"""Analyse des performances Neo4j avant et après indexation (PROFILE).

Usage : python scripts/performance_neo4j.py
Requête mesurée : formations d'un niveau donné. Le script supprime
d'abord l'index mesuré pour obtenir un vrai « avant », profile, recrée
l'index, attend sa mise en ligne, re-profile et compare les db hits.
L'index est conservé à la fin (il est utile au catalogue), même en cas
d'erreur pendant les mesures : aucune donnée n'est supprimée.
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.db.neo4j import get_driver

QUERY = """
MATCH (formation:Formation)
WHERE formation.level = $level
RETURN formation.code AS code, formation.title AS titre
ORDER BY code
"""

INDEX = (
    "CREATE INDEX formation_niveau IF NOT EXISTS "
    "FOR (f:Formation) ON (f.level)"
)

DROP_INDEX = "DROP INDEX formation_niveau IF EXISTS"


def total_db_hits(plan) -> int | None:
    """Somme récursive des db hits du plan PROFILE.

    Selon la version du driver, le plan est un objet (attributs
    ``db_hits`` / ``children``) ou un dictionnaire (clés ``dbHits`` /
    ``children``). Les deux formes sont acceptées.
    """
    if plan is None:
        return None
    if isinstance(plan, dict):
        hits = plan.get("dbHits", 0) or 0
        children = plan.get("children") or []
    else:
        hits = getattr(plan, "db_hits", 0) or 0
        children = getattr(plan, "children", None) or []
    return hits + sum(total_db_hits(child) or 0 for child in children)


def profile(session) -> dict:
    result = session.run("PROFILE " + QUERY, level="Débutant")
    records = [dict(record) for record in result]
    summary = result.consume()
    return {"rows": len(records), "db_hits": total_db_hits(summary.profile)}


def creer_index(session) -> None:
    """Créer l'index mesuré et attendre sa mise en ligne."""
    session.run(INDEX).consume()
    # L'index se construit en arrière-plan : attendre qu'il soit
    # en ligne, sinon le PROFILE suivant mesure encore sans index.
    session.run("CALL db.awaitIndexes(30)").consume()


def main() -> None:
    driver = get_driver()
    index_a_restaurer = False
    index_restaure = False
    try:
        with driver.session() as session:
            # Vrai « avant » : supprimer d'abord l'index mesuré s'il
            # existe déjà (par exemple après un lancement précédent).
            # Le drapeau est levé avant la suppression : si une mesure
            # échoue ensuite, le finally recrée l'index.
            index_a_restaurer = True
            session.run(DROP_INDEX).consume()
            print("Index formation_niveau supprimé avant la mesure « avant ».")
            before = profile(session)
            print(f"AVANT index : {before['rows']} lignes, {before['db_hits']} db hits")
            creer_index(session)
            index_restaure = True
            print("Index formation_niveau recréé et en ligne.")
            after = profile(session)
            print(f"APRÈS index : {after['rows']} lignes, {after['db_hits']} db hits")
            if before["db_hits"] and after["db_hits"] is not None:
                gain = before["db_hits"] - after["db_hits"]
                print(f"Gain : {gain} db hits en moins")
    finally:
        # Ne jamais laisser la base sans l'index mesuré, même si une
        # mesure a échoué après sa suppression.
        if index_a_restaurer and not index_restaure:
            try:
                with driver.session() as session:
                    creer_index(session)
                print("Index formation_niveau restauré après l'erreur.")
            except Exception as restore_error:
                print(
                    "ATTENTION : index non restauré :",
                    type(restore_error).__name__, "-", restore_error,
                )
        driver.close()


if __name__ == "__main__":
    main()
