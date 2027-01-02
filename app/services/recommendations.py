import logging

from fastapi import HTTPException
from neo4j import Driver
from pymongo.database import Database

from app.cypher.queries import EXPLANATION_PATH
from app.services.catalogue import serialize
from app.services.planner import (
    assess_skills, build_recommendation_plans, career_matching, find_gaps,
    full_learning_path,
)
from app.services.sync import student_in_graph

logger = logging.getLogger(__name__)

UNSYNCED_WARNING = (
    "Étudiant pas encore synchronisé dans Neo4j : l'analyse ci-dessous est "
    "calculée depuis MongoDB. Lancez python scripts/sync_neo4j.py pour "
    "mettre le graphe à jour."
)

STALE_GRAPH_WARNING = (
    "Graphe Neo4j pas à jour par rapport à MongoDB : les relations de "
    "cet étudiant dans Neo4j diffèrent de son profil MongoDB. Lancez "
    "python scripts/sync_neo4j.py pour mettre le graphe à jour."
)


def _student(database: Database, student_id: str) -> dict:
    student = database.etudiants.find_one({"_id": _object_id(student_id)})
    if student is None:
        raise HTTPException(status_code=404, detail="Étudiant introuvable")
    return serialize(student)


def _object_id(value: str):
    from bson import ObjectId

    if not ObjectId.is_valid(value):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    return ObjectId(value)


def _job(database: Database, student: dict) -> dict:
    job = database.metiers.find_one({"code": student["target_metier"]})
    if job is None:
        raise HTTPException(status_code=404, detail="Métier cible introuvable")
    return serialize(job)


def _graph_student_state(session, student_id: str) -> dict | None:
    """État réel de l'étudiant dans Neo4j : nœud + relations, ou None."""
    record = session.run(
        "MATCH (s:Etudiant {id: $student_id}) "
        "RETURN s.name AS name, s.email AS email, "
        "s.target_metier AS target_metier",
        student_id=student_id,
    ).single()
    if record is None:
        return None
    skills = session.run(
        "MATCH (s:Etudiant {id: $student_id})-[r:POSSEDE]->(c:Competence) "
        "RETURN c.nom AS name, r.niveau AS level",
        student_id=student_id,
    )
    jobs = session.run(
        "MATCH (s:Etudiant {id: $student_id})-[:VISE]->(m:Metier) "
        "RETURN m.code AS code",
        student_id=student_id,
    )
    formations = session.run(
        "MATCH (s:Etudiant {id: $student_id})-[:A_SUIVI]->(f:Formation) "
        "RETURN f.code AS code",
        student_id=student_id,
    )
    return {
        "name": record["name"],
        "email": record["email"],
        "target_metier": record["target_metier"],
        "skills": [(row["name"], row["level"]) for row in skills],
        "jobs": [row["code"] for row in jobs],
        "formations": [row["code"] for row in formations],
    }


def is_synchronized(driver: Driver, student_id: str,
                    student: dict | None = None) -> bool:
    """Le graphe reflète-t-il exactement le profil MongoDB ?

    Avant, seule l'existence du nœud Etudiant comptait : un profil
    modifié sans synchronisation réussie gardait `synchronise: true`
    alors que ses relations Neo4j étaient périmées. Maintenant les
    relations réelles (POSSEDE avec niveaux, VISE, A_SUIVI, sans
    doublon) et les propriétés du nœud sont comparées à MongoDB.
    Un étudiant archivé est « synchronisé » quand il est absent du
    graphe, et périmé s'il y est encore.
    """
    try:
        with driver.session() as session:
            state = _graph_student_state(session, student_id)
    except Exception:
        logger.exception("Vérification de synchronisation impossible pour %s", student_id)
        return False
    if student is None:
        # Appelant historique sans profil : existence du nœud seulement.
        return state is not None
    if not student_in_graph(student):
        return state is None
    if state is None:
        return False
    expected_skills = {
        skill["name"]: skill["level"]
        for skill in student.get("current_skills", [])
    }
    return (
        state["name"] == student.get("name")
        and state["email"] == student.get("email")
        and state["target_metier"] == student.get("target_metier")
        and len(state["skills"]) == len(expected_skills)
        and dict(state["skills"]) == expected_skills
        and state["jobs"] == [student.get("target_metier")]
        and len(state["formations"])
        == len(set(student.get("completed_formations", [])))
        and set(state["formations"])
        == set(student.get("completed_formations", []))
    )


