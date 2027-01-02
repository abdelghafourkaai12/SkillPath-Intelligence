"""Logique pure de planification, testable sans bases de données."""


def skill_levels(student: dict) -> dict[str, int]:
    return {item["name"]: item["level"] for item in student.get("current_skills", [])}


def find_gaps(student: dict, job: dict) -> list[dict]:
    current = skill_levels(student)
    gaps = []
    for requirement in job.get("required_skills", []):
        skill = requirement["name"]
        required = requirement["level"]
        level = current.get(skill, 0)
        if level < required:
            gaps.append({
                "competence": skill,
                "niveau_requis": required,
                "niveau_actuel": level,
                "niveau_manquant": required - level,
            })
    return sorted(gaps, key=lambda gap: gap["competence"])


def assess_skills(student: dict, job: dict) -> list[dict]:
    """Évaluation complète : chaque exigence du métier choisi, suffisante
    ou à développer, avec niveau actuel et niveau requis. Le métier
    évalué est toujours celui choisi par l'étudiant."""
    current = skill_levels(student)
    assessment = []
    for requirement in job.get("required_skills", []):
        skill = requirement["name"]
        required = requirement["level"]
        level = current.get(skill, 0)
        assessment.append({
            "competence": skill,
            "niveau_requis": required,
            "niveau_actuel": level,
            "niveau_manquant": max(0, required - level),
            "statut": "suffisant" if level >= required else "a_developper",
        })
    return sorted(assessment, key=lambda item: item["competence"])


def _coverage(student: dict, job: dict) -> tuple[float, list[dict], list[dict]]:
    assessment = assess_skills(student, job)
    total = sum(item["niveau_requis"] for item in assessment)
    covered = sum(min(item["niveau_actuel"], item["niveau_requis"])
                  for item in assessment)
    sufficient = [item for item in assessment if item["statut"] == "suffisant"]
    to_develop = [item for item in assessment if item["statut"] != "suffisant"]
    return (covered / total if total else 0.0), sufficient, to_develop


def career_matching(student: dict, jobs: list[dict],
                    target_code: str) -> dict | None:
    """Métier alternatif compatible avec les compétences fortes, à titre
    de suggestion expliquée seulement : l'objectif choisi par l'étudiant
    reste l'objectif principal et n'est jamais remplacé.

    Un alternatif n'est proposé que s'il s'appuie sur au moins deux
    compétences déjà au niveau requis et couvre mieux les exigences
    que le métier choisi (ou au moins la moitié de ses niveaux).
    """
    target = next((job for job in jobs if job.get("code") == target_code), None)
    target_coverage = _coverage(student, target)[0] if target else 0.0
    best = None
    for job in jobs:
        if job.get("code") == target_code:
            continue
        coverage, sufficient, to_develop = _coverage(student, job)
        if len(sufficient) < 2:
            continue
        if coverage <= target_coverage and coverage < 0.5:
            continue
        candidate = (coverage, len(sufficient), job, sufficient, to_develop)
        if best is None or candidate[:2] > best[:2]:
            best = candidate
    if best is None:
        return None
    coverage, _, job, sufficient, to_develop = best
    strong = ", ".join(
        f"{item['competence']} ({item['niveau_actuel']}/{item['niveau_requis']})"
        for item in sufficient)
    return {
        "code": job["code"],
        "title": job["title"],
        "compatibilite": round(100 * coverage),
        "competences_suffisantes": sufficient,
        "competences_a_developper": to_develop,
        "explication": (
            f"« {job['title']} » est compatible avec vos compétences "
            f"actuelles : {strong} atteignent déjà le niveau requis "
            f"({round(100 * coverage)} % des niveaux exigés couverts). "
            "C'est une piste alternative seulement : votre objectif "
            "choisi reste l'objectif principal."
        ),
    }


def _formation_code(reference: str, formations: dict[str, dict]) -> bool:
    return reference in formations


