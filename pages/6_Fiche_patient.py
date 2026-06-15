"""Vue patient 360 : recherche rapide et fiche complete d'un patient.

Regroupe sur un seul ecran les coordonnees du patient, son parcours (cas et
progression du statut) et tous les documents generes, pour retrouver et
consulter une situation en quelques secondes.
"""

from __future__ import annotations

import streamlit as st

from core.database import init_db
from core import documents as docgen
from core.models import STATUTS
from core import repository as repo

st.set_page_config(page_title="Fiche patient", layout="wide")
init_db()

st.title("Fiche patient (vue 360)")

patients = repo.list_patients()
if not patients:
    st.warning("Aucun patient. Creez-en un dans la page Patients.")
    st.stop()

# --- Recherche rapide -------------------------------------------------------
recherche = st.text_input(
    "Recherche rapide", placeholder="Tapez un nom, un prenom...",
    help="Filtre la liste des patients en temps reel.",
)
terme = recherche.strip().lower()
filtres = [
    p for p in patients
    if not terme or terme in p.nom_complet.lower()
] or patients

if terme and not any(terme in p.nom_complet.lower() for p in patients):
    st.info("Aucun patient ne correspond a cette recherche. Liste complete affichee.")

patient_id = st.selectbox(
    "Patient", options=[p.id for p in filtres],
    format_func=lambda k: next(p.nom_complet for p in filtres if p.id == k),
)
patient = repo.get_patient(patient_id)

# --- Coordonnees ------------------------------------------------------------
st.divider()
st.header(patient.nom_complet)
c1, c2, c3 = st.columns(3)
c1.markdown(f"**Date de naissance**\n\n{patient.date_naissance or '-'}")
c2.markdown(f"**Telephone**\n\n{patient.telephone or '-'}")
c3.markdown(f"**Email**\n\n{patient.email or '-'}")
if patient.notes:
    st.markdown(f"**Notes**\n\n{patient.notes}")

# --- Parcours et documents par cas ------------------------------------------
cas_list = repo.list_cas(patient_id=patient_id)
st.divider()
st.subheader(f"Parcours implantaire ({len(cas_list)} cas)")

if not cas_list:
    st.info("Aucun cas pour ce patient. Creez-en un dans la page Cas implantaires.")
else:
    for cas in cas_list:
        reference = docgen.reference_dossier(patient, cas)
        with st.expander(f"{cas.libelle} - {cas.statut}", expanded=(len(cas_list) == 1)):
            st.caption(f"Reference : {reference}")

            ca, cb = st.columns(2)
            ca.markdown(f"**Dent(s)** : {cas.dents or '-'}")
            ca.markdown(f"**Actes prevus** : {cas.actes_prevus or '-'}")
            cb.markdown(f"**Date de chirurgie** : {cas.date_chirurgie or '-'}")
            cb.markdown(f"**Etapes** : {cas.etapes or '-'}")

            if cas.prochaine_action or cas.date_echeance:
                st.info(
                    f"Prochaine action : {cas.prochaine_action or '-'}"
                    + (f" (echeance {cas.date_echeance})" if cas.date_echeance else "")
                )

            # Progression du statut (timeline simple, purement administrative).
            try:
                position = STATUTS.index(cas.statut)
            except ValueError:
                position = -1
            etapes_affichees = []
            for i, s in enumerate(STATUTS):
                if i < position:
                    etapes_affichees.append(f"[x] {s}")
                elif i == position:
                    etapes_affichees.append(f"**> {s}**")
                else:
                    etapes_affichees.append(f"[ ] {s}")
            st.markdown("**Avancement** : " + "  -  ".join(etapes_affichees))

            # Documents generes pour ce cas.
            docs = repo.list_documents(cas.id)
            if docs:
                st.markdown("**Documents generes**")
                st.dataframe(
                    [
                        {
                            "Type": d["titre"], "Format": (d["format"] or "").upper(),
                            "Date": d["created_at"], "Fichier": d["chemin"],
                        }
                        for d in docs
                    ],
                    use_container_width=True, hide_index=True,
                )
            else:
                st.caption("Aucun document genere pour ce cas. Allez dans la page Documents.")
