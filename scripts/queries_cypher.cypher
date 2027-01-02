// ============================================================================
// SkillPath Intelligence — 12 requêtes Cypher documentées
// Cahier des charges : 10 requêtes minimum, parcours de longueur variable,
// motifs complexes, OPTIONAL MATCH / WITH / WHERE / UNWIND / COLLECT,
// agrégations. Exécution : scripts/queries_neo4j.py ou Neo4j Browser.
// Paramètres d'exemple : $student_id (id MongoDB d'un étudiant actif),
// $formation_code = 'REACT301', $skill_name = 'React'.
// Exemple vérifié dans data/*.json : l'étudiant actif premier par ordre
// alphabétique est Adam Michel, il vise Développeur Web Frontend, qui
// exige React (niveau 4, absent de son profil), et REACT301 enseigne
// React. Q2 retourne donc ce chemin d'explication, Q3 la chaîne
// REACT301 -> JS101/TS201 -> WEB101, Q5 la formation REACT301.
// ============================================================================

// Q1 — Lacunes de compétences d'un étudiant (motif complexe + OPTIONAL MATCH)
// Question : quelles compétences manquent à l'étudiant pour son métier cible ?
MATCH (student:Etudiant {id: $student_id})-[:VISE]->(job:Metier)
MATCH (job)-[required:EXIGE]->(skill:Competence)
OPTIONAL MATCH (student)-[owned:POSSEDE]->(skill)
WITH skill, required.niveau AS required_level, coalesce(owned.niveau, 0) AS current_level
WHERE current_level < required_level
RETURN skill.nom AS competence, required_level AS niveau_requis,
       current_level AS niveau_actuel, required_level - current_level AS niveau_manquant
ORDER BY competence;

// Q2 — Chemin d'explication d'une recommandation (motif multi-sauts)
// Question : pourquoi cette formation est-elle recommandée à cet étudiant ?
// Résultat attendu avec les paramètres d'exemple : un chemin
// Adam Michel -VISE-> Développeur Web Frontend -EXIGE-> React
// <-ENSEIGNE- REACT301 (Applications avec React).
MATCH p = (student:Etudiant {id: $student_id})-[:VISE]->(job:Metier)
          -[:EXIGE]->(skill:Competence {nom: $skill_name})
          <-[:ENSEIGNE]-(formation:Formation {code: $formation_code})
RETURN p;

// Q3 — Chaîne complète des prérequis (parcours de longueur variable *1..)
// Question : quels prérequis, directs et indirects, avant cette formation ?
MATCH path = (formation:Formation {code: $formation_code})-[:PREREQUIS*1..]->(prereq:Formation)
RETURN prereq.code AS code, prereq.title AS titre, length(path) AS profondeur
ORDER BY profondeur DESC, code;

// Q4 — Plus court chemin de prérequis entre deux formations
// Question : quel est l'enchaînement le plus court de A vers B ?
// Résultat attendu : chaine = ['DL401', 'ML301', 'DATA201', 'SQL101'],
// sauts = 3 (DL401 exige ML301, qui exige DATA201, qui exige SQL101,
// d'après les prérequis de data/formations.json).
MATCH (a:Formation {code: 'SQL101'}), (b:Formation {code: 'DL401'})
MATCH p = shortestPath((b)-[:PREREQUIS*]->(a))
RETURN [n IN nodes(p) | n.code] AS chaine, length(p) AS sauts;

// Q5 — Formations qui enseignent une compétence, triées par durée
// Question : quelles formations enseignent la compétence d'exemple, de la plus courte à la plus longue ?
MATCH (formation:Formation)-[:ENSEIGNE]->(skill:Competence {nom: $skill_name})
RETURN formation.code AS code, formation.title AS titre, formation.duration AS duree
ORDER BY duree;

// Q6 — Compétences les plus demandées par les métiers (agrégation)
// Question : quelles compétences sont exigées par le plus de métiers ?
MATCH (job:Metier)-[r:EXIGE]->(skill:Competence)
RETURN skill.nom AS competence, count(job) AS metiers,
       round(avg(r.niveau), 2) AS niveau_moyen_exige
ORDER BY metiers DESC, competence
LIMIT 10;

// Q7 — Centralité de degré des compétences (algorithme de graphe)
// Question : quelles compétences sont les plus centrales du graphe ?
MATCH (skill:Competence)
OPTIONAL MATCH (skill)<-[:ENSEIGNE]-(formation:Formation)
OPTIONAL MATCH (skill)<-[:EXIGE]-(job:Metier)
WITH skill, count(DISTINCT formation) AS enseignee_par, count(DISTINCT job) AS exigee_par
RETURN skill.nom AS competence, enseignee_par, exigee_par,
       enseignee_par + exigee_par AS degre
ORDER BY degre DESC, competence
LIMIT 10;

// Q8 — Étudiants similaires par compétences partagées (similarité)
// Question : quels étudiants partagent le plus de compétences avec celui-ci ?
MATCH (me:Etudiant {id: $student_id})-[:POSSEDE]->(skill:Competence)
                  <-[:POSSEDE]-(other:Etudiant)
WHERE other.id <> me.id
WITH other, count(skill) AS partagees, collect(skill.nom) AS competences
RETURN other.name AS etudiant, other.target_metier AS metier_vise,
       partagees, competences
ORDER BY partagees DESC, etudiant
LIMIT 5;

// Q9 — Répartition des étudiants par métier et par domaine (UNWIND + COLLECT)
// Question : combien d'étudiants visent chaque métier, et quels domaines dominent ?
MATCH (student:Etudiant)-[:VISE]->(job:Metier)
WITH job, count(student) AS etudiants
MATCH (job)-[:EXIGE]->(skill:Competence)-[:APPARTIENT_A]->(domain:Domaine)
RETURN job.title AS metier, etudiants,
       collect(DISTINCT domain.name) AS domaines
ORDER BY etudiants DESC;

// Q10 — Formations passerelles : enseignent une compétence d'un autre domaine
// Question : quelles formations relient deux domaines de compétences ?
MATCH (formation:Formation)-[:ENSEIGNE]->(skill:Competence)
      -[:APPARTIENT_A]->(domain:Domaine)
WITH formation, collect(DISTINCT domain.name) AS domaines
WHERE size(domaines) > 1
RETURN formation.code AS code, formation.title AS titre, domaines
ORDER BY code;

// Q11 — Couverture du catalogue par domaine (agrégation + UNWIND)
// Question : combien de compétences et de formations par domaine ?
MATCH (domain:Domaine)<-[:APPARTIENT_A]-(skill:Competence)
OPTIONAL MATCH (formation:Formation)-[:ENSEIGNE]->(skill)
WITH domain, count(DISTINCT skill) AS competences,
     collect(DISTINCT formation.code) AS codes
UNWIND codes AS code
RETURN domain.name AS domaine, competences, count(code) AS formations
ORDER BY domaine;

// Q12 — Graphe complet d'un étudiant (voisinage, COLLECT)
// Question : tout ce qui est relié à cet étudiant, en une requête ?
MATCH (student:Etudiant {id: $student_id})
OPTIONAL MATCH (student)-[r]-(connected)
RETURN student.name AS etudiant,
       collect(DISTINCT type(r)) AS types_relations,
       collect(DISTINCT coalesce(connected.title, connected.name, connected.nom, connected.code)) AS voisins;
