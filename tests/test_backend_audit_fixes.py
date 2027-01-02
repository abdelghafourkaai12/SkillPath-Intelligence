"""Régressions backend de l'audit SkillPath du 30 décembre 2026.

Phases 2, 3, 4 et 7-backend : erreurs 500 devenues 409/422,
validation stricte, `statut` source de vérité unique du graphe,
messages de synchronisation honnêtes, fraîcheur réelle des
relations, schémas/index au démarrage, health réel, filtre statut
protégé, relations Neo4j en double réconciliées, graphe en 400 sur
identifiant mal formé. Aucune base réelle : doubles en mémoire.
"""
from unittest.mock import MagicMock
from urllib.parse import unquote

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, WriteError

import app.main as main_module
import app.routers.catalogue as catalogue_router
import app.routers.graph as graph_router
import app.services.sync as sync_module
from app.db.mongo import mongo_dependency
from app.db.schema import COLLECTION_SCHEMAS, apply_mongo_schema
from app.main import app
from app.models.catalogue import EtudiantCreate
from app.services.catalogue import serialize
from app.services.recommendations import is_synchronized, recommendations
from app.services.sync import (
    CONSTRAINTS, _deduplicate_relationships, _prepare_data,
    student_in_graph, sync_after_mutation,
)
from tests.test_references import RefDatabase


# ---------------------------------------------------------------- doubles

class FakeCursor(list):
    def sort(self, *_args):
        return self


class FakeCollection:
    def __init__(self, docs=()):
        self.docs = list(docs)
        self.insert_error = None
        self.update_error = None

    def find(self, query=None, projection=None):
        docs = self.docs
        if query:
            docs = [doc for doc in docs
                    if all(doc.get(key) == value
                           for key, value in query.items())]
        return FakeCursor(docs)

    def find_one(self, query):
        for doc in self.docs:
            if all(doc.get(key) == value for key, value in query.items()):
                return doc
        return None

    def insert_one(self, payload):
        if self.insert_error is not None:
            raise self.insert_error
        doc = {"_id": ObjectId(), **payload}
        self.docs.append(doc)
        return type("R", (), {"inserted_id": doc["_id"]})()

    def update_one(self, query, update):
        if self.update_error is not None:
            raise self.update_error
        doc = self.find_one(query)
        if doc is None:
            return type("R", (), {"matched_count": 0})()
        doc.update(update["$set"])
        return type("R", (), {"matched_count": 1})()

    def delete_one(self, query):
        doc = self.find_one(query)
        if doc is None:
            return type("R", (), {"deleted_count": 0})()
        self.docs.remove(doc)
        return type("R", (), {"deleted_count": 1})()

    def count_documents(self, query):
        count = 0
        for doc in self.docs:
            matched = True
            for key, value in query.items():
                field = doc
                for part in key.split("."):
                    if isinstance(field, list):
                        field = [item.get(part) for item in field]
                    else:
                        field = field.get(part) if isinstance(field, dict) else None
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
            old_value = array_filters[0].get(
                "s.name", array_filters[0].get("s"))
            for doc in self.docs:
                if set_key == "current_skills.$[s].name":
                    for skill in doc.get("current_skills", []):
                        if skill["name"] == old_value:
                            skill["name"] = new_value
                elif set_key == "required_skills.$[s].name":
                    for skill in doc.get("required_skills", []):
                        if skill["name"] == old_value:
                            skill["name"] = new_value
                else:
                    field = set_key.split(".")[0]
                    doc[field] = [new_value if item == old_value else item
                                  for item in doc.get(field, [])]
        else:
            (key, old_value), = query.items()
            for doc in self.docs:
                if doc.get(key) == old_value:
                    doc[set_key] = new_value


