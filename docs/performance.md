# Mesures de performance avant / après indexation

Le cahier des charges demande des mesures `explain` (MongoDB) et `PROFILE`
(Neo4j) avant et après index. Les deux scripts sont fournis et
rejouables ; les chiffres doivent être relevés sur la machine de
démonstration, car ils dépendent du cache et de la charge.

> État honnête : ces mesures n'ont pas encore été exécutées dans
> l'environnement de préparation de cette version (Docker indisponible).
> Aucun chiffre n'est donc inventé ici ; la procédure ci-dessous produit
> les résultats réels en deux commandes, à coller dans ce fichier avant la
> soutenance.

## MongoDB — `explain("executionStats")`

```bash
python scripts/performance_mongodb.py
```

Requête mesurée : étudiants possédant Python au niveau 3 ou plus
(`$elemMatch` sur `current_skills`). Le script affiche le plan
d'exécution, les documents et clés examinés et le temps, avant puis après
création de l'index composé `idx_etudiants_competence_niveau`
(`current_skills.name`, `current_skills.level`), puis la réduction en
pourcentage. Point de vigilance à commenter en soutenance : le temps
brut varie avec le cache, le critère fiable est la chute des documents
examinés (passage d'un balayage de collection à un balayage d'index).

## Neo4j — `PROFILE`

```bash
python scripts/performance_neo4j.py
```

Requête mesurée : formations d'un niveau donné
(`WHERE formation.level = 'Débutant'`), propriété non indexée au départ.
Le script profile la requête, crée l'index `formation_niveau`, re-profile
et compare les **db hits**, critère stable de Neo4j. L'index est conservé :
il sert le catalogue.

## Résultats à relever

| Base | Requête | Avant index | Après index |
|---|---|---|---|
| MongoDB | Python niveau ≥ 3 | documents examinés : … | documents examinés : … |
| Neo4j | Formations débutant | db hits : … | db hits : … |
