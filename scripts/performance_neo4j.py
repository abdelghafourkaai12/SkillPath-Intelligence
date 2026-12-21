"""Analyse des performances Neo4j avant et après indexation (PROFILE).

Usage : python scripts/performance_neo4j.py
Requête mesurée : formations d'un niveau donné (propriété non indexée au
départ). On profile, on crée l'index, on re-profile, on compare les
db hits. L'index créé est conservé (il est utile au catalogue).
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


def profile(session) -> dict:
    result = session.run("PROFILE " + QUERY, level="Débutant")
    records = [dict(record) for record in result]
    summary = result.consume()
    plan = summary.profile
    return {"rows": len(records), "db_hits": plan.db_hits if plan else None}


def main() -> None:
    driver = get_driver()
    try:
        with driver.session() as session:
            before = profile(session)
            print(f"AVANT index : {before['rows']} lignes, {before['db_hits']} db hits")
            session.run(INDEX).consume()
            after = profile(session)
            print(f"APRÈS index : {after['rows']} lignes, {after['db_hits']} db hits")
            if before["db_hits"] and after["db_hits"] is not None:
                gain = before["db_hits"] - after["db_hits"]
                print(f"Gain : {gain} db hits en moins")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
