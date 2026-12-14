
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
]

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


def _prepare_data(database: Database) -> dict:
    students = list(
    database.etudiants.find({"graph_enabled": {"$ne": False}})
)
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
                    f"Étudiant {student['_id']} : formation terminée introuvable ({code})"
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

    # 5. Delete relationships managed by this synchronization.
    tx.run(
        """
        MATCH ()-[r]->()
        WHERE type(r) IN $types
        DELETE r
        """,
        types=MANAGED_RELATIONSHIPS,
    ).consume()

    # 6. Synchronize the skill catalogue and its domain membership.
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

    # 12. Remove students no longer present in MongoDB.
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

    # 15. Remove orphan competencies.
    tx.run(
        """
        MATCH (c:Competence)
        WHERE NOT (c)--()
        DETACH DELETE c
        """
    ).consume()

    tx.run(
        """
        MATCH (d:Domaine)
        WHERE NOT (d)<-[:APPARTIENT_A]-(:Competence)
        DETACH DELETE d
        """
    ).consume()


def sync_graph(database: Database, driver: Driver) -> dict[str, int]:
    data = _prepare_data(database)

    with driver.session() as session:
        # Schema setup.
        for statement in CONSTRAINTS:
            session.run(statement).consume()

        # All data modifications happen in one transaction.
        session.execute_write(_sync_transaction, data)

    result = {
        "etudiants": len(data["students"]),
        "formations": len(data["courses"]),
        "metiers": len(data["jobs"]),
        "competences": len(data["competences"]),
        "domaines": len(data["domains"]),
    }

    logger.info("Synchronisation Neo4j terminée : %s", result)

    return result
