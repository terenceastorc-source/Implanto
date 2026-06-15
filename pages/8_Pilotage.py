"""Tableau de bord de pilotage : activite, conversion des devis, CA previsionnel.

Indicateurs administratifs uniquement (aucune donnee envoyee a l'externe).
Ils sont calcules a partir des cas, devis et paiements saisis localement.
"""

from __future__ import annotations

import streamlit as st

from core.database import init_db
from core.models import STATUTS
from core import repository as repo

st.set_page_config(page_title="Pilotage", layout="wide")
init_db()

st.title("Pilotage de l'activite")
st.caption(
    "Vue d'ensemble administrative du cabinet : volume de dossiers, conversion "
    "des devis et suivi des encaissements. Donnees locales uniquement."
)


def _euro(montant: float) -> str:
    return f"{float(montant or 0):,.2f} EUR".replace(",", " ")


patients = repo.list_patients()
cas = repo.list_cas()
finances = repo.list_finances()
stats_statut = repo.compter_cas_par_statut()

# --- Indicateurs d'activite -------------------------------------------------
st.subheader("Activite")
a1, a2, a3, a4 = st.columns(4)
a1.metric("Patients", len(patients))
a2.metric("Cas implantaires", len(cas))
chirurgies_realisees = sum(
    stats_statut.get(s, 0) for s in ("Chirurgie realisee", "Prothese en cours", "Termine")
)
a3.metric("Chirurgies realisees", chirurgies_realisees)
a4.metric("Dossiers termines", stats_statut.get("Termine", 0))

st.divider()

# --- Conversion des devis ---------------------------------------------------
st.subheader("Conversion des devis")

devis_envoyes = [f for f in finances if f["devis_statut"] in ("Envoye", "Accepte", "Refuse")]
devis_acceptes = [f for f in finances if f["devis_statut"] == "Accepte"]
devis_refuses = [f for f in finances if f["devis_statut"] == "Refuse"]
nb_envoyes = len(devis_envoyes)
taux_conversion = (len(devis_acceptes) / nb_envoyes * 100) if nb_envoyes else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Devis envoyes", nb_envoyes)
c2.metric("Devis acceptes", len(devis_acceptes))
c3.metric("Devis refuses", len(devis_refuses))
c4.metric("Taux de conversion", f"{taux_conversion:.0f} %")

if nb_envoyes == 0:
    st.info(
        "Renseignez le statut des devis (page Suivi financier) pour calculer "
        "votre taux de conversion."
    )

st.divider()

# --- Chiffre d'affaires (previsionnel et encaisse) --------------------------
st.subheader("Chiffre d'affaires")

ca_accepte = sum(f["montant_devis"] for f in devis_acceptes)
ca_encaisse = sum(f["total_paye"] for f in finances)
ca_reste = sum(f["reste_du"] for f in devis_acceptes if f["reste_du"] > 0)
ca_en_attente = sum(
    f["montant_devis"] for f in finances if f["devis_statut"] == "Envoye"
)

ca1, ca2, ca3, ca4 = st.columns(4)
ca1.metric("CA accepte", _euro(ca_accepte))
ca2.metric("Encaisse", _euro(ca_encaisse))
ca3.metric("Reste a encaisser", _euro(ca_reste))
ca4.metric("Devis en attente", _euro(ca_en_attente))

st.caption(
    "CA accepte = somme des devis acceptes. Encaisse = paiements enregistres. "
    "Reste a encaisser = devis acceptes non encore soldes."
)

st.divider()

# --- Repartition des dossiers par statut ------------------------------------
st.subheader("Repartition des dossiers par statut")
lignes_statut = [
    {"Statut": s, "Dossiers": stats_statut.get(s, 0)}
    for s in STATUTS if stats_statut.get(s, 0)
]
if lignes_statut:
    st.bar_chart(lignes_statut, x="Statut", y="Dossiers")
    st.dataframe(lignes_statut, use_container_width=True, hide_index=True)
else:
    st.info("Aucun cas enregistre pour le moment.")
