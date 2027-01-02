
import logging

from pymongo.database import Database
from neo4j import Driver

logger = logging.getLogger(__name__)

CONSTRAINTS = [
    "CREATE CONSTRAINT etudiant_id IF NOT EXISTS FOR (n:Etudiant) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT competence_nom IF NOT EXISTS FOR (n:Competence) REQUIRE n.nom IS UNIQUE",
    "CREATE CONSTRAINT formation_code IF NOT EXISTS FOR (n:Formation) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT metier_code IF NOT EXISTS FOR (n:Metier) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT domaine_code IF NOT EXISTS FOR (n:Domaine) REQUIRE n.code IS UNIQUE",
    "CREATE INDEX competence_domaine IF NOT EXISTS FOR (n:Competence) ON (n.domain)",
    "CREATE INDEX etudiant_metier IF NOT EXISTS FOR (n:Etudiant) ON (n.target_metier)",
    "CREATE INDEX metier_titre IF NOT EXISTS FOR (n:Metier) ON (n.title)",
    "CREATE INDEX formation_titre IF NOT EXISTS FOR (n:Formation) ON (n.title)",
    # Index de performance mesuré par scripts/performance_neo4j.py :
    # créé ici (sync + démarrage API) pour exister sur une base neuve.
    "CREATE INDEX formation_niveau IF NOT EXISTS FOR (f:Formation) ON (f.level)",
]

def student_in_graph(student: dict) -> bool:
    """Présence dans Neo4j décidée par `statut`, source de vérité unique.

    "actif" -> dans le graphe, "archive" -> hors du graphe, quoi que
    vaille l'ancien champ `graph_enabled`. Celui-ci ne sert plus que
    pour les très anciens documents sans `statut`. Un statut inconnu
    (ancien document libre) est traité comme hors graphe : mieux vaut
    un étudiant absent qu'un statut inventé dans Neo4j.
    """
    statut = student.get("statut")
    if statut == "actif":
        return True
    if statut == "archive":
        return False
    if statut is None:
        return student.get("graph_enabled", True) is not False
    return False


MANAGED_RELATIONSHIPS = [
    "POSSEDE",
    "VISE",
    "A_SUIVI",
    "ENSEIGNE",
    "PREREQUIS",
    "REQUIERT",
    "EXIGE",
    "APPARTIENT_A",
]

# Réconciliation ciblée : pour chaque type de relation géré, on supprime
# uniquement les relations dont la paire (source, cible) n'existe plus dans
# MongoDB. Exemple : une compétence retirée du profil d'un étudiant laisse
# une relation POSSEDE obsolète dans Neo4j tant que la synchronisation ne
# la réconcilie pas ; le nœud Competence global, lui, n'est jamais supprimé
# ici car il peut encore servir à d'autres étudiants ou formations.
# (type, label source, clé source, label cible, clé cible, clé des données,
#  champ source dans les données, champ cible dans les données)
RECONCILIATIONS = [
    ("POSSEDE", "Etudiant", "id", "Competence", "nom",
     "student_skills", "id", "name"),
    ("VISE", "Etudiant", "id", "Metier", "code",
     "student_jobs", "id", "target"),
    ("A_SUIVI", "Etudiant", "id", "Formation", "code",
     "completed_courses", "id", "code"),
    ("ENSEIGNE", "Formation", "code", "Competence", "nom",
     "taught_skills", "code", "name"),
    ("PREREQUIS", "Formation", "code", "Formation", "code",
     "course_prerequisites", "code", "prerequisite"),
    ("REQUIERT", "Formation", "code", "Competence", "nom",
     "skill_prerequisites", "code", "name"),
    ("EXIGE", "Metier", "code", "Competence", "nom",
     "job_requirements", "code", "name"),
    ("APPARTIENT_A", "Competence", "nom", "Domaine", "code",
     "competences", "name", "domain_code"),
]


def _reconcile_relationships(tx, data: dict) -> dict[str, int]:
    """Supprime les relations gérées devenues obsolètes, type par type.

    Ne supprime jamais de nœud : une compétence retirée d'un profil perd
    seulement sa relation POSSEDE avec cet étudiant.
    """
    deleted: dict[str, int] = {}
    for rel_type, src_label, src_key, dst_label, dst_key, data_key, src_field, dst_field in RECONCILIATIONS:
        pairs = [[item[src_field], item[dst_field]] for item in data[data_key]]
        summary = tx.run(
            f"""
            MATCH (a:{src_label})-[r:{rel_type}]->(b:{dst_label})
            WHERE NOT [a.{src_key}, b.{dst_key}] IN $pairs
            DELETE r
            """,
            pairs=pairs,
        ).consume()
        deleted[rel_type] = summary.counters.relationships_deleted
    return deleted


