"""Page de gestion des cas implantaires."""

from __future__ import annotations

import re

import streamlit as st

from core.database import init_db
from core.models import ACTES, STATUTS, Cas
from core import documents as docgen
from core import repository as repo

st.set_page_config(page_title="Cas implantaires", layout="wide")
init_db()

st.title("Cas implantaires")

patients = repo.list_patients()
if not patients:
    st.warning("Creez d'abord un patient dans la page Patients.")
    st.stop()

patient_map = {p.id: p.nom_complet for p in patients}
patient_id = st.selectbox(
    "Patient", options=list(patient_map.keys()), format_func=lambda k: patient_map[k]
)

cas_existants = repo.list_cas(patient_id=patient_id)
options = {0: "+ Nouveau cas"}
options.update({c.id: c.libelle for c in cas_existants})
choix = st.selectbox("Cas", options=list(options.keys()), format_func=lambda k: options[k])

cas = repo.get_cas(choix) if choix else Cas(patient_id=patient_id)

if cas.id:
    patient = repo.get_patient(patient_id)
    st.caption(f"Reference du dossier : **{docgen.reference_dossier(patient, cas)}**")

# --- Formulaire -------------------------------------------------------------
with st.form("form_cas"):
    dents = st.text_input(
        "Dent(s) concernee(s)", value=cas.dents,
        placeholder="Ex. : 16, 26 ou secteur 4",
        help="Notation libre. Indiquez la ou les dents, ou le secteur concerne.",
    )

    actes_existants = [a.strip() for a in cas.actes_prevus.split(",") if a.strip()]
    actes_connus = [a for a in actes_existants if a in ACTES]
    actes_libres = [a for a in actes_existants if a not in ACTES]

    actes_select = st.multiselect(
        "Type d'acte envisage", options=ACTES, default=actes_connus,
        help="Selectionnez un ou plusieurs actes. Ajoutez les actes specifiques ci-dessous.",
    )
    actes_autres = st.text_input(
        "Autres actes (separes par des virgules)", value=", ".join(actes_libres)
    )

    etapes = st.text_area(
        "Etapes prevues", value=cas.etapes, height=100,
        placeholder="Ex. : extraction, cicatrisation 8 sem., pose implant, prothese a 3 mois",
        help="Decrivez la sequence administrative et clinique prevue.",
    )

    c1, c2 = st.columns(2)
    date_chirurgie = c1.text_input(
        "Date de chirurgie", value=cas.date_chirurgie, placeholder="JJ/MM/AAAA",
        help="Laissez vide si la date n'est pas encore planifiee.",
    )
    statut = c2.selectbox(
        "Statut du dossier", options=STATUTS,
        index=STATUTS.index(cas.statut) if cas.statut in STATUTS else 0,
        help="Faites evoluer le statut au fil de l'avancement du dossier.",
    )

    st.markdown("**Suivi / rappel**")
    s1, s2 = st.columns([2, 1])
    prochaine_action = s1.text_input(
        "Prochaine action a faire", value=cas.prochaine_action,
        placeholder="Ex. : relancer la mutuelle, planifier la chirurgie, controle cicatrisation",
        help="Action administrative a ne pas oublier. Apparait dans les rappels de l'accueil.",
    )
    date_echeance = s2.text_input(
        "Echeance", value=cas.date_echeance, placeholder="JJ/MM/AAAA",
        help="Date limite/rappel pour la prochaine action.",
    )

    notes = st.text_area("Notes du cas", value=cas.notes, height=100)

    enregistrer = st.form_submit_button(
        "Enregistrer le cas", use_container_width=True, type="primary"
    )

if enregistrer:
    erreurs = []
    if not dents.strip():
        erreurs.append("Indiquez au moins la (les) dent(s) concernee(s).")
    if date_chirurgie.strip() and not re.match(r"^\d{2}/\d{2}/\d{4}$", date_chirurgie.strip()):
        erreurs.append("La date de chirurgie doit etre au format JJ/MM/AAAA (ou laissee vide).")
    if date_echeance.strip() and not re.match(r"^\d{2}/\d{2}/\d{4}$", date_echeance.strip()):
        erreurs.append("L'echeance doit etre au format JJ/MM/AAAA (ou laissee vide).")

    if erreurs:
        for e in erreurs:
            st.error(e)
    else:
        actes = actes_select + [a.strip() for a in actes_autres.split(",") if a.strip()]
        c = Cas(
            id=cas.id, patient_id=patient_id, dents=dents.strip(),
            actes_prevus=", ".join(actes), etapes=etapes.strip(),
            date_chirurgie=date_chirurgie.strip(), statut=statut, notes=notes.strip(),
            prochaine_action=prochaine_action.strip(), date_echeance=date_echeance.strip(),
        )
        if cas.id:
            repo.update_cas(c)
            st.success("Cas mis a jour.")
        else:
            new_id = repo.create_cas(c)
            st.success(
                f"Cas cree (#{new_id}). Generez ses documents dans la page Documents."
            )
        st.rerun()

# --- Suppression securisee --------------------------------------------------
if choix:
    with st.expander("Supprimer ce cas"):
        st.warning(
            "La suppression efface definitivement ce cas et l'historique de ses "
            "documents. Cette action est irreversible."
        )
        confirme = st.checkbox("Je confirme vouloir supprimer ce cas.")
        if st.button("Supprimer definitivement", disabled=not confirme):
            repo.delete_cas(choix)
            st.success("Cas supprime.")
            st.rerun()
