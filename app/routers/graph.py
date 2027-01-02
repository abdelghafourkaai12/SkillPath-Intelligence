import logging

from bson import ObjectId
from fastapi import APIRouter, HTTPException
from pymongo.database import Database

from app.cypher.queries import STUDENT_GRAPH
from app.db.mongo import get_database
from app.db.neo4j import get_driver
from app.services.recommendations import (
    STALE_GRAPH_WARNING, UNSYNCED_WARNING, is_synchronized,
)
from app.services.sync import student_in_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/graph", tags=["graphe"])


def _fallback_graph(database: Database, student_id: str) -> dict | None:
    """Graphe construit depuis MongoDB pour un étudiant pas encore synchronisé.

    Avant, l'endpoint renvoyait 404 et l'interface affichait « Could not
    load the graph » alors que le profil existe. On montre le même
    contenu (étudiant, compétences, formations terminées, métier visé)
    avec un avertissement explicite.
    """
    if not ObjectId.is_valid(student_id):
        return None
    student = database.etudiants.find_one({"_id": ObjectId(student_id)})
    if student is None:
        return None
    nodes = [{
        "id": f"etudiant:{student_id}", "labels": ["Etudiant"],
        "properties": {"id": student_id, "name": student["name"],
                       "email": student.get("email", "")},
    }]
    edges = []

    def add(node_id, label, properties, edge_type, source, target, edge_props=None):
        if all(node["id"] != node_id for node in nodes):
            nodes.append({"id": node_id, "labels": [label], "properties": properties})
        edges.append({
            "id": f"{edge_type}:{source}->{target}", "type": edge_type,
            "source": source, "target": target, "properties": edge_props or {},
        })

    student_node = nodes[0]["id"]
    for skill in student.get("current_skills", []):
        add(f"competence:{skill['name']}", "Competence", {"nom": skill["name"]},
            "POSSEDE", student_node, f"competence:{skill['name']}",
            {"niveau": skill["level"]})
    formations = {doc["code"]: doc for doc in database.formations.find()}
    for code in student.get("completed_formations", []):
        course = formations.get(code)
        title = course["title"] if course else f"{code} (hors catalogue)"
        add(f"formation:{code}", "Formation", {"code": code, "title": title},
            "A_SUIVI", student_node, f"formation:{code}")
        if course:
            for skill in course.get("skills_taught", []):
                add(f"competence:{skill}", "Competence", {"nom": skill},
                    "ENSEIGNE", f"formation:{code}", f"competence:{skill}")
    job = database.metiers.find_one({"code": student.get("target_metier")})
    if job:
        add(f"metier:{job['code']}", "Metier",
            {"code": job["code"], "title": job["title"]},
            "VISE", student_node, f"metier:{job['code']}")
        for requirement in job.get("required_skills", []):
            add(f"competence:{requirement['name']}", "Competence",
                {"nom": requirement["name"]},
                "EXIGE", f"metier:{job['code']}",
                f"competence:{requirement['name']}",
                {"niveau": requirement["level"]})
    return {
        "nodes": nodes,
        "edges": edges,
        "synchronise": False,
        "avertissement": UNSYNCED_WARNING,
    }


@router.get("/etudiants/{student_id}")
def student_graph(student_id: str):
    # Identifiant mal formé : 400, comme les autres endpoints (avant :
    # 404, indiscernable d'un étudiant absent). Vérifié avant tout
    # accès base pour répondre même si Neo4j est injoignable.
    if not ObjectId.is_valid(student_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    database = get_database()
    student = database.etudiants.find_one({"_id": ObjectId(student_id)})
    if student is None:
        raise HTTPException(status_code=404, detail="Étudiant introuvable")

    driver = get_driver()
    try:
        with driver.session() as session:
            record = session.run(STUDENT_GRAPH, student_id=student_id).single()
    except Exception:
        # Neo4j injoignable : graphe reconstruit depuis MongoDB avec
        # avertissement, plutôt qu'un 500 sans contenu.
        logger.exception("Lecture du graphe Neo4j impossible")
        if not student_in_graph(student):
            return {
                "nodes": [], "edges": [], "synchronise": False,
                "avertissement": (
                    "Étudiant archivé (hors graphe) et Neo4j "
                    "injoignable : absence du graphe non vérifiée."),
            }
        fallback = _fallback_graph(database, student_id)
        fallback["avertissement"] = (
            "Neo4j injoignable : graphe reconstruit depuis MongoDB. "
            + UNSYNCED_WARNING)
        return fallback

    if record is None or record["student"] is None:
        if not student_in_graph(student):
            # Archivé et absent de Neo4j : c'est l'état correct.
            return {
                "nodes": [], "edges": [], "synchronise": True,
                "avertissement": (
                    "Étudiant archivé : il est hors du graphe Neo4j, "
                    "c'est l'état attendu."),
            }
        fallback = _fallback_graph(database, student_id)
        if fallback is not None:
            return fallback
        raise HTTPException(status_code=404, detail="Étudiant introuvable")
    # `is not None`, pas la vérité booléenne : une relation sans propriétés
    # (VISE, A_SUIVI) est falsy pour le driver et disparaissait du graphe.
    nodes = [record["student"],
             *[node for node in record["connected_nodes"] if node is not None]]
    unique_nodes = {node.element_id: node for node in nodes}
    relationships = {rel.element_id: rel
                     for rel in record["relationships"] if rel is not None}
    # Fraîcheur réelle : les relations Neo4j sont comparées au profil
    # MongoDB, l'existence du nœud ne suffit plus à dire « synchronisé »
    # (un archivé encore présent est aussi périmé).
    synchronized = is_synchronized(driver, student_id, student)
    return {
        "nodes": [
            {"id": str(node.element_id), "labels": list(node.labels), "properties": dict(node)}
            for node in unique_nodes.values()
        ],
        "edges": [
            {"id": str(rel.element_id), "type": rel.type,
             "source": str(rel.start_node.element_id),
             "target": str(rel.end_node.element_id), "properties": dict(rel)}
            for rel in relationships.values()
        ],
        "synchronise": synchronized,
        "avertissement": None if synchronized else STALE_GRAPH_WARNING,
    }