class FakeDatabase:
    def __init__(self):
        self.student_id = ObjectId()
        self.competences = FakeCollection([
            {"_id": ObjectId(), "name": "Python",
             "domain": "Développement", "description": ""},
            {"_id": ObjectId(), "name": "ETL",
             "domain": "Data & IA", "description": ""},
        ])
        self.formations = FakeCollection([
            {"_id": ObjectId(), "code": "PY101", "title": "Python",
             "description": "", "level": "Débutant", "duration": 10,
             "skills_taught": ["Python"], "prerequisites": [], "tags": []},
            {"_id": ObjectId(), "code": "PY201", "title": "Pandas",
             "description": "", "level": "Intermédiaire", "duration": 12,
             "skills_taught": ["ETL"], "prerequisites": ["PY101"],
             "tags": []},
        ])
        self.metiers = FakeCollection([
            {"_id": ObjectId(), "code": "DATA_ENG", "title": "Data Engineer",
             "description": "",
             "required_skills": [{"name": "Python", "level": 3}]},
        ])
        self.etudiants = FakeCollection([
            {"_id": self.student_id, "name": "Nouveau Test",
             "email": "nouveau@exemple.fr",
             "current_skills": [{"name": "Python", "level": 4}],
             "completed_formations": ["PY101"],
             "target_metier": "DATA_ENG", "statut": "actif",
             "graph_enabled": True},
        ])

    def __getitem__(self, name):
        return getattr(self, name)


FORMATION = {"code": "NEW101", "title": "Nouvelle formation",
             "description": "", "level": "Débutant", "duration": 8,
             "skills_taught": ["Python"], "prerequisites": [], "tags": []}
METIER = {"code": "NEW_JOB", "title": "Nouveau métier", "description": "",
          "required_skills": [{"name": "Python", "level": 3}]}
ETUDIANT = {"name": "Autre Test", "email": "autre@exemple.fr",
            "current_skills": [{"name": "Python", "level": 2}],
            "completed_formations": [], "target_metier": "DATA_ENG",
            "statut": "actif", "graph_enabled": True}


@pytest.fixture
def api(monkeypatch):
    database = FakeDatabase()
    sync_state = {"synchronise": True, "erreur": None, "details": {}}
    monkeypatch.setattr(
        catalogue_router, "sync_after_mutation",
        lambda _database: dict(sync_state))
    app.dependency_overrides[mongo_dependency] = lambda: database
    client = TestClient(app, raise_server_exceptions=False)
    yield client, database, sync_state
    app.dependency_overrides.pop(mongo_dependency, None)


def duplicate_error(field="email", value="nouveau@exemple.fr"):
    return DuplicateKeyError(
        "E11000 duplicate key", code=11000,
        details={"keyPattern": {field: 1}, "keyValue": {field: value}})


# ------------------------------------------------- phase 2 : 409 et 422

def test_create_duplicate_email_is_409_not_500(api):
    client, database, _ = api
    database.etudiants.insert_error = duplicate_error()
    response = client.post("/etudiants", json=ETUDIANT)
    assert response.status_code == 409
    assert "déjà utilisée" in response.json()["detail"]


def test_update_duplicate_email_is_409_not_500(api):
    client, database, _ = api
    database.etudiants.update_error = duplicate_error()
    response = client.put(
        f"/etudiants/{database.student_id}", json=ETUDIANT)
    assert response.status_code == 409


def test_create_duplicate_code_is_409_not_500(api):
    client, database, _ = api
    database.formations.insert_error = duplicate_error("code", "PY101")
    response = client.post("/formations", json=FORMATION)
    assert response.status_code == 409
    assert "code est déjà utilisé" in response.json()["detail"]


def test_write_error_121_is_422_on_create_and_update(api):
    client, database, _ = api
    database.formations.insert_error = WriteError(
        "Document failed validation", code=121)
    assert client.post("/formations", json=FORMATION).status_code == 422
    database.formations.insert_error = None
    database.formations.update_error = WriteError(
        "Document failed validation", code=121)
    formation_id = database.formations.docs[0]["_id"]
    response = client.put(f"/formations/{formation_id}", json=FORMATION)
    assert response.status_code == 422
    assert "validation MongoDB" in response.json()["detail"]


