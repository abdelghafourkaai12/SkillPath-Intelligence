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
lecture, modification et suppression des quatre modules : étudiants,
formations, compétences et métiers.

Projet NoSQL (documents et graphes) : **MongoDB** stocke les données métier
riches et variables, **Neo4j** exploite les relations, les chemins et les
recommandations. La justification de chaque choix, comparée au modèle
relationnel, est dans
[`docs/justification_modeles.md`](docs/justification_modeles.md).


## Aperçu de l'interface

### Vue d'ensemble
918 étudiants au total, dont 413 actifs analysés, 32 formations,
41 compétences et 10 métiers cibles.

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

**Formations, compétences et métiers** — même CRUD complet : bouton
d'ajout, modification et suppression avec confirmation sur chaque élément
(voir la section CRUD ci-dessous pour les quatre captures).

![Formations](docs/screenshots/formations.png)
![Métiers](docs/screenshots/careers.png)

## CRUD complet dans l'interface

Les quatre modules se gèrent directement depuis l'interface, sans passer
par l'API :

| Opération | Étudiants | Formations | Métiers | Compétences |
|---|---|---|---|---|
| **Créer** | Bouton d'ajout, formulaire complet | Bouton d'ajout, formulaire complet | Bouton d'ajout, formulaire complet | Bouton d'ajout, formulaire complet |
| **Lire** | Liste, profil, lacunes et parcours | Catalogue complet | Liste des métiers cibles | Catalogue des 41 compétences par domaine |
| **Modifier** | Même formulaire, prérempli | Même formulaire, prérempli ; un renommage de code se propage aux formations terminées et aux prérequis | Même formulaire, prérempli ; un renommage de code se propage au métier visé des étudiants | Même formulaire, prérempli ; un renommage se propage aux étudiants, formations et métiers |
| **Supprimer** | Confirmation qui nomme l'élément | Confirmation qui nomme l'élément ; refusée avec le détail des usages si encore référencée (formations terminées, prérequis) | Confirmation qui nomme l'élément ; refusée avec le détail des usages si des étudiants visent encore ce métier | Refusée avec le détail des usages si la compétence est encore référencée |

**Étudiants** — modification d'un profil réel, bouton d'ajout visible en arrière-plan.

![CRUD étudiants](docs/screenshots/crud-students.png)

**Formations** — modification d'une formation du catalogue, avec compétences et prérequis.

![CRUD formations](docs/screenshots/crud-formations.png)

**Métiers** — modification d'un métier cible et de ses compétences requises par niveau.

![CRUD métiers](docs/screenshots/crud-careers.png)

**Compétences** — catalogue des 41 compétences réelles, par domaine, avec
le même CRUD complet. Une compétence encore utilisée par des étudiants, des
formations ou des métiers ne peut pas être supprimée : l'interface affiche
le nombre d'usages au lieu de casser les données liées.

![CRUD compétences](docs/screenshots/crud-competences.png)

Les formulaires valident chaque champ et affichent les erreurs en français,
sous le champ concerné. Chaque création, modification ou suppression
réussie est enregistrée dans MongoDB, puis la synchronisation Neo4j est
relancée automatiquement par l'API : les relations gérées sont fusionnées
(`MERGE`) et réconciliées, c'est-à-dire que les relations devenues
obsolètes (par exemple une compétence retirée d'un profil) sont supprimées
du graphe. Le script `python scripts/sync_neo4j.py` reste le filet de
sécurité manuel : projection initiale après le seed, ou rattrapage si
Neo4j était injoignable au moment d'une écriture.

## Comment la recommandation fonctionne

1. **Lacunes** : les niveaux exigés par le métier cible sont comparés aux
   niveaux de l'étudiant, calculés depuis MongoDB (source de vérité des
   profils) ; Neo4j sert aux chemins d'explication quand le graphe est à
   jour. La requête Cypher Q1 de `scripts/queries_cypher.cypher` montre
   l'équivalent graphe, mais ce n'est pas elle que l'API exécute.
2. **Candidates** : les formations qui enseignent une compétence manquante,
   hors formations déjà terminées.
3. **Prérequis** : tri topologique du graphe des prérequis, cycles détectés,
   formation fournisseur insérée quand le prérequis est une compétence.
4. **Parcours** : couverture gloutonne des lacunes restantes, formation la
   plus courte en cas d'égalité.
5. **Explication** : chaque recommandation est justifiée par le chemin
   étudiant → métier → compétence ← formation.

Quatre algorithmes de graphes sont implémentés et comparés, avec des
mesures réelles sur les 412 étudiants actifs du jeu de seed livré, dans
[`docs/algorithmes.md`](docs/algorithmes.md) : tri topologique, couverture
gloutonne, centralité de degré des compétences, similarité de Jaccard entre
étudiants, plus un plus court chemin BFS dans les prérequis. L'interface,
elle, analyse les 413 étudiants actifs de la base vivante (voir
« Données »).

## Données

Jeu synthétique déterministe, livré en JSON dans [`data/`](data/).
Deux bases de chiffres coexistent et ne doivent pas être confondues :

- **Base vivante** (base de démonstration actuelle, audit du
  30 décembre 2026) : 918 étudiants dont 413 actifs, 1 001 documents,
  501 nœuds, 1 950 relations. C'est elle que montrent l'interface, les
  captures et les mesures de performance ci-dessous.