def analyze_gaps(database: Database, driver: Driver, student_id: str) -> tuple[dict, dict, list[dict]]:
    """Lacunes = niveau actuel comparé aux exigences du métier cible.

    Calculées depuis MongoDB (source de vérité des profils) pour qu'un
    étudiant pas encore synchronisé dans Neo4j ne paraisse pas sans
    lacune. Le graphe sert aux chemins d'explication quand il est à jour.
    """
    student = _student(database, student_id)
    job = _job(database, student)
    return student, job, find_gaps(student, job)


def _progress(student: dict, courses: list[dict], path: list[dict]) -> dict:
    by_code = {course["code"]: course for course in courses}
    completed = [by_code[code] for code in student.get("completed_formations", [])
                 if code in by_code]
    unknown = [code for code in student.get("completed_formations", [])
               if code not in by_code]
    total = len(completed) + len(path)
    return {
        "formations_terminees": [course["code"] for course in completed],
        "formations_restantes": [course["code"] for course in path],
        "codes_inconnus": unknown,
        "pourcentage": round(100 * len(completed) / total) if total else 100,
    }


def _fallback_path(student: dict, job: dict, course: dict, skill: str) -> dict:
    """Chemin d'explication construit depuis MongoDB si Neo4j est en retard."""
    nodes = [
        {"id": f"etudiant:{student['id']}", "labels": ["Etudiant"],
         "properties": {"id": student["id"], "name": student["name"]}},
        {"id": f"metier:{job['code']}", "labels": ["Metier"],
         "properties": {"code": job["code"], "title": job["title"]}},
        {"id": f"competence:{skill}", "labels": ["Competence"],
         "properties": {"nom": skill}},
        {"id": f"formation:{course['code']}", "labels": ["Formation"],
         "properties": {"code": course["code"], "title": course["title"]}},
    ]
    relationships = [
        {"id": "vise", "type": "VISE", "start_node": nodes[0]["id"],
         "end_node": nodes[1]["id"], "properties": {}},
        {"id": "exige", "type": "EXIGE", "start_node": nodes[1]["id"],
         "end_node": nodes[2]["id"], "properties": {}},
        {"id": "enseigne", "type": "ENSEIGNE", "start_node": nodes[3]["id"],
         "end_node": nodes[2]["id"], "properties": {}},
    ]
    return {"nodes": nodes, "relationships": relationships}


