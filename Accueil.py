"""Point d'entree de l'application Streamlit : tableau de bord.

Lancement :  streamlit run Accueil.py
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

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

# Raccourcis vers les actions les plus frequentes (gain de temps).
liens = st.columns(4)
liens[0].page_link("pages/00_Ma_journee.py", label="Ma journee")
liens[1].page_link("pages/0_Dossier_express.py", label="Nouveau dossier express")
liens[2].page_link("pages/10_Relances.py", label="Relances du jour")
liens[3].page_link("pages/3_Documents.py", label="Generer des documents")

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

# --- Rappels et echeances (actionnables) ------------------------------------
st.subheader("Rappels et echeances")
st.caption(
    "Traitez vos rappels sans quitter l'accueil : marquez une action faite, "
    "reportez-la d'une semaine, ou ouvrez directement le dossier."
)
aujourd_hui = date.today()
echeances = repo.list_echeances()

# Tri : actions datees d'abord (de la plus urgente a la plus lointaine), puis
# les actions sans date. date.max sert de cle de tri pour les ranger en dernier.
items = []
for e in echeances:
    d = _parse_date(e.get("date_echeance", ""))
    if d is None:
        categorie, cle_tri = "sans_date", date.max
    elif d < aujourd_hui:
        categorie, cle_tri = "retard", d
    else:
        categorie, cle_tri = "avenir", d
    items.append((cle_tri, categorie, d, e))

items.sort(key=lambda x: x[0])
nb_retard = sum(1 for _, cat, _, _ in items if cat == "retard")

if nb_retard:
    st.error(f"{nb_retard} action(s) en retard a traiter.")

if items:
    entete = st.columns([3, 2, 4, 2, 3])
    for col, titre in zip(
        entete, ["Patient", "Dossier", "Action a faire", "Echeance", "Actions"]
    ):
        col.markdown(f"**{titre}**")

    for _, categorie, d, e in items:
        cas_id = e["cas_id"]
        ligne = st.columns([3, 2, 4, 2, 3])
        ligne[0].write(f"{e['prenom']} {e['nom']}")
        ligne[1].write(f"#{cas_id} ({e.get('dents') or '-'})")
        ligne[2].write(e.get("prochaine_action") or "-")
        echeance_txt = e.get("date_echeance") or "-"
        if categorie == "retard":
            ligne[3].markdown(f":red[{echeance_txt}]")
        else:
            ligne[3].write(echeance_txt)

        boutons = ligne[4].columns(3)
        if boutons[0].button("Fait", key=f"fait_{cas_id}", help="Marquer l'action comme faite"):
            repo.set_suivi(cas_id, "", "")
            st.rerun()
        if boutons[1].button("+7j", key=f"report_{cas_id}", help="Reporter de 7 jours"):
            base = d if (d and d >= aujourd_hui) else aujourd_hui
            nouvelle = (base + timedelta(days=7)).strftime("%d/%m/%Y")
            repo.set_suivi(cas_id, e.get("prochaine_action") or "", nouvelle)
            st.rerun()
        if boutons[2].button("Ouvrir", key=f"open_{cas_id}", help="Ouvrir le dossier"):
            st.session_state["focus_patient_id"] = e["patient_id"]
            st.session_state["focus_cas_id"] = cas_id
            st.switch_page("pages/2_Cas_implantaires.py")
else:
    st.info(
        "Aucun rappel. Ajoutez une 'prochaine action' et une echeance sur un cas "
        "(page Cas implantaires) pour la voir apparaitre ici."
    )

st.divider()

# --- Chirurgies a venir : controle administratif ----------------------------
st.subheader("Chirurgies a venir : controle administratif")
st.caption(
    "Verification automatique, pour chaque chirurgie planifiee, que le dossier "
    "administratif est complet : devis accepte, consentement et instructions "
    "pre-operatoires generes. Controle purement administratif."
)

chirurgies = []
for c in cas:
    d = _parse_date(c.date_chirurgie)
    if d is not None and d >= aujourd_hui:
        chirurgies.append((d, c))
chirurgies.sort(key=lambda x: x[0])

if chirurgies:
    patients_par_id = {p.id: p for p in patients}
    for d, c in chirurgies:
        p = patients_par_id.get(c.patient_id)
        if p is None:
            continue
        docs_generes = repo.types_documents_generes(c.id)
        manques = []
        if c.devis_statut != "Accepte":
            manques.append(f"devis non accepte ({c.devis_statut.lower()})")
        if "consentement" not in docs_generes:
            manques.append("consentement non genere")
        if "instructions_preop" not in docs_generes:
            manques.append("instructions pre-op non generees")

        ligne = st.columns([2, 3, 4, 2])
        ligne[0].write(f"**{d.strftime('%d/%m/%Y')}**")
        ligne[1].write(f"{p.nom_complet} - {c.dents or 'dents a preciser'}")
        if manques:
            ligne[2].markdown(f":orange[A completer : {', '.join(manques)}]")
        else:
            ligne[2].markdown(":green[Dossier administratif complet]")
        if ligne[3].button("Ouvrir", key=f"chir_{c.id}", help="Ouvrir le dossier"):
            st.session_state["focus_patient_id"] = c.patient_id
            st.session_state["focus_cas_id"] = c.id
            st.switch_page("pages/2_Cas_implantaires.py")
else:
    st.info(
        "Aucune chirurgie planifiee. Renseignez la date de chirurgie d'un cas "
        "pour activer le controle automatique du dossier."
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
