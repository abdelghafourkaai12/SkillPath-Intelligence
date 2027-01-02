import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

SkillLevel = Annotated[int, Field(ge=1, le=5)]

# Valeurs réellement présentes dans le catalogue (data/formations.json,
# scripts/seed.py) : un niveau libre (« Super expert ») est refusé en 422
# au lieu d'entrer en base et de casser les filtres par niveau.
FormationLevel = Literal["Débutant", "Intermédiaire", "Avancé", "Expert"]
FORMATION_LEVELS = ("Débutant", "Intermédiaire", "Avancé", "Expert")

# `statut` est la source de vérité unique de la présence dans le graphe :
# "actif" -> dans Neo4j, "archive" -> hors Neo4j. `graph_enabled` n'est
# plus qu'un reflet dérivé, recalculé à chaque écriture (voir plus bas).
StudentStatut = Literal["actif", "archive"]
STUDENT_STATUTS = ("actif", "archive")

# Chaînes nettoyées (espaces de bord retirés) avec longueur minimale
# alignée sur le $jsonSchema MongoDB : avant, un code ou un titre d'un
# seul caractère passait l'API puis MongoDB le refusait en 500.
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2)]
# Nom de compétence : le schéma MongoDB accepte 1 caractère (« C »),
# mais jamais vide ni blanc.
SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TagText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _refuse_duplicates(values: list, label: str) -> list:
    seen, duplicates = set(), []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    if duplicates:
        raise ValueError(
            f"{label} en double : {', '.join(map(str, duplicates))}. "
            "Chaque élément ne doit apparaître qu'une fois.")
    return values


# Les modèles de sortie (Formation, Metier, Etudiant, Competence) sont
# volontairement tolérants : un ancien document imparfait (niveau libre,
# e-mail sans format, doublon…) doit rester lisible. Seules les
# écritures (modèles *Create) sont strictes et refusent en 422.


class FormationBase(BaseModel):
    code: str
    title: str
    description: str = ""
    duration: int = Field(gt=0, description="Durée en heures")
    skills_taught: list[str] = Field(min_length=1)
    prerequisites: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class FormationCreate(FormationBase):
    code: ShortText
    title: ShortText
    level: FormationLevel
    skills_taught: list[SkillName] = Field(min_length=1)
    prerequisites: list[SkillName] = Field(default_factory=list)
    tags: list[TagText] = Field(default_factory=list)

    @field_validator("skills_taught", "prerequisites", "tags")
    @classmethod
    def _no_duplicates(cls, values: list[str], info) -> list[str]:
        labels = {
            "skills_taught": "Compétences enseignées",
            "prerequisites": "Prérequis",
            "tags": "Étiquettes",
        }
        return _refuse_duplicates(values, labels[info.field_name])

    @model_validator(mode="after")
    def _no_self_prerequisite(self):
        if self.code in self.prerequisites:
            raise ValueError(
                f"Prérequis invalide : la formation « {self.code} » ne peut "
                "pas être son propre prérequis.")
        return self


class Formation(FormationBase):
    id: str
    level: str
    # Renseignés uniquement après une écriture (POST/PUT) : résultat de la
    # synchronisation Neo4j automatique. `None` en lecture (non vérifié).
    synchronise: bool | None = None
    avertissement: str | None = None


class SkillRequirement(BaseModel):
    name: str
    level: SkillLevel


class SkillRequirementCreate(SkillRequirement):
    name: SkillName


class MetierBase(BaseModel):
    code: str
    title: str
    description: str = ""
    required_skills: list[SkillRequirement] = Field(default_factory=list)


class MetierCreate(MetierBase):
    code: ShortText
    title: ShortText
    # Un métier sans compétence requise donnerait 0 lacune pour tout le
    # monde : refusé en 422.
    required_skills: list[SkillRequirementCreate] = Field(min_length=1)

    @field_validator("required_skills")
    @classmethod
    def _no_duplicate_requirements(cls, values):
        _refuse_duplicates(
            [item.name for item in values], "Compétences requises")
        return values


class Metier(MetierBase):
    id: str
    synchronise: bool | None = None
    avertissement: str | None = None


class StudentSkill(BaseModel):
    name: str
    level: SkillLevel


class StudentSkillCreate(StudentSkill):
    name: SkillName


class EtudiantBase(BaseModel):
    name: str
    email: str
    current_skills: list[StudentSkill] = Field(default_factory=list)
    completed_formations: list[str] = Field(default_factory=list)
    target_metier: str


class EtudiantCreate(EtudiantBase):
    name: ShortText
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5)]
    current_skills: list[StudentSkillCreate] = Field(default_factory=list)
    completed_formations: list[ShortText] = Field(default_factory=list)
    target_metier: ShortText
    statut: StudentStatut = "actif"
    # Accepté pour compatibilité avec l'ancien payload, mais ignoré :
    # recalculé depuis `statut`, seule source de vérité.
    graph_enabled: bool = True

    @field_validator("email")
    @classmethod
    def _email_format(cls, value: str) -> str:
        if not EMAIL_PATTERN.match(value):
            raise ValueError(
                f"Adresse e-mail invalide : « {value} ». "
                "Format attendu : nom@exemple.fr.")
        return value

    @field_validator("current_skills")
    @classmethod
    def _no_duplicate_skills(cls, values):
        _refuse_duplicates(
            [item.name for item in values], "Compétences actuelles")
        return values

    @field_validator("completed_formations")
    @classmethod
    def _no_duplicate_formations(cls, values):
        return _refuse_duplicates(values, "Formations terminées")

    @model_validator(mode="after")
    def _graph_enabled_from_statut(self):
        self.graph_enabled = self.statut == "actif"
        return self


class Etudiant(EtudiantBase):
    id: str
    # Sortie tolérante : un ancien statut libre reste lisible, mais
    # `graph_enabled` affiché suit toujours `statut` quand il est connu.
    statut: str = "actif"
    graph_enabled: bool = True
    synchronise: bool | None = None
    avertissement: str | None = None

    @model_validator(mode="after")
    def _graph_enabled_from_statut(self):
        if self.statut in STUDENT_STATUTS:
            self.graph_enabled = self.statut == "actif"
        return self


CompetenceDomain = Literal[
    "Data & IA", "Développement", "Cloud & DevOps",
    "Bases de données", "Cybersécurité",
]
COMPETENCE_DOMAINS = (
    "Data & IA", "Développement", "Cloud & DevOps",
    "Bases de données", "Cybersécurité",
)


class CompetenceCreate(BaseModel):
    name: SkillName
    domain: CompetenceDomain
    description: str = ""


class Competence(BaseModel):
    id: str
    name: str
    domain: str
    description: str = ""
    synchronise: bool | None = None
    avertissement: str | None = None


class Lacune(BaseModel):
    competence: str
    niveau_requis: int
    niveau_actuel: int
    niveau_manquant: int