@pytest.mark.parametrize("path,payload", [
    ("/formations", {**FORMATION, "code": "X"}),
    ("/formations", {**FORMATION, "code": ""}),
    ("/formations", {**FORMATION, "code": "  "}),
    ("/formations", {**FORMATION, "title": "X"}),
    ("/formations", {**FORMATION, "level": "Super expert"}),
    ("/formations", {**FORMATION, "skills_taught": [""]}),
    ("/formations", {**FORMATION, "prerequisites": [""]}),
    ("/formations", {**FORMATION, "tags": [" "]}),
    ("/metiers", {**METIER, "code": "X"}),
    ("/metiers", {**METIER, "title": "X"}),
    ("/metiers", {**METIER, "required_skills": []}),
    ("/etudiants", {**ETUDIANT, "name": "X"}),
    ("/etudiants", {**ETUDIANT, "email": "pas-un-email"}),
    ("/etudiants", {**ETUDIANT, "email": "a@b"}),
    ("/etudiants", {**ETUDIANT, "statut": "inconnu"}),
    ("/etudiants", {**ETUDIANT, "target_metier": ""}),
    ("/etudiants", {**ETUDIANT, "completed_formations": [""]}),
    ("/competences", {"name": " ", "domain": "Data & IA",
                      "description": ""}),
])
def test_invalid_payloads_are_422(api, path, payload):
    client, _, _ = api
    response = client.post(path, json=payload)
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("path,payload", [
    ("/formations", {**FORMATION, "skills_taught": ["Python", "Python"]}),
    ("/formations", {**FORMATION, "prerequisites": ["PY101", "PY101"]}),
    ("/formations", {**FORMATION, "tags": ["data", "data"]}),
    ("/metiers", {**METIER, "required_skills": [
        {"name": "Python", "level": 3}, {"name": "Python", "level": 5}]}),
    ("/etudiants", {**ETUDIANT, "current_skills": [
        {"name": "Python", "level": 2}, {"name": "Python", "level": 4}]}),
    ("/etudiants", {**ETUDIANT,
                    "completed_formations": ["PY101", "PY101"]}),
])
def test_duplicates_inside_lists_are_422(api, path, payload):
    client, _, _ = api
    response = client.post(path, json=payload)
    assert response.status_code == 422, response.text
    assert "double" in response.text


def test_self_prerequisite_is_422(api):
    client, _, _ = api
    response = client.post(
        "/formations",
        json={**FORMATION, "prerequisites": ["NEW101"]})
    assert response.status_code == 422


def test_prerequisite_cycle_is_422(api):
    client, database, _ = api
    py101 = database.formations.docs[0]
    payload = {**FORMATION, "code": "PY101", "title": "Python",
               "prerequisites": ["PY201"]}
    response = client.put(f"/formations/{py101['_id']}", json=payload)
    assert response.status_code == 422
    assert "Cycle de prérequis" in response.json()["detail"]
    assert "PY101" in response.json()["detail"]
    assert "PY201" in response.json()["detail"]


def test_rename_creating_cycle_or_self_reference_is_422(api):
    client, database, _ = api
    py101 = database.formations.docs[0]
    # Renommer PY101 en PY102 avec prérequis PY201 : après propagation
    # PY201 exige PY102, qui exige PY201 -> cycle.
    response = client.put(
        f"/formations/{py101['_id']}",
        json={**FORMATION, "code": "PY102", "prerequisites": ["PY201"]})
    assert response.status_code == 422
    # Prérequis = ancien code : devient auto-référence après propagation.
    response = client.put(
        f"/formations/{py101['_id']}",
        json={**FORMATION, "code": "PY102", "prerequisites": ["PY101"]})
    assert response.status_code == 422


def test_valid_create_still_201_with_sync_fields(api):
    client, _, _ = api
    response = client.post("/formations", json=FORMATION)
    assert response.status_code == 201
    body = response.json()
    assert body["code"] == "NEW101"
    assert body["synchronise"] is True
    assert body["avertissement"] is None


# --------------------------------------- phase 3 : statut source unique

def test_graph_enabled_derived_from_statut_in_model():
    archived = EtudiantCreate(**{**ETUDIANT, "statut": "archive",
                                 "graph_enabled": True})
    assert archived.graph_enabled is False
    active = EtudiantCreate(**{**ETUDIANT, "statut": "actif",
                               "graph_enabled": False})
    assert active.graph_enabled is True


def test_archive_and_reactivate_through_api(api):
    client, database, _ = api
    response = client.post(
        "/etudiants",
        json={**ETUDIANT, "statut": "archive", "graph_enabled": True})
    assert response.status_code == 201
    assert response.json()["graph_enabled"] is False
    stored = database.etudiants.docs[-1]
    assert stored["statut"] == "archive"
    assert stored["graph_enabled"] is False

    response = client.put(
        f"/etudiants/{stored['_id']}",
        json={**ETUDIANT, "statut": "actif", "graph_enabled": False})
    assert response.status_code == 200
    assert response.json()["graph_enabled"] is True
    assert stored["graph_enabled"] is True


