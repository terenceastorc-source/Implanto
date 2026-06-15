"""Page de suivi financier : montant des devis, paiements, reste du.

Outil purement administratif : il aide a suivre l'etat des reglements.
Il n'effectue aucune facturation ni tele-transmission.
"""

from __future__ import annotations

import re
from datetime import date

import streamlit as st

from core.database import init_db
from core.models import DEVIS_STATUTS, MOYENS_PAIEMENT
from core import repository as repo

st.set_page_config(page_title="Suivi financier", layout="wide")
init_db()

st.title("Suivi financier")
st.caption(
    "Suivi administratif des devis et des reglements. Les montants restent "
    "indicatifs et sous la responsabilite du praticien."
)


def _euro(montant: float) -> str:
    return f"{float(montant or 0):,.2f} EUR".replace(",", " ")


# --- Vue d'ensemble ---------------------------------------------------------
finances = repo.list_finances()

total_devis = sum(f["montant_devis"] for f in finances)
total_encaisse = sum(f["total_paye"] for f in finances)
total_reste = sum(f["reste_du"] for f in finances)
# Le "reste du" ne concerne vraiment que les devis acceptes.
reste_accepte = sum(
    f["reste_du"] for f in finances if f["devis_statut"] == "Accepte" and f["reste_du"] > 0
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total devis", _euro(total_devis))
c2.metric("Encaisse", _euro(total_encaisse))
c3.metric("Reste du (tous devis)", _euro(total_reste))
c4.metric("Reste du (devis acceptes)", _euro(reste_accepte))

st.divider()

# --- Tableau de synthese ----------------------------------------------------
st.subheader("Synthese par dossier")

if finances:
    lignes = [
        {
            "Dossier": f"#{f['cas_id']}",
            "Patient": f"{f['prenom']} {f['nom']}",
            "Dent(s)": f.get("dents") or "-",
            "Statut devis": f["devis_statut"],
            "Montant devis": _euro(f["montant_devis"]),
            "Encaisse": _euro(f["total_paye"]),
            "Reste du": _euro(f["reste_du"]),
        }
        for f in finances
    ]
    st.dataframe(lignes, use_container_width=True, hide_index=True)
else:
    st.info("Aucun cas enregistre pour le moment.")

st.divider()

# --- Detail d'un dossier ----------------------------------------------------
st.subheader("Gerer un dossier")

if not finances:
    st.stop()

options = {
    f["cas_id"]: f"#{f['cas_id']} - {f['prenom']} {f['nom']} ({f.get('dents') or '-'})"
    for f in finances
}
cas_id = st.selectbox(
    "Dossier", options=list(options.keys()), format_func=lambda k: options[k]
)
cas = repo.get_cas(cas_id)
fiche = next(f for f in finances if f["cas_id"] == cas_id)

# Montant et statut du devis.
with st.form("form_devis"):
    st.markdown("**Devis**")
    col1, col2 = st.columns(2)
    montant_devis = col1.number_input(
        "Montant du devis (EUR)", min_value=0.0, step=50.0,
        value=float(cas.montant_devis or 0),
        help="Montant total des honoraires presentes au patient.",
    )
    devis_statut = col2.selectbox(
        "Statut du devis", options=DEVIS_STATUTS,
        index=DEVIS_STATUTS.index(cas.devis_statut)
        if cas.devis_statut in DEVIS_STATUTS else 0,
    )
    if st.form_submit_button("Enregistrer le devis", type="primary"):
        repo.set_finance(cas_id, montant_devis, devis_statut)
        st.success("Devis mis a jour.")
        st.rerun()

st.markdown("**Paiements enregistres**")
paiements = repo.list_paiements(cas_id)
total_paye = repo.total_paye(cas_id)
reste = float(cas.montant_devis or 0) - total_paye

m1, m2, m3 = st.columns(3)
m1.metric("Montant devis", _euro(cas.montant_devis))
m2.metric("Encaisse", _euro(total_paye))
m3.metric("Reste du", _euro(reste))

if paiements:
    for p in paiements:
        ligne = st.columns([2, 2, 3, 3, 1])
        ligne[0].write(p.get("date_paiement") or "-")
        ligne[1].write(_euro(p["montant"]))
        ligne[2].write(p.get("moyen") or "-")
        ligne[3].write(p.get("notes") or "")
        if ligne[4].button("Suppr.", key=f"del_pai_{p['id']}"):
            repo.delete_paiement(p["id"])
            st.rerun()
else:
    st.info("Aucun paiement enregistre pour ce dossier.")

# Ajout d'un paiement.
with st.form("form_paiement", clear_on_submit=True):
    st.markdown("**Ajouter un paiement**")
    p1, p2, p3 = st.columns(3)
    date_paiement = p1.text_input(
        "Date", value=date.today().strftime("%d/%m/%Y"), placeholder="JJ/MM/AAAA"
    )
    montant = p2.number_input("Montant (EUR)", min_value=0.0, step=50.0)
    moyen = p3.selectbox("Moyen", options=MOYENS_PAIEMENT)
    notes = st.text_input("Note (facultatif)", placeholder="Ex. : acompte, solde...")

    if st.form_submit_button("Ajouter le paiement", type="primary"):
        erreurs = []
        if montant <= 0:
            erreurs.append("Indiquez un montant superieur a 0.")
        if date_paiement.strip() and not re.match(
            r"^\d{2}/\d{2}/\d{4}$", date_paiement.strip()
        ):
            erreurs.append("La date doit etre au format JJ/MM/AAAA (ou laissee vide).")
        if erreurs:
            for e in erreurs:
                st.error(e)
        else:
            repo.add_paiement(
                cas_id, date_paiement.strip(), montant, moyen, notes.strip()
            )
            st.success("Paiement ajoute.")
            st.rerun()
