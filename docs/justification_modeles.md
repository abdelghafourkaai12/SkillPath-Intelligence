# Justification des choix de modélisation

## 1. Comparaison des modèles de données

| Besoin du projet | Modèle relationnel | Modèle documentaire (MongoDB) | Modèle graphe (Neo4j) | Choix retenu |
|---|---|---|---|---|
| Catalogue des formations | Très adapté aux données structurées et aux contraintes ; les compétences et prérequis demanderaient plusieurs tables et jointures. | Adapté aux fiches de formation : les compétences enseignées, prérequis et tags peuvent être intégrés au document. | Utile pour naviguer entre formations et compétences, moins pratique comme stockage principal des descriptions détaillées. | MongoDB pour les fiches ; Neo4j pour les relations. |
| Profils étudiants | Adapté aux données normalisées et à l'intégrité référentielle. | Adapté au profil et à ses compétences courantes ; les compétences sont intégrées au document étudiant car elles sont consultées avec le profil. | Très adapté pour relier un étudiant à ses compétences, formations suivies et métier visé. | MongoDB pour le profil source ; Neo4j pour l'analyse des relations. |
| Métiers et compétences requises | Modélisation normalisée avec tables métier, compétence et table d'association. | Un métier peut embarquer sa liste de compétences requises avec leur niveau. | Représente naturellement le motif Métier–EXIGE–Compétence et facilite les parcours multi-sauts. | MongoDB pour les données descriptives ; Neo4j pour l'exploration. |
| Référentiel des compétences et domaines | Tables de référence et clés étrangères, solution robuste mais nécessitant des jointures. | Collection dédiée avec un document par compétence et son domaine. | Nœuds Compétence et Domaine reliés par APPARTIENT_A ; utile pour naviguer entre catégories. | MongoDB comme référentiel canonique et Neo4j comme projection graphe. |
| Prérequis et parcours pédagogiques | Tables d'association récursives ; les parcours demandent des jointures récursives. | Les prérequis peuvent être stockés dans le document formation, mais les parcours complexes sont moins naturels. | Les relations PREREQUIS et les chemins multi-sauts sont au cœur du modèle graphe. | Stockage du catalogue dans MongoDB et calcul/navigation dans Neo4j. |
| Recommandation explicable | Possible avec des jointures, mais les chemins deviennent difficiles à lire lorsque les relations se multiplient. | Possible avec des recherches et agrégations, mais peu naturel pour les chemins de relations. | Très adapté pour produire un chemin explicatif Étudiant → Métier → Compétence ← Formation. | Neo4j pour l'explication par chemin ; Python pour le classement et la planification. |

## 2. Modèle documentaire MongoDB

Quatre collections sont retenues :

- `formations` : un document par formation. Les compétences enseignées, prérequis, tags et informations descriptives sont imbriqués, car ils sont généralement lus avec la formation.
- `metiers` : un document par métier. La liste `required_skills` est imbriquée avec le niveau attendu, car elle constitue une partie intrinsèque de la fiche métier.
- `etudiants` : un document par étudiant. `current_skills` et `completed_formations` sont imbriqués pour récupérer le profil en une lecture. `target_metier` conserve le code métier comme référence logique vers `metiers`.
- `competences` : référentiel canonique indépendant, avec un document par compétence et son domaine. Cette collection évite de dupliquer les descriptions et catégories de compétences dans le catalogue.

Les codes de formation et métier, l'email étudiant et le nom de compétence sont protégés par des index uniques. Les validateurs `$jsonSchema` contrôlent les champs obligatoires, les types et les niveaux de compétence.

## 3. Modèle graphe Neo4j

Les cinq catégories de nœuds sont : `Etudiant`, `Formation`, `Metier`, `Competence` et `Domaine`.

Les relations sont :

- `POSSEDE` : Etudiant vers Competence, avec le niveau actuel.
- `VISE` : Etudiant vers Metier.
- `A_SUIVI` : Etudiant vers Formation.
- `ENSEIGNE` : Formation vers Competence.
- `PREREQUIS` : Formation vers Formation.
- `REQUIERT` : Formation vers Competence.
- `EXIGE` : Metier vers Competence, avec le niveau requis.
- `APPARTIENT_A` : Competence vers Domaine.

Les identifiants métier sont uniques dans Neo4j : `Etudiant.id`, `Formation.code`, `Metier.code`, `Competence.nom` et `Domaine.code`. La synchronisation MongoDB → Neo4j est rejouable, relancée automatiquement après chaque écriture CRUD réussie (le script `scripts/sync_neo4j.py` sert à la projection initiale et au rattrapage manuel), et utilise `MERGE` pour les nœuds et relations. Dans la même transaction, les relations gérées devenues obsolètes sont réconciliées : toute relation dont la paire (source, cible) n'existe plus dans MongoDB est supprimée, afin que le graphe reflète l'état source.

## 4. Limites connues et compromis

- MongoDB et Neo4j ne partagent pas une transaction distribuée. MongoDB reste la source de vérité ; Neo4j est une projection reconstruisible par synchronisation, automatique après écriture mais rattrapable manuellement si Neo4j était injoignable. Les lacunes sont calculées depuis MongoDB, le graphe servant aux chemins d'explication.
- Les références logiques (`target_metier`, `completed_formations`) ne bénéficient pas de clés étrangères natives MongoDB. Leur cohérence est vérifiée à l'écriture par l'API et avant chaque synchronisation.
- L'imbrication facilite la lecture mais peut entraîner une duplication si les mêmes informations détaillées sont répétées dans plusieurs documents. Le référentiel `competences` réduit ce risque.
- Les performances doivent être mesurées sur le volume exigé par le sujet, avec `explain("executionStats")` et `PROFILE`. Les choix d'index seront ensuite justifiés par les mesures, pas seulement par leur présence.
