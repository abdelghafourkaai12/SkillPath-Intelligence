
"""Génération déterministe des données du projet de recommandation."""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.schema import apply_mongo_schema
from app.db.mongo import get_client
from app.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


SKILLS = [
    "Python", "SQL", "Statistiques", "Machine learning", "Deep learning",
    "Pandas", "NumPy", "Visualisation de données", "Power BI", "Tableau",
    "Docker", "Kubernetes", "Linux", "Réseaux", "CI/CD", "Terraform",
    "AWS", "Azure", "Git", "JavaScript", "TypeScript", "HTML", "CSS",
    "React", "Node.js", "API REST", "FastAPI", "Django", "Java", "Spring",
    "Modélisation de données", "MongoDB", "Neo4j", "Cypher", "Sécurité",
    "Agile", "Communication", "Gestion de projet", "Excel", "ETL", "Spark",
]

COURSE_DATA = [
    ("PY101", "Python pour débuter", ["Python", "Git"], [], 18, "Débutant"),
    ("PY201", "Python appliqué aux données", ["Pandas", "NumPy"], ["Python"], 24, "Intermédiaire"),
    ("PY301", "Python avancé", ["Python", "API REST"], ["PY201"], 30, "Avancé"),
    ("SQL101", "Fondamentaux de SQL", ["SQL"], [], 16, "Débutant"),
    ("DATA201", "Statistiques pour la donnée", ["Statistiques", "Excel"], ["SQL101"], 20, "Intermédiaire"),
    ("ML301", "Machine learning avec Python", ["Machine learning"], ["PY201", "DATA201"], 32, "Avancé"),
    ("DL401", "Deep learning pratique", ["Deep learning"], ["ML301"], 36, "Expert"),
    ("VIZ201", "Visualisation de données", ["Visualisation de données", "Tableau"], ["SQL101"], 18, "Intermédiaire"),
    ("BI201", "Tableaux de bord Power BI", ["Power BI"], ["SQL101"], 20, "Intermédiaire"),
    ("ETL301", "Pipelines ETL modernes", ["ETL"], ["SQL101", "PY201"], 28, "Avancé"),
    ("SPARK301", "Traitement distribué avec Spark", ["Spark"], ["PY201", "ETL301"], 32, "Avancé"),
    ("WEB101", "Créer des pages web", ["HTML", "CSS"], [], 20, "Débutant"),
    ("JS101", "JavaScript essentiel", ["JavaScript"], ["WEB101"], 24, "Débutant"),
    ("TS201", "TypeScript pour le web", ["TypeScript"], ["JS101"], 20, "Intermédiaire"),
    ("REACT301", "Applications avec React", ["React"], ["JS101", "TS201"], 28, "Avancé"),
    ("NODE301", "Services backend Node.js", ["Node.js", "API REST"], ["JS101"], 28, "Avancé"),
    ("FAST301", "API performantes avec FastAPI", ["FastAPI", "API REST"], ["PY101"], 24, "Intermédiaire"),
    ("DJANGO301", "Applications web avec Django", ["Django"], ["PY101", "SQL101"], 30, "Intermédiaire"),
    ("JAVA101", "Programmation Java", ["Java"], [], 28, "Débutant"),
    ("SPRING301", "Microservices avec Spring", ["Spring", "API REST"], ["JAVA101"], 32, "Avancé"),
    ("GIT101", "Git et travail collaboratif", ["Git", "Agile"], [], 12, "Débutant"),
    ("LINUX101", "Administration Linux", ["Linux", "Réseaux"], [], 24, "Débutant"),
    ("DOCKER201", "Conteneurs avec Docker", ["Docker"], ["LINUX101"], 18, "Intermédiaire"),
    ("KUBE301", "Orchestration Kubernetes", ["Kubernetes"], ["DOCKER201"], 30, "Avancé"),
    ("CICD301", "Automatisation CI/CD", ["CI/CD"], ["GIT101", "DOCKER201"], 22, "Avancé"),
    ("TF301", "Infrastructure avec Terraform", ["Terraform"], ["LINUX101"], 24, "Avancé"),
    ("AWS301", "Déployer sur AWS", ["AWS"], ["LINUX101", "DOCKER201"], 28, "Avancé"),
    ("AZ301", "Services cloud Azure", ["Azure"], ["LINUX101"], 26, "Avancé"),
    ("MONGO201", "Modélisation documentaire MongoDB", ["MongoDB", "Modélisation de données"], ["SQL101"], 20, "Intermédiaire"),
    ("NEO301", "Bases graphe et Cypher", ["Neo4j", "Cypher"], ["SQL101"], 24, "Intermédiaire"),
    ("SEC301", "Sécurité applicative", ["Sécurité"], ["LINUX101", "GIT101"], 26, "Avancé"),
    ("PROJ201", "Gestion de projet agile", ["Gestion de projet", "Communication"], ["GIT101"], 16, "Intermédiaire"),
]

