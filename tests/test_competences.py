import pytest
from bson import ObjectId
from fastapi import HTTPException

from app.services.catalogue import delete_competence, update_competence


class FakeCollection:
    def __init__(self, docs):
        self.docs = docs

    def find_one(self, query):
        for doc in self.docs:
            if all(doc.get(key) == value for key, value in query.items()):
                return doc
        return None

    def count_documents(self, query):
        (key, value), = query.items()
        count = 0
        for doc in self.docs:
            field = doc
            for part in key.split("."):
                if isinstance(field, list):
                    field = [item.get(part) for item in field]
                else:
                    field = field.get(part)
            if field == value or (isinstance(field, list) and value in field):
                count += 1
        return count

    def update_one(self, query, update):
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

    def update_many(self, query, update, array_filters=None):
        # Applique les trois formes de renommage utilisées par le service.
        (set_key, new_name), = update["$set"].items()
        old_name = array_filters[0]["s.name"] if "s.name" in array_filters[0] \
            else array_filters[0]["s"]
        for doc in self.docs:
            if set_key == "current_skills.$[s].name":
                for skill in doc.get("current_skills", []):
                    if skill["name"] == old_name:
                        skill["name"] = new_name
            elif set_key in ("skills_taught.$[s]", "prerequisites.$[s]"):
                field = set_key.split(".")[0]
                doc[field] = [
                    new_name if item == old_name else item
                    for item in doc.get(field, [])]
            elif set_key == "required_skills.$[s].name":
                for skill in doc.get("required_skills", []):
                    if skill["name"] == old_name:
                        skill["name"] = new_name


class FakeDatabase:
    def __init__(self):
        self.skill_id = ObjectId()
        self.competences = FakeCollection([
            {"_id": self.skill_id, "name": "Python",
             "domain": "Développement", "description": "Langage"},
            {"_id": ObjectId(), "name": "Rust",
             "domain": "Développement", "description": "Langage"},
        ])
        self.etudiants = FakeCollection([
            {"current_skills": [{"name": "Python", "level": 2}]}])
        self.formations = FakeCollection([{"skills_taught": ["Python", "Git"]}])
        self.metiers = FakeCollection([
            {"required_skills": [{"name": "Python", "level": 3}]}])


def test_delete_used_competence_is_refused():
    database = FakeDatabase()
    with pytest.raises(HTTPException) as excinfo:
        delete_competence(database, str(database.skill_id))
    assert excinfo.value.status_code == 409
    assert "encore utilisée" in excinfo.value.detail
    assert len(database.competences.docs) == 2


def test_delete_unused_competence_succeeds():
    database = FakeDatabase()
    rust = database.competences.docs[1]
    delete_competence(database, str(rust["_id"]))
    assert [doc["name"] for doc in database.competences.docs] == ["Python"]


def test_rename_competence_propagates_to_references():
    database = FakeDatabase()
    update_competence(database, str(database.skill_id), {
        "name": "Python 3", "domain": "Développement", "description": "Langage"})
    assert database.etudiants.docs[0]["current_skills"][0]["name"] == "Python 3"
    assert database.formations.docs[0]["skills_taught"] == ["Python 3", "Git"]
    assert database.metiers.docs[0]["required_skills"][0]["name"] == "Python 3"