def test_serialize_normalizes_contradictory_graph_enabled():
    doc = {"_id": ObjectId(), "statut": "archive", "graph_enabled": True}
    assert serialize(doc)["graph_enabled"] is False
    doc = {"_id": ObjectId(), "statut": "actif", "graph_enabled": False}
    assert serialize(doc)["graph_enabled"] is True


def test_student_in_graph_statut_wins():
    assert student_in_graph({"statut": "actif", "graph_enabled": False})
    assert not student_in_graph({"statut": "archive", "graph_enabled": True})
    assert student_in_graph({"graph_enabled": True})
    assert not student_in_graph({"graph_enabled": False})
    assert student_in_graph({})
    assert not student_in_graph({"statut": "inconnu", "graph_enabled": True})


def test_prepare_data_excludes_archived_includes_reactivated():
    database = FakeDatabase()
    database.etudiants.docs = [
        {"_id": "a", "name": "Actif", "email": "a@exemple.fr",
         "target_metier": "DATA_ENG", "current_skills": [],
         "completed_formations": [], "statut": "actif",
         "graph_enabled": False},
        {"_id": "b", "name": "Archive", "email": "b@exemple.fr",
         "target_metier": "DATA_ENG", "current_skills": [],
         "completed_formations": [], "statut": "archive",
         "graph_enabled": True},
    ]
    data = _prepare_data(database)
    assert [student["id"] for student in data["students"]] == ["a"]


# --------------------------------- phase 4 : synchronisation honnête

def test_sync_failure_visible_in_create_and_update_response(api):
    client, database, sync_state = api
    sync_state.update(synchronise=False,
                      erreur="ServiceUnavailable : Neo4j injoignable")
    response = client.post("/formations", json=FORMATION)
    assert response.status_code == 201  # écriture MongoDB réussie
    body = response.json()
    assert body["synchronise"] is False
    assert "synchronisation Neo4j échouée" in body["avertissement"]

    formation_id = database.formations.docs[0]["_id"]
    response = client.put(
        f"/formations/{formation_id}",
        json={**FORMATION, "code": "PY101", "title": "Python"})
    assert response.status_code == 200
    assert response.json()["synchronise"] is False
    assert response.json()["avertissement"]


def test_sync_failure_visible_in_delete_headers(api):
    client, database, sync_state = api
    formation_id = database.formations.docs[1]["_id"]
    # PY201 est utilisée comme prérequis ? Non : elle exige PY101,
    # personne ne l'exige et aucun étudiant ne l'a terminée.
    response = client.delete(f"/formations/{formation_id}")
    assert response.status_code == 204
    assert response.headers["x-synchronise"] == "true"

    sync_state.update(synchronise=False, erreur="Neo4j injoignable")
    competence_id = database.competences.docs[1]["_id"]
    # ETL est enseignée/exigée : suppression refusée, on prend un
    # étudiant pour le cas 204 avec échec de synchronisation.
    response = client.delete(f"/etudiants/{database.student_id}")
    assert response.status_code == 204
    assert response.headers["x-synchronise"] == "false"
    warning = unquote(response.headers["x-avertissement-synchronisation"])
    assert "synchronisation Neo4j échouée" in warning
    assert competence_id  # silence linter, cas refusé non testé ici


def test_sync_after_mutation_returns_honest_status(monkeypatch):
    monkeypatch.setattr(
        sync_module, "sync_graph",
        lambda _db, _driver: {"etudiants": 1})
    import app.db.neo4j as neo4j_module
    monkeypatch.setattr(neo4j_module, "get_driver", lambda: object())
    assert sync_after_mutation(object()) == {
        "synchronise": True, "erreur": None, "details": {"etudiants": 1}}

    def boom(_db, _driver):
        raise RuntimeError("Neo4j injoignable")

    monkeypatch.setattr(sync_module, "sync_graph", boom)
    result = sync_after_mutation(object())
    assert result["synchronise"] is False
    assert "Neo4j injoignable" in result["erreur"]
    assert result["details"] is None


