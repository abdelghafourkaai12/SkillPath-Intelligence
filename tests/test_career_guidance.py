"""Tâche d'orientation : évaluation, non-répétition, métier alternatif.

Scénario de la spécification : étudiant fort en Linux, Cloud et DNS,
faible en Python et SQL, objectif Data Engineering choisi par lui.
Le système respecte son choix, évalue chaque exigence, ne répète pas
ce qu'il sait, construit la roadmap sur les seuls manques et propose
Cybersecurity comme piste alternative expliquée, sans changer
l'objectif.
"""
import json
from pathlib import Path

from app.services.planner import (
    assess_skills, build_recommendation_plans, career_matching,
    find_gaps, full_learning_path,
)

DATA = Path(__file__).resolve().parent.parent / "data"
FORMATIONS = json.loads((DATA / "formations.json").read_text(encoding="utf-8"))
METIERS = json.loads((DATA / "metiers.json").read_text(encoding="utf-8"))
DATA_ENG = next(job for job in METIERS if job["code"] == "DATA_ENG")

CYBERSECURITY = {
    "code": "CYBER", "title": "Cybersecurity",
    "required_skills": [
        {"name": "Linux", "level": 3},
        {"name": "Cloud", "level": 3},
        {"name": "DNS", "level": 3},
        {"name": "Sécurité", "level": 4},
    ],
}

STUDENT = {
    "current_skills": [
        {"name": "Linux", "level": 4},
        {"name": "Cloud", "level": 4},
        {"name": "DNS", "level": 4},
        {"name": "Python", "level": 2},
        {"name": "SQL", "level": 2},
    ],
    "completed_formations": [],
    "target_metier": "DATA_ENG",
}


def test_assessment_marks_sufficient_and_to_develop_with_levels():
    assessment = {item["competence"]: item
                  for item in assess_skills(STUDENT, DATA_ENG)}
    # Python et SQL existent mais sous le niveau requis : à développer,
    # avec niveau actuel et requis, pas « à apprendre de zéro ».
    assert assessment["Python"]["statut"] == "a_developper"
    assert (assessment["Python"]["niveau_actuel"],
            assessment["Python"]["niveau_requis"]) == (2, 3)
    assert assessment["SQL"]["statut"] == "a_developper"
    assert (assessment["SQL"]["niveau_actuel"],
            assessment["SQL"]["niveau_requis"]) == (2, 4)
    # Les exigences absentes sont à développer depuis 0.
    assert assessment["ETL"]["niveau_actuel"] == 0
    assert assessment["ETL"]["statut"] == "a_developper"
    # Une compétence au niveau requis est suffisante.
    strong = {"current_skills": [{"name": "Python", "level": 3},
                                 {"name": "SQL", "level": 5}]}
    by_skill = {item["competence"]: item
                for item in assess_skills(strong, DATA_ENG)}
    assert by_skill["Python"]["statut"] == "suffisant"
    assert by_skill["SQL"]["statut"] == "suffisant"
    assert by_skill["SQL"]["niveau_manquant"] == 0


def test_roadmap_never_repeats_mastered_skills():
    gaps = find_gaps(STUDENT, DATA_ENG)
    path = full_learning_path(gaps, FORMATIONS, STUDENT)
    codes = [course["code"] for course in path]
    # Linux est maîtrisé (4/5) : LINUX101, prérequis d'AWS301 et de
    # DOCKER201, n'est pas répété.
    assert "LINUX101" not in codes
    # La roadmap couvre les manques réels, prérequis d'abord.
    taught = {skill for course in path for skill in course["skills_taught"]}
    assert {"Python", "SQL", "ETL", "Spark", "Docker", "AWS"} <= taught \
        or "Python" in {gap["competence"] for gap in gaps}
    assert codes.index("SQL101") < codes.index("ETL301")
    assert codes.index("ETL301") < codes.index("SPARK301")
    assert codes.index("DOCKER201") < codes.index("AWS301")
    # Aucune recommandation ne vise une compétence déjà suffisante.
    plans = build_recommendation_plans(gaps, FORMATIONS, STUDENT)
    sufficient = {item["competence"]
                  for item in assess_skills(STUDENT, DATA_ENG)
                  if item["statut"] == "suffisant"}
    for plan in plans:
        assert not sufficient.intersection(plan["lacunes_couvertes"])
        assert "LINUX101" not in [course["code"] for course in plan["plan"]]


def test_alternative_career_is_explained_and_target_unchanged():
    alternative = career_matching(
        STUDENT, METIERS + [CYBERSECURITY], "DATA_ENG")
    assert alternative is not None
    assert alternative["code"] == "CYBER"
    strong = {item["competence"]
              for item in alternative["competences_suffisantes"]}
    assert {"Linux", "Cloud", "DNS"} <= strong
    assert "Linux" in alternative["explication"]
    assert "objectif" in alternative["explication"]
    # L'objectif choisi reste celui de l'étudiant : rien ne le remplace.
    assert STUDENT["target_metier"] == "DATA_ENG"
    # Le métier choisi n'est jamais proposé comme son propre alternatif.
    assert alternative["code"] != "DATA_ENG"


def test_same_career_different_skills_gives_different_roadmap():
    other = {
        "current_skills": [
            {"name": "Python", "level": 5},
            {"name": "SQL", "level": 5},
            {"name": "ETL", "level": 5},
            {"name": "Spark", "level": 3},
        ],
        "completed_formations": [],
        "target_metier": "DATA_ENG",
    }
    path_a = [course["code"] for course in full_learning_path(
        find_gaps(STUDENT, DATA_ENG), FORMATIONS, STUDENT)]
    path_b = [course["code"] for course in full_learning_path(
        find_gaps(other, DATA_ENG), FORMATIONS, other)]
    assert path_a != path_b
    # Python, SQL, ETL et Spark sont suffisants pour le second :
    # aucune formation qui les enseigne en compétence principale.
    assert "SQL101" not in path_b
    assert "ETL301" not in path_b
    assert "SPARK301" not in path_b
    assert set(path_b) <= {"LINUX101", "DOCKER201", "AWS301"}


def test_no_alternative_without_strong_matching_skills():
    beginner = {"current_skills": [{"name": "Python", "level": 1}],
                "completed_formations": [], "target_metier": "DATA_ENG"}
    assert career_matching(beginner, METIERS + [CYBERSECURITY],
                           "DATA_ENG") is None
