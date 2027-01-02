"""Phase 1 : protection des références Formation et Metier.

Régression de l'audit du 30 décembre 2026 : supprimer une formation
ou un métier encore utilisés laissait des références pendantes et une
synchronisation Neo4j en échec silencieux, et renommer un code ne
propageait pas aux références.
"""
import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.services.catalogue import (
    delete_formation, delete_metier, formation_usage, metier_usage,
    update_formation, update_metier,
)
from tests.test_competences import FakeCollection


class RefCollection(FakeCollection):
    def count_documents(self, query):
        count = 0
        for doc in self.docs:
            matched = True
            for key, value in query.items():
                field = doc.get(key)
                if isinstance(value, dict) and "$ne" in value:
                    matched &= field != value["$ne"]
                elif isinstance(field, list):
                    matched &= value in field
                else:
                    matched &= field == value
            count += matched
        return count

    def update_many(self, query, update, array_filters=None):
        (set_key, new_value), = update["$set"].items()
        if array_filters:
            old_value = array_filters[0]["s"]
            field = set_key.split(".")[0]
            for doc in self.docs:
                doc[field] = [
                    new_value if item == old_value else item
                    for item in doc.get(field, [])]
        else:
            (key, old_value), = query.items()
            for doc in self.docs:
                if doc.get(key) == old_value:
                    doc[set_key] = new_value


class RefDatabase:
    def __init__(self):
        self.formation_id = ObjectId()
        self.metier_id = ObjectId()
        self.formations = RefCollection([
            {"_id": self.formation_id, "code": "PY101", "title": "Python",
             "description": "", "level": "Débutant", "duration": 10,
             "skills_taught": ["Python"], "prerequisites": [], "tags": []},
            {"_id": ObjectId(), "code": "PY201", "title": "Pandas",
             "description": "", "level": "Intermédiaire", "duration": 12,
             "skills_taught": ["ETL"], "prerequisites": ["PY101"],
             "tags": []},
            {"_id": ObjectId(), "code": "LIBRE101", "title": "Libre",
             "description": "", "level": "Débutant", "duration": 5,
             "skills_taught": [], "prerequisites": [], "tags": []},
        ])
        self.metiers = RefCollection([
            {"_id": self.metier_id, "code": "DATA_ENG",
             "title": "Data Engineer", "description": "",
             "required_skills": [{"name": "Python", "level": 3}]},
            {"_id": ObjectId(), "code": "LIBRE_JOB", "title": "Libre",
             "description": "", "required_skills": []},
        ])
        self.etudiants = RefCollection([
            {"completed_formations": ["PY101"], "target_metier": "DATA_ENG"},
            {"completed_formations": ["PY101", "PY201"],
             "target_metier": "DATA_ENG"},
        ])


def formation_payload(code):
    return {"code": code, "title": "Python", "description": "",
            "level": "Débutant", "duration": 10,
            "skills_taught": ["Python"], "prerequisites": [], "tags": []}


def metier_payload(code):
    return {"code": code, "title": "Data Engineer", "description": "",
            "required_skills": [{"name": "Python", "level": 3}]}


def test_delete_used_formation_is_refused_with_usage_counts():
    database = RefDatabase()
    assert formation_usage(
        database, "PY101", str(database.formation_id)) == {
            "etudiants": 2, "prerequis": 1}
    with pytest.raises(HTTPException) as excinfo:
        delete_formation(database, str(database.formation_id))
    assert excinfo.value.status_code == 409
    assert "2 étudiants" in excinfo.value.detail
    assert "1 formations" in excinfo.value.detail
    assert len(database.formations.docs) == 3


def test_delete_unused_formation_succeeds():
    database = RefDatabase()
    libre = database.formations.docs[2]
    delete_formation(database, str(libre["_id"]))
    assert [doc["code"] for doc in database.formations.docs] == [
        "PY101", "PY201"]


def test_rename_formation_propagates_to_references():
    database = RefDatabase()
    update_formation(database, str(database.formation_id),
                     formation_payload("PY102"))
    assert database.etudiants.docs[0]["completed_formations"] == ["PY102"]
    assert database.etudiants.docs[1]["completed_formations"] == [
        "PY102", "PY201"]
    assert database.formations.docs[1]["prerequisites"] == ["PY102"]


def test_rename_formation_to_existing_code_is_refused():
    database = RefDatabase()
    with pytest.raises(HTTPException) as excinfo:
        update_formation(database, str(database.formation_id),
                         formation_payload("PY201"))
    assert excinfo.value.status_code == 409


def test_delete_used_metier_is_refused_with_usage_counts():
    database = RefDatabase()
    assert metier_usage(database, "DATA_ENG") == {"etudiants": 2}
    with pytest.raises(HTTPException) as excinfo:
        delete_metier(database, str(database.metier_id))
    assert excinfo.value.status_code == 409
    assert "2 étudiants" in excinfo.value.detail
    assert len(database.metiers.docs) == 2


def test_delete_unused_metier_succeeds():
    database = RefDatabase()
    libre = database.metiers.docs[1]
    delete_metier(database, str(libre["_id"]))
    assert [doc["code"] for doc in database.metiers.docs] == ["DATA_ENG"]


def test_rename_metier_propagates_to_students():
    database = RefDatabase()
    update_metier(database, str(database.metier_id),
                  metier_payload("DATA_ENGINEER"))
    assert [doc["target_metier"] for doc in database.etudiants.docs] == [
        "DATA_ENGINEER", "DATA_ENGINEER"]


def test_rename_metier_to_existing_code_is_refused():
    database = RefDatabase()
    with pytest.raises(HTTPException) as excinfo:
        update_metier(database, str(database.metier_id),
                      metier_payload("LIBRE_JOB"))
    assert excinfo.value.status_code == 409
