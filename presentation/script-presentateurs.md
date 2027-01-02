# SkillPath Intelligence — script des présentateurs

Projet collaboratif d'Abdelghafour Kaaious et Achraf Fahmi, IIR — EMSI Casablanca.

13 slides. Total visé : 15 minutes.
- Slides 1 à 13 : environ 11 minutes.
- Application en direct : environ 3 minutes.
- Questions et marge : environ 1 minute, puis réponses du jury.

Répartition : Achraf Fahmi, slides 1 à 6 et 12. Abdelghafour Kaaious, slides 7 à 11. Slide 13 et application en direct à deux.

Temps de parole par présentateur (slides + application en direct, hors
minute de questions et de marge) :
- Achraf Fahmi : environ 7 minutes 30 (slides 1 à 6 et 12 : 5:50,
  moitié de la slide 13 : 0:10, application en direct : 1:30).
- Abdelghafour Kaaious : environ 6 minutes 30 (slides 7 à 11 : 4:50,
  moitié de la slide 13 : 0:10, application en direct : 1:30).
- Total parlé : environ 14 minutes, plus 1 minute de questions et de
  marge : 15 minutes.

| Slide | Titre | Qui | Durée |
|---|---|---|---|
| 1/13 | SkillPath Intelligence | Achraf | 0:40 |
| 2/13 | Plan | Achraf | 0:30 |
| 3/13 | Contexte et problématique | Achraf | 0:50 |
| 4/13 | Objectifs | Achraf | 0:50 |
| 5/13 | Cahier des charges NoSQL | Achraf | 0:50 |
| 6/13 | Méthodologie | Achraf | 0:50 |
| 7/13 | Conception : documents et graphe | Abdelghafour | 1:10 |
| 8/13 | Architecture et technologies | Abdelghafour | 0:50 |
| 9/13 | Réalisation | Abdelghafour | 0:50 |
| 10/13 | CRUD complet dans l'interface | Abdelghafour | 1:00 |
| 11/13 | Résultats et tests | Abdelghafour | 1:00 |
| 12/13 | Pourquoi ces deux bases ? | Achraf | 1:20 |
| 13/13 | Application en direct | Les deux | 0:20 + 3:00 en direct |

## Slide 1/13 — SkillPath Intelligence

Achraf Fahmi — 0:40

Bonjour. Nous présentons SkillPath Intelligence, un projet NoSQL réalisé en collaboration par Abdelghafour Kaaious et moi-même, Achraf Fahmi, en IIR à l'EMSI Casablanca. L'application recommande un parcours de formation personnalisé, ordonné par les prérequis et expliqué par le graphe.

Geste : regardez le jury, souriez, annoncez le sujet avec assurance.

## Slide 2/13 — Plan

Achraf Fahmi — 0:30

Le plan suit les critères : contexte et objectifs, conception des deux bases, réalisation avec le CRUD complet, résultats, justification des choix, puis l'application en direct et vos questions.

Geste : orientez le regard vers l'écran, puis revenez vers le jury.

## Slide 3/13 — Contexte et problématique

Achraf Fahmi — 0:50

Le problème : un étudiant vise un métier, mais il ne voit ni les compétences qui lui manquent, ni l'ordre des formations. Choisir au hasard bloque sur un prérequis ou rallonge le parcours. Notre question : quel parcours, dans quel ordre, et pourquoi ?

Geste : mettez de l'intonation, montrez l'importance du sujet avec les mains.

## Slide 4/13 — Objectifs

Achraf Fahmi — 0:50

Quatre objectifs : détecter les lacunes, recommander les formations adaptées, ordonner le parcours en respectant les prérequis, et expliquer chaque choix. Le tout avec une application claire et un CRUD complet.

Geste : montrez du doigt les points clés, un par un.

## Slide 5/13 — Cahier des charges NoSQL

Achraf Fahmi — 0:50

Le cahier des charges impose MongoDB et Neo4j avec des minimums précis : collections et schémas, types de nœuds et de relations, volume, requêtes documentées, deux algorithmes de graphes comparés, et une application fonctionnelle sur des données cohérentes.

Geste : utilisez les mains pour insister sur les contraintes.

## Slide 6/13 — Méthodologie

Achraf Fahmi — 0:50

Notre démarche : modéliser, générer un jeu de données synthétique déterministe et cohérent, synchroniser MongoDB vers Neo4j sans doublons, recommander, puis tester et comparer. MongoDB reste la source de vérité, Neo4j est la projection graphe.

Geste : suivez le schéma du doigt, de gauche à droite.

## Slide 7/13 — Conception : documents et graphe

Abdelghafour Kaaious — 1:10

