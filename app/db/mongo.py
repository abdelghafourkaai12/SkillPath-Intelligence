import logging
from functools import lru_cache

from fastapi import Depends
from pymongo import MongoClient
from pymongo.database import Database

from app.config import settings

logger = logging.getLogger(__name__)


@lru_cache
def get_client() -> MongoClient:
    return MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)


def get_database() -> Database:
    try:
        database = get_client()[settings.mongo_database]
        database.command("ping")
        return database
    except Exception:
        logger.exception("Connexion à MongoDB impossible")
        raise


def mongo_dependency() -> Database:
    return get_database()


MongoDB = Depends(mongo_dependency)
