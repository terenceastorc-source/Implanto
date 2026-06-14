"""Page de generation des documents administratifs."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.database import init_db
from core import documents as docgen
from core import repository as repo

st.set_page_config(page_title="Documents", layout="wide")
init_db()

st.title("Generation de documents")

etat_pdf = docgen.statut_pdf()
if etat_pdf["disponible"]:
    st.caption("PDF actif : " + etat_pdf["detail"])
else:
    st.info(etat_pdf["detail"])

patients = repo.list_patients()
if not patients:
    st.warning("Creez d'abord un patient et un cas.")
    st.stop()

patient_map = {p.id: p.nom_complet for p in patients}
patient_id = st.selectbox(
    "Patient", options=list(patient_map.keys()), format_func=lambda k: patient_map[k]
)

cas_list = repo.list_cas(patient_id=patient_id)
if not cas_list:
    st.warning("Ce patient n'a aucun cas. Creez-en un dans la page Cas implantaires.")
    st.stop()

cas_map = {c.id: c.libelle for c in cas_list}
cas_id = st.selectbox("Cas", options=list(cas_map.keys()), format_func=lambda k: cas_map[k])

patient = repo.get_patient(patient_id)
cas = repo.get_cas(cas_id)

st.caption(f"Reference du dossier : **{docgen.reference_dossier(patient, cas)}**")

templates = docgen.list_templates()
type_doc = st.selectbox(
    "Type de document", options=list(templates.keys()), format_func=lambda k: templates[k]
)

extra: dict = {}

# --- Champs specifiques selon le type de document ---------------------------
if type_doc == "devis":
    st.subheader("Lignes du devis")
    st.caption("Renseignez les actes, leurs honoraires et la base de remboursement.")
    actes_defaut = [a.strip() for a in cas.actes_prevus.split(",") if a.strip()]
    base_rows = [
        {"libelle": a, "dent": cas.dents, "honoraires": 0.0, "base_remboursement": 0.0}
        for a in actes_defaut
    ] or [{"libelle": "", "dent": cas.dents, "honoraires": 0.0, "base_remboursement": 0.0}]
    lignes = st.data_editor(
        base_rows,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "libelle": st.column_config.TextColumn("Acte"),
            "dent": st.column_config.TextColumn("Dent"),
            "honoraires": st.column_config.NumberColumn("Honoraires (EUR)", min_value=0.0, step=10.0),
            "base_remboursement": st.column_config.NumberColumn("Base remb. (EUR)", min_value=0.0, step=10.0),
        },
        key="editeur_devis",
    )
    lignes = [l for l in lignes if str(l.get("libelle", "")).strip()]
    extra["lignes"] = lignes
    extra["total_honoraires"] = sum(float(l.get("honoraires") or 0) for l in lignes)
    extra["total_base"] = sum(float(l.get("base_remboursement") or 0) for l in lignes)
    extra["validite_jours"] = st.number_input("Validite du devis (jours)", value=180, step=30)
    if lignes:
        st.metric("Total honoraires", f"{extra['total_honoraires']:.2f} EUR")

elif type_doc == "courrier_patient":
    extra["formule_appel"] = st.text_input("Formule d'appel", value="Cher patient, chere patiente,")
    extra["corps_libre"] = st.text_area(
        "Corps du courrier (laisser vide pour le texte par defaut)", height=140
    )

elif type_doc == "courrier_correspondant":
    extra["correspondant_nom"] = st.text_input("Nom du correspondant", value="Dr ...")
    extra["correspondant_adresse"] = st.text_input("Adresse du correspondant")
    extra["corps_libre"] = st.text_area("Corps du courrier (optionnel)", height=140)

elif type_doc == "compte_rendu_operatoire":
    extra["anesthesie"] = st.text_input("Anesthesie", value="Anesthesie locale.")
    extra["deroulement"] = st.text_area("Deroulement de l'intervention", height=120)
    extra["materiel"] = st.text_area(
        "Materiel implante (marque, reference, diametre, longueur, lot)", height=80
    )
    extra["suites"] = st.text_area("Suites et consignes", height=80)

elif type_doc in ("instructions_preop", "instructions_postop"):
    extra["consignes_specifiques"] = st.text_area("Consignes specifiques (optionnel)", height=100)

# --- Generation -------------------------------------------------------------
clean_extra = {k: v for k, v in extra.items() if v not in ("", None)}

if st.button("Generer le document", type="primary", use_container_width=True):
    resultat = docgen.generer_document(patient, cas, type_doc, extra=clean_extra)
    repo.record_document(
        cas_id=cas.id, type_=type_doc, titre=resultat["titre"],
        chemin=resultat["pdf_path"] or resultat["html_path"], format_=resultat["format"],
    )
    # Le resultat est conserve en session pour survivre au rerun declenche par
    # les boutons de telechargement (sinon l'apercu et les fichiers disparaissent).
    st.session_state["dernier_document"] = resultat

# --- Affichage du dernier document genere (persiste apres rerun) ------------
resultat = st.session_state.get("dernier_document")
if resultat:
    st.divider()
    st.success(f"Document genere : {resultat['titre']} ({resultat['format'].upper()}).")

    html_path = Path(resultat["html_path"])
    cols = st.columns(2)
    if html_path.exists():
        cols[0].download_button(
            "Telecharger le HTML", data=html_path.read_bytes(),
            file_name=html_path.name, mime="text/html", use_container_width=True,
        )
    if resultat["pdf_path"] and Path(resultat["pdf_path"]).exists():
        pdf_path = Path(resultat["pdf_path"])
        cols[1].download_button(
            "Telecharger le PDF", data=pdf_path.read_bytes(),
            file_name=pdf_path.name, mime="application/pdf", use_container_width=True,
        )
    else:
        cols[1].caption("Pour un PDF : ouvrez le HTML et imprimez-le en PDF depuis le navigateur.")

    with st.expander("Apercu du document", expanded=True):
        st.components.v1.html(resultat["html"], height=600, scrolling=True)

    st.caption(f"Fichier enregistre dans : {html_path.parent}")

# --- Historique des documents du cas ----------------------------------------
st.divider()
st.subheader("Documents deja generes pour ce cas")
docs = repo.list_documents(cas.id)
if docs:
    st.dataframe(
        [{"Type": d["titre"], "Format": (d["format"] or "").upper(),
          "Date": d["created_at"], "Fichier": d["chemin"]} for d in docs],
        use_container_width=True, hide_index=True,
    )
else:
    st.info("Aucun document genere pour ce cas pour l'instant.")
