from pydantic import BaseModel

from app.models.catalogue import Lacune


class GraphNode(BaseModel):
    id: str
    labels: list[str]
    properties: dict


class GraphRelationship(BaseModel):
    id: str
    type: str
    start_node: str
    end_node: str
    properties: dict


class Recommendation(BaseModel):
    formation: dict
    parcours: list[dict]
    lacunes_couvertes: list[str]
    prerequis: list[str]
    explication: str
    chemin: dict


class RecommendationResponse(BaseModel):
    etudiant_id: str
    metier_cible: str
    lacunes: list[Lacune]
    recommandations: list[Recommendation]


class LearningPathResponse(BaseModel):
    etudiant_id: str
    metier_cible: str
    formations: list[dict]
    duree_totale: int
