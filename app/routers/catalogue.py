from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo.database import Database

from app.db.mongo import mongo_dependency
from app.models.catalogue import (
    STUDENT_STATUTS, Competence, CompetenceCreate, Etudiant, EtudiantCreate,
    Formation, FormationCreate, Metier, MetierCreate,
)
from app.services.sync import sync_after_mutation
from app.services.catalogue import (
    create_item, delete_competence, delete_formation, delete_item,
    delete_metier, get_by_id, list_items, update_competence,
    update_formation, update_item, update_metier, validate_references,
)

router = APIRouter()


def _with_sync_status(document: dict, database: Database) -> dict:
    """Ajoute le résultat honnête de la synchronisation automatique.

    Réponse d'écriture (POST/PUT), champs additifs :
    - `synchronise` : true si Neo4j est à jour, false si la
      synchronisation a échoué (l'écriture MongoDB, elle, a réussi) ;
    - `avertissement` : null, ou le message d'échec à afficher.
    En lecture (GET), ces champs valent null (non vérifié).
    """
    sync = sync_after_mutation(database)
    avertissement = None
    if not sync["synchronise"]:
        avertissement = (
            "Écriture MongoDB réussie mais synchronisation Neo4j "
            f"échouée : {sync['erreur']}. Le graphe n'est pas à jour ; "
            "relancez python scripts/sync_neo4j.py.")
    return {**document, "synchronise": sync["synchronise"],
            "avertissement": avertissement}


def _delete_response(database: Database) -> Response:
    """204 conservé, résultat de synchronisation en en-têtes.

    Un 204 n'a pas de corps : le résultat voyage en en-têtes
    `X-Synchronise: true|false` et, en cas d'échec,
    `X-Avertissement-Synchronisation` (texte encodé en pourcent,
    à décoder côté client).
    """
    sync = sync_after_mutation(database)
    headers = {"X-Synchronise": "true" if sync["synchronise"] else "false"}
    if not sync["synchronise"]:
        headers["X-Avertissement-Synchronisation"] = quote(
            "Suppression MongoDB réussie mais synchronisation Neo4j "
            f"échouée : {sync['erreur']}. Le graphe n'est pas à jour ; "
            "relancez python scripts/sync_neo4j.py.")
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers=headers)


def _check_statut_filter(collection_name: str, statut: str | None) -> None:
    """Le filtre statut n'existe que pour les étudiants.

    Avant, /formations?statut=actif renvoyait une liste vide en silence
    (aucune formation n'a de statut), ce qui ressemblait à « aucun
    résultat ». Maintenant : 422 explicite, idem pour un statut
    étudiant inconnu.
    """
    if statut is None:
        return
    if collection_name != "etudiants":
        raise HTTPException(
            status_code=422,
            detail=(
                "Filtre « statut » réservé aux étudiants "
                f"(/etudiants?statut=actif) : les {collection_name} "
                "n'ont pas de statut."))
    if statut not in STUDENT_STATUTS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Statut invalide : « {statut} ». "
                "Valeurs acceptées : actif, archive."))


def _crud_routes(path: str, collection_name: str, model, response_model,
                 update_handler=None, delete_handler=None):
    child = APIRouter(prefix=path, tags=[collection_name])

    @child.get("", response_model=list[response_model])
    def list_route(statut: str | None = None, database: Database = Depends(mongo_dependency)):
        # Filtre optionnel (étudiants actifs/archivés) : /etudiants?statut=actif
        _check_statut_filter(collection_name, statut)
        return list_items(database[collection_name], statut=statut)

    @child.post("", status_code=status.HTTP_201_CREATED, response_model=response_model)
    def create_route(payload: model, database: Database = Depends(mongo_dependency)):
        validate_references(database, collection_name, payload.model_dump())
        created = create_item(database[collection_name], payload.model_dump())
        return _with_sync_status(created, database)

    @child.get("/{item_id}", response_model=response_model)
    def get_route(item_id: str, database: Database = Depends(mongo_dependency)):
        return get_by_id(database[collection_name], item_id)

    @child.put("/{item_id}", response_model=response_model)
    def update_route(item_id: str, payload: model, database: Database = Depends(mongo_dependency)):
        validate_references(
            database, collection_name, payload.model_dump(),
            current_id=item_id)
        if update_handler is not None:
            updated = update_handler(database, item_id, payload.model_dump())
        else:
            updated = update_item(
                database[collection_name], item_id, payload.model_dump())
        return _with_sync_status(updated, database)

    @child.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_route(item_id: str, database: Database = Depends(mongo_dependency)):
        if delete_handler is not None:
            delete_handler(database, item_id)
        else:
            delete_item(database[collection_name], item_id)
        return _delete_response(database)

    return child


competences_router = APIRouter(prefix="/competences", tags=["competences"])


@competences_router.get("", response_model=list[Competence])
def list_competences(statut: str | None = None,
                     database: Database = Depends(mongo_dependency)):
    _check_statut_filter("competences", statut)
    return list_items(database.competences)


@competences_router.post("", status_code=status.HTTP_201_CREATED,
                         response_model=Competence)
def create_competence(payload: CompetenceCreate,
                      database: Database = Depends(mongo_dependency)):
    validate_references(database, "competences", payload.model_dump())
    created = create_item(database.competences, payload.model_dump())
    return _with_sync_status(created, database)


@competences_router.get("/{item_id}", response_model=Competence)
def get_competence(item_id: str, database: Database = Depends(mongo_dependency)):
    return get_by_id(database.competences, item_id)


@competences_router.put("/{item_id}", response_model=Competence)
def put_competence(item_id: str, payload: CompetenceCreate,
                   database: Database = Depends(mongo_dependency)):
    validate_references(
        database, "competences", payload.model_dump(), current_id=item_id)
    updated = update_competence(database, item_id, payload.model_dump())
    return _with_sync_status(updated, database)


@competences_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_competence(item_id: str, database: Database = Depends(mongo_dependency)):
    delete_competence(database, item_id)
    return _delete_response(database)


router.include_router(competences_router)
router.include_router(_crud_routes(
    "/formations", "formations", FormationCreate, Formation,
    update_handler=update_formation, delete_handler=delete_formation))
router.include_router(_crud_routes(
    "/metiers", "metiers", MetierCreate, Metier,
    update_handler=update_metier, delete_handler=delete_metier))
router.include_router(_crud_routes("/etudiants", "etudiants", EtudiantCreate, Etudiant))
