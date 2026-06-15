"""Point d'entree de l'application Streamlit : tableau de bord.

Lancement :  streamlit run Accueil.py
"""

from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from core import config
from core.database import init_db
from core import documents as docgen
from core.models import STATUTS
from core import repository as repo


def _parse_date(texte: str) -> date | None:
    """Convertit une date JJ/MM/AAAA en objet date (ou None si invalide)."""
    try:
        return datetime.strptime((texte or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


st.set_page_config(page_title="Cabinet Implanto - Administratif", layout="wide")

# Initialisation de la base au premier lancement.
init_db()

st.title("Gestion administrative - Implantologie")
st.caption(
    "Outil local d'aide a la gestion administrative des cas implantaires. "
    "Il n'etablit aucun diagnostic et ne remplace pas le jugement clinique du praticien."
)

settings = config.load_settings()
patients = repo.list_patients()
cas = repo.list_cas()
stats = repo.compter_cas_par_statut()

# --- Indicateurs principaux -------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Patients", len(patients))
c2.metric("Cas implantaires", len(cas))
c3.metric("Cas a preparer", stats.get("A preparer", 0))
c4.metric("Chirurgies prevues", stats.get("Chirurgie prevue", 0))

st.divider()

# --- Rappels et echeances ---------------------------------------------------
st.subheader("Rappels et echeances")
aujourd_hui = date.today()
echeances = repo.list_echeances()
# Tri : les actions datees d'abord (du plus urgent au plus lointain), puis les
# actions sans date. Les echeances depassees sont signalees.
en_retard, a_venir, sans_date = [], [], []
for e in echeances:
    d = _parse_date(e.get("date_echeance", ""))
    ligne = {
        "Patient": f"{e['prenom']} {e['nom']}",
        "Cas": f"#{e['cas_id']} ({e.get('dents') or '-'})",
        "Action a faire": e.get("prochaine_action") or "-",
        "Echeance": e.get("date_echeance") or "-",
        "Statut": e.get("statut", ""),
    }
    if d is None:
        sans_date.append(ligne)
    elif d < aujourd_hui:
        ligne["Echeance"] = f"{e['date_echeance']} (en retard)"
        en_retard.append((d, ligne))
    else:
        a_venir.append((d, ligne))

en_retard.sort(key=lambda x: x[0])
a_venir.sort(key=lambda x: x[0])
lignes_echeances = [l for _, l in en_retard] + [l for _, l in a_venir] + sans_date

if en_retard:
    st.error(f"{len(en_retard)} action(s) en retard a traiter.")
if lignes_echeances:
    st.dataframe(lignes_echeances, use_container_width=True, hide_index=True)
else:
    st.info(
        "Aucun rappel. Ajoutez une 'prochaine action' et une echeance sur un cas "
        "(page Cas implantaires) pour la voir apparaitre ici."
    )

st.divider()

col_gauche, col_droite = st.columns(2)

# --- Repartition par statut -------------------------------------------------
with col_gauche:
    st.subheader("Repartition des cas par statut")
    lignes = [{"Statut": s, "Cas": stats.get(s, 0)} for s in STATUTS if stats.get(s, 0)]
    if lignes:
        st.dataframe(lignes, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun cas enregistre pour le moment.")

# --- Documents recents ------------------------------------------------------
with col_droite:
    st.subheader("Documents recemment generes")
    recents = repo.list_recent_documents(limit=8)
    if recents:
        st.dataframe(
            [
                {
                    "Document": d["titre"],
                    "Patient": f"{d['prenom']} {d['nom']}",
                    "Format": (d["format"] or "").upper(),
                    "Date": d["created_at"],
                }
                for d in recents
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Aucun document genere pour l'instant.")

st.divider()

# --- Aide au demarrage ------------------------------------------------------
st.subheader("Par ou commencer")
st.markdown(
    """
1. **Parametres** - renseignez les coordonnees du cabinet (en-tete des documents) et gerez vos **sauvegardes**.
2. **Patients** - creez et gerez vos fiches patients (donnees stockees uniquement sur ce poste).
3. **Cas implantaires** - pour chaque patient, ouvrez un cas (dents, actes, etapes, statut).
4. **Documents** - generez devis, consentement, courriers, comptes rendus et checklists.
5. **Modeles et variables** - consultez les variables disponibles pour personnaliser les modeles.

Utilisez le menu de gauche pour naviguer.
"""
)

# --- Etat de l'outil --------------------------------------------------------
etat_pdf = docgen.statut_pdf()
cols = st.columns(2)
cols[0].info(
    "Confidentialite : toutes les donnees restent sur votre ordinateur "
    "(base SQLite locale, aucun envoi vers un service externe)."
)
cols[1].info("PDF : " + etat_pdf["detail"])

if not config.SETTINGS_PATH.exists():
    st.warning(
        "Pensez a renseigner les coordonnees du cabinet dans la page Parametres "
        "avant de generer vos premiers documents."
    )
