from contextlib import contextmanager

from bson import ObjectId
from fastapi import HTTPException
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError, WriteError

from app.models.catalogue import (
    EMAIL_PATTERN, FORMATION_LEVELS, STUDENT_STATUTS,
)


def serialize(document: dict | None) -> dict | None:
    if document is None:
        return None
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    # `statut` est la source de vérité : l'affichage de `graph_enabled`
    # suit toujours, même pour un ancien document contradictoire.
    if result.get("statut") in STUDENT_STATUTS:
        result["graph_enabled"] = result["statut"] == "actif"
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


def _duplicate_detail(exc: Exception) -> str:
    details = getattr(exc, "details", None) or {}
    key_pattern = details.get("keyPattern") or {}
    key_value = details.get("keyValue") or {}
    if key_pattern:
        field = next(iter(key_pattern))
        value = key_value.get(field)
        labels = {
            "code": "Ce code est déjà utilisé",
            "email": "Cette adresse e-mail est déjà utilisée",
            "name": "Ce nom est déjà utilisé",
        }
        label = labels.get(field, f"Valeur déjà utilisée pour « {field} »")
        return f"{label} : « {value} »." if value is not None else f"{label}."
    return "Code ou adresse déjà utilisé."


@contextmanager
def translate_mongo_write_errors():
    """Traduit les refus MongoDB en réponses HTTP explicites.

    Avant : un PUT avec un code/e-mail déjà pris (DuplicateKeyError,
    11000) ou un champ trop court refusé par le $jsonSchema
    (WriteError 121) remontait en 500 sans message. Maintenant :
    doublon -> 409, validation MongoDB -> 422.
    """
    try:
        yield
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=409, detail=_duplicate_detail(exc)) from exc
    except WriteError as exc:
        if getattr(exc, "code", None) == 121:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Données refusées par la validation MongoDB "
                    "($jsonSchema) : vérifiez les champs obligatoires, "
                    "les longueurs minimales et les valeurs autorisées. "
                    f"Détail MongoDB : {exc}")) from exc
        if getattr(exc, "code", None) == 11000:
            raise HTTPException(
                status_code=409, detail=_duplicate_detail(exc)) from exc
        raise
    except Exception as exc:
        # Filet pour les doubles de test / autres pilotes : même
        # traduction sur le code d'erreur brut.
        if getattr(exc, "code", None) == 11000:
            raise HTTPException(
                status_code=409, detail=_duplicate_detail(exc)) from exc
        if getattr(exc, "code", None) == 121:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Données refusées par la validation MongoDB "
                    f"($jsonSchema). Détail MongoDB : {exc}")) from exc
        raise


def _normalized_payload(payload: dict) -> dict:
    """`statut` décide seul de `graph_enabled` à chaque écriture."""
    payload = dict(payload)
    if "statut" in payload:
        payload["graph_enabled"] = payload["statut"] == "actif"
    return payload


def create_item(collection: Collection, payload: dict) -> dict:
    payload = _normalized_payload(payload)
    with translate_mongo_write_errors():
        result = collection.insert_one(payload)
    return get_by_id(collection, str(result.inserted_id))


def update_item(collection: Collection, item_id: str, payload: dict) -> dict:
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    payload = _normalized_payload(payload)
    with translate_mongo_write_errors():
        result = collection.update_one(
            {"_id": ObjectId(item_id)}, {"$set": payload})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Ressource introuvable")
    return get_by_id(collection, item_id)