JOB_DATA = [
    ("DATA_SCI", "Data Scientist", ["Python", "Statistiques", "Machine learning", "SQL", "Pandas", "Visualisation de données"]),
    ("DATA_ENG", "Data Engineer", ["Python", "SQL", "ETL", "Spark", "Docker", "AWS"]),
    ("DEVOPS", "Ingénieur DevOps", ["Linux", "Docker", "Kubernetes", "CI/CD", "Terraform", "Réseaux"]),
    ("WEB_FRONT", "Développeur Web Frontend", ["HTML", "CSS", "JavaScript", "TypeScript", "React", "Git"]),
    ("WEB_BACK", "Développeur Web Backend", ["Python", "API REST", "FastAPI", "SQL", "Docker", "Sécurité"]),
    ("CLOUD", "Architecte Cloud", ["AWS", "Azure", "Terraform", "Réseaux", "Sécurité", "Kubernetes"]),
    ("BI", "Analyste Business Intelligence", ["SQL", "Power BI", "Tableau", "Excel", "Visualisation de données"]),
    ("JAVA_DEV", "Développeur Java", ["Java", "Spring", "API REST", "SQL", "Git"]),
    ("DBA", "Administrateur de bases de données", ["SQL", "MongoDB", "Modélisation de données", "Linux", "Sécurité"]),
    ("ML_ENG", "Ingénieur Machine Learning", ["Python", "Machine learning", "Deep learning", "Docker", "AWS", "Statistiques"]),
]

FIRST_NAMES = [
    "Camille", "Sofiane", "Léa", "Amine", "Nora", "Hugo", "Inès",
    "Yanis", "Sarah", "Mehdi", "Emma", "Ilyes", "Chloé", "Adam",
    "Maya", "Noah", "Jade", "Rayan", "Lina", "Arthur"
]

LAST_NAMES = [
    "Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard",
    "Petit", "Durand", "Leroy", "Moreau", "Simon", "Laurent",
    "Lefebvre", "Michel", "Garcia", "David", "Bertrand", "Roux",
    "Vincent", "Fournier"
]


def build_competences():
    skill_domains = {
        "Data & IA": {
            "Python", "SQL", "Statistiques", "Machine learning",
            "Deep learning", "Pandas", "NumPy",
            "Visualisation de données", "Power BI", "Tableau",
            "Excel", "ETL", "Spark"
        },
        "Développement": {
            "JavaScript", "TypeScript", "HTML", "CSS", "React",
            "Node.js", "API REST", "FastAPI", "Django", "Java",
            "Spring", "Git", "Agile", "Communication",
            "Gestion de projet"
        },
        "Cloud & DevOps": {
            "Docker", "Kubernetes", "Linux", "Réseaux",
            "CI/CD", "Terraform", "AWS", "Azure"
        },
        "Bases de données": {
            "Modélisation de données", "MongoDB", "Neo4j", "Cypher"
        },
        "Cybersécurité": {"Sécurité"},
    }

    competences = []

    for domain, names in skill_domains.items():
        for name in sorted(names):
            competences.append({
                "name": name,
                "domain": domain,
                "description": (
                    f"Compétence du domaine {domain.lower()} : {name}."
                ),
            })

    if {item["name"] for item in competences} != set(SKILLS):
        raise ValueError(
            "Chaque compétence doit appartenir à un seul domaine."
        )

    return competences


