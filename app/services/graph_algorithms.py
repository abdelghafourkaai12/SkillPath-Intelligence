"""Algorithmes de graphes du projet (Python pur, sans dépendance lourde).

Deux algorithmes documentés pour le cahier des charges, en plus du
planificateur glouton de ``planner.py`` :

1. **Centralité de degré des compétences** : une compétence est centrale
   si beaucoup de formations l'enseignent et beaucoup de métiers l'exigent.
   Elle sert à pondérer le choix des formations (approche B de la
   comparaison documentée dans ``docs/algorithmes.md``).
2. **Similarité de Jaccard entre étudiants** : recommandation par les pairs
   (étudiants partageant les mêmes compétences), utile pour suggérer le
   métier ou les formations suivies par des profils proches.

S'y ajoute un **plus court chemin (BFS)** dans le graphe des prérequis,
qui donne la chaîne de prérequis la plus courte vers une formation cible.
"""

from collections import deque

from app.services.planner import prerequisite_plan, skill_levels


def skill_centrality(formations: list[dict], jobs: list[dict]) -> dict[str, float]:
    """Centralité de degré normalisée (0..1) de chaque compétence.

    Degré = nombre de formations qui l'enseignent + nombre de métiers qui
    l'exigent + nombre de formations qui la requièrent en prérequis.
    """
    degree: dict[str, int] = {}
    formation_codes = {course["code"] for course in formations}
    for course in formations:
        for skill in course.get("skills_taught", []):
            degree[skill] = degree.get(skill, 0) + 1
        for prerequisite in course.get("prerequisites", []):
            # Un prérequis peut être un code de formation ou une compétence.
            if prerequisite not in formation_codes:
                degree[prerequisite] = degree.get(prerequisite, 0) + 1
    for job in jobs:
        for requirement in job.get("required_skills", []):
            degree[requirement["name"]] = degree.get(requirement["name"], 0) + 1
    if not degree:
        return {}
    maximum = max(degree.values())
    return {skill: round(value / maximum, 4) for skill, value in sorted(degree.items())}


def centrality_weighted_path(
    gaps: list[dict],
    formations: list[dict],
    jobs: list[dict],
    student: dict,
) -> list[dict]:
    """Approche B : couvrir les lacunes en préférant les compétences centrales.

    Même contrainte de prérequis que l'approche gloutonne, mais le critère de
    choix est le score ``centralité des lacunes couvertes / durée totale du
    plan`` au lieu du simple nombre de lacunes couvertes.
    """
    centrality = skill_centrality(formations, jobs)
    by_code = {formation["code"]: formation for formation in formations}
    skills = set(skill_levels(student))
    completed = set(student.get("completed_formations", []))
    uncovered = {gap["competence"] for gap in gaps}
    for course in formations:
        if course["code"] in completed:
            uncovered.difference_update(course.get("skills_taught", []))
    selected: dict[str, dict] = {}

    while uncovered:
        candidates = []
        for course in formations:
            if course["code"] in completed or course["code"] in selected:
                continue
            covered = uncovered.intersection(course.get("skills_taught", []))
            if not covered:
                continue
            plan = prerequisite_plan(course, by_code, skills,
                                     completed | set(selected),
                                     skill_levels(student))
            if plan is None:
                continue
            plan_duration = sum(item["duration"] for item in plan)
            score = sum(centrality.get(skill, 0.0) for skill in covered) / max(plan_duration, 1)
            candidates.append((score, course, covered, plan))
        if not candidates:
            break
        _, course, covered, plan = max(
            candidates, key=lambda row: (row[0], -row[1]["duration"], row[1]["code"])
        )
        for item in plan:
            if item["code"] not in completed:
                selected[item["code"]] = item
                skills.update(item.get("skills_taught", []))
                uncovered.difference_update(item.get("skills_taught", []))
        uncovered.difference_update(covered)
    return list(selected.values())


def student_similarity(student: dict, students: list[dict], top_k: int = 5) -> list[dict]:
    """Similarité de Jaccard sur les compétences, étudiants les plus proches."""
    mine = set(skill_levels(student))
    scored = []
    for other in students:
        if other is student or other.get("email") == student.get("email"):
            continue
        theirs = set(skill_levels(other))
        union = mine | theirs
        if not union:
            continue
        score = len(mine & theirs) / len(union)
        if score > 0:
            scored.append({
                "name": other.get("name"),
                "email": other.get("email"),
                "target_metier": other.get("target_metier"),
                "similarity": round(score, 4),
                "shared_skills": sorted(mine & theirs),
            })
    scored.sort(key=lambda item: (-item["similarity"], item["name"] or ""))
    return scored[:top_k]


def shortest_prerequisite_chain(formations: list[dict], target_code: str) -> list[str]:
    """Plus court chemin BFS (en nombre de formations) vers la cible.

    Retourne les codes de la chaîne, prérequis d'abord, cible en dernier.
    Liste vide si la cible est inconnue ou inatteignable.
    """
    by_code = {formation["code"]: formation for formation in formations}
    if target_code not in by_code:
        return []
    # BFS depuis la cible en suivant les arêtes « requiert » à rebours :
    # on cherche la chaîne la plus courte qui mène à la cible.
    queue: deque[tuple[str, list[str]]] = deque([(target_code, [target_code])])
    visited = {target_code}
    best: list[str] | None = None
    while queue:
        code, chain = queue.popleft()
        prerequisites = [p for p in by_code[code].get("prerequisites", []) if p in by_code]
        if not prerequisites:
            best = chain
            break
        for prerequisite in prerequisites:
            if prerequisite not in visited:
                visited.add(prerequisite)
                queue.append((prerequisite, [prerequisite, *chain]))
    return best or [target_code]