def delete_item(collection: Collection, item_id: str) -> None:
    if not ObjectId.is_valid(item_id):
        raise HTTPException(status_code=400, detail="Identifiant invalide")
    result = collection.delete_one({"_id": ObjectId(item_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Ressource introuvable")


def competence_usage(database, name: str) -> dict:
    """Où la compétence est référencée par son nom dans les autres collections."""
    return {
        "etudiants": database.etudiants.count_documents(
            {"current_skills.name": name}),
        "formations": database.formations.count_documents(
            {"skills_taught": name}),
        "metiers": database.metiers.count_documents(
            {"required_skills.name": name}),
        # Un prérequis peut être un nom de compétence (ex. PY201 exige
        # Python) : sans ce compte, renommer la compétence laissait un
        # prérequis orphelin et la synchronisation recréait un nœud.
        "prerequis": database.formations.count_documents(
            {"prerequisites": name}),
    }


def update_competence(database, item_id: str, payload: dict) -> dict:
    current = get_by_id(database.competences, item_id)
    old_name, new_name = current["name"], payload["name"]
    if new_name != old_name:
        clash = database.competences.find_one({"name": new_name})
        if clash is not None:
            raise HTTPException(
                status_code=409, detail="Une compétence porte déjà ce nom.")
    updated = update_item(database.competences, item_id, payload)
    if new_name != old_name:
        # Les références sont par nom : propager le renommage pour ne
        # casser ni profils, ni catalogue, ni métiers.
        with translate_mongo_write_errors():
            database.etudiants.update_many(
                {"current_skills.name": old_name},
                {"$set": {"current_skills.$[s].name": new_name}},
                array_filters=[{"s.name": old_name}])
            database.formations.update_many(
                {"skills_taught": old_name},
                {"$set": {"skills_taught.$[s]": new_name}},
                array_filters=[{"s": old_name}])
            database.metiers.update_many(
                {"required_skills.name": old_name},
                {"$set": {"required_skills.$[s].name": new_name}},
                array_filters=[{"s.name": old_name}])
            database.formations.update_many(
                {"prerequisites": old_name},
                {"$set": {"prerequisites.$[s]": new_name}},
                array_filters=[{"s": old_name}])
    return updated


def formation_usage(database, code: str, item_id: str) -> dict:
    """Où le code de formation est référencé dans les autres documents."""
    return {
        "etudiants": database.etudiants.count_documents(
            {"completed_formations": code}),
        # Un prérequis peut être un code de formation. La formation
        # elle-même est exclue : une auto-référence ne doit pas bloquer
        # sa propre suppression.
        "prerequis": database.formations.count_documents(
            {"prerequisites": code, "_id": {"$ne": ObjectId(item_id)}}),
    }


def update_formation(database, item_id: str, payload: dict) -> dict:
    current = get_by_id(database.formations, item_id)
    old_code, new_code = current["code"], payload["code"]
    if new_code != old_code:
        clash = database.formations.find_one({"code": new_code})
        if clash is not None:
            raise HTTPException(
                status_code=409, detail="Une formation porte déjà ce code.")
    updated = update_item(database.formations, item_id, payload)
    if new_code != old_code:
        # Les références sont par code : propager le renommage pour ne
        # casser ni formations terminées ni prérequis.
        with translate_mongo_write_errors():
            database.etudiants.update_many(
                {"completed_formations": old_code},
                {"$set": {"completed_formations.$[s]": new_code}},
                array_filters=[{"s": old_code}])
            database.formations.update_many(
                {"prerequisites": old_code},
                {"$set": {"prerequisites.$[s]": new_code}},
                array_filters=[{"s": old_code}])
    return updated


def delete_formation(database, item_id: str) -> None:
    current = get_by_id(database.formations, item_id)
    usage = formation_usage(database, current["code"], item_id)
    if any(usage.values()):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Formation « {current['code']} » encore utilisée "
                f"({usage['etudiants']} étudiants l'ont terminée, "
                f"{usage['prerequis']} formations la requièrent en "
                "prérequis) : suppression refusée pour ne pas casser "
                "les données liées."))
    delete_item(database.formations, item_id)


def metier_usage(database, code: str) -> dict:
    """Où le code de métier est référencé dans les autres documents."""
    return {
        "etudiants": database.etudiants.count_documents(
            {"target_metier": code}),
    }


def update_metier(database, item_id: str, payload: dict) -> dict:
    current = get_by_id(database.metiers, item_id)
    old_code, new_code = current["code"], payload["code"]
    if new_code != old_code:
        clash = database.metiers.find_one({"code": new_code})
        if clash is not None:
            raise HTTPException(
                status_code=409, detail="Un métier porte déjà ce code.")
    updated = update_item(database.metiers, item_id, payload)
    if new_code != old_code:
        # Les références sont par code : propager le renommage aux
        # étudiants qui visent ce métier.
        with translate_mongo_write_errors():
            database.etudiants.update_many(
                {"target_metier": old_code},
                {"$set": {"target_metier": new_code}})
    return updated


def delete_metier(database, item_id: str) -> None:
    current = get_by_id(database.metiers, item_id)
    usage = metier_usage(database, current["code"])
    if any(usage.values()):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Métier « {current['code']} » encore utilisé "
                f"({usage['etudiants']} étudiants le visent) : "
                "suppression refusée pour ne pas casser les données "
                "liées."))
    delete_item(database.metiers, item_id)


