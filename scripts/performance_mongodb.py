
"""Analyse des performances MongoDB avant et après indexation."""

import sys
import time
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


def indexes_equivalents(collection):
    """Index existants sur exactement les mêmes clés que l'index mesuré."""
    return [
        index
        for index in collection.list_indexes()
        if list(index["key"].items()) == INDEX_KEYS
    ]


def supprimer_index_mesure(collection):
    """Supprimer l'index mesuré pour obtenir un vrai « avant ».

    Seul l'index composé mesuré (ou un équivalent sur les mêmes clés)
    est supprimé : aucune donnée et aucun autre index n'est touché.
    L'index est recréé avant la mesure « après » et reste en place à
    la fin du script, même en cas d'erreur (voir executer_analyse).
    """
    supprimes = []
    for index in indexes_equivalents(collection):
        collection.drop_index(index["name"])
        supprimes.append(index["name"])
        print("\nIndex supprimé avant la mesure « avant » :", index["name"])
    if not supprimes:
        print("\nAucun index équivalent présent : mesure « avant » directe.")
    return supprimes


def attendre_index(collection, name, timeout=30):
    """Attendre que l'index soit présent et ait fini de se construire."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for index in collection.list_indexes():
            if index["name"] == name and not index.get("building"):
                return
        time.sleep(0.2)
    raise TimeoutError(f"Index {name} toujours en construction après {timeout} s")


def creer_index(collection):
    """Créer l'index composé mesuré et attendre sa mise en service."""

    for index in indexes_equivalents(collection):
        print(
            "\nIndex équivalent déjà présent :",
            index["name"]
        )
        attendre_index(collection, index["name"])
        return index["name"]

    name = collection.create_index(
        INDEX_KEYS,
        name=INDEX_NAME
    )
    attendre_index(collection, name)

    print("\nIndex composé créé et en service :", name)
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
    collection = None
    index_a_restaurer = False
    index_restaure = False

    try:
        db = client[settings.mongo_database]
        collection = db.etudiants

        print("\nANALYSE DES PERFORMANCES MONGODB")
        print("Base de données :", settings.mongo_database)
        print("Collection :", collection.name)

        afficher_indexes(collection)

        # 1. Supprimer l'index mesuré, puis mesurer « avant » sans lui.
        #    Le drapeau est levé avant la suppression : si quoi que ce
        #    soit échoue ensuite, le finally recrée l'index.
        index_a_restaurer = True
        supprimer_index_mesure(collection)
        print("\nMesure avant indexation...")
        explain_before = obtenir_explain(collection)

        afficher_statistiques(
            "AVANT INDEXATION",
            explain_before
        )

        # 2. Recréation de l'index composé et attente de sa mise en
        #    service avant la mesure « après ».
        creer_index(collection)
        index_restaure = True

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
        # Ne jamais laisser la base sans l'index mesuré, même si une
        # mesure a échoué après sa suppression.
        if index_a_restaurer and not index_restaure and collection is not None:
            try:
                creer_index(collection)
                print("\nIndex restauré après l'erreur :", INDEX_NAME)
            except Exception as restore_error:
                print(
                    "\nATTENTION : index non restauré :",
                    type(restore_error).__name__, "-", restore_error,
                )
        client.close()


if __name__ == "__main__":
    executer_analyse()
