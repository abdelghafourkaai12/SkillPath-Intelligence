
from unittest.mock import MagicMock

import pytest

from app.services.sync import _prepare_data, sync_graph



class FakeCollection:
    def __init__(self, documents):
        self.documents = documents

    def find(self, query=None):
        if not query:
            return self.documents

        results = self.documents

        for field, condition in query.items():
            if isinstance(condition, dict) and "$ne" in condition:
                expected = condition["$ne"]
                results = [
                    document
                    for document in results
                    if document.get(field) != expected
                ]
            else:
                results = [
                    document
                    for document in results
                    if document.get(field) == condition
                ]

        return results



class FakeDatabase:
    def __init__(self, students, courses, jobs):
        self.etudiants = FakeCollection(students)
        self.formations = FakeCollection(courses)
        self.metiers = FakeCollection(jobs)


@pytest.fixture
def sample_database():
    students = [
        {
            "_id": "student-1",
            "name": "Test Student",
            "email": "test@example.com",
            "target_metier": "DEV",
            "current_skills": [
                {"name": "Python", "level": 2}
            ],
            "completed_formations": ["PY101"],
        }
    ]

    courses = [
        {
            "code": "PY101",
            "title": "Python Basics",
            "description": "Python introduction",
            "level": "Débutant",
            "duration": 10,
            "skills_taught": ["Python"],
            "prerequisites": [],
            "tags": ["Python"],
        }
    ]

    jobs = [
        {
            "code": "DEV",
            "title": "Développeur Python",
            "description": "Développement Python",
            "required_skills": [
                {"name": "Python", "level": 4}
            ],
        }
    ]

    return FakeDatabase(students, courses, jobs)


def test_prepare_data_counts_and_relationships(sample_database):
    data = _prepare_data(sample_database)

    assert len(data["students"]) == 1
    assert len(data["courses"]) == 1
    assert len(data["jobs"]) == 1
    assert data["competences"] == [{
        "name": "Python",
        "domain_code": "NON_CLASSE",
        "domain": "Non classé",
        "description": "Python",
    }]
    assert data["domains"] == [{"code": "NON_CLASSE", "name": "Non classé"}]

    assert data["student_skills"] == [
        {"id": "student-1", "name": "Python", "level": 2}
    ]

    assert data["student_jobs"] == [
        {"id": "student-1", "target": "DEV"}
    ]

    assert data["completed_courses"] == [
        {"id": "student-1", "code": "PY101"}
    ]


def test_prepare_data_rejects_unknown_target_metier(sample_database):
    sample_database.etudiants.documents[0]["target_metier"] = "UNKNOWN"

    with pytest.raises(ValueError, match="métier cible introuvable"):
        _prepare_data(sample_database)


def test_prepare_data_rejects_unknown_completed_formation(sample_database):
    sample_database.etudiants.documents[0]["completed_formations"] = [
        "UNKNOWN"
    ]

    with pytest.raises(ValueError, match="formation terminée introuvable"):
        _prepare_data(sample_database)


def test_sync_graph_executes_transaction(sample_database):
    driver = MagicMock()
    session = MagicMock()

    driver.session.return_value.__enter__.return_value = session

    result = sync_graph(sample_database, driver)

    assert result == {
        "etudiants": 1,
        "formations": 1,
        "metiers": 1,
        "competences": 1,
        "domaines": 1,
    }

    assert session.execute_write.called

    # Schema statements are executed before the transaction.
    assert session.run.call_count == len(__import__("app.services.sync", fromlist=["CONSTRAINTS"]).CONSTRAINTS)