def delete_competence(database, item_id: str) -> None:
    current = get_by_id(database.competences, item_id)
    usage = competence_usage(database, current["name"])
    if any(usage.values()):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Compétence « {current['name']} » encore utilisée "
                f"({usage['etudiants']} étudiants, {usage['formations']} "
                f"formations, {usage['metiers']} métiers, "
                f"{usage['prerequis']} prérequis) : suppression "
                "refusée pour ne pas casser les données liées."))
    delete_item(database.competences, item_id)


def _unknown(values, known):
    return sorted({value for value in values if value not in known})


def _duplicates(values) -> list:
    seen, duplicates = set(), []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


def _check_list(values, label: str, problems: list, min_length: int = 1):
    """Doublons et entrées vides/trop courtes dans une liste, en 422."""
    values = list(values or [])
    duplicates = _duplicates(values)
    if duplicates:
        problems.append(
            f"{label} en double : {', '.join(map(str, duplicates))}. "
            "Chaque élément ne doit apparaître qu'une fois.")
    bad = [value for value in values
           if not isinstance(value, str)
           or len(value.strip()) < min_length]
    if bad:
        problems.append(
            f"{label} : entrées vides ou trop courtes "
            f"({', '.join(repr(value) for value in bad)}).")
    return values


def _check_short_text(payload: dict, field: str, label: str,
                      problems: list, min_length: int = 2):
    if field not in payload:
        return
    value = payload.get(field)
    if not isinstance(value, str) or len(value.strip()) < min_length:
        problems.append(
            f"{label} trop court : « {value} » "
            f"(minimum {min_length} caractères).")


def _prerequisite_cycle(database, payload: dict,
                        current_id: str | None) -> list[str] | None:
    """Cycle de prérequis formations si on applique ce payload, sinon None.

    Le graphe testé est celui d'après écriture : en renommage, l'ancien
    code est remplacé par le nouveau partout (propagation comprise),
    donc un cycle créé par le renommage est aussi détecté.
    """
    formations = list(database.formations.find(
        {}, {"code": 1, "prerequisites": 1}))
    codes = {doc["code"] for doc in formations}
    old_code = None
    if current_id is not None and ObjectId.is_valid(current_id):
        current = database.formations.find_one({"_id": ObjectId(current_id)})
        if current is not None:
            old_code = current["code"]
    new_code = payload.get("code")

    graph: dict[str, list[str]] = {}
    for doc in formations:
        code = doc["code"]
        if old_code is not None and code == old_code:
            continue  # remplacée par le payload ci-dessous
        graph[code] = [
            new_code if (old_code is not None and item == old_code) else item
            for item in doc.get("prerequisites", [])
            if item in codes or item == old_code
        ]
    graph[new_code] = [
        item for item in payload.get("prerequisites", [])
        if item in codes or item == new_code or item == old_code
    ]
    # Un prérequis égal à l'ancien code devient le nouveau après
    # propagation : c'est une auto-référence.
    graph[new_code] = [
        new_code if item == old_code else item
        for item in graph[new_code]
    ]

    # DFS depuis la formation écrite : un cycle qui ne la concerne pas
    # (ancien cycle déjà en base) ne doit pas bloquer cette écriture.
    path: list[str] = []
    on_path: set[str] = set()
    done: set[str] = set()

    def visit(code: str) -> list[str] | None:
        if code in on_path:
            return path[path.index(code):] + [code]
        if code in done:
            return None
        path.append(code)
        on_path.add(code)
        for prerequisite in graph.get(code, []):
            cycle = visit(prerequisite)
            if cycle is not None:
                return cycle
        path.pop()
        on_path.discard(code)
        done.add(code)
        return None

    return visit(new_code)


