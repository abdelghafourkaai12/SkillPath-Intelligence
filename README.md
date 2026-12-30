<p align="center">
  <img src="docs/banner.svg" alt="SkillPath Intelligence" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-FastAPI-3776AB?logo=python&logoColor=white" alt="Python / FastAPI">
  <img src="https://img.shields.io/badge/React-TypeScript-20232A?logo=react&logoColor=61DAFB" alt="React / TypeScript">
  <img src="https://img.shields.io/badge/MongoDB-documents-47A248?logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Neo4j-graphe-4581C3?logo=neo4j&logoColor=white" alt="Neo4j">
</p>

# SkillPath Intelligence

Recommandation intelligente de parcours de formation : à partir des
compétences d'un étudiant et du métier qu'il vise, le système détecte ses
lacunes, recommande des formations qui respectent les prérequis, génère un
parcours ordonné et explique chaque recommandation par un chemin dans le
graphe. L'interface couvre aussi le CRUD complet : création,
lecture, modification et suppression des étudiants, formations et métiers.

Projet NoSQL (documents et graphes) : **MongoDB** stocke les données métier
riches et variables, **Neo4j** exploite les relations, les chemins et les
recommandations. La justification de chaque choix, comparée au modèle
relationnel, est dans
[`docs/justification_modeles.md`](docs/justification_modeles.md).


## Aperçu de l'interface

### Vue d'ensemble
412 apprenants actifs analysés, 32 formations, 10 métiers cibles.