La conception part du modèle conceptuel. MongoDB stocke les documents riches : étudiants avec leurs compétences et niveaux, formations, métiers et référentiel, avec schémas de validation et index uniques. Neo4j projette cinq types de nœuds et huit relations, avec le niveau actuel et le niveau requis portés par les liens. C'est ce graphe qui rend les prérequis et l'explication naturels.

Geste : pointez chaque partie du schéma, expliquez oralement.

## Slide 8/13 — Architecture et technologies

Abdelghafour Kaaious — 0:50

L'architecture reste simple : interface React, API FastAPI en Python, deux bases sous Docker. La synchronisation reconstruit le graphe depuis MongoDB, elle est rejouable sans doublons, et la logique est couverte par des tests automatisés.

Geste : suivez le flux de gauche à droite avec la main.

## Slide 9/13 — Réalisation

Abdelghafour Kaaious — 0:50

Voici l'application réelle : le profil d'un étudiant avec ses lacunes et les formations recommandées, chacune expliquée, puis le parcours généré, ordonné par les prérequis, avec sa durée totale. L'analyse porte sur les 413 étudiants actifs.

Geste : montrez les captures, partagez l'expérience de réalisation.

## Slide 10/13 — CRUD complet dans l'interface

Abdelghafour Kaaious — 1:00

Le CRUD est complet dans l'interface, dans les quatre sections : étudiants, formations, compétences et métiers. Créer avec un formulaire, lire, modifier le même formulaire prérempli, supprimer avec une confirmation qui nomme l'élément. Les quatre captures montrent chaque section, sur les données réelles du projet : 918 étudiants au total dont 413 actifs, 32 formations, 41 compétences, 10 métiers. Une compétence, une formation ou un métier encore référencés ne peuvent pas être supprimés — le refus détaille les usages — et un renommage se propage aux références. Après une modification, la synchronisation Neo4j est relancée automatiquement par l'API, avec réconciliation des relations obsolètes.

Geste : montrez les quatre captures, une par section, en insistant sur les compétences.

## Slide 11/13 — Résultats et tests

Abdelghafour Kaaious — 1:00

Les volumes dépassent les minimums : 1 001 documents, 501 nœuds, 1 950 relations dans la base vivante — le seed livré, lui, compte 917 étudiants, 1 000 documents, 500 nœuds et 1 941 relations, l'écart étant un profil actif ajouté localement. Sur les 412 étudiants actifs du seed, la couverture des lacunes est complète, et les 95 tests passent, dont le CRUD des compétences, des formations et des métiers et la validation des références et prérequis. La comparaison des algorithmes est honnête : l'approche gloutonne reste la plus courte, 131,8 heures en moyenne contre 135,4 pour la centralité.

Geste : montrez les résultats, commentez-les avec assurance.

## Slide 12/13 — Pourquoi ces deux bases ?

Achraf Fahmi — 1:20

Pourquoi ces deux bases ? MongoDB apporte les fiches riches et validées, proches de l'usage réel. Neo4j apporte les chemins : prérequis enchaînés et explication par le graphe, les lacunes étant calculées depuis MongoDB. En relationnel, ces parcours demanderaient des jointures récursives répétées et une explication reconstruite à la main. Les performances sont mesurées : côté MongoDB, l'index composé fait passer les documents examinés de 918 à 39, soit 95,75 % de moins ; côté Neo4j, l'index fait passer la requête de 79 à 22 db hits. Nos limites sont franches : pas de transaction distribuée entre les deux bases — la synchronisation est automatique après chaque écriture, mais rattrapable manuellement si Neo4j tombe — niveau de sortie des formations non modélisé et données synthétiques.

Geste : regardez le jury, soyez honnête et ouvert sur les limites.

## Slide 13/13 — Application en direct

Abdelghafour Kaaious et Achraf Fahmi — 0:20, puis 3:00 en direct

Merci pour votre attention. Nous passons à l'application en direct, puis nous répondrons à vos questions.

Geste : souriez, regardez le jury, ouvrez les bras.

### Scénario de l'application en direct, environ 3 minutes

À tester avant la soutenance, sur la machine de présentation, bases et interface déjà lancées.

1. Achraf, 0:45 — Créer : ajouter une formation simple depuis la section Formations, montrer la validation du formulaire, enregistrer, la formation apparaît dans la liste.
2. Achraf, 0:45 — Modifier puis supprimer : rouvrir la même formation en modification, changer un champ, enregistrer, puis la supprimer et montrer la confirmation qui nomme l'élément.
3. Abdelghafour, 0:45 — Recommander : ouvrir un étudiant actif, montrer ses lacunes et les formations recommandées, chacune avec son explication.
4. Abdelghafour, 0:45 — Parcours et graphe : générer le parcours ordonné par les prérequis avec la durée totale, puis ouvrir le graphe de l'étudiant pour montrer le chemin qui explique un choix.

