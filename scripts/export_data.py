"""Exporte les jeux de données synthétiques en JSON dans data/.

Les fichiers produits sont exactement les documents insérés par seed.py
(4 collections, 1 000 documents). Ils servent de livrable « jeux de
données » et d'entrée au script d'import JSON.
"""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from scripts.seed import build_competences, build_formations, build_metiers, build_students

DATA_DIR = ROOT_DIR / "data"


def export() -> dict[str, int]:
    DATA_DIR.mkdir(exist_ok=True)
    datasets = {
        "competences": build_competences(),
        "formations": build_formations(),
        "metiers": build_metiers(),
        "etudiants": build_students(),
    }
    counts = {}
    for name, documents in datasets.items():
        path = DATA_DIR / f"{name}.json"
        path.write_text(
            json.dumps(documents, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        counts[name] = len(documents)
    counts["total"] = sum(counts.values())
    return counts


if __name__ == "__main__":
    print(export())