class FakeGraphDriver:
    """Neo4j en mémoire : état configurable, requêtes dispatchées."""

    def __init__(self, state=None):
        # state None = pas de nœud ; sinon dict name/email/target/
        # skills [(nom, niveau)]/jobs [codes]/formations [codes]
        self.state = state

    def session(self):
        driver = self

        class _Session:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def run(self, query, **_kwargs):
                state = driver.state
                if "RETURN s.name" in query:
                    record = None if state is None else {
                        "name": state["name"], "email": state["email"],
                        "target_metier": state["target_metier"]}
                    return type("R", (), {
                        "single": lambda self: record})()
                if state is None:
                    return []
                if "POSSEDE" in query:
                    return [{"name": name, "level": level}
                            for name, level in state["skills"]]
                if "VISE" in query:
                    return [{"code": code} for code in state["jobs"]]
                if "A_SUIVI" in query:
                    return [{"code": code}
                            for code in state["formations"]]
                return []

        return _Session()


STUDENT = {"name": "Nouveau Test", "email": "nouveau@exemple.fr",
           "target_metier": "DATA_ENG",
           "current_skills": [{"name": "Python", "level": 4}],
           "completed_formations": ["PY101"], "statut": "actif"}
FRESH_STATE = {"name": "Nouveau Test", "email": "nouveau@exemple.fr",
               "target_metier": "DATA_ENG", "skills": [("Python", 4)],
               "jobs": ["DATA_ENG"], "formations": ["PY101"]}


def test_freshness_compares_actual_relations():
    assert is_synchronized(
        FakeGraphDriver(FRESH_STATE), "id", STUDENT) is True
    stale_level = {**FRESH_STATE, "skills": [("Python", 2)]}
    assert is_synchronized(
        FakeGraphDriver(stale_level), "id", STUDENT) is False
    extra_skill = {**FRESH_STATE,
                   "skills": [("Python", 4), ("ETL", 3)]}
    assert is_synchronized(
        FakeGraphDriver(extra_skill), "id", STUDENT) is False
    duplicate = {**FRESH_STATE,
                 "skills": [("Python", 4), ("Python", 4)]}
    assert is_synchronized(
        FakeGraphDriver(duplicate), "id", STUDENT) is False
    wrong_job = {**FRESH_STATE, "jobs": ["AUTRE"]}
    assert is_synchronized(
        FakeGraphDriver(wrong_job), "id", STUDENT) is False
    assert is_synchronized(FakeGraphDriver(None), "id", STUDENT) is False


def test_freshness_archived_student():
    archived = {**STUDENT, "statut": "archive"}
    assert is_synchronized(FakeGraphDriver(None), "id", archived) is True
    assert is_synchronized(
        FakeGraphDriver(FRESH_STATE), "id", archived) is False


def test_recommendations_stale_graph_not_reported_synchronized():
    database = RefDatabase()
    stale = {**FRESH_STATE, "name": "Nouveau",
             "skills": [("Python", 1)], "formations": []}
    result = recommendations(
        database, FakeGraphDriver(stale), str(database.student_id))
    assert result["synchronise"] is False
    assert "pas à jour" in result["avertissement"]


# ------------------------------------------------ phase 7-backend

class SchemaCollection:
    def __init__(self, indexes=()):
        self.indexes = list(indexes)
        self.created_indexes = []

    def list_indexes(self):
        return self.indexes

    def create_index(self, keys, unique=False, name=None):
        self.created_indexes.append((keys, unique, name))
        return name


class SchemaDatabase:
    def __init__(self, existing=()):
        self.existing = list(existing)
        self.created_collections = []
        self.commands = []
        for name in COLLECTION_SCHEMAS:
            setattr(self, name, SchemaCollection())

    def list_collection_names(self):
        return self.existing

    def create_collection(self, name, **kwargs):
        self.created_collections.append((name, kwargs))

    def command(self, command):
        self.commands.append(command)


def test_apply_schema_on_empty_database_creates_validators_and_indexes():
    database = SchemaDatabase()
    apply_mongo_schema(database)
    assert {name for name, _ in database.created_collections} == set(
        COLLECTION_SCHEMAS)
    for _name, kwargs in database.created_collections:
        assert kwargs["validationLevel"] == "strict"
        assert kwargs["validationAction"] == "error"
    created = {name for _keys, _unique, name
               in database.etudiants.created_indexes}
    assert "idx_etudiants_competence_niveau" in created
    assert "idx_etudiants_statut" in created
    assert "uq_etudiants_email" in created
    keys_by_name = {name: keys for keys, _u, name
                    in database.etudiants.created_indexes}
    assert keys_by_name["idx_etudiants_competence_niveau"] == [
        ("current_skills.name", 1), ("current_skills.level", 1)]
    assert keys_by_name["idx_etudiants_statut"] == [("statut", 1)]