Secours en cas de souci technique : les captures des slides 9 et 10 montrent l'application et le CRUD dans les quatre sections. Le code et le README de lancement sont dans le dépôt Git, avec ce support de présentation. Aucun rapport écrit n'est demandé.

## Questions individuelles probables (10 questions), réponses courtes

Chaque membre doit pouvoir répondre à chacune.

**Pourquoi MongoDB ?**
Les fiches sont riches et imbriquées : un étudiant porte ses compétences et niveaux, une formation ses prérequis et compétences enseignées. Le document évite de disperser une fiche en plusieurs tables, et les schémas de validation plus les index uniques gardent la cohérence.

**Pourquoi Neo4j ?**
Le cœur du sujet est relationnel au sens graphe : prérequis enchaînés, chemins d'explication. Neo4j suit ces chemins directement, les lacunes étant calculées depuis MongoDB, avec le niveau actuel et le niveau requis sur les liens, là où une autre base devrait reconstruire les parcours.

**Pourquoi pas une base relationnelle ?**
Elle stockerait les fiches, mais les parcours demanderaient des jointures récursives à profondeur variable, répétées pour chaque étudiant, et l'explication de chaque recommandation serait à reconstruire à la main. Le graphe rend ces deux points naturels.

**Comment marche la synchronisation ?**
MongoDB est la source de vérité. Après chaque écriture CRUD réussie, l'API relance automatiquement la projection vers Neo4j : fusions idempotentes par MERGE, et réconciliation qui supprime les relations devenues obsolètes, par exemple une compétence retirée d'un profil. Rejouée, elle ne crée pas de doublons et une seconde synchronisation ne supprime rien. Le script manuel reste le filet de sécurité si Neo4j était injoignable pendant une écriture.

**Pourquoi 413 étudiants actifs sur 918 ?**
Le graphe dépasse le minimum de 500 nœuds : 413 étudiants actifs, 32 formations, 10 métiers, 41 compétences et 5 domaines font 501 nœuds. Les autres étudiants restent dans MongoDB, archivés, et l'interface ne montre que les actifs. Précision honnête : ce sont les chiffres de la base vivante ; le seed livré compte 917 étudiants dont 412 actifs, 1 000 documents, 500 nœuds et 1 941 relations, l'écart étant un profil actif ajouté localement après le seed.

**Quelles sont les limites ?**
Une formation déclare les compétences enseignées, pas le niveau atteint à la sortie. Il n'y a pas de transaction distribuée : la synchronisation est automatique après chaque écriture, mais si Neo4j tombe pendant une écriture, le rattrapage est manuel. Les données sont synthétiques. Les performances mesurées restent celles de ce volume de données : les temps bruts varient avec le cache, donc nous citons les documents examinés et les db hits, plus stables.

**Quels algorithmes, et lequel gagne ?**
Une approche gloutonne qui couvre les lacunes au plus court, et une approche par centralité des compétences — degré normalisé : formations qui enseignent la compétence, métiers qui l'exigent, plus formations qui la requièrent en prérequis. Sur les 412 étudiants actifs du seed, les deux couvrent tout, mais la gloutonne reste plus courte : 131,8 heures en moyenne contre 135,4. La centralité n'améliore pas la durée sur ce catalogue, et nous le disons.

**Et les performances ?**
Elles sont mesurées le 30 décembre 2026 sous Docker, avant et après index, chaque script supprimant d'abord l'index pour un vrai « avant » puis le recréant. MongoDB, étudiants avec Python au niveau 3 ou plus : 918 documents examinés avant, 39 après, soit 95,75 % de moins, plan passé de COLLSCAN à IXSCAN. Neo4j, formations de niveau débutant : 79 db hits avant, 22 après. Les temps bruts varient avec le cache, donc nous citons ces deux critères stables.

**Comment le parcours respecte-t-il les prérequis ?**
Le planificateur ordonne les formations par tri topologique sur le graphe des prérequis, détecte les cycles, et tient compte des compétences déjà acquises et des formations déjà suivies pour ne pas les reproposer.

**Que se passe-t-il après une modification dans l'interface ?**
Elle est enregistrée dans MongoDB tout de suite, la liste se met à jour, et l'API relance automatiquement la synchronisation Neo4j avec réconciliation des relations obsolètes. Les lacunes sont calculées depuis MongoDB ; le graphe sert aux chemins d'explication. Si Neo4j était injoignable pendant l'écriture, le script de synchronisation manuel rattrape la projection.