def _deduplicate_relationships(tx) -> dict[str, int]:
    """Supprime les relations gérées en double, une seule conservée.

    L'API crée les relations en MERGE et n'en produit pas en double,
    mais une relation dupliquée injectée à la main dans Neo4j
    survivait à la réconciliation, qui ne compare que les paires
    (source, cible). Ici, pour chaque paire, toutes les relations
    sauf la première sont supprimées ; aucun nœud n'est touché.
    """
    deleted: dict[str, int] = {}
    for rel_type, src_label, _sk, dst_label, _dk, *_rest in RECONCILIATIONS:
        summary = tx.run(
            f"""
            MATCH (a:{src_label})-[r:{rel_type}]->(b:{dst_label})
            WITH a, b, collect(r) AS rels
            WHERE size(rels) > 1
            UNWIND rels[1..] AS doublon
            DELETE doublon
            """,
        ).consume()
        deleted[rel_type] = summary.counters.relationships_deleted
    return deleted


def _prepare_data(database: Database) -> dict:
    # `statut` décide seul : un archivé sort du graphe à la prochaine
    # synchronisation (réconciliation + suppression du nœud), un
    # étudiant réactivé y rentre, même si `graph_enabled` dit l'inverse.
    students = [
        student for student in database.etudiants.find()
        if student_in_graph(student)
    ]
    courses = list(database.formations.find())
    jobs = list(database.metiers.find())
    # The fourth MongoDB collection is the canonical skill catalogue.
    if hasattr(database, "competences"):
        competence_documents = list(database.competences.find())
    else:  # Backward-compatible fallback for isolated unit tests.
        names = {skill for course in courses for skill in course.get("skills_taught", [])}
        names.update(req["name"] for job in jobs for req in job.get("required_skills", []))
        names.update(skill["name"] for student in students for skill in student.get("current_skills", []))
        competence_documents = [{"name": name, "domain": "Non classé", "description": name} for name in sorted(names)]

    course_codes = {course["code"] for course in courses}
    job_codes = {job["code"] for job in jobs}

    # Validate references before modifying Neo4j.
    for student in students:
        target = student.get("target_metier")

        if target not in job_codes:
            raise ValueError(
                f"Étudiant {student['_id']} : métier cible introuvable ({target})"
            )

        for code in student.get("completed_formations", []):
            if code not in course_codes:
                raise ValueError(
                    f"Étudiant {student.get('name')} ({student['_id']}) : "
                    f"formation terminée hors catalogue ({code}). Corrigez le "
                    "code dans le profil ou archivez l'étudiant, puis relancez "
                    "la synchronisation."
                )

        skill_names = {doc["name"] for doc in competence_documents}
        for skill in student.get("current_skills", []):
            if skill["name"] not in skill_names:
                raise ValueError(
                    f"Étudiant {student.get('name')} ({student['_id']}) : "
                    f"compétence hors catalogue ({skill['name']}). Corrigez "
                    "l'orthographe vers le catalogue ou ajoutez la compétence, "
                    "puis relancez la synchronisation."
                )

    formation_nodes = [
        {
            "code": course["code"],
            "title": course["title"],
            "description": course.get("description"),
            "level": course.get("level"),
            "duration": course.get("duration"),
            "tags": course.get("tags", []),
        }
        for course in courses
    ]

    job_nodes = [
        {
            "code": job["code"],
            "title": job["title"],
            "description": job.get("description"),
        }
        for job in jobs
    ]

    domain_codes = {
        "Data & IA": "DATA_IA",
        "Développement": "DEVELOPPEMENT",
        "Cloud & DevOps": "CLOUD_DEVOPS",
        "Bases de données": "BASES_DONNEES",
        "Cybersécurité": "CYBERSECURITE",
        "Non classé": "NON_CLASSE",
    }
    domain_nodes = {}
    competence_nodes = []
    for competence in competence_documents:
        domain = competence.get("domain", "Non classé")
        domain_code = domain_codes.get(domain, domain.upper().replace(" ", "_").replace("&", "ET"))
        domain_nodes[domain_code] = {"code": domain_code, "name": domain}
        competence_nodes.append({
            "name": competence["name"],
            "domain_code": domain_code,
            "domain": domain,
            "description": competence.get("description", ""),
        })

    student_nodes = [
        {
            "id": str(student["_id"]),
            "name": student["name"],
            "email": student["email"],
            "target_metier": student["target_metier"],
        }
        for student in students
    ]

    taught_skills = []
    course_prerequisites = []
    skill_prerequisites = []
    job_requirements = []
    student_skills = []
    student_jobs = []
    completed_courses = []

    for course in courses:
        for skill in course.get("skills_taught", []):
            taught_skills.append({
                "code": course["code"],
                "name": skill,
            })

        for prerequisite in course.get("prerequisites", []):
            if prerequisite in course_codes:
                course_prerequisites.append({
                    "code": course["code"],
                    "prerequisite": prerequisite,
                })
            else:
                skill_prerequisites.append({
                    "code": course["code"],
                    "name": prerequisite,
                })

    for job in jobs:
        for requirement in job.get("required_skills", []):
            job_requirements.append({
                "code": job["code"],
                "name": requirement["name"],
                "level": requirement["level"],
            })

    for student in students:
        student_id = str(student["_id"])

        student_jobs.append({
            "id": student_id,
            "target": student["target_metier"],
        })

        for skill in student.get("current_skills", []):
            student_skills.append({
                "id": student_id,
                "name": skill["name"],
                "level": skill["level"],
            })

        for code in set(student.get("completed_formations", [])):
            completed_courses.append({
                "id": student_id,
                "code": code,
            })

    return {
        "students": student_nodes,
        "courses": formation_nodes,
        "jobs": job_nodes,
        "domains": list(domain_nodes.values()),
        "competences": competence_nodes,
        "taught_skills": taught_skills,
        "course_prerequisites": course_prerequisites,
        "skill_prerequisites": skill_prerequisites,
        "job_requirements": job_requirements,
        "student_skills": student_skills,
        "student_jobs": student_jobs,
        "completed_courses": completed_courses,
    }