def test_apply_schema_on_existing_database_is_idempotent():
    database = SchemaDatabase(existing=list(COLLECTION_SCHEMAS))
    # Index de performance déjà présent sous le même nom : réutilisé.
    database.etudiants.indexes = [
        {"name": "idx_etudiants_competence_niveau",
         "key": {"current_skills.name": 1, "current_skills.level": 1}},
        {"name": "idx_etudiants_statut", "key": {"statut": 1}},
    ]
    apply_mongo_schema(database)
    assert database.created_collections == []
    assert {command["collMod"] for command in database.commands} == set(
        COLLECTION_SCHEMAS)
    created = {name for _k, _u, name in database.etudiants.created_indexes}
    assert "idx_etudiants_competence_niveau" not in created
    assert "idx_etudiants_statut" not in created


def test_schema_validators_are_strict():
    formation = COLLECTION_SCHEMAS["formations"]["properties"]
    assert formation["level"]["enum"] == [
        "Débutant", "Intermédiaire", "Avancé", "Expert"]
    metier = COLLECTION_SCHEMAS["metiers"]["properties"]
    assert metier["required_skills"]["minItems"] == 1
    etudiant = COLLECTION_SCHEMAS["etudiants"]["properties"]
    assert etudiant["statut"]["enum"] == ["actif", "archive"]
    assert "pattern" in etudiant["email"]


def test_neo4j_performance_index_in_schema_statements():
    assert any("formation_niveau" in statement and "f.level" in statement
               for statement in CONSTRAINTS)


def test_deduplicate_relationships_keeps_one_per_pair():
    tx = MagicMock()
    tx.run.return_value.consume.return_value \
        .counters.relationships_deleted = 1
    deleted = _deduplicate_relationships(tx)
    queries = [call.args[0] for call in tx.run.call_args_list]
    assert len(queries) == 8  # un par type de relation géré
    assert all("collect(r)" in query and "rels[1..]" in query
               and "DELETE doublon" in query for query in queries)
    assert all("DETACH" not in query for query in queries)
    assert deleted["POSSEDE"] == 1


