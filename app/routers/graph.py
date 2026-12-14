from fastapi import APIRouter, Depends, HTTPException
from neo4j import Driver

from app.cypher.queries import STUDENT_GRAPH
from app.db.neo4j import neo4j_dependency

router = APIRouter(prefix="/graph", tags=["graphe"])


@router.get("/etudiants/{student_id}")
def student_graph(student_id: str, driver: Driver = Depends(neo4j_dependency)):
    with driver.session() as session:
        record = session.run(STUDENT_GRAPH, student_id=student_id).single()
    if record is None or record["student"] is None:
        raise HTTPException(status_code=404, detail="Étudiant introuvable dans le graphe")
    nodes = [record["student"], *[node for node in record["connected_nodes"] if node]]
    unique_nodes = {node.element_id: node for node in nodes}
    relationships = {rel.element_id: rel for rel in record["relationships"] if rel}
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
    }
