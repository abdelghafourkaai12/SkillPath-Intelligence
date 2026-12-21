from fastapi import APIRouter, Depends, status
from pymongo.database import Database

from app.db.mongo import mongo_dependency
from app.models.catalogue import (
    Etudiant, EtudiantCreate, Formation, FormationCreate, Metier, MetierCreate,
)
from app.services.catalogue import (
    create_item, delete_item, get_by_id, list_items, update_item,
)

router = APIRouter()


def _crud_routes(path: str, collection_name: str, model, response_model):
    child = APIRouter(prefix=path, tags=[collection_name])

    @child.get("", response_model=list[response_model])
    def list_route(statut: str | None = None, database: Database = Depends(mongo_dependency)):
        # Filtre optionnel (étudiants actifs/archivés) : /etudiants?statut=actif
        return list_items(database[collection_name], statut=statut)

    @child.post("", status_code=status.HTTP_201_CREATED, response_model=response_model)
    def create_route(payload: model, database: Database = Depends(mongo_dependency)):
        return create_item(database[collection_name], payload.model_dump())

    @child.get("/{item_id}", response_model=response_model)
    def get_route(item_id: str, database: Database = Depends(mongo_dependency)):
        return get_by_id(database[collection_name], item_id)

    @child.put("/{item_id}", response_model=response_model)
    def update_route(item_id: str, payload: model, database: Database = Depends(mongo_dependency)):
        return update_item(database[collection_name], item_id, payload.model_dump())

    @child.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_route(item_id: str, database: Database = Depends(mongo_dependency)):
        delete_item(database[collection_name], item_id)

    return child


router.include_router(_crud_routes("/formations", "formations", FormationCreate, Formation))
router.include_router(_crud_routes("/metiers", "metiers", MetierCreate, Metier))
router.include_router(_crud_routes("/etudiants", "etudiants", EtudiantCreate, Etudiant))
