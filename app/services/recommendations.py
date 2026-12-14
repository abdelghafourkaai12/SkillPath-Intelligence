import logging

from fastapi import HTTPException
from neo4j import Driver
from pymongo.database import Database

from app.cypher.queries import EXPLANATION_PATH, GAP_ANALYSIS
from app.services.catalogue import serialize
from app.services.planner import build_recommendation_plans, full_learning_path

logger = logging.getLogger(__name__)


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


def analyze_gaps(database: Database, driver: Driver, student_id: str) -> tuple[dict, dict, list[dict]]:
    student = _student(database, student_id)
    job = _job(database, student)
    try:
        with driver.session() as session:
            records = session.run(GAP_ANALYSIS, student_id=student_id)
            gaps = [dict(record) for record in records]
    except Exception:
        logger.exception("Analyse Cypher des lacunes impossible pour %s", student_id)
        raise
    # The graph is intentionally authoritative for endpoint analysis.
    return student, job, gaps


def recommendations(database: Database, driver: Driver, student_id: str) -> dict:
    student, job, gaps = analyze_gaps(database, driver, student_id)
    courses = [serialize(item) for item in database.formations.find()]
    if not gaps:
        return {
            "etudiant_id": student_id, "metier_cible": job["title"],
            "lacunes": [], "recommandations": [],
        }

    plans = build_recommendation_plans(gaps, courses, student)
    output = []
    for item in plans:
        course = item["formation"]
        explanations = []
        paths = []
        for skill in item["lacunes_couvertes"]:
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
                raise
            if record is None:
                continue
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
            paths.append(path_json)
            explanations.append(
                f"Étudiant « {student['name']} » : manque {skill} → "
                f"Formation « {course['title']} » enseigne {skill} → "
                f"Métier « {job['title']} » exige {skill}."
            )
        if explanations:
            output.append({
                "formation": course,
                "parcours": item["plan"],
                "lacunes_couvertes": item["lacunes_couvertes"],
                "prerequis": item["prerequis"],
                "explication": " ".join(explanations),
                "chemin": paths[0] if len(paths) == 1 else {"paths": paths},
            })
    return {
        "etudiant_id": student_id,
        "metier_cible": job["title"],
        "lacunes": gaps,
        "recommandations": output,
    }


def learning_path(database: Database, driver: Driver, student_id: str) -> dict:
    student, job, gaps = analyze_gaps(database, driver, student_id)
    courses = [serialize(item) for item in database.formations.find()]
    path = full_learning_path(gaps, courses, student)
    return {
        "etudiant_id": student_id,
        "metier_cible": job["title"],
        "formations": path,
        "duree_totale": sum(item["duration"] for item in path),
    }
