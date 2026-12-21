"""Importe les fichiers JSON de data/ dans MongoDB (upsert, rejouable).

Usage : python scripts/import_data.py
Équivalent fichier de seed.py : mêmes documents, même schéma, mêmes index.
"""

import json
import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.config import settings
from app.db.mongo import get_client
from app.db.schema import apply_mongo_schema

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

KEYS = {
    "competences": "name",
    "formations": "code",
    "metiers": "code",
    "etudiants": "email",
}


def import_data() -> dict[str, int]:
    client = get_client()
    try:
        db = client[settings.mongo_database]
        apply_mongo_schema(db)
        counts = {}
        for name, key in KEYS.items():
            path = ROOT_DIR / "data" / f"{name}.json"
            documents = json.loads(path.read_text(encoding="utf-8"))
            for document in documents:
                db[name].update_one({key: document[key]}, {"$set": document}, upsert=True)
            counts[name] = db[name].count_documents({})
        counts["total"] = sum(counts.values())
        logger.info("Import JSON terminé : %s", counts)
        return counts
    finally:
        client.close()


if __name__ == "__main__":
    print(import_data())
