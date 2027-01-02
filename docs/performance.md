# Mesures de performance avant / après indexation

Le cahier des charges demande des mesures `explain` (MongoDB) et `PROFILE`
(Neo4j) avant et après index. Les deux scripts sont fournis et
rejouables ; les chiffres ci-dessous ont été relevés le 30 décembre 2026
sur le PC de démonstration (Docker, MongoDB 7 et Neo4j 5), avec les
base vivante du projet : 918 étudiants (413 actifs), 32 formations,
10 métiers, 41 compétences. Sur le seul seed livré (917 étudiants), la
même requête MongoDB donnerait 917 → 38 documents examinés ; les chiffres
ci-dessous sont ceux de la base vivante. Avant
chaque mesure, l'index concerné a été supprimé pour mesurer un vrai
« avant », puis le script l'a recréé.

## MongoDB — `explain("executionStats")`

```bash
python scripts/performance_mongodb.py
```

Requête mesurée : étudiants possédant Python au niveau 3 ou plus
(`$elemMatch` sur `current_skills`), 39 documents retournés.

| Mesure | Avant index | Après index |
|---|---|---|
| Plan | `COLLSCAN` (balayage de collection) | `IXSCAN` sur `idx_etudiants_competence_niveau` |
| Documents examinés | 918 | 39 |
| Clés examinées | 0 | 39 |
| Temps d'exécution | 2 ms | 22 ms |

Réduction des documents examinés : **95,75 %** (918 → 39). Le temps
brut ne s'améliore pas sur ce volume : la collection est petite et le
cache joue en faveur du premier passage. Le critère fiable, et
l'argument en soutenance, est la chute des documents examinés grâce au
passage d'un balayage de collection à un balayage d'index composé
(`current_skills.name`, `current_skills.level`).

## Neo4j — `PROFILE`

```bash
python scripts/performance_neo4j.py
```

Requête mesurée : formations d'un niveau donné
(`WHERE formation.level = 'Débutant'`), 7 lignes retournées, propriété
non indexée au départ. Le script profile la requête, crée l'index
`formation_niveau`, attend sa mise en ligne (`db.awaitIndexes`),
re-profile et compare les **db hits**, critère stable de Neo4j.

| Mesure | Avant index | Après index |
|---|---|---|
| Db hits | 79 | 22 |

Gain : **57 db hits en moins** (79 → 22). L'index est conservé : il
sert le catalogue.

## Résultats relevés

| Base | Requête | Avant index | Après index |
|---|---|---|---|
| MongoDB | Python niveau ≥ 3 | 918 documents examinés | 39 documents examinés (−95,75 %) |
| Neo4j | Formations débutant | 79 db hits | 22 db hits (−57) |

Mesures du 30 décembre 2026 sur le PC de démonstration ; les temps
bruts varient avec le cache et la charge, les documents examinés et les
db hits sont les critères stables.
