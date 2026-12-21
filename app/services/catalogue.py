from bson import ObjectId
from fastapi import HTTPException
from pymongo.collection import Collection


def serialize(document: dict | None) -> dict | None:
    if document is None:
        return None
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


def get_by_id(collection: Collection, item_id: str) -> dict:
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    document = collection.find_one({"_id": ObjectId(item_id)})
    if document is None:
        raise HTTPException(status_code=404, detail="Ressource introuvable")
    return serialize(document)


def list_items(collection: Collection, statut: str | None = None) -> list[dict]:
    query = {"statut": statut} if statut else {}
    return [serialize(document) for document in collection.find(query).sort("_id", 1)]


def create_item(collection: Collection, payload: dict) -> dict:
    try:
        result = collection.insert_one(payload)
    except Exception as exc:
        if getattr(exc, "code", None) == 11000:
            raise HTTPException(status_code=409, detail="Code ou adresse déjà utilisé") from exc
        raise
    return get_by_id(collection, str(result.inserted_id))


def update_item(collection: Collection, item_id: str, payload: dict) -> dict:
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    result = collection.update_one({"_id": ObjectId(item_id)}, {"$set": payload})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Ressource introuvable")
    return get_by_id(collection, item_id)


def delete_item(collection: Collection, item_id: str) -> None:
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    result = collection.delete_one({"_id": ObjectId(item_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Ressource introuvable")
