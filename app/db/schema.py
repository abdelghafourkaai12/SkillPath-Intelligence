
"""Validation JSON Schema et index MongoDB du projet."""

from pymongo import ASCENDING
from pymongo.database import Database


COLLECTION_SCHEMAS = {
    "formations": {
        "bsonType": "object",
        "required": [
            "code", "title", "description", "level", "duration",
            "skills_taught", "prerequisites", "tags"
        ],
        "properties": {
            "code": {"bsonType": "string", "minLength": 2},
            "title": {"bsonType": "string", "minLength": 2},
            "description": {"bsonType": "string"},
            # Même liste fermée que l'API : un niveau libre inséré en
            # direct est refusé par MongoDB (WriteError 121 -> 422).
            "level": {
                "bsonType": "string",
                "enum": ["Débutant", "Intermédiaire", "Avancé", "Expert"],
            },
            "duration": {"bsonType": ["int", "long"], "minimum": 1},
            "skills_taught": {
                "bsonType": "array",
                "items": {"bsonType": "string"},
                "minItems": 1
            },
            "prerequisites": {
                "bsonType": "array",
                "items": {"bsonType": "string"}
            },
            "tags": {
                "bsonType": "array",
                "items": {"bsonType": "string"}
            },
        },
    },
    "metiers": {
        "bsonType": "object",
        "required": ["code", "title", "description", "required_skills"],
        "properties": {
            "code": {"bsonType": "string", "minLength": 2},
            "title": {"bsonType": "string", "minLength": 2},
            "description": {"bsonType": "string"},
            "required_skills": {
                "bsonType": "array",
                "minItems": 1,
                "items": {
                    "bsonType": "object",
                    "required": ["name", "level"],
                    "properties": {
                        "name": {"bsonType": "string"},
                        "level": {
                            "bsonType": ["int", "long"],
                            "minimum": 1,
                            "maximum": 5
                        },
                    },
                },
            },
        },
    },
    "etudiants": {
        "bsonType": "object",
        "required": [
            "name", "email", "current_skills",
            "completed_formations", "target_metier"
        ],
        "properties": {
            "name": {"bsonType": "string", "minLength": 2},
            "email": {
                "bsonType": "string",
                "minLength": 5,
                "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
            },
            # `statut` est la source de vérité de la présence dans le
            # graphe ; `graph_enabled` n'en est que le reflet dérivé.
            # Non requis ici pour ne pas bloquer d'anciens documents,
            # mais toute valeur présente doit être valide.
            "statut": {
                "bsonType": "string",
                "enum": ["actif", "archive"],
            },
            "graph_enabled": {"bsonType": "bool"},
            "current_skills": {
                "bsonType": "array",
                "items": {
                    "bsonType": "object",
                    "required": ["name", "level"],
                    "properties": {
                        "name": {"bsonType": "string"},
                        "level": {
                            "bsonType": ["int", "long"],
                            "minimum": 1,
                            "maximum": 5
                        },
                    },
                },
            },
            "completed_formations": {
                "bsonType": "array",
                "items": {"bsonType": "string"}
            },
            "target_metier": {"bsonType": "string"},
        },
    },
    "competences": {
        "bsonType": "object",
        "required": ["name", "domain", "description"],
        "properties": {
            "name": {"bsonType": "string", "minLength": 1},
            "domain": {
                "bsonType": "string",
                "enum": [
                    "Data & IA",
                    "Développement",
                    "Cloud & DevOps",
                    "Bases de données",
                    "Cybersécurité"
                ]
            },
            "description": {"bsonType": "string"},
        },
    },
}


def ensure_index(collection, keys, unique=False, name=None):
    """
    Crée un index uniquement s'il n'existe pas déjà.
    Réutilise les index existants pour éviter IndexOptionsConflict.
    Ne supprime aucun index ni aucune donnée.
    """
    for index in collection.list_indexes():
        existing_keys = list(index["key"].items())

        if existing_keys == keys:
            existing_unique = index.get("unique", False)

            if existing_unique == unique:
                return index["name"]

            raise RuntimeError(
                f"Conflit d'index dans {collection.name}: "
                f"{existing_keys}. "
                f"Unique existant={existing_unique}, "
                f"unique demandé={unique}. "
                "Aucun index n'a été supprimé."
            )

    return collection.create_index(
        keys,
        unique=unique,
        name=name
    )


def apply_mongo_schema(database: Database) -> None:
    """
    Crée les 4 collections ou applique leur validateur
    sans supprimer les données existantes.
    """
    existing = set(database.list_collection_names())

    for name, schema in COLLECTION_SCHEMAS.items():
        validator = {"$jsonSchema": schema}

        if name not in existing:
            database.create_collection(
                name,
                validator=validator,
                validationLevel="strict",
                validationAction="error"
            )
        else:
            database.command({
                "collMod": name,
                "validator": validator,
                "validationLevel": "strict",
                "validationAction": "error",
            })

    # Index uniques
    ensure_index(
        database.formations,
        [("code", ASCENDING)],
        unique=True,
        name="uq_formations_code"
    )

    ensure_index(
        database.metiers,
        [("code", ASCENDING)],
        unique=True,
        name="uq_metiers_code"
    )

    ensure_index(
        database.etudiants,
        [("email", ASCENDING)],
        unique=True,
        name="uq_etudiants_email"
    )

    ensure_index(
        database.competences,
        [("name", ASCENDING)],
        unique=True,
        name="uq_competences_name"
    )

    # Index composés et secondaires
    ensure_index(
        database.competences,
        [("domain", ASCENDING), ("name", ASCENDING)],
        name="ix_competences_domain_name"
    )

    ensure_index(
        database.formations,
        [("level", ASCENDING), ("duration", ASCENDING)],
        name="ix_formations_level_duration"
    )

    ensure_index(
        database.metiers,
        [("title", ASCENDING)],
        name="ix_metiers_title"
    )

    ensure_index(
        database.etudiants,
        [("target_metier", ASCENDING)],
        name="ix_etudiants_target_metier"
    )

    # Index de performance, créés par le code d'installation (démarrage
    # API, seed, import) et plus seulement par les scripts de mesure :
    # une base neuve les a dès le départ.
    # - compétence + niveau : requête mesurée de
    #   scripts/performance_mongodb.py (Python niveau >= 3).
    ensure_index(
        database.etudiants,
        [("current_skills.name", ASCENDING),
         ("current_skills.level", ASCENDING)],
        name="idx_etudiants_competence_niveau"
    )

    # - statut : filtre principal de l'interface (actifs/archivés),
    #   avant en COLLSCAN sur les 918 étudiants.
    ensure_index(
        database.etudiants,
        [("statut", ASCENDING)],
        name="idx_etudiants_statut"
    )