def build_formations():
    return [
        {
            "code": code,
            "title": title,
            "description": (
                f"Parcours pratique en français : {title.lower()}, "
                "avec exercices et cas concrets."
            ),
            "level": level,
            "duration": duration,
            "skills_taught": skills,
            "prerequisites": prereqs,
            "tags": [level.lower(), "formation professionnelle"],
        }
        for code, title, skills, prereqs, duration, level in COURSE_DATA
    ]


def build_metiers():
    return [
        {
            "code": code,
            "title": title,
            "description": (
                f"Compétences et missions principales du métier "
                f"de {title.lower()}."
            ),
            "required_skills": [
                {"name": skill, "level": 3 + (index % 3)}
                for index, skill in enumerate(skills)
            ],
        }
        for code, title, skills in JOB_DATA
    ]


def build_students():
    students = []

    # Les 20 étudiants initiaux restent actifs.
    for index, (first, last) in enumerate(
        zip(FIRST_NAMES, LAST_NAMES)
    ):
        job = JOB_DATA[index % len(JOB_DATA)]
        skills = job[2][index % len(job[2]):]

        student_skills = [
            {
                "name": skill,
                "level": 1 + ((index + offset) % 3)
            }
            for offset, skill in enumerate(skills[:2])
        ]

        completed = (
            [COURSE_DATA[index % 5][0]]
            if index % 3 == 0 else []
        )

        students.append({
            "name": f"{first} {last}",
            "email": (
                f"{first.lower()}.{last.lower()}{index}@exemple.fr"
            ),
            "current_skills": student_skills,
            "completed_formations": completed,
            "target_metier": job[0],
            "graph_enabled": True,
            "statut": "actif",
        })

    # 897 étudiants synthétiques supplémentaires.
    # 392 actifs dans Neo4j et 505 archivés dans MongoDB.
    for index in range(1, 898):
        is_active = index <= 392

        job = JOB_DATA[index % len(JOB_DATA)]
        course = COURSE_DATA[index % len(COURSE_DATA)]

        selected_skills = [
            SKILLS[(index * 3 + offset) % len(SKILLS)]
            for offset in range(3)
        ]

        student_skills = [
            {
                "name": skill,
                "level": 1 + ((index + offset) % 5)
            }
            for offset, skill in enumerate(selected_skills)
        ]

        completed = [course[0]] if index % 3 == 0 else []

        students.append({
            "name": f"Apprenant {index:04d}",
            "email": f"apprenant{index:04d}@exemple.fr",
            "current_skills": student_skills,
            "completed_formations": completed,
            "target_metier": job[0],
            "graph_enabled": is_active,
            "statut": "actif" if is_active else "archive",
        })

    return students


def upsert_documents(collection, documents, key):
    for document in documents:
        collection.update_one(
            {key: document[key]},
            {"$set": document},
            upsert=True
        )


def seed() -> dict[str, int]:
    if len(set(SKILLS)) != 41:
        raise ValueError("Le catalogue doit contenir 41 compétences.")

    client = get_client()

    try:
        db = client[settings.mongo_database]

        apply_mongo_schema(db)

        competences = build_competences()
        formations = build_formations()
        metiers = build_metiers()
        students = build_students()

        # Vérification des références métier des étudiants.
        valid_jobs = {job["code"] for job in metiers}
        valid_courses = {course["code"] for course in formations}

        for student in students:
            if student["target_metier"] not in valid_jobs:
                raise ValueError(
                    f"Métier introuvable : {student['target_metier']}"
                )

            for code in student["completed_formations"]:
                if code not in valid_courses:
                    raise ValueError(
                        f"Formation introuvable : {code}"
                    )

        # Insertion idempotente : aucune duplication.
        upsert_documents(db.formations, formations, "code")
        upsert_documents(db.metiers, metiers, "code")
        upsert_documents(db.etudiants, students, "email")
        upsert_documents(db.competences, competences, "name")

        result = {
            "formations": db.formations.count_documents({}),
            "metiers": db.metiers.count_documents({}),
            "etudiants": db.etudiants.count_documents({}),
            "competences": db.competences.count_documents({}),
        }

        result["total"] = sum(result.values())

        logger.info("Données créées ou mises à jour : %s", result)

        return result

    finally:
        client.close()


if __name__ == "__main__":
    seed()
