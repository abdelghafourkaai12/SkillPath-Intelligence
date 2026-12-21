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


def _formation_code(reference: str, formations: dict[str, dict]) -> bool:
    return reference in formations


def prerequisite_plan(
    target: dict,
    formations: dict[str, dict],
    current_skills: set[str],
    completed: set[str],
) -> list[dict] | None:
    """Return prerequisite formations in topological order, or None if impossible."""
    ordered: list[dict] = []
    visiting: set[str] = set()
    included: set[str] = set()
    skills_covered = set(current_skills)
    done = set(completed)

    def add_formation(course: dict) -> bool:
        code = course["code"]
        if code in done or code in included:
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

    return ordered if add_formation(target) else None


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
            plan = prerequisite_plan(formation, by_code, skills, completed)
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
            plan = prerequisite_plan(course, by_code, skills, completed | set(selected))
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
