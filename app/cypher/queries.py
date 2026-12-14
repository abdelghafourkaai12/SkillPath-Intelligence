
"""Requêtes Cypher utilisées par l'analyse et le graphe."""

GAP_ANALYSIS = """
MATCH (student:Etudiant {id: $student_id})-[:VISE]->(job:Metier)
MATCH (job)-[required:EXIGE]->(skill:Competence)
OPTIONAL MATCH (student)-[owned:POSSEDE]->(skill)
WITH skill,
     required.niveau AS required_level,
     coalesce(owned.niveau, 0) AS current_level
WHERE current_level < required_level
RETURN
    skill.nom AS competence,
    required_level AS niveau_requis,
    current_level AS niveau_actuel,
    required_level - current_level AS niveau_manquant
ORDER BY competence
"""

EXPLANATION_PATH = """
MATCH p = (student:Etudiant {id: $student_id})
          -[:VISE]->(job:Metier)
          -[:EXIGE]->(skill:Competence)
          <-[:ENSEIGNE]-(formation:Formation {code: $formation_code})
WHERE skill.nom = $skill_name
RETURN p
"""

STUDENT_GRAPH = """
MATCH (student:Etudiant {id: $student_id})
OPTIONAL MATCH (student)-[r]-(connected)
RETURN
    student,
    collect(DISTINCT r) AS relationships,
    collect(DISTINCT connected) AS connected_nodes
"""
