import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.db.mongo import get_client
from app.db.neo4j import get_driver
from app.routers.catalogue import router as catalogue_router
from app.routers.etudiants import router as etudiants_router
from app.routers.graph import router as graph_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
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


@app.get("/health")
def health():
    return {"status": "ok"}
