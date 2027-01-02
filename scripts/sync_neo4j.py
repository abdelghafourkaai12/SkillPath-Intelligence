
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.mongo import get_client, get_database
from app.db.neo4j import get_driver
from app.services.sync import sync_graph

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


def main():
    driver = get_driver()

    try:
        driver.verify_connectivity()

        database = get_database()
        result = sync_graph(database, driver)

        etudiants = result.get("etudiants", 0)
        formations = result.get("formations", 0)
        competences = result.get("competences", 0)
        metiers = result.get("metiers", 0)
        domaines = result.get("domaines", 0)
        total_noeuds = etudiants + formations + competences + metiers + domaines

        print("\n========== SYNCHRONISATION MongoDB -> Neo4j ==========")
        print("Modules synchronisés :")
        print(f"  Étudiants actifs : {etudiants}")
        print(f"  Formations       : {formations}")
        print(f"  Compétences      : {competences}")
        print(f"  Métiers          : {metiers}")
        print(f"  Domaines         : {domaines}")
        print(f"Total des nœuds projetés dans Neo4j : {total_noeuds}")
        print("\nSynchronisation terminée avec succès.")

    except Exception:
        logger.exception("Échec de la synchronisation")
        raise

    finally:
        driver.close()
        get_client().close()


if __name__ == "__main__":
    main()