def recommendations(database: Database, driver: Driver, student_id: str) -> dict:
    student, job, gaps = analyze_gaps(database, driver, student_id)
    courses = [serialize(item) for item in database.formations.find()]
    synchronized = is_synchronized(driver, student_id, student)
    jobs = [serialize(item) for item in database.metiers.find()]
    base = {
        "etudiant_id": student_id,
        "metier_cible": job["title"],
        "lacunes": gaps,
        "evaluation": assess_skills(student, job),
        "metier_alternatif": career_matching(
            student, jobs, student["target_metier"]),
        "synchronise": synchronized,
        "avertissement": None if synchronized else STALE_GRAPH_WARNING,
        "progression": _progress(student, courses, full_learning_path(gaps, courses, student)),
    }
    if not gaps:
        return {**base, "recommandations": [],
                "raison": "Aucune lacune : le niveau actuel couvre toutes les "
                          "compétences exigées par le métier cible."}

    plans = build_recommendation_plans(gaps, courses, student)
    gap_levels = {gap["competence"]: gap for gap in gaps}
    # Priorité : plus la formation couvre de niveaux manquants, plus elle
    # passe tôt ; à égalité, la plus courte d'abord.
    plans.sort(key=lambda item: (
        -sum(gap_levels[skill]["niveau_manquant"] for skill in item["lacunes_couvertes"]),
        -len(item["lacunes_couvertes"]),
        item["formation"]["duration"],
        item["formation"]["code"],
    ))
    output = []
    for rank, item in enumerate(plans, start=1):
        course = item["formation"]
        explanations = []
        paths = []
        for skill in item["lacunes_couvertes"]:
            gap = gap_levels[skill]
            explanations.append(
                f"Priorité {rank} : « {job['title']} » exige {skill} niveau "
                f"{gap['niveau_requis']}, niveau actuel {gap['niveau_actuel']} "
                f"(manque {gap['niveau_manquant']}). La formation "
                f"« {course['title']} » ({course['code']}, {course['duration']} h) "
                f"enseigne {skill}"
                + (f" après ses prérequis {', '.join(item['prerequis'])}."
                   if item["prerequis"] else ", sans prérequis bloquant.")
            )
            path_json = None
            if synchronized:
                try:
                    with driver.session() as session:
                        record = session.run(
                            EXPLANATION_PATH,
                            student_id=student_id,
                            formation_code=course["code"],
                            skill_name=skill,
                        ).single()
                except Exception:
                    logger.exception("Chemin d'explication impossible")
                    record = None
                if record is not None:
                    path = record["p"]
                    path_json = {
                        "nodes": [
                            {"id": str(node.element_id), "labels": list(node.labels),
                             "properties": dict(node)}
                            for node in path.nodes
                        ],
                        "relationships": [
                            {"id": str(rel.element_id), "type": rel.type,
                             "start_node": str(rel.start_node.element_id),
                             "end_node": str(rel.end_node.element_id),
                             "properties": dict(rel)}
                            for rel in path.relationships
                        ],
                    }
            paths.append(path_json or _fallback_path(student, job, course, skill))
        nodes = {node["id"]: node for path in paths for node in path["nodes"]}
        relationships = {
            rel["id"]: rel for path in paths for rel in path["relationships"]
        }
        output.append({
            "formation": course,
            "parcours": item["plan"],
            "lacunes_couvertes": item["lacunes_couvertes"],
            "prerequis": item["prerequis"],
            "priorite": rank,
            "explication": " ".join(explanations),
            "chemin": {
                "nodes": list(nodes.values()),
                "relationships": list(relationships.values()),
                "paths": paths,
            },
        })
    raison = None
    if not output:
        raison = (
            "Des lacunes existent mais aucune formation du catalogue ne les "
            "couvre avec des prérequis satisfaisables : "
            + ", ".join(gap["competence"] for gap in gaps) + "."
        )
    return {**base, "recommandations": output, "raison": raison}


def learning_path(database: Database, driver: Driver, student_id: str) -> dict:
    student, job, gaps = analyze_gaps(database, driver, student_id)
    courses = [serialize(item) for item in database.formations.find()]
    path = full_learning_path(gaps, courses, student)
    synchronized = is_synchronized(driver, student_id, student)
    raison = None
    if not path:
        raison = (
            "Aucune formation restante : le niveau actuel couvre les "
            "exigences du métier cible."
            if not gaps else
            "Aucune formation du catalogue ne couvre les lacunes restantes "
            "avec des prérequis satisfaisables : "
            + ", ".join(gap["competence"] for gap in gaps) + "."
        )
    jobs = [serialize(item) for item in database.metiers.find()]
    return {
        "etudiant_id": student_id,
        "metier_cible": job["title"],
        "formations": path,
        "duree_totale": sum(item["duration"] for item in path),
        "lacunes": gaps,
        "evaluation": assess_skills(student, job),
        "metier_alternatif": career_matching(
            student, jobs, student["target_metier"]),
        "synchronise": synchronized,
        "avertissement": None if synchronized else STALE_GRAPH_WARNING,
        "raison": raison,
        "progression": _progress(student, courses, path),
    }