def prerequisite_plan(
    target: dict,
    formations: dict[str, dict],
    current_skills: set[str],
    completed: set[str],
    levels: dict[str, int] | None = None,
) -> list[dict] | None:
    """Return prerequisite formations in topological order, or None if impossible.

    Une formation prérequise dont la compétence principale est déjà
    maîtrisée (niveau 3 ou plus) n'est pas répétée : on ne réapprend
    pas ce que l'étudiant sait déjà.
    """
    levels = levels or {}
    ordered: list[dict] = []
    visiting: set[str] = set()
    included: set[str] = set()
    skills_covered = set(current_skills)
    done = set(completed)

    def add_formation(course: dict, is_target: bool = False) -> bool:
        code = course["code"]
        if code in done or code in included:
            return True
        taught = course.get("skills_taught", [])
        if not is_target and taught and levels.get(taught[0], 0) >= 3:
            skills_covered.update(taught)
            done.add(code)
            return True
        if code in visiting:
            return False
        visiting.add(code)
        for prerequisite in course.get("prerequisites", []):
            if _formation_code(prerequisite, formations):
                if not add_formation(formations[prerequisite]):
                    visiting.remove(code)
                    return False
            elif prerequisite not in skills_covered:
                providers = [
                    candidate for candidate in formations.values()
                    if prerequisite in candidate.get("skills_taught", [])
                    and candidate["code"] != code
                ]
                providers.sort(key=lambda candidate: (candidate["duration"], candidate["code"]))
                provider_added = False
                for provider in providers:
                    if add_formation(provider):
                        provider_added = True
                        break
                if not provider_added:
                    visiting.remove(code)
                    return False
        visiting.remove(code)
        included.add(code)
        ordered.append(course)
        skills_covered.update(course.get("skills_taught", []))
        done.add(code)
        return True

    return ordered if add_formation(target, is_target=True) else None


def build_recommendation_plans(
    gaps: list[dict],
    formations: list[dict],
    student: dict,
) -> list[dict]:
    by_code = {formation["code"]: formation for formation in formations}
    skills = set(skill_levels(student))
    completed = set(student.get("completed_formations", []))
    plans: dict[str, dict] = {}

    for gap in gaps:
        for formation in formations:
            if formation["code"] in completed:
                continue
            if gap["competence"] not in formation.get("skills_taught", []):
                continue
            plan = prerequisite_plan(formation, by_code, skills, completed,
                                 skill_levels(student))
            if plan is None:
                continue
            entry = plans.setdefault(formation["code"], {
                "formation": formation,
                "lacunes_couvertes": set(),
                "prerequis": [item["code"] for item in plan[:-1]],
                "plan": plan,
            })
            entry["lacunes_couvertes"].add(gap["competence"])

    results = []
    for item in plans.values():
        item["lacunes_couvertes"] = sorted(item["lacunes_couvertes"])
        results.append(item)
    results.sort(key=lambda item: (
        -len(item["lacunes_couvertes"]),
        item["formation"]["duration"],
        item["formation"]["code"],
    ))
    return results


def full_learning_path(gaps: list[dict], formations: list[dict], student: dict) -> list[dict]:
    """Greedily cover remaining gaps, expanding and preserving prerequisite order."""
    by_code = {formation["code"]: formation for formation in formations}
    skills = set(skill_levels(student))
    completed = set(student.get("completed_formations", []))
    uncovered = {gap["competence"] for gap in gaps}
    # Une formation déjà terminée couvre ses compétences : on ne la
    # recommande pas une deuxième fois.
    for course in formations:
        if course["code"] in completed:
            uncovered.difference_update(course.get("skills_taught", []))
    selected: dict[str, dict] = {}

    while uncovered:
        candidates = []
        for course in formations:
            if course["code"] in completed:
                continue
            covered = uncovered.intersection(course.get("skills_taught", []))
            if not covered:
                continue
            plan = prerequisite_plan(course, by_code, skills,
                                     completed | set(selected),
                                     skill_levels(student))
            if plan is not None:
                candidates.append((course, covered, plan))
        if not candidates:
            break
        course, covered, plan = min(
            candidates,
            key=lambda row: (-len(row[1]), row[0]["duration"], row[0]["code"]),
        )
        for item in plan:
            if item["code"] not in completed:
                selected[item["code"]] = item
                skills.update(item.get("skills_taught", []))
                # Les prérequis enseignent aussi des compétences : elles
                # comptent comme couvertes, pas seulement la cible directe.
                uncovered.difference_update(item.get("skills_taught", []))
        uncovered.difference_update(covered)
    return list(selected.values())
