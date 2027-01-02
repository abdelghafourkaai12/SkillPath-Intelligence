# Algorithmes de graphes et comparaison des approches

Le cahier des charges demande deux algorithmes de graphes pertinents et la
comparaison d'au moins deux approches. Le projet en implémente quatre, en
Python pur (`app/services/planner.py` et `app/services/graph_algorithms.py`),
testés dans `tests/test_recommendations.py` et
`tests/test_graph_algorithms.py`.

## Les algorithmes

1. **Tri topologique des prérequis** (`prerequisite_plan`) : parcours en
   profondeur du graphe des prérequis, détection de cycles, ordre
   d'apprentissage valide. Un prérequis peut être une formation ou une
   compétence ; dans le second cas, la formation fournisseur la plus courte
   est insérée.
2. **Couverture gloutonne des lacunes** (`full_learning_path`, approche A) :
   à chaque étape, la formation qui couvre le plus de lacunes restantes est
   choisie, la plus courte en cas d'égalité, prérequis inclus.
3. **Centralité de degré des compétences** (`skill_centrality`) : degré
   normalisé d'une compétence, calculé en Python sur le catalogue :
   formations qui l'enseignent (ENSEIGNE) + métiers qui l'exigent
   (EXIGE) + formations qui la requièrent comme prérequis-compétence
   (REQUIERT). Sur les données du projet, les compétences les plus
   centrales sont Python (1,0), SQL (1,0), API REST (0,86), Docker
   (0,71) et AWS (0,57). La requête Cypher Q7 calcule un degré voisin
   dans Neo4j, mais sans le terme REQUIERT : elle donne par exemple
   Python à 6/7 ≈ 0,86 là où le code donne 1,0. Les deux définitions
   ne sont donc pas interchangeables ; l'approche B utilise celle du
   code.
4. **Similarité de Jaccard entre étudiants** (`student_similarity`) :
   recommandation par les pairs sur l'ensemble des compétences possédées.
   Exemple réel : Camille Martin est la plus proche d'Apprenant 0041,
   Apprenant 0082 et Apprenant 0123 (similarité 0,67, compétences partagées
   Python et Statistiques). La requête Cypher Q8 est l'équivalent graphe.

S'y ajoute un **plus court chemin BFS** dans le graphe des prérequis
(`shortest_prerequisite_chain`, requête Cypher Q4) : la chaîne la plus
courte vers DL401 est PY201 → ML301 → DL401.

## Comparaison : approche A (gloutonne) contre approche B (centralité)

L'approche B (`centrality_weighted_path`) garde la même contrainte de
prérequis mais choisit la formation qui maximise
`centralité des lacunes couvertes / durée totale du plan`, au lieu du nombre
de lacunes couvertes.

Mesure réelle sur les 412 étudiants actifs du jeu de seed livré
(`data/*.json` ; la base vivante compte 413 actifs, voir le README),
tous ayant au moins une lacune, couverture comptée avec les formations
déjà terminées :

| Critère | A — gloutonne | B — centralité |
|---|---:|---:|
| Formations par parcours (moyenne) | 6,03 | 6,21 |
| Durée du parcours (moyenne) | 131,8 h | 135,4 h |
| Durée du parcours (médiane) | 128 h | 130 h |
| Lacunes couvertes (moyenne) | 5,54 | 5,54 |
| Couverture complète | 412/412 | 412/412 |

Par étudiant : les deux approches donnent la même durée dans 375 cas,
l'approche A est plus courte dans 36 cas, l'approche B dans 1 cas.

**Conclusion honnête** : sur ce catalogue, la pondération par centralité
n'améliore pas la durée ; elle allonge légèrement les parcours parce
qu'elle favorise des compétences centrales enseignées par des formations
plus longues. L'approche A reste donc celle de l'API. L'approche B garde un
intérêt si l'objectif devient de prioriser les compétences les plus
transférables entre métiers plutôt que la durée minimale.

Exemple vérifié (Camille Martin, cible Data Scientist, 6 lacunes) : les
deux approches donnent SQL101 → VIZ201 → DATA201 → PY201 → ML301, soit
5 formations et 110 h, la formation PY101 déjà terminée couvrant la lacune
Python.

## Orientation personnalisée (évaluation et métier alternatif)

L'objectif professionnel est choisi par l'étudiant et n'est jamais
remplacé par le système. `assess_skills` évalue chaque exigence du
métier choisi : compétence **suffisante** (niveau actuel ≥ requis,
exclue de la roadmap, jamais répétée) ou **à développer** (niveau
actuel et requis affichés). Les recommandations et la roadmap ne
couvrent que les manques, ordonnés par les prérequis réels ; une
formation prérequise dont la compétence principale est déjà maîtrisée
(niveau 3 ou plus) n'est pas répétée. Deux étudiants visant le même
métier avec des compétences différentes obtiennent donc des roadmaps
différentes.

`career_matching` propose, à titre de piste alternative seulement, le
métier le plus compatible avec les compétences fortes de l'étudiant
(au moins deux compétences déjà au niveau requis, couverture des
niveaux exigés supérieure à celle du métier choisi ou d'au moins
50 %), avec l'explication des compétences qui le justifient.
L'objectif choisi reste l'objectif principal.