- **Jeu de seed livré** (`scripts/seed.py` et `data/*.json`) :
  917 étudiants dont 412 actifs, 1 000 documents, 500 nœuds,
  1 941 relations. L'écart avec la base vivante est un profil étudiant
  actif ajouté localement après le seed ; relancer le seed ramène aux
  chiffres du seed.

| Élément (base vivante) | Nombre |
|---|---:|
| Documents MongoDB (918 étudiants, 32 formations, 10 métiers, 41 compétences) | 1 001 |
| Nœuds Neo4j (413 étudiants actifs, 32 formations, 10 métiers, 41 compétences, 5 domaines) | 501 |
| Relations Neo4j (8 types) | 1 950 |

Sur les 918 étudiants au total, 413 sont actifs et 505 sont archivés.
Les archivés restent dans MongoDB sans être projetés dans le graphe ;
l'interface n'analyse que les 413 actifs. Validation et limites
dans [`docs/evaluation.md`](docs/evaluation.md).

## Conformité au cahier des charges

| Exigence | Réalisation |
|---|---|
| Justification des modèles | [`docs/justification_modeles.md`](docs/justification_modeles.md), comparaison par besoin |
| MongoDB : 4 collections, `$jsonSchema` | `etudiants`, `formations`, `metiers`, `competences`, validateurs stricts |
| Neo4j : 5 nœuds, 5 relations | 5 catégories, 8 types de relations |
| Volume : 1 000 documents, 500 nœuds, 1 500 relations | Base vivante : 1 001 / 501 / 1 950 ; seed livré : 1 000 / 500 / 1 941 |
| Intégrité | Index uniques MongoDB, contraintes et index Neo4j |
| Données JSON ou CSV | [`data/*.json`](data/), import rejouable |
| Synchronisation rejouable | Automatique après chaque écriture CRUD réussie, `MERGE` et réconciliation des relations obsolètes, une transaction ; `scripts/sync_neo4j.py` en rattrapage manuel |
| 8 requêtes MongoDB, 3 agrégations | 9 requêtes, 4 agrégations (`$lookup`, `$unwind`, `$group`, `$facet`) |
| 10 requêtes Cypher documentées | 12 requêtes dans [`scripts/queries_cypher.cypher`](scripts/queries_cypher.cypher) |
| 2 algorithmes de graphes + comparaison | [`docs/algorithmes.md`](docs/algorithmes.md), mesures sur les 412 étudiants actifs du seed |
| Performance avant / après index | Mesurée : MongoDB 918 → 39 documents examinés (−95,75 %), Neo4j 79 → 22 db hits ; détail dans [`docs/performance.md`](docs/performance.md) |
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
est enregistrée dans MongoDB et l'API relance automatiquement la
synchronisation Neo4j (fusion `MERGE` et réconciliation des relations
obsolètes). Si Neo4j était injoignable pendant l'écriture, relancer
`python scripts/sync_neo4j.py` pour rattraper la projection.

## API

| Méthode | Endpoint | Description |
|---|---|---|
| GET, POST | `/etudiants`, `/formations`, `/metiers`, `/competences` | Liste et création des quatre modules (`/etudiants?statut=actif` pour les actifs) |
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

Performances mesurées le 30 décembre 2026 (Docker, données du projet),
avant puis après création de l'index, chaque script supprimant d'abord
l'index concerné pour mesurer un vrai « avant » puis le recréant :

| Base | Requête mesurée | Avant index | Après index |
|---|---|---|---|
| MongoDB | Étudiants avec Python au niveau 3 ou plus | 918 documents examinés | 39 documents examinés (−95,75 %) |
| Neo4j | Formations de niveau débutant | 79 db hits | 22 db hits |

Détail et procédure : [`docs/performance.md`](docs/performance.md).

## Tests

```bash
pytest
```

<!-- Nombre de tests à mettre à jour à chaque ajout dans tests/ :
     dernier comptage le 30 décembre 2026. -->
95 tests au 31 décembre 2026 : planification et prérequis,
synchronisation et réconciliation, centralité, similarité, plus court
chemin, couverture des lacunes, CRUD des compétences, des formations et
des métiers (suppression refusée si l'élément est encore référencé,
suppression libre sinon, renommage propagé aux références) et validation
des références et prérequis.

## Structure du projet

```
app/          API FastAPI : routers, services, modèles, requêtes Cypher
frontend/     Interface React + TypeScript
data/         Jeux de données JSON (4 collections)
scripts/      Seed, import/export, synchronisation, requêtes, performance
docs/         Justification, algorithmes, évaluation, performance, captures
tests/        Tests automatisés
streamlit_app.py  Explorateur de données optionnel
presentation/ Support de présentation de la soutenance
```

Support de présentation (PPTX, PDF et script des présentateurs) :
[`presentation/`](presentation/).

## Limites

Niveau de sortie des formations non modélisé, pas de transaction
distribuée entre MongoDB (source de vérité) et Neo4j : la synchronisation
automatique après écriture peut échouer si Neo4j est injoignable, et le
script manuel sert alors de rattrapage. Données synthétiques, API sans
authentification pensée pour un usage local. Détail dans
[`docs/evaluation.md`](docs/evaluation.md).

## Auteurs

- **Abdelghafour Kaaious** — propriétaire du dépôt :
  [github.com/abdelghafourkaai12](https://github.com/abdelghafourkaai12) ·
  [LinkedIn](https://www.linkedin.com/in/abdelghafour-kaaious-302982372/)
- **Achraf Fahmi** — collaborateur :
  [github.com/achraffahmi26-rgb](https://github.com/achraffahmi26-rgb)
