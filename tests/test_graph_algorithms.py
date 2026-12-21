from app.services.graph_algorithms import (
    centrality_weighted_path,
    shortest_prerequisite_chain,
    skill_centrality,
    student_similarity,
)
from app.services.planner import full_learning_path

FORMATIONS = [
    {"code": "PY101", "duration": 18, "skills_taught": ["Python", "Git"], "prerequisites": []},
    {"code": "PY201", "duration": 24, "skills_taught": ["Pandas"], "prerequisites": ["Python"]},
    {"code": "ML301", "duration": 32, "skills_taught": ["Machine learning"],
     "prerequisites": ["PY201"]},
    {"code": "DL401", "duration": 36, "skills_taught": ["Deep learning"],
     "prerequisites": ["ML301"]},
]
JOBS = [
    {"code": "DATA_SCI", "required_skills": [
        {"name": "Python", "level": 3}, {"name": "Machine learning", "level": 5}]},
    {"code": "DATA_ENG", "required_skills": [{"name": "Python", "level": 4}]},
]


def test_skill_centrality_ranks_most_connected_skill_first():
    centrality = skill_centrality(FORMATIONS, JOBS)
    assert centrality["Python"] == 1.0
    assert centrality["Git"] < centrality["Python"]
    # Les codes de formation ne sont pas des compétences.
    assert "PY201" not in centrality


def test_shortest_prerequisite_chain():
    assert shortest_prerequisite_chain(FORMATIONS, "DL401") == ["PY201", "ML301", "DL401"]
    assert shortest_prerequisite_chain(FORMATIONS, "PY101") == ["PY101"]
    assert shortest_prerequisite_chain(FORMATIONS, "INCONNU") == []


def test_student_similarity_jaccard():
    student = {"name": "A", "email": "a@exemple.fr",
               "current_skills": [{"name": "Python", "level": 2},
                                  {"name": "SQL", "level": 3}]}
    others = [
        student,
        {"name": "B", "email": "b@exemple.fr", "target_metier": "DATA_ENG",
         "current_skills": [{"name": "Python", "level": 3},
                            {"name": "SQL", "level": 2},
                            {"name": "Docker", "level": 1}]},
        {"name": "C", "email": "c@exemple.fr", "target_metier": "DEVOPS",
         "current_skills": [{"name": "Linux", "level": 4}]},
    ]
    result = student_similarity(student, others)
    assert [item["name"] for item in result] == ["B"]
    assert result[0]["similarity"] == round(2 / 3, 4)


def test_centrality_path_covers_gaps_and_respects_prerequisites():
    student = {"current_skills": [], "completed_formations": []}
    gaps = [{"competence": "Machine learning"}, {"competence": "Pandas"}]
    path = centrality_weighted_path(gaps, FORMATIONS, JOBS, student)
    codes = [course["code"] for course in path]
    assert codes.index("PY201") < codes.index("ML301")
    taught = {skill for course in path for skill in course["skills_taught"]}
    assert {"Machine learning", "Pandas"} <= taught


def test_completed_formation_is_not_recommended_again():
    student = {"current_skills": [{"name": "Python", "level": 1}],
               "completed_formations": ["PY101"]}
    gaps = [{"competence": "Python"}, {"competence": "Pandas"}]
    path = full_learning_path(gaps, FORMATIONS, student)
    assert [course["code"] for course in path] == ["PY201"]
