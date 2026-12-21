from typing import Annotated

from pydantic import BaseModel, Field

SkillLevel = Annotated[int, Field(ge=1, le=5)]


class FormationCreate(BaseModel):
    code: str
    title: str
    description: str
    level: str
    duration: int = Field(gt=0, description="Durée en heures")
    skills_taught: list[str] = Field(min_length=1)
    prerequisites: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class Formation(FormationCreate):
    id: str


class SkillRequirement(BaseModel):
    name: str
    level: SkillLevel


class MetierCreate(BaseModel):
    code: str
    title: str
    description: str
    required_skills: list[SkillRequirement]


class Metier(MetierCreate):
    id: str


class StudentSkill(BaseModel):
    name: str
    level: SkillLevel


class EtudiantCreate(BaseModel):
    name: str
    email: str
    current_skills: list[StudentSkill] = Field(default_factory=list)
    completed_formations: list[str] = Field(default_factory=list)
    target_metier: str
    statut: str = "actif"
    graph_enabled: bool = True


class Etudiant(EtudiantCreate):
    id: str


class Lacune(BaseModel):
    competence: str
    niveau_requis: int
    niveau_actuel: int
    niveau_manquant: int