def _sync_transaction(tx, data: dict) -> None:
    # 1. Create or update Formation nodes.
    tx.run(
        """
        UNWIND $items AS item
        MERGE (f:Formation {code: item.code})
        SET f.title = item.title,
            f.description = item.description,
            f.level = item.level,
            f.duration = item.duration,
            f.tags = item.tags
        """,
        items=data["courses"],
    ).consume()

    # 2. Create or update Metier nodes.
    tx.run(
        """
        UNWIND $items AS item
        MERGE (m:Metier {code: item.code})
        SET m.title = item.title,
            m.description = item.description
        """,
        items=data["jobs"],
    ).consume()

    # 3. Create or update Etudiant nodes.
    tx.run(
        """
        UNWIND $items AS item
        MERGE (s:Etudiant {id: item.id})
        SET s.name = item.name,
            s.email = item.email,
            s.target_metier = item.target_metier
        """,
        items=data["students"],
    ).consume()

    # 4. Create or update Domain nodes (the fifth node category).
    tx.run(
        """
        UNWIND $items AS item
        MERGE (d:Domaine {code: item.code})
        SET d.name = item.name
        """,
        items=data["domains"],
    ).consume()

    # 5. Synchronize the skill catalogue and its domain membership.
    tx.run(
        """
        UNWIND $items AS item
        MERGE (c:Competence {nom: item.name})
        SET c.domain = item.domain,
            c.description = item.description
        WITH c, item
        MATCH (d:Domaine {code: item.domain_code})
        MERGE (c)-[:APPARTIENT_A]->(d)
        """,
        items=data["competences"],
    ).consume()

    # 7. Formation teaches Competence.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (f:Formation {code: item.code})
        MERGE (c:Competence {nom: item.name})
        MERGE (f)-[:ENSEIGNE]->(c)
        """,
        items=data["taught_skills"],
    ).consume()

    # 6. Formation requires another Formation.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (f:Formation {code: item.code})
        MATCH (required:Formation {code: item.prerequisite})
        MERGE (f)-[:PREREQUIS]->(required)
        """,
        items=data["course_prerequisites"],
    ).consume()

    # 7. Formation requires a skill prerequisite.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (f:Formation {code: item.code})
        MERGE (c:Competence {nom: item.name})
        MERGE (f)-[:REQUIERT]->(c)
        """,
        items=data["skill_prerequisites"],
    ).consume()

    # 8. Metier requires Competence.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (m:Metier {code: item.code})
        MERGE (c:Competence {nom: item.name})
        MERGE (m)-[r:EXIGE]->(c)
        SET r.niveau = item.level
        """,
        items=data["job_requirements"],
    ).consume()

    # 9. Etudiant possesses Competence.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (s:Etudiant {id: item.id})
        MERGE (c:Competence {nom: item.name})
        MERGE (s)-[r:POSSEDE]->(c)
        SET r.niveau = item.level
        """,
        items=data["student_skills"],
    ).consume()

    # 10. Etudiant targets Metier.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (s:Etudiant {id: item.id})
        MATCH (m:Metier {code: item.target})
        MERGE (s)-[:VISE]->(m)
        """,
        items=data["student_jobs"],
    ).consume()

    # 11. Etudiant completed Formation.
    tx.run(
        """
        UNWIND $items AS item
        MATCH (s:Etudiant {id: item.id})
        MATCH (f:Formation {code: item.code})
        MERGE (s)-[:A_SUIVI]->(f)
        """,
        items=data["completed_courses"],
    ).consume()

    # 12. Réconcilier : supprimer les relations gérées qui n'existent plus
    # dans MongoDB (compétence retirée d'un profil, formation terminée
    # retirée, métier cible changé, prérequis ou exigence retirés...).
    # Les nœuds cibles ne sont pas supprimés ici.
    deleted = _reconcile_relationships(tx, data)

    # 12bis. Supprimer les relations gérées en double (injection
    # manuelle dans Neo4j) en n'en gardant qu'une par paire.
    duplicates = _deduplicate_relationships(tx)

    # 13. Remove students no longer present in MongoDB.
    tx.run(
        """
        MATCH (s:Etudiant)
        WHERE NOT (s.id IN $ids)
        DETACH DELETE s
        """,
        ids=[item["id"] for item in data["students"]],
    ).consume()

    # 13. Remove obsolete formations.
    tx.run(
        """
        MATCH (f:Formation)
        WHERE NOT (f.code IN $codes)
        DETACH DELETE f
        """,
        codes=[item["code"] for item in data["courses"]],
    ).consume()

    # 14. Remove obsolete jobs.
    tx.run(
        """
        MATCH (m:Metier)
        WHERE NOT (m.code IN $codes)
        DETACH DELETE m
        """,
        codes=[item["code"] for item in data["jobs"]],
    ).consume()

    # 16. Remove competencies that left the catalogue AND have no
    # relationship left. A catalogue competence is never deleted here,
    # even if no student currently possesses it.
    tx.run(
        """
        MATCH (c:Competence)
        WHERE NOT (c.nom IN $names) AND NOT (c)--()
        DETACH DELETE c
        """,
        names=[item["name"] for item in data["competences"]],
    ).consume()

    tx.run(
        """
        MATCH (d:Domaine)
        WHERE NOT (d)<-[:APPARTIENT_A]-(:Competence)
        DETACH DELETE d
        """
    ).consume()

    return {"obsoletes": deleted, "doublons": duplicates}


