from fastapi import APIRouter, Depends
from neo4j import Driver
from pymongo.database import Database

from app.db.mongo import mongo_dependency
from app.db.neo4j import neo4j_dependency
from app.models.catalogue import Lacune
from app.models.recommendation import LearningPathResponse, RecommendationResponse
from app.services.recommendations import analyze_gaps, learning_path, recommendations

router = APIRouter(prefix="/etudiants", tags=["analyse et recommandations"])


@router.get("/{student_id}/lacunes", response_model=list[Lacune])
def gaps_route(
    student_id: str,
    database: Database = Depends(mongo_dependency),
    driver: Driver = Depends(neo4j_dependency),
):
    return analyze_gaps(database, driver, student_id)[2]


@router.get("/{student_id}/recommandations", response_model=RecommendationResponse)
def recommendations_route(
    student_id: str,
    database: Database = Depends(mongo_dependency),
    driver: Driver = Depends(neo4j_dependency),
):
    return recommendations(database, driver, student_id)


@router.get("/{student_id}/parcours", response_model=LearningPathResponse)
def learning_path_route(
    student_id: str,
    database: Database = Depends(mongo_dependency),
    driver: Driver = Depends(neo4j_dependency),
):
    return learning_path(database, driver, student_id)
