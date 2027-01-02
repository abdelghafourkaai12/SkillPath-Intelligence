import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import settings
from app.db.mongo import get_client, get_database
from app.db.neo4j import get_driver
from app.db.schema import apply_mongo_schema
from app.routers.catalogue import router as catalogue_router
from app.routers.etudiants import router as etudiants_router
from app.routers.graph import router as graph_router
from app.services.sync import ensure_neo4j_schema

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _apply_schemas_on_startup(app: FastAPI) -> None:
    """Schémas et index des deux bases, appliqués au démarrage.

    Avant, validateurs $jsonSchema et index MongoDB (dont les index de
    performance compétence/niveau et statut) n'existaient qu'après un
    seed/import : une API démarrée sur une base vide écrivait sans
    protection. L'application est idempotente et ne supprime ni
    données ni index, sur base vide comme existante. Un échec (base
    injoignable, doublons empêchant un index unique…) ne bloque pas le
    démarrage : il est journalisé et visible dans /health.
    Désactivable avec SKILLPATH_SKIP_SCHEMA_ON_STARTUP=1 (tests).
    """
    state = {"mongodb": "inconnu", "neo4j": "inconnu"}
    if os.getenv("SKILLPATH_SKIP_SCHEMA_ON_STARTUP", "").lower() in (
            "1", "true", "yes"):
        state = {"mongodb": "ignore", "neo4j": "ignore"}
        app.state.schema_status = state
        return
    try:
        apply_mongo_schema(get_database())
        state["mongodb"] = "ok"
    except Exception:
        logger.exception(
            "Application du schéma MongoDB impossible au démarrage ; "
            "l'API démarre quand même, voir /health")
        state["mongodb"] = "error"
    try:
        ensure_neo4j_schema(get_driver())
        state["neo4j"] = "ok"
    except Exception:
        logger.exception(
            "Application du schéma Neo4j impossible au démarrage ; "
            "l'API démarre quand même, voir /health")
        state["neo4j"] = "error"
    app.state.schema_status = state


@asynccontextmanager
async def lifespan(app: FastAPI):
    _apply_schemas_on_startup(app)
    yield
    get_client().close()
    get_driver().close()


app = FastAPI(
    title="Recommandation intelligente de parcours de formation",
    description="API de recommandation personnalisée de formations.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(catalogue_router)
app.include_router(etudiants_router)
app.include_router(graph_router)


@app.get("/", include_in_schema=False)
def index() -> RedirectResponse:
    return RedirectResponse(url="/docs")


def _check_mongo() -> dict:
    """Ping MongoDB avec délai court, sans bloquer /health 30 s."""
    from pymongo import MongoClient

    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=2000)
    try:
        client[settings.mongo_database].command("ping")
        return {"status": "ok", "erreur": None}
    except Exception as exc:
        return {"status": "error",
                "erreur": f"{type(exc).__name__} : {exc}"[:300]}
    finally:
        client.close()


def _check_neo4j() -> dict:
    """Connectivité Neo4j avec délai court, driver temporaire fermé."""
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=2,
    )
    try:
        driver.verify_connectivity()
        return {"status": "ok", "erreur": None}
    except Exception as exc:
        return {"status": "error",
                "erreur": f"{type(exc).__name__} : {exc}"[:300]}
    finally:
        driver.close()


@app.get("/health")
def health(request: Request):
    """Santé réelle des deux bases, plus un « ok » constant.

    200 + `status: "ok"` seulement si MongoDB et Neo4j répondent et
    que l'application des schémas au démarrage n'a pas échoué.
    Sinon 503 + `status: "degraded"` avec le détail par base, pour
    que l'indicateur « System online » de l'interface dise vrai.
    """
    mongodb = _check_mongo()
    neo4j = _check_neo4j()
    schema = getattr(request.app.state, "schema_status",
                     {"mongodb": "inconnu", "neo4j": "inconnu"})
    healthy = (
        mongodb["status"] == "ok"
        and neo4j["status"] == "ok"
        and "error" not in schema.values()
    )
    body = {
        "status": "ok" if healthy else "degraded",
        "mongodb": mongodb,
        "neo4j": neo4j,
        "schema": schema,
    }
    return JSONResponse(body, status_code=200 if healthy else 503)
