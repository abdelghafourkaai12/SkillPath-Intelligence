
"""Catalogue de 9 requêtes MongoDB documentées."""

import logging
import sys
from pathlib import Path
from pprint import pprint

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.db.mongo import get_client
from app.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def afficher(titre, resultat):
    print("\n" + "=" * 80)
    print(titre)
    print("=" * 80)

    if not resultat:
        print("Aucun résultat.")
        return

    for document in resultat:
        pprint(document, sort_dicts=False)


def executer_requetes():
    client = get_client()

    try:
        db = client[settings.mongo_database]

        # Q1 : Formations de niveau débutant
        q1 = list(
            db.formations.find(
                {"level": "Débutant"},
                {"_id": 0, "code": 1, "title": 1, "duration": 1}
            ).sort("title", 1)
        )
        afficher("Q1 - Formations de niveau débutant", q1)

        # Q2 : Étudiants visant Data Scientist
        q2 = list(
            db.etudiants.find(
                {"target_metier": "DATA_SCI"},
                {
                    "_id": 0,
                    "name": 1,
                    "email": 1,
                    "target_metier": 1,
                    "statut": 1
                }
            ).limit(10)
        )
        afficher("Q2 - Étudiants visant Data Scientist", q2)

        # Q3 : Compétences du domaine Data & IA
        q3 = list(
            db.competences.find(
                {"domain": "Data & IA"},
                {"_id": 0, "name": 1, "domain": 1}
            ).sort("name", 1)
        )
        afficher("Q3 - Compétences du domaine Data & IA", q3)

        # Q4 : Étudiants possédant Python avec niveau >= 3
        q4 = list(
            db.etudiants.find(
                {
                    "current_skills": {
                        "$elemMatch": {
                            "name": "Python",
                            "level": {"$gte": 3}
                        }
                    }
                },
                {
                    "_id": 0,
                    "name": 1,
                    "current_skills": 1,
                    "target_metier": 1
                }
            ).limit(10)
        )
        afficher("Q4 - Étudiants ayant Python niveau >= 3", q4)

        # Q5 : Formations enseignant Docker
        q5 = list(
            db.formations.find(
                {"skills_taught": "Docker"},
                {
                    "_id": 0,
                    "code": 1,
                    "title": 1,
                    "skills_taught": 1,
                    "duration": 1
                }
            )
        )
        afficher("Q5 - Formations enseignant Docker", q5)

        # Q6 : Nombre d'étudiants par métier
        # Utilisation de $lookup, $unwind et $group
        pipeline6 = [
            {
                "$lookup": {
                    "from": "metiers",
                    "localField": "target_metier",
                    "foreignField": "code",
                    "as": "metier"
                }
            },
            {"$unwind": "$metier"},
            {
                "$group": {
                    "_id": "$target_metier",
                    "nom_metier": {"$first": "$metier.title"},
                    "nombre_etudiants": {"$sum": 1}
                }
            },
            {"$sort": {"nombre_etudiants": -1}}
        ]

        q6 = list(db.etudiants.aggregate(pipeline6))
        afficher("Q6 - Répartition des étudiants par métier", q6)

        # Q7 : Statistiques des formations par niveau
        pipeline7 = [
            {
                "$group": {
                    "_id": "$level",
                    "nombre_formations": {"$sum": 1},
                    "duree_moyenne": {"$avg": "$duration"},
                    "duree_minimale": {"$min": "$duration"},
                    "duree_maximale": {"$max": "$duration"}
                }
            },
            {"$sort": {"nombre_formations": -1}}
        ]

        q7 = list(db.formations.aggregate(pipeline7))
        afficher("Q7 - Statistiques des formations par niveau", q7)

        # Q8 : Top 10 des compétences possédées
        pipeline8 = [
            {"$unwind": "$current_skills"},
            {
                "$group": {
                    "_id": "$current_skills.name",
                    "nombre_etudiants": {"$sum": 1},
                    "niveau_moyen": {
                        "$avg": "$current_skills.level"
                    }
                }
            },
            {"$sort": {"nombre_etudiants": -1}},
            {"$limit": 10}
        ]

        q8 = list(db.etudiants.aggregate(pipeline8))
        afficher("Q8 - Top 10 des compétences possédées", q8)

        # Q9 : Tableau de bord analytique avec $facet
        # Trois analyses exécutées dans un seul pipeline.
        pipeline9 = [
            {
                "$facet": {

                    # Facette 1 : statistiques globales
                    "statistiques_globales": [
                        {
                            "$group": {
                                "_id": None,
                                "nombre_total_etudiants": {
                                    "$sum": 1
                                },
                                "nombre_etudiants_actifs": {
                                    "$sum": {
                                        "$cond": [
                                            {"$eq": ["$statut", "actif"]},
                                            1,
                                            0
                                        ]
                                    }
                                },
                                "nombre_etudiants_archives": {
                                    "$sum": {
                                        "$cond": [
                                            {"$eq": ["$statut", "archive"]},
                                            1,
                                            0
                                        ]
                                    }
                                }
                            }
                        },
                        {
                            "$project": {
                                "_id": 0
                            }
                        }
                    ],

                    # Facette 2 : répartition par métier
                    "repartition_par_metier": [
                        {
                            "$group": {
                                "_id": "$target_metier",
                                "nombre_etudiants": {"$sum": 1}
                            }
                        },
                        {
                            "$sort": {
                                "nombre_etudiants": -1
                            }
                        },
                        {
                            "$limit": 10
                        }
                    ],

                    # Facette 3 : top 5 des compétences
                    "top_competences": [
                        {
                            "$unwind": "$current_skills"
                        },
                        {
                            "$group": {
                                "_id": "$current_skills.name",
                                "nombre_etudiants": {"$sum": 1},
                                "niveau_moyen": {
                                    "$avg": "$current_skills.level"
                                }
                            }
                        },
                        {
                            "$sort": {
                                "nombre_etudiants": -1
                            }
                        },
                        {
                            "$limit": 5
                        }
                    ]
                }
            }
        ]

        q9_result = list(db.etudiants.aggregate(pipeline9))

        afficher(
            "Q9 - Tableau de bord analytique avec $facet",
            q9_result
        )

        # Résumé d'exécution
        print("\n" + "=" * 80)
        print("RÉSUMÉ DES REQUÊTES MONGODB")
        print("=" * 80)

        print("Q1 : Formations débutantes :", len(q1))
        print("Q2 : Étudiants Data Scientist :", len(q2))
        print("Q3 : Compétences Data & IA :", len(q3))
        print("Q4 : Étudiants ayant Python >= 3 :", len(q4))
        print("Q5 : Formations Docker :", len(q5))
        print("Q6 : Groupes de métiers :", len(q6))
        print("Q7 : Niveaux de formation :", len(q7))
        print("Q8 : Compétences classées :", len(q8))
        print("Q9 : Résultat $facet :", len(q9_result))

        print("\n9 REQUÊTES MONGODB EXÉCUTÉES AVEC SUCCÈS.")

    finally:
        client.close()


if __name__ == "__main__":
    executer_requetes()