def test_health_ok_and_degraded(monkeypatch):
    monkeypatch.setattr(main_module, "_check_mongo",
                        lambda: {"status": "ok", "erreur": None})
    monkeypatch.setattr(main_module, "_check_neo4j",
                        lambda: {"status": "ok", "erreur": None})
    app.state.schema_status = {"mongodb": "ok", "neo4j": "ok"}
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["mongodb"]["status"] == "ok"
    assert response.json()["neo4j"]["status"] == "ok"

    monkeypatch.setattr(
        main_module, "_check_neo4j",
        lambda: {"status": "error", "erreur": "ServiceUnavailable"})
    response = client.get("/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["neo4j"]["status"] == "error"
    assert body["mongodb"]["status"] == "ok"


def test_startup_applies_schemas_and_failure_is_visible(monkeypatch):
    calls = []
    monkeypatch.setattr(main_module, "get_database", lambda: object())
    monkeypatch.setattr(main_module, "get_driver", lambda: MagicMock())
    monkeypatch.setattr(main_module, "get_client",
                        lambda: MagicMock())
    monkeypatch.setattr(
        main_module, "apply_mongo_schema",
        lambda _db: calls.append("mongo"))
    monkeypatch.setattr(
        main_module, "ensure_neo4j_schema",
        lambda _driver: calls.append("neo4j"))
    monkeypatch.setattr(main_module, "_check_mongo",
                        lambda: {"status": "ok", "erreur": None})
    monkeypatch.setattr(main_module, "_check_neo4j",
                        lambda: {"status": "ok", "erreur": None})
    monkeypatch.delenv("SKILLPATH_SKIP_SCHEMA_ON_STARTUP", raising=False)
    with TestClient(app, raise_server_exceptions=False) as client:
        assert calls == ["mongo", "neo4j"]
        assert client.get("/health").json()["schema"] == {
            "mongodb": "ok", "neo4j": "ok"}

    def boom(_db):
        raise RuntimeError("MongoDB injoignable")

    monkeypatch.setattr(main_module, "apply_mongo_schema", boom)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/health")
        assert response.status_code == 503
        assert response.json()["schema"]["mongodb"] == "error"
        assert response.json()["status"] == "degraded"


@pytest.mark.parametrize("path", [
    "/formations?statut=actif",
    "/metiers?statut=actif",
    "/competences?statut=actif",
    "/etudiants?statut=inconnu",
])
def test_statut_filter_misuse_is_422(api, path):
    client, _, _ = api
    response = client.get(path)
    assert response.status_code == 422
    assert "statut" in response.json()["detail"].lower()


def test_statut_filter_on_students_still_works(api):
    client, _, _ = api
    response = client.get("/etudiants?statut=actif")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["synchronise"] is None
    response = client.get("/etudiants?statut=archive")
    assert response.status_code == 200
    assert response.json() == []


def test_graph_invalid_id_is_400_before_database(monkeypatch):
    def explode():
        raise AssertionError("la base ne doit pas être touchée")

    monkeypatch.setattr(graph_router, "get_database", explode)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/graph/etudiants/pas-un-identifiant")
    assert response.status_code == 400
    assert "invalide" in response.json()["detail"]


class FakeNode(dict):
    def __init__(self, element_id, labels, properties):
        super().__init__(properties)
        self.element_id = element_id
        self.labels = labels


class FakeGraphEndpointDriver(FakeGraphDriver):
    """Ajoute la réponse de STUDENT_GRAPH à FakeGraphDriver."""

    def __init__(self, state=None, graph_record=None):
        super().__init__(state)
        self.graph_record = graph_record

    def session(self):
        parent = super().session()
        driver = self

        class _Session:
            def __enter__(self):
                parent.__enter__()
                return self

            def __exit__(self, *args):
                return parent.__exit__(*args)

            def run(self, query, **kwargs):
                if "OPTIONAL MATCH" in query:
                    record = driver.graph_record
                    return type("R", (), {
                        "single": lambda self: record})()
                return parent.run(query, **kwargs)

        return _Session()


def _graph_client(monkeypatch, database, driver):
    monkeypatch.setattr(graph_router, "get_database", lambda: database)
    monkeypatch.setattr(graph_router, "get_driver", lambda: driver)
    return TestClient(app, raise_server_exceptions=False)


def test_graph_archived_student_absent_is_synchronized(monkeypatch):
    database = FakeDatabase()
    database.etudiants.docs[0]["statut"] = "archive"
    database.etudiants.docs[0]["graph_enabled"] = True  # contradictoire
    client = _graph_client(
        monkeypatch, database, FakeGraphEndpointDriver(None, None))
    response = client.get(f"/graph/etudiants/{database.student_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["nodes"] == [] and body["edges"] == []
    assert body["synchronise"] is True
    assert "archivé" in body["avertissement"]


def test_graph_active_student_absent_falls_back_unsynchronized(monkeypatch):
    database = FakeDatabase()
    client = _graph_client(
        monkeypatch, database, FakeGraphEndpointDriver(None, None))
    response = client.get(f"/graph/etudiants/{database.student_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["synchronise"] is False
    assert body["avertissement"]
    assert body["nodes"]


def test_graph_stale_relations_not_reported_synchronized(monkeypatch):
    database = FakeDatabase()
    record = {
        "student": FakeNode("1", ["Etudiant"],
                            {"id": str(database.student_id),
                             "name": "Nouveau Test"}),
        "connected_nodes": [],
        "relationships": [],
    }
    stale = {**FRESH_STATE, "skills": [("Python", 1)]}
    client = _graph_client(
        monkeypatch, database, FakeGraphEndpointDriver(stale, record))
    response = client.get(f"/graph/etudiants/{database.student_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["synchronise"] is False
    assert "pas à jour" in body["avertissement"]

    fresh = dict(FRESH_STATE)
    client = _graph_client(
        monkeypatch, database, FakeGraphEndpointDriver(fresh, record))
    response = client.get(f"/graph/etudiants/{database.student_id}")
    assert response.json()["synchronise"] is True
    assert response.json()["avertissement"] is None


def test_graph_unknown_student_is_404(monkeypatch):
    database = FakeDatabase()
    client = _graph_client(
        monkeypatch, database, FakeGraphEndpointDriver(None, None))
    response = client.get(f"/graph/etudiants/{ObjectId()}")
    assert response.status_code == 404
