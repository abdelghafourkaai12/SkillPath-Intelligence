
# Recommandation intelligente de parcours de formation

Application de recommandation de formations personnalisées à partir des compétences d'un étudiant, des prérequis pédagogiques et du métier ciblé.

Le projet utilise MongoDB pour stocker les données documentaires et Neo4j pour représenter les relations entre étudiants, compétences, formations et métiers. Une API FastAPI expose les fonctionnalités et une interface Streamlit permet l'exploration interactive.

## Technologies

- Python 3.12+
- FastAPI
- MongoDB 7
- Neo4j 5
- Streamlit
- Docker Compose
- Pytest

## Architecture des données

### MongoDB

Quatre collections :
- `formations`
- `metiers`
- `etudiants`
- `competences`

Les collections utilisent des validateurs `$jsonSchema` et des index adaptés aux recherches.

### Neo4j

Cinq catégories de nœuds :
- `Etudiant`
- `Formation`
- `Metier`
- `Competence`
- `Domaine`

Les relations représentent les compétences possédées, les formations suivies, les prérequis et les compétences exigées par les métiers.

## Prérequis

- Python 3.12+
- Docker Desktop avec Docker Compose
- Git

## Installation

Depuis la racine du projet :

```powershell
Copy-Item .env.example .env
```

Configurez ensuite les paramètres de connexion dans `.env`, notamment `NEO4J_PASSWORD`.

Démarrez les bases de données :

```powershell
docker compose up -d
```

Créez l'environnement Python :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Initialisez les données :

```powershell
python scripts/seed.py
python scripts/sync_neo4j.py
```

## Démarrage de l'API

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

Documentation Swagger :

http://localhost:8000/docs

État de santé :

http://localhost:8000/health

## Interface Streamlit

Dans un deuxième terminal :

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run streamlit_app.py
```

L'interface utilise l'API disponible par défaut sur `http://localhost:8000`. La variable `API_URL` permet de modifier cette adresse.

## Fonctionnalités

- Consultation du catalogue de formations et des métiers.
- Gestion des étudiants et de leurs compétences.
- Détection des lacunes par rapport au métier ciblé.
- Recommandation de formations selon les compétences manquantes.
- Prise en compte des prérequis et de l'ordre pédagogique.
- Calcul d'un parcours de formation et de sa durée.
- Exploration des relations dans Neo4j.
- Synchronisation MongoDB vers Neo4j avec `MERGE`.

## Tests

Exécutez les tests :

```powershell
pytest -q
```

## Scripts disponibles

| Script | Description |
|---|---|
| `scripts/seed.py` | Génération des données de démonstration |
| `scripts/sync_neo4j.py` | Synchronisation MongoDB vers Neo4j |
| `scripts/queries_mongodb.py` | Requêtes MongoDB documentées |
| `scripts/performance_mongodb.py` | Analyse des performances MongoDB |

## Données de démonstration

Le jeu de données est synthétique et reproductible. Le script de génération utilise des opérations `upsert` pour éviter les duplications lors de ses exécutions successives.

## Configuration et sécurité

- Ne jamais publier le fichier `.env`.
- Utiliser `.env.example` comme modèle de configuration.
- Ne pas intégrer de mots de passe ou de jetons réels dans le code source.
- Les ports des bases de données sont destinés à un environnement local de démonstration.
