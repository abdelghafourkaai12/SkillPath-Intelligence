"""Contrôle référentiel et étudiant pas encore synchronisé.

Régression du 30 décembre 2026 : un étudiant ajouté avec des codes
FORM001..003 et des compétences hors catalogue bloquait la
synchronisation et affichait 0 lacune / 0 recommandation.
"""
import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.routers.graph import _fallback_graph
from app.services.catalogue import (
    competence_usage, update_competence, validate_references,
)
from app.services.recommendations import analyze_gaps, recommendations
from tests.test_competences import FakeCollection


class FakeCursor(list):
    def sort(self, *_args):
        return self


class RefCollection(FakeCollection):
    def find(self, query=None, projection=None):
        return FakeCursor(self.docs)


class RefDatabase:
    def __init__(self):
        self.skill_id = ObjectId()
        self.student_id = ObjectId()
        self.competences = RefCollection([
            {"_id": self.skill_id, "name": "Python",
             "domain": "Développement", "description": ""},
            {"_id": ObjectId(), "name": "ETL",
             "domain": "Data & IA", "description": ""},
        ])
        self.formations = RefCollection([
            {"_id": ObjectId(), "code": "PY101", "title": "Python",
             "description": "", "level": "Débutant", "duration": 10,
             "skills_taught": ["Python"], "prerequisites": [], "tags": []},
            {"_id": ObjectId(), "code": "PY201", "title": "Pandas",
             "description": "", "level": "Intermédiaire", "duration": 12,
             "skills_taught": ["ETL"], "prerequisites": ["Python"], "tags": []},
        ])
        self.metiers = RefCollection([
            {"_id": ObjectId(), "code": "DATA_ENG", "title": "Data Engineer",
             "description": "",
             "required_skills": [{"name": "Python", "level": 3},
                                 {"name": "ETL", "level": 5}]},
        ])
        self.etudiants = RefCollection([
            {"_id": self.student_id, "name": "Nouveau",
             "email": "nouveau@exemple.fr",
             "current_skills": [{"name": "Python", "level": 4}],
             "completed_formations": ["FORM001"],
             "target_metier": "DATA_ENG", "statut": "actif",
             "graph_enabled": True},
        ])


class EmptyGraphDriver:
    """Neo4j sans l'étudiant : session qui ne renvoie rien."""

    class _Session:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def run(self, *_args, **_kwargs):
            return type("R", (), {"single": lambda self: None})()

    def session(self):
        return self._Session()


def test_validate_references_refuses_unknown_formation_code():
    database = RefDatabase()
    with pytest.raises(HTTPException) as excinfo:
        validate_references(database, "etudiants", {
            "current_skills": [{"name": "Python", "level": 4}],
            "completed_formations": ["FORM001"],
            "target_metier": "DATA_ENG",
        })
    assert excinfo.value.status_code == 422
    assert "FORM001" in excinfo.value.detail


def test_validate_references_refuses_unknown_skill_and_accepts_catalogue():
    database = RefDatabase()
    with pytest.raises(HTTPException) as excinfo:
        validate_references(database, "etudiants", {
            "current_skills": [{"name": "Git et GitHub", "level": 4}],
            "completed_formations": ["PY101"],
            "target_metier": "DATA_ENG",
        })
    assert "Git et GitHub" in excinfo.value.detail
    validate_references(database, "etudiants", {
        "current_skills": [{"name": "Python", "level": 4}],
        "completed_formations": ["PY101"],
        "target_metier": "DATA_ENG",
    })


def test_rename_competence_propagates_to_prerequisites():
    database = RefDatabase()
    assert competence_usage(database, "Python")["prerequis"] == 1
    update_competence(database, str(database.skill_id), {
        "name": "Python 3", "domain": "Développement", "description": ""})
    py201 = database.formations.docs[1]
    assert py201["prerequisites"] == ["Python 3"]


def test_unsynchronized_student_still_gets_gaps_and_recommendations():
    database = RefDatabase()
    student, _job, gaps = analyze_gaps(
        database, EmptyGraphDriver(), str(database.student_id))
    assert student["name"] == "Nouveau"
    assert [(gap["competence"], gap["niveau_actuel"], gap["niveau_requis"])
            for gap in gaps] == [("ETL", 0, 5)]

    result = recommendations(
        database, EmptyGraphDriver(), str(database.student_id))
    assert result["synchronise"] is False
    assert result["avertissement"]
    assert [item["formation"]["code"]
            for item in result["recommandations"]] == ["PY201"]
    assert "ETL" in result["recommandations"][0]["explication"]
    assert result["progression"]["codes_inconnus"] == ["FORM001"]


def test_fallback_graph_shows_student_skills_formations_and_job():
    database = RefDatabase()
    graph = _fallback_graph(database, str(database.student_id))
    labels = {node["labels"][0] for node in graph["nodes"]}
    assert {"Etudiant", "Competence", "Formation", "Metier"} <= labels
    assert graph["synchronise"] is False
    assert graph["avertissement"]
    assert {edge["type"] for edge in graph["edges"]} >= {
        "POSSEDE", "A_SUIVI", "VISE", "EXIGE"}
