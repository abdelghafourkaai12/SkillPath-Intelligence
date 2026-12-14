import logging
from functools import lru_cache
from typing import Iterator

from fastapi import Depends
from neo4j import Driver, GraphDatabase

from app.config import settings

logger = logging.getLogger(__name__)


@lru_cache
def get_driver() -> Driver:
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )


def neo4j_dependency() -> Iterator[Driver]:
    driver = get_driver()
    try:
        driver.verify_connectivity()
        yield driver
    except Exception:
        logger.exception("Connexion à Neo4j impossible")
        raise


Neo4jDriver = Depends(neo4j_dependency)