def ensure_neo4j_schema(driver: Driver) -> None:
    """Contraintes et index Neo4j (dont formation_niveau), idempotent.

    Appelé par la synchronisation et au démarrage de l'API pour qu'une
    base neuve ait le schéma sans attendre un premier CRUD.
    """
    with driver.session() as session:
        for statement in CONSTRAINTS:
            session.run(statement).consume()


def sync_graph(database: Database, driver: Driver) -> dict[str, int]:
    data = _prepare_data(database)

    ensure_neo4j_schema(driver)

    with driver.session() as session:
        # All data modifications happen in one transaction.
        deleted = session.execute_write(_sync_transaction, data)

    if isinstance(deleted, dict) and "obsoletes" in deleted:
        obsolete = deleted["obsoletes"]
        duplicates = deleted["doublons"]
    else:  # double de test renvoyant l'ancien format
        obsolete = deleted if isinstance(deleted, dict) else {}
        duplicates = {}

    result = {
        "etudiants": len(data["students"]),
        "formations": len(data["courses"]),
        "metiers": len(data["jobs"]),
        "competences": len(data["competences"]),
        "domaines": len(data["domains"]),
        "relations_obsoletes_supprimees": sum(obsolete.values()),
        "relations_doublons_supprimees": sum(duplicates.values()),
    }

    logger.info("Synchronisation Neo4j terminée : %s", result)

    return result


def sync_after_mutation(database: Database) -> dict:
    """Synchronise Neo4j juste après une écriture CRUD réussie.

    Sans cela, retirer une compétence d'un profil mettait MongoDB à jour
    mais laissait l'ancienne relation POSSEDE dans le graphe jusqu'au
    lancement manuel de scripts/sync_neo4j.py : le profil affichait 9
    compétences et le Knowledge Graph toujours 10. L'écriture MongoDB
    reste la source de vérité : si Neo4j est injoignable, l'écriture
    n'est pas annulée, mais l'échec est renvoyé à l'appelant pour
    apparaître dans la réponse API (`synchronise: false` +
    `avertissement`) au lieu d'un succès mensonger. Le script manuel
    reste le filet de sécurité.
    """
    try:
        from app.db.neo4j import get_driver

        result = sync_graph(database, get_driver())
        return {"synchronise": True, "erreur": None, "details": result}
    except Exception as exc:
        logger.exception(
            "Synchronisation Neo4j après écriture CRUD impossible ; "
            "relancez python scripts/sync_neo4j.py"
        )
        return {
            "synchronise": False,
            "erreur": f"{type(exc).__name__} : {exc}"[:500],
            "details": None,
        }