![Vue d'ensemble](docs/screenshots/overview.png)

### Étudiants et intelligence
Profil, compétences, lacunes, recommandations expliquées et parcours.
Ajout, modification et suppression directement depuis l'interface.

![Étudiants](docs/screenshots/students.png)

### Parcours d'apprentissage
Exemple vérifié : Camille Martin, cible Data Scientist, 6 lacunes,
parcours de 5 formations en 110 h.

![Parcours](docs/screenshots/learning-paths.png)

### Graphe de connaissances
Tout ce qui est relié à un apprenant dans Neo4j : nœuds et relations.

![Graphe de connaissances](docs/screenshots/knowledge-graph.png)

**Formations et métiers** — même CRUD complet : bouton d'ajout,
modification et suppression avec confirmation sur chaque élément.

![Formations](docs/screenshots/formations.png)
![Métiers](docs/screenshots/careers.png)

## CRUD complet dans l'interface

Les trois catalogues se gèrent directement depuis l'interface, sans passer
par l'API :

| Opération | Étudiants | Formations | Métiers |
|---|---|---|---|
| **Créer** | Bouton d'ajout, formulaire complet | Bouton d'ajout, formulaire complet | Bouton d'ajout, formulaire complet |
| **Lire** | Liste, profil, lacunes et parcours | Catalogue complet | Liste des métiers cibles |
| **Modifier** | Même formulaire, prérempli | Même formulaire, prérempli | Même formulaire, prérempli |
| **Supprimer** | Confirmation qui nomme l'élément | Confirmation qui nomme l'élément | Confirmation qui nomme l'élément |

**Étudiants** — modification d'un profil réel, bouton d'ajout visible en arrière-plan.

![CRUD étudiants](docs/screenshots/crud-students.png)

**Formations** — modification d'une formation du catalogue, avec compétences et prérequis.

![CRUD formations](docs/screenshots/crud-formations.png)

**Métiers** — modification d'un métier cible et de ses compétences requises par niveau.

![CRUD métiers](docs/screenshots/crud-careers.png)

Les formulaires valident chaque champ et affichent les erreurs en français,
sous le champ concerné. Chaque modification est enregistrée dans MongoDB ;
les recommandations Neo4j se mettent à jour après relance de la
synchronisation (`python scripts/sync_neo4j.py`), et l'interface le
rappelle après la première modification.

## Comment la recommandation fonctionne

1. **Lacunes** : les niveaux exigés par le métier cible sont comparés aux
   niveaux de l'étudiant (requête Cypher, Neo4j fait foi).
2. **Candidates** : les formations qui enseignent une compétence manquante,
   hors formations déjà terminées.
3. **Prérequis** : tri topologique du graphe des prérequis, cycles détectés,
   formation fournisseur insérée quand le prérequis est une compétence.
4. **Parcours** : couverture gloutonne des lacunes restantes, formation la
   plus courte en cas d'égalité.
5. **Explication** : chaque recommandation est justifiée par le chemin
   étudiant → métier → compétence ← formation.

Quatre algorithmes de graphes sont implémentés et comparés, avec des
mesures réelles sur les 412 étudiants actifs, dans
[`docs/algorithmes.md`](docs/algorithmes.md) : tri topologique, couverture
gloutonne, centralité de degré des compétences, similarité de Jaccard entre
étudiants, plus un plus court chemin BFS dans les prérequis.

## Données

Jeu synthétique déterministe, livré en JSON dans [`data/`](data/) :

| Élément | Nombre |
|---|---:|
| Documents MongoDB (917 étudiants, 32 formations, 10 métiers, 41 compétences) | 1 000 |
| Nœuds Neo4j (412 étudiants actifs, 32 formations, 10 métiers, 41 compétences, 5 domaines) | 500 |
| Relations Neo4j (8 types) | 1 941 |

Les 505 étudiants archivés restent dans MongoDB sans être projetés dans le
graphe ; l'interface n'analyse que les 412 actifs. Validation et limites
dans [`docs/evaluation.md`](docs/evaluation.md).

## Conformité au cahier des charges

| Exigence | Réalisation |
|---|---|
| Justification des modèles | [`docs/justification_modeles.md`](docs/justification_modeles.md), comparaison par besoin |
| MongoDB : 4 collections, `$jsonSchema` | `etudiants`, `formations`, `metiers`, `competences`, validateurs stricts |
| Neo4j : 5 nœuds, 5 relations | 5 catégories, 8 types de relations |
| Volume : 1 000 documents, 500 nœuds, 1 500 relations | 1 000 / 500 / 1 941 |
| Intégrité | Index uniques MongoDB, contraintes et index Neo4j |
| Données JSON ou CSV | [`data/*.json`](data/), import rejouable |
| Synchronisation rejouable | `scripts/sync_neo4j.py`, `MERGE`, une transaction |
| 8 requêtes MongoDB, 3 agrégations | 9 requêtes, 4 agrégations (`$lookup`, `$unwind`, `$group`, `$facet`) |
| 10 requêtes Cypher documentées | 12 requêtes dans [`scripts/queries_cypher.cypher`](scripts/queries_cypher.cypher) |
| 2 algorithmes de graphes + comparaison | [`docs/algorithmes.md`](docs/algorithmes.md), mesures sur 412 étudiants |
| Performance avant / après index | Scripts `explain` et `PROFILE`, procédure dans [`docs/performance.md`](docs/performance.md) |
| Application Python, interface | FastAPI + React, CRUD complet dans l'interface, explorateur Streamlit |
| Évaluation et limites | [`docs/evaluation.md`](docs/evaluation.md) |

## Stack technique

- **Backend** : Python, FastAPI, PyMongo, driver Neo4j, Streamlit.
- **Frontend** : React, TypeScript, Vite, Three.js, GSAP, Framer Motion, Axios.
- **Bases** : MongoDB 7, Neo4j 5 (Docker Compose).

```
React / Streamlit ──> FastAPI ──> MongoDB (source de vérité)
                          │
                          └────> Neo4j (projection graphe, synchronisée)
```

## Installation et exécution

Prérequis : Python 3, Node.js et Docker.

```bash
git clone https://github.com/abdelghafourkaai12/SkillPath-Intelligence.git
cd SkillPath-Intelligence
cp .env.example .env          # Windows PowerShell : Copy-Item .env.example .env
# puis définir NEO4J_PASSWORD dans .env
docker compose up -d          # MongoDB + Neo4j

python -m venv .venv
source .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt

python scripts/seed.py        # ou : python scripts/import_data.py (JSON)
python scripts/sync_neo4j.py  # projection MongoDB -> Neo4j
uvicorn app.main:app --reload
```

API et documentation Swagger : http://localhost:8000/docs

Dans un second terminal :

```bash
cd frontend
npm install
npm run dev
```

Interface : http://localhost:5173 — explorateur de données optionnel :
`streamlit run streamlit_app.py`.

Après une création, modification ou suppression dans l'interface, la donnée
est enregistrée dans MongoDB. Les recommandations lisent Neo4j : relancer
`python scripts/sync_neo4j.py` pour les mettre à jour. L'interface affiche
ce rappel après chaque modification.

## API

| Méthode | Endpoint | Description |
|---|---|---|
| GET, POST | `/etudiants`, `/formations`, `/metiers` | Liste et création (`/etudiants?statut=actif` pour les actifs) |
| GET, PUT, DELETE | `/{ressource}/{id}` | Lecture, mise à jour, suppression |
| GET | `/etudiants/{id}/lacunes` | Lacunes de compétences |
| GET | `/etudiants/{id}/recommandations` | Formations recommandées et explications |
| GET | `/etudiants/{id}/parcours` | Parcours d'apprentissage ordonné |
| GET | `/graph/etudiants/{id}` | Graphe de l'étudiant |

## Requêtes, algorithmes et performance

```bash
python scripts/queries_mongodb.py       # 9 requêtes MongoDB documentées
python scripts/queries_neo4j.py         # 12 requêtes Cypher documentées
python scripts/performance_mongodb.py   # explain avant / après index
python scripts/performance_neo4j.py     # PROFILE avant / après index
python scripts/export_data.py           # régénère data/*.json
```

## Tests

```bash
pytest
```

13 tests : planification et prérequis, synchronisation, centralité,
similarité, plus court chemin et couverture des lacunes.

## Structure du projet

```
app/          API FastAPI : routers, services, modèles, requêtes Cypher
frontend/     Interface React + TypeScript
data/         Jeux de données JSON (4 collections)
scripts/      Seed, import/export, synchronisation, requêtes, performance
docs/         Justification, algorithmes, évaluation, performance, captures
tests/        Tests automatisés
streamlit_app.py  Explorateur de données optionnel
```

## Limites

Niveau de sortie des formations non modélisé, synchronisation manuelle
(MongoDB source de vérité), données synthétiques, API sans authentification
pensée pour la démonstration locale. Détail dans
[`docs/evaluation.md`](docs/evaluation.md).

## Auteurs

- **Abdelghafour Kaaious** — propriétaire du dépôt :
  [github.com/abdelghafourkaai12](https://github.com/abdelghafourkaai12) ·
  [LinkedIn](https://www.linkedin.com/in/abdelghafour-kaaious-302982372/)
- **Achraf Fahmi** — collaborateur :
  [github.com/achraffahmi26-rgb](https://github.com/achraffahmi26-rgb)
