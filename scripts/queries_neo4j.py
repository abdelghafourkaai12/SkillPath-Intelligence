"""Exécute les 12 requêtes de scripts/queries_cypher.cypher sur Neo4j.

Usage : python scripts/queries_neo4j.py
Prérequis : docker compose up -d, seed, puis sync (voir README).
"""

import re
import sys
from pathlib import Path
from pprint import pprint

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.db.neo4j import get_driver


def load_queries() -> list[tuple[str, str]]:
    text = (ROOT_DIR / "scripts" / "queries_cypher.cypher").read_text(encoding="utf-8")
    queries = []
    title = ""
    for block in text.split(";"):
        lines = [line for line in block.splitlines() if not line.strip().startswith("//")]
        statement = "\n".join(lines).strip()
        match = re.search(r"// (Q\d+ — [^\n]+)", block)
        if match:
            title = match.group(1)
        if statement:
            queries.append((title, statement))
    return queries


def main() -> None:
    driver = get_driver()
    try:
        with driver.session() as session:
            student = session.run(
                "MATCH (s:Etudiant) RETURN s.id AS id ORDER BY s.name LIMIT 1"
            ).single()
            params = {
                "student_id": student["id"] if student else "",
                "formation_code": "DL401",
                "skill_name": "Python",
            }
            for title, statement in load_queries():
                print("\n" + "=" * 80)
                print(title)
                print("=" * 80)
                records = [dict(record) for record in session.run(statement, **params)]
                for record in records[:10]:
                    pprint(record, sort_dicts=False)
                print(f"({len(records)} résultat(s))")
    finally:
        driver.close()


if __name__ == "__main__":
    main()
