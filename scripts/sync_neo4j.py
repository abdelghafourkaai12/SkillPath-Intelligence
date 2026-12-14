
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

        print("\n========== SYNCHRONISATION ==========")
        print(f"Étudiants  : {result['etudiants']}")
        print(f"Formations : {result['formations']}")
        print(f"Métiers    : {result['metiers']}")
        print("\nSynchronisation terminée avec succès.")

    except Exception:
        logger.exception("Échec de la synchronisation")
        raise

    finally:
        driver.close()
        get_client().close()


if __name__ == "__main__":
    main()
