<p align="center"><img src="docs/banner.svg" alt="SkillPath Intelligence" width="100%"></p>

<p align="center">
<img src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white" alt="Python">
<img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/React-20232A?logo=react" alt="React">
<img src="https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white" alt="MongoDB">
<img src="https://img.shields.io/badge/Neo4j-4581C3?logo=neo4j&logoColor=white" alt="Neo4j">
</p>

# SkillPath Intelligence

An intelligent learning-path recommendation platform that connects student competencies, educational formations, and career objectives.

## Overview

SkillPath Intelligence identifies student skill gaps, recommends relevant training courses, and generates personalized learning paths based on career requirements and prerequisites.

## Demo

<p align="center"><img src="docs/screenshots/demo.gif" alt="SkillPath Intelligence demo" width="100%"></p>

## A Tour of the Interface

### Overview
Key figures at a glance: learners, formations and career targets.

![Overview](docs/screenshots/overview.png)

### Students
Search learners and see their current skills, completed formations and target career.

![Students](docs/screenshots/students.png)

### Learning Paths
Pick a student to get an ordered roadmap with durations and skills covered.

![Learning paths](docs/screenshots/learning-paths.png)

<details>
<summary><b>More screens: formations and careers</b></summary>

![Formations](docs/screenshots/formations.png)
![Careers](docs/screenshots/careers.png)

</details>

## How Recommendations Work

1. **Skill gaps:** the target career's required levels are compared with the student's levels (Neo4j query).
2. **Candidates:** formations teaching a missing skill are selected, excluding completed ones.
3. **Prerequisites:** required formations are added first.
4. **Path:** the planner greedily picks the formation covering the most remaining gaps, preferring the shortest on ties.

The recommendations endpoint also explains each suggestion through the graph path student → career → skill ← formation.

## Validated Demo Dataset

| Resource | Records |
|---|---:|
| Students | 917 |
| Formations | 32 |
| Career targets | 10 |

## Key Features

- Student profiles and competency management.
- Skill-gap detection.
- Personalized formation recommendations.
- Prerequisite-aware learning paths.
- Learning-duration calculation.
- MongoDB and Neo4j integration.
- REST API with Swagger documentation.
- Interactive React dashboard.
- Three.js 3D observatory.
- Streamlit data exploration.

## Technology Stack

**Backend:** Python, FastAPI, PyMongo, Neo4j Driver, Streamlit.

**Frontend:** React, TypeScript, Vite, Three.js, GSAP, Framer Motion, Axios.

**Databases:** MongoDB, Neo4j.

## How It Works

```mermaid
flowchart LR
  UI[React / Streamlit] --> API[FastAPI]
  API --> M[(MongoDB)]
  API --> N[(Neo4j)]
  M -- sync --> N
```

## Getting Started

Requirements: Python 3, Node.js and Docker.

```bash
git clone https://github.com/abdelghafourkaai12/SkillPath-Intelligence.git
cd SkillPath-Intelligence
cp .env.example .env          # set NEO4J_PASSWORD
docker compose up -d
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/seed.py
python scripts/sync_neo4j.py
uvicorn app.main:app --reload
```

Swagger UI: http://localhost:8000/docs

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Optional data explorer: `streamlit run streamlit_app.py`

## API

| Method | Endpoint | Description |
|---|---|---|
| GET, POST | `/etudiants`, `/formations`, `/metiers` | List and create |
| GET, PUT, DELETE | `/{resource}/{id}` | Read, update, delete |
| GET | `/etudiants/{id}/lacunes` | Skill gaps |
| GET | `/etudiants/{id}/recommandations` | Recommended courses |
| GET | `/etudiants/{id}/parcours` | Learning path |
| GET | `/graph/etudiants/{id}` | Student graph |

## Tests

```bash
pytest
```

## Demo Results

A validated example generated a learning path containing six formations with a total estimated duration of 140 hours.

## Project Status

Backend, recommendation workflow, database integration, automated tests, and frontend production build validated in the local development environment.

## Author

**Abdelghafour Kaaious**

- GitHub: https://github.com/abdelghafourkaai12
- LinkedIn: https://www.linkedin.com/in/abdelghafour-kaaious-302982372/