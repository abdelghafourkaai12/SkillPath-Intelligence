
"""Analyse des performances MongoDB avant et après indexation."""

import sys
from pathlib import Path
from pprint import pprint

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.db.mongo import get_client
from app.config import settings


INDEX_NAME = "idx_etudiants_competence_niveau"

QUERY = {
    "current_skills": {
        "$elemMatch": {
            "name": "Python",
            "level": {"$gte": 3}
        }
    }
}

INDEX_KEYS = [
    ("current_skills.name", 1),
    ("current_skills.level", 1)
]


def afficher_indexes(collection):
    print("\n--- INDEXES EXISTANTS ---")

    for index in collection.list_indexes():
        pprint({
            "name": index["name"],
            "key": dict(index["key"]),
            "unique": index.get("unique", False)
        })


def obtenir_explain(collection):
    """Exécuter explain directement via la commande MongoDB."""
    return collection.database.command({
        "explain": {
            "find": collection.name,
            "filter": QUERY
        },
        "verbosity": "executionStats"
    })


def afficher_statistiques(titre, explain):
    stats = explain["executionStats"]

    print("\n" + "=" * 70)
    print(titre)
    print("=" * 70)

    print("Documents retournés :", stats.get("nReturned", 0))
    print("Documents examinés :", stats.get("totalDocsExamined", 0))
    print("Clés examinées :", stats.get("totalKeysExamined", 0))
    print("Temps d'exécution (ms) :", stats.get("executionTimeMillis", 0))

    print("\nPlan d'exécution :")
    pprint(explain["queryPlanner"]["winningPlan"])


def creer_index(collection):
    """Créer un index composé sans supprimer les index existants."""

    for index in collection.list_indexes():
        if list(index["key"].items()) == INDEX_KEYS:
            print(
                "\nIndex équivalent déjà présent :",
                index["name"]
            )
            return index["name"]

    name = collection.create_index(
        INDEX_KEYS,
        name=INDEX_NAME
    )

    print("\nIndex composé créé :", name)
    return name


def comparer_performances(explain_before, explain_after):
    before = explain_before["executionStats"]
    after = explain_after["executionStats"]

    print("\n" + "=" * 70)
    print("COMPARAISON AVANT / APRÈS INDEXATION")
    print("=" * 70)

    docs_before = before.get("totalDocsExamined", 0)
    docs_after = after.get("totalDocsExamined", 0)

    keys_before = before.get("totalKeysExamined", 0)
    keys_after = after.get("totalKeysExamined", 0)

    time_before = before.get("executionTimeMillis", 0)
    time_after = after.get("executionTimeMillis", 0)

    print(f"Documents examinés : {docs_before} -> {docs_after}")
    print(f"Clés examinées : {keys_before} -> {keys_after}")
    print(f"Temps d'exécution : {time_before} ms -> {time_after} ms")

    if docs_before > 0:
        reduction = (
            (docs_before - docs_after) / docs_before
        ) * 100

        print(f"Réduction des documents examinés : {reduction:.2f}%")

    print(
        "\nInterprétation : vérifier le plan d'exécution "
        "pour confirmer l'utilisation de l'index."
    )

    print(
        "Attention : le temps d'exécution peut varier "
        "selon le cache et la charge du serveur."
    )


def executer_analyse():
    client = get_client()

    try:
        db = client[settings.mongo_database]
        collection = db.etudiants

        print("\nANALYSE DES PERFORMANCES MONGODB")
        print("Base de données :", settings.mongo_database)
        print("Collection :", collection.name)

        afficher_indexes(collection)

        # 1. Mesure avant indexation
        print("\nMesure avant indexation...")
        explain_before = obtenir_explain(collection)

        afficher_statistiques(
            "AVANT INDEXATION",
            explain_before
        )

        # 2. Création de l'index composé
        creer_index(collection)

        # 3. Mesure après indexation
        print("\nMesure après indexation...")
        explain_after = obtenir_explain(collection)

        afficher_statistiques(
            "APRÈS INDEXATION",
            explain_after
        )

        # 4. Comparaison
        comparer_performances(
            explain_before,
            explain_after
        )

        # 5. Vérification finale des index
        afficher_indexes(collection)

        print("\nAnalyse terminée avec succès.")

    except Exception as error:
        print("\nERREUR DURANT L'ANALYSE :")
        print(type(error).__name__, "-", error)
        raise

    finally:
        client.close()


if __name__ == "__main__":
    executer_analyse()
