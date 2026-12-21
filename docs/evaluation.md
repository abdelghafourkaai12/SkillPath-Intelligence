# Évaluation, validation et limites

## Volumes réels du jeu de données

Données synthétiques déterministes (`scripts/seed.py`, exportées en JSON
dans `data/`) :

| Élément | Nombre | Exigence du cahier des charges |
|---|---:|---:|
| Documents MongoDB (917 étudiants, 32 formations, 10 métiers, 41 compétences) | 1 000 | 1 000 |
| Nœuds Neo4j (412 étudiants actifs, 32 formations, 10 métiers, 41 compétences, 5 domaines) | 500 | 500 |
| Relations Neo4j | 1 941 | 1 500 |

Détail des relations : POSSEDE 1 214, VISE 412, A_SUIVI 137, EXIGE 57,
ENSEIGNE 46, APPARTIENT_A 41, PREREQUIS 33, REQUIERT 1.

Les 505 étudiants archivés restent dans MongoDB (volume documentaire) mais
ne sont pas projetés dans Neo4j (`graph_enabled: false`) ; l'interface ne
propose l'analyse que pour les 412 étudiants actifs.

## Validation des résultats

- **Couverture** : sur les 412 étudiants actifs, le parcours généré couvre
  toutes les lacunes dans 412 cas sur 412 (formations déjà terminées
  comptées comme couvrant leurs compétences). Détail et comparaison des
  deux approches dans `docs/algorithmes.md`.
- **Exemple bout en bout** : Camille Martin (cible Data Scientist) a
  6 lacunes — Machine learning 0/5, Pandas 0/4, Python 1/3, SQL 0/3,
  Statistiques 2/4, Visualisation de données 0/5. Parcours généré :
  SQL101 → VIZ201 → DATA201 → PY201 → ML301, 5 formations, 110 h, chaque
  prérequis placé avant la formation qui le requiert.
- **Tests automatisés** : logique de planification, synchronisation et
  algorithmes de graphes couverts par la suite `tests/` (voir README pour
  la commande et le nombre de tests).
- **Intégrité** : index uniques MongoDB (code formation, code métier,
  email étudiant, nom de compétence), contraintes d'unicité Neo4j sur les
  cinq catégories de nœuds, validateurs `$jsonSchema` stricts, références
  vérifiées avant synchronisation.

## Limites connues

1. **Niveau de sortie non modélisé** : une formation déclare les
   compétences enseignées, pas le niveau atteint. Une formation débutant
   peut donc être comptée comme couvrant une lacune de niveau 5. C'est la
   principale limite du modèle de recommandation.
2. **Synchronisation manuelle** : les écritures de l'API vont dans MongoDB
   seul ; Neo4j est une projection reconstruite par
   `scripts/sync_neo4j.py`. Entre deux synchronisations, les
   recommandations peuvent être en retard sur les dernières modifications.
   MongoDB reste la source de vérité, il n'y a pas de transaction
   distribuée entre les deux bases.
3. **Données synthétiques** : profils générés par règles simples, pas de
   données réelles d'apprenants ; les durées et niveaux sont indicatifs.
4. **Pas d'authentification** : l'API est ouverte, pensée pour une
   démonstration locale. Elle ne doit pas être exposée telle quelle.
5. **Références logiques** : `target_metier` et `completed_formations`
   n'ont pas de clé étrangère native dans MongoDB ; leur cohérence est
   vérifiée à la synchronisation, pas à l'écriture.
6. **Classement simple** : l'approche gloutonne optimise le nombre de
   lacunes couvertes puis la durée de la formation, pas la durée totale du
   plan ni un score de pertinence appris.
