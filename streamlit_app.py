import json
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Parcours de formation", page_icon="🎓")
st.title("Recommandation intelligente de parcours")
st.caption("Explorez les lacunes, les recommandations et le graphe étudiant.")

try:
    students = requests.get(f"{API_URL}/etudiants", timeout=5).json()
except requests.RequestException as exc:
    st.error(f"API indisponible : {exc}")
    st.stop()

if not students:
    st.info("Aucun étudiant trouvé. Lancez d'abord scripts/seed.py.")
    st.stop()

labels = {f"{student['name']} — {student['email']}": student["id"] for student in students}
selected = st.selectbox("Étudiant", list(labels))
student_id = labels[selected]

if st.button("Afficher les recommandations"):
    try:
        recommendation = requests.get(
            f"{API_URL}/etudiants/{student_id}/recommandations", timeout=15
        ).json()
        st.subheader(f"Objectif : {recommendation['metier_cible']}")
        st.write("Lacunes")
        st.dataframe(recommendation["lacunes"], use_container_width=True)
        st.write("Formations recommandées")
        for item in recommendation["recommandations"]:
            ordered = " → ".join(course["title"] for course in item["parcours"])
            st.caption(f"Parcours préalable : {ordered}")
            st.markdown(f"**{item['formation']['title']}** — {item['formation']['duration']} h")
            st.write(item["explication"])
            st.json(item["chemin"])
        graph = requests.get(f"{API_URL}/graph/etudiants/{student_id}", timeout=15).json()
        st.write(f"Graphe : {len(graph['nodes'])} nœuds, {len(graph['edges'])} relations")
        node_ids = {
            node["id"]: f"n{index}" for index, node in enumerate(graph["nodes"])
        }
        diagram = ["digraph {"]
        for node in graph["nodes"]:
            props = node["properties"]
            label = props.get("title") or props.get("name") or props.get("nom") or props.get("code")
            label = label or ", ".join(node["labels"])
            diagram.append(f"  {node_ids[node['id']]} [label={json.dumps(label, ensure_ascii=False)}];")
        for edge in graph["edges"]:
            if edge["source"] in node_ids and edge["target"] in node_ids:
                diagram.append(
                    f"  {node_ids[edge['source']]} -> {node_ids[edge['target']]} "
                    f"[label={json.dumps(edge['type'], ensure_ascii=False)}];"
                )
        diagram.append("}")
        st.graphviz_chart("\n".join(diagram))
        st.json(graph)
    except requests.RequestException as exc:
        st.error(f"Erreur lors de l'appel API : {exc}")
