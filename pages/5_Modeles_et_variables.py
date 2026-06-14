"""Page d'aide : liste des modeles et des variables disponibles."""

from __future__ import annotations

import streamlit as st

from core import config
from core import documents as docgen

st.set_page_config(page_title="Modeles et variables", layout="wide")

st.title("Modeles et variables")
st.caption(
    "Les modeles sont des fichiers texte modifiables, situes dans le dossier "
    f"`{config.TEMPLATES_DIR}`. Adaptez-y librement les formulations : vos modifications "
    "s'appliquent a tous les documents de ce type."
)

st.info(
    "Une variable manquante ne bloque pas la generation : elle s'affiche simplement "
    "vide dans le document.",
)

# --- Variables communes a tous les documents --------------------------------
st.header("Variables disponibles dans tous les modeles")
st.dataframe(
    [{"Variable": "{{ " + nom + " }}", "Description": desc} for nom, desc in docgen.DOCUMENT_VARIABLES],
    use_container_width=True, hide_index=True,
)

# --- Modeles et variables specifiques ---------------------------------------
st.header("Modeles detectes et variables specifiques")
templates = docgen.list_templates()
for cle, libelle in templates.items():
    with st.expander(f"{libelle}  -  templates/{cle}.html.j2"):
        specifiques = docgen.VARIABLES_SPECIFIQUES.get(cle)
        if specifiques:
            st.write("Variables specifiques (saisies au moment de la generation) :")
            st.dataframe(
                [{"Variable": "{{ " + nom + " }}", "Description": desc} for nom, desc in specifiques],
                use_container_width=True, hide_index=True,
            )
        else:
            st.write("Ce modele utilise uniquement les variables communes ci-dessus.")

# --- Rappel du style commun -------------------------------------------------
st.header("Apparence commune")
st.markdown(
    "Le fichier `templates/_base.html.j2` definit l'en-tete, le pied de page "
    "(reference du dossier, date de generation, version, avertissement) et le style "
    "commun a tous les documents. Modifiez-le pour changer l'apparence en une seule fois."
)