def validate_references(database, collection_name: str, payload: dict,
                        current_id: str | None = None) -> None:
    """Refuse les références hors catalogue avec un message explicite.

    Sans ce contrôle, un code inventé (FORM001) ou une compétence mal
    orthographiée entrait en base, bloquait la synchronisation Neo4j et
    faisait afficher 0 lacune / 0 recommandation, ce qui est trompeur.

    Contrôle aussi, en défense derrière les modèles Pydantic : doublons
    dans les listes, entrées vides, champs trop courts, e-mail sans
    format, statut/niveau libres, métier sans exigence, prérequis
    auto-référent et cycles de prérequis. Tout refus est un 422.
    """
    skills = {doc["name"] for doc in database.competences.find({}, {"name": 1})}
    codes = {doc["code"] for doc in database.formations.find({}, {"code": 1})}
    problems = []
    if collection_name == "etudiants":
        _check_short_text(payload, "name", "Nom", problems)
        _check_short_text(payload, "target_metier", "Métier cible", problems)
        email = payload.get("email")
        if email is not None and (
                not isinstance(email, str)
                or not EMAIL_PATTERN.match(email.strip())):
            problems.append(
                f"Adresse e-mail invalide : « {email} ». "
                "Format attendu : nom@exemple.fr.")
        statut = payload.get("statut")
        if statut is not None and statut not in STUDENT_STATUTS:
            problems.append(
                f"Statut invalide : « {statut} ». "
                "Valeurs acceptées : actif, archive.")
        skill_names = _check_list(
            [s.get("name") for s in payload.get("current_skills", [])],
            "Compétences actuelles", problems)
        bad = _unknown(
            [name for name in skill_names if isinstance(name, str)], skills)
        if bad:
            problems.append(
                "Compétences hors catalogue : " + ", ".join(bad)
                + ". Choisissez des compétences du catalogue (page Skills).")
        completed = _check_list(
            payload.get("completed_formations", []),
            "Formations terminées", problems, min_length=2)
        bad = _unknown(
            [code for code in completed if isinstance(code, str)], codes)
        if bad:
            problems.append(
                "Formations terminées inconnues : " + ", ".join(bad)
                + ". Utilisez les codes du catalogue (ex. PY101, SQL101).")
        jobs = {doc["code"] for doc in database.metiers.find({}, {"code": 1})}
        target = payload.get("target_metier")
        if isinstance(target, str) and len(target.strip()) >= 2 \
                and target not in jobs:
            problems.append(f"Métier cible inconnu : {target}.")
    elif collection_name == "formations":
        _check_short_text(payload, "code", "Code", problems)
        _check_short_text(payload, "title", "Titre", problems)
        level = payload.get("level")
        if level is not None and level not in FORMATION_LEVELS:
            problems.append(
                f"Niveau de formation invalide : « {level} ». "
                "Valeurs acceptées : " + ", ".join(FORMATION_LEVELS) + ".")
        taught = _check_list(
            payload.get("skills_taught", []),
            "Compétences enseignées", problems)
        if not taught:
            problems.append(
                "Compétences enseignées : au moins une compétence "
                "est requise.")
        bad = _unknown(
            [name for name in taught if isinstance(name, str)], skills)
        if bad:
            problems.append("Compétences enseignées hors catalogue : " + ", ".join(bad) + ".")
        prerequisites = _check_list(
            payload.get("prerequisites", []), "Prérequis", problems)
        _check_list(payload.get("tags", []), "Étiquettes", problems)
        code = payload.get("code")
        if code is not None and code in prerequisites:
            problems.append(
                f"Prérequis invalide : la formation « {code} » ne peut "
                "pas être son propre prérequis.")
        bad = _unknown(
            [item for item in prerequisites
             if isinstance(item, str) and item != code],
            codes | skills)
        if bad:
            problems.append(
                "Prérequis inconnus : " + ", ".join(bad)
                + ". Un prérequis est un code de formation ou une compétence du catalogue.")
        if not problems and isinstance(code, str):
            cycle = _prerequisite_cycle(database, payload, current_id)
            if cycle is not None:
                problems.append(
                    "Cycle de prérequis détecté : "
                    + " → ".join(cycle)
                    + ". Une formation ne peut pas dépendre d'elle-même, "
                    "même indirectement.")
    elif collection_name == "metiers":
        _check_short_text(payload, "code", "Code", problems)
        _check_short_text(payload, "title", "Titre", problems)
        required = payload.get("required_skills", [])
        if not required:
            problems.append(
                "Compétences requises : au moins une compétence "
                "est requise pour un métier.")
        required_names = _check_list(
            [s.get("name") for s in required],
            "Compétences requises", problems)
        bad = _unknown(
            [name for name in required_names if isinstance(name, str)],
            skills)
        if bad:
            problems.append("Compétences requises hors catalogue : " + ", ".join(bad) + ".")
    elif collection_name == "competences":
        _check_short_text(payload, "name", "Nom", problems, min_length=1)
    if problems:
        raise HTTPException(status_code=422, detail=" ".join(problems))
