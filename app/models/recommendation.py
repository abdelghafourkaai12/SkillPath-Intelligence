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
    priorite: int = 0
    explication: str
    chemin: dict


class Progression(BaseModel):
    formations_terminees: list[str] = []
    formations_restantes: list[str] = []
    codes_inconnus: list[str] = []
    pourcentage: int = 0


class SkillAssessment(BaseModel):
    competence: str
    niveau_requis: int
    niveau_actuel: int
    niveau_manquant: int
    statut: str  # "suffisant" ou "a_developper"


class CareerAlternative(BaseModel):
    code: str
    title: str
    compatibilite: int
    competences_suffisantes: list[SkillAssessment] = []
    competences_a_developper: list[SkillAssessment] = []
    explication: str


class RecommendationResponse(BaseModel):
    etudiant_id: str
    metier_cible: str
    lacunes: list[Lacune]
    evaluation: list[SkillAssessment] = []
    metier_alternatif: CareerAlternative | None = None
    recommandations: list[Recommendation]
    synchronise: bool = True
    avertissement: str | None = None
    raison: str | None = None
    progression: Progression = Progression()


class LearningPathResponse(BaseModel):
    etudiant_id: str
    metier_cible: str
    formations: list[dict]
    duree_totale: int
    lacunes: list[Lacune] = []
    evaluation: list[SkillAssessment] = []
    metier_alternatif: CareerAlternative | None = None
    synchronise: bool = True
    avertissement: str | None = None
    raison: str | None = None
    progression: Progression = Progression()
