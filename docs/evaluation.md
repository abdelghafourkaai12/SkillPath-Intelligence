# Évaluation, validation et limites

## Volumes réels du jeu de données

Données synthétiques déterministes (`scripts/seed.py`, exportées en JSON
dans `data/`). Deux bases de chiffres, à ne pas confondre : le **seed
livré** (917 étudiants dont 412 actifs, 1 000 documents, 500 nœuds,
1 941 relations) et la **base vivante** de démonstration, auditée le
30 décembre 2026, qui compte un profil actif de plus. Le tableau ci-dessous
est celui de la base vivante ; relancer le seed ramène aux chiffres du seed.

| Élément (base vivante) | Nombre | Exigence du cahier des charges |
|---|---:|---:|
| Documents MongoDB (918 étudiants, 32 formations, 10 métiers, 41 compétences) | 1 001 | 1 000 |
| Nœuds Neo4j (413 étudiants actifs, 32 formations, 10 métiers, 41 compétences, 5 domaines) | 501 | 500 |
| Relations Neo4j | 1 950 | 1 500 |

Détail des relations (base vivante) : POSSEDE 1 222, VISE 413,
A_SUIVI 137, EXIGE 57, ENSEIGNE 46, APPARTIENT_A 41, PREREQUIS 33,
REQUIERT 1.

Les 505 étudiants archivés restent dans MongoDB (volume documentaire) mais
ne sont pas projetés dans Neo4j (`graph_enabled: false`) ; l'interface ne
propose l'analyse que pour les 413 étudiants actifs.

## Validation des résultats

- **Couverture** : sur les 412 étudiants actifs du seed, le parcours
  généré couvre toutes les lacunes dans 412 cas sur 412 (formations déjà
  terminées comptées comme couvrant leurs compétences). Détail et
  comparaison des deux approches dans `docs/algorithmes.md`.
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
2. **Pas de transaction distribuée** : chaque écriture CRUD réussie va
   dans MongoDB, puis l'API relance automatiquement la synchronisation
   Neo4j (fusion `MERGE` et réconciliation : les relations gérées
   devenues obsolètes sont supprimées). Mais si Neo4j est injoignable au
   moment de l'écriture, l'écriture MongoDB reste valable et la
   projection est en retard jusqu'au rattrapage manuel par
   `scripts/sync_neo4j.py`. MongoDB reste la source de vérité ; les
   lacunes sont d'ailleurs calculées depuis MongoDB, Neo4j servant aux
   chemins d'explication.
3. **Données synthétiques** : profils générés par règles simples, pas de
   données réelles d'apprenants ; les durées et niveaux sont indicatifs.
4. **Pas d'authentification** : l'API est ouverte, pensée pour une
   démonstration locale. Elle ne doit pas être exposée telle quelle.
5. **Références logiques** : `target_metier` et `completed_formations`
   n'ont pas de clé étrangère native dans MongoDB ; leur cohérence est
   vérifiée à l'écriture par l'API et avant chaque synchronisation.
6. **Classement simple** : l'approche gloutonne optimise le nombre de
   lacunes couvertes puis la durée de la formation, pas la durée totale du
   plan ni un score de pertinence appris.
