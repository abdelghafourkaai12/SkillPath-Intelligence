from app.services.planner import build_recommendation_plans, find_gaps, full_learning_path


def test_gap_detection_reports_absent_and_under_level_skills():
    student = {"current_skills": [{"name": "Python", "level": 2}]}
    job = {"required_skills": [
        {"name": "Python", "level": 4},
        {"name": "SQL", "level": 3},
    ]}

    gaps = find_gaps(student, job)

    assert [(gap["competence"], gap["niveau_actuel"], gap["niveau_requis"]) for gap in gaps] == [
        ("Python", 2, 4), ("SQL", 0, 3),
    ]


def test_recommendation_respects_prerequisites_and_orders_dependency():
    student = {"current_skills": [], "completed_formations": []}
    courses = [
        {"code": "BASICS", "title": "Bases Python", "duration": 12,
         "skills_taught": ["Python"], "prerequisites": []},
        {"code": "ADV", "title": "Python avancé", "duration": 20,
         "skills_taught": ["Machine learning"], "prerequisites": ["BASICS"]},
    ]
    gaps = [{"competence": "Machine learning"}]

    plans = build_recommendation_plans(gaps, courses, student)

    assert len(plans) == 1
    assert plans[0]["formation"]["code"] == "ADV"
    assert [course["code"] for course in plans[0]["plan"]] == ["BASICS", "ADV"]
    assert plans[0]["prerequis"] == ["BASICS"]


def test_unavailable_skill_prerequisite_blocks_recommendation():
    student = {"current_skills": [], "completed_formations": []}
    courses = [{
        "code": "BLOCKED", "title": "Formation bloquée", "duration": 10,
        "skills_taught": ["Cypher avancé"], "prerequisites": ["Compétence inconnue"],
    }]

    assert build_recommendation_plans([{"competence": "Cypher avancé"}], courses, student) == []


def test_learning_path_is_ordered_and_deduplicates_prerequisite():
    student = {"current_skills": [], "completed_formations": []}
    courses = [
        {"code": "BASE", "duration": 10, "skills_taught": ["Python"], "prerequisites": []},
        {"code": "A", "duration": 20, "skills_taught": ["Machine learning"], "prerequisites": ["BASE"]},
        {"code": "B", "duration": 15, "skills_taught": ["Statistiques"], "prerequisites": ["BASE"]},
    ]

    path = full_learning_path(
        [{"competence": "Machine learning"}, {"competence": "Statistiques"}], courses, student,
    )

    assert [course["code"] for course in path] == ["BASE", "B", "A"]
