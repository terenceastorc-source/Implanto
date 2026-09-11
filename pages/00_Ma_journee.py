"""Ma journee : tout ce qu'il y a a faire aujourd'hui, sur un seul ecran.

Regroupe les chirurgies du jour (avec l'etat du dossier administratif), les
rappels dus ou en retard et les devis en attente de reponse. Une feuille de
journee imprimable peut etre telechargee pour travailler papier en main.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import streamlit as st

from core import config
from core.database import init_db
from core import documents as docgen
from core import repository as repo

st.set_page_config(page_title="Ma journee", layout="wide")
init_db()

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = [
    "janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
    "aout", "septembre", "octobre", "novembre", "decembre",
]


def _parse_date(texte: str) -> date | None:
    try:
        return datetime.strptime((texte or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


aujourd_hui = date.today()
date_complete = (
    f"{JOURS[aujourd_hui.weekday()].capitalize()} {aujourd_hui.day} "
    f"{MOIS[aujourd_hui.month - 1]} {aujourd_hui.year}"
)

st.title("Ma journee")
st.caption(f"{date_complete} - l'essentiel a traiter, sur un seul ecran.")

patients = repo.list_patients()
patients_par_id = {p.id: p for p in patients}
tous_cas = repo.list_cas()

# --- Collecte des elements du jour ------------------------------------------
chirurgies_jour = []
chirurgies_semaine = []
for c in tous_cas:
    d = _parse_date(c.date_chirurgie)
    if d == aujourd_hui:
        chirurgies_jour.append(c)
    elif d and aujourd_hui < d <= aujourd_hui + timedelta(days=7):
        chirurgies_semaine.append((d, c))
chirurgies_semaine.sort(key=lambda x: x[0])

rappels_du_jour = []
for e in repo.list_echeances():
    d = _parse_date(e.get("date_echeance", ""))
    if d is not None and d <= aujourd_hui:
        rappels_du_jour.append((d, e))
rappels_du_jour.sort(key=lambda x: x[0])

devis_attente = [c for c in tous_cas if c.devis_statut == "Envoye"]


def _etat_dossier(c) -> str:
    """Resume l'etat administratif d'un dossier avant chirurgie."""
    docs = repo.types_documents_generes(c.id)
    manques = []
    if c.devis_statut != "Accepte":
        manques.append("devis non accepte")
    if "consentement" not in docs:
        manques.append("consentement non genere")
    if "instructions_preop" not in docs:
        manques.append("instructions pre-op non generees")
    return "Complet" if not manques else "A completer : " + ", ".join(manques)


# --- Indicateurs -------------------------------------------------------------
m1, m2, m3, m4 = st.columns(4)
m1.metric("Chirurgies aujourd'hui", len(chirurgies_jour))
m2.metric("Chirurgies sous 7 jours", len(chirurgies_semaine))
m3.metric("Rappels a traiter", len(rappels_du_jour))
m4.metric("Devis en attente", len(devis_attente))

# --- Feuille de journee imprimable -------------------------------------------
settings = config.load_settings()
contexte = {
    **settings,
    "date_jour_complet": date_complete,
    "date_jour": aujourd_hui.strftime("%d/%m/%Y"),
    "date_generation": datetime.now().strftime("%d/%m/%Y a %H:%M"),
    "version_outil": config.APP_VERSION,
    "avertissement": docgen.AVERTISSEMENT_STANDARD,
    "chirurgies": [
        {
            "patient": patients_par_id[c.patient_id].nom_complet,
            "dents": c.dents or "-",
            "actes": c.actes_prevus or "-",
            "etat_dossier": _etat_dossier(c),
        }
        for c in chirurgies_jour
        if c.patient_id in patients_par_id
    ],
    "rappels": [
        {
            "patient": f"{e['prenom']} {e['nom']}",
            "action": e.get("prochaine_action") or "-",
            "echeance": e.get("date_echeance") or "-",
        }
        for _, e in rappels_du_jour
    ],
    "devis_attente": [
        {
            "patient": patients_par_id[c.patient_id].nom_complet,
            "dents": c.dents or "-",
            "montant": c.montant_devis,
        }
        for c in devis_attente
        if c.patient_id in patients_par_id
    ],
}
feuille_html = docgen.render_html("feuille_jour", contexte)
st.download_button(
    "Telecharger la feuille de journee (imprimable)",
    data=feuille_html.encode("utf-8"),
    file_name=f"feuille_jour_{aujourd_hui.strftime('%Y%m%d')}.html",
    mime="text/html",
    help="Recapitulatif du jour a imprimer : chirurgies, rappels, devis en attente.",
)

st.divider()

# --- Chirurgies --------------------------------------------------------------
st.subheader("Chirurgies aujourd'hui")
if chirurgies_jour:
    for c in chirurgies_jour:
        p = patients_par_id.get(c.patient_id)
        if p is None:
            continue
        ligne = st.columns([3, 5, 2])
        ligne[0].write(f"**{p.nom_complet}** - {c.dents or 'dents a preciser'}")
        etat = _etat_dossier(c)
        if etat == "Complet":
            ligne[1].markdown(":green[Dossier administratif complet]")
        else:
            ligne[1].markdown(f":orange[{etat}]")
        if ligne[2].button("Ouvrir", key=f"jour_chir_{c.id}"):
            st.session_state["focus_patient_id"] = c.patient_id
            st.session_state["focus_cas_id"] = c.id
            st.switch_page("pages/2_Cas_implantaires.py")
else:
    st.info("Aucune chirurgie prevue aujourd'hui.")

if chirurgies_semaine:
    with st.expander(f"Chirurgies des 7 prochains jours ({len(chirurgies_semaine)})"):
        for d, c in chirurgies_semaine:
            p = patients_par_id.get(c.patient_id)
            if p is None:
                continue
            st.write(
                f"**{d.strftime('%d/%m/%Y')}** - {p.nom_complet} - "
                f"{c.dents or 'dents a preciser'} ({_etat_dossier(c)})"
            )

st.divider()

# --- Rappels du jour ----------------------------------------------------------
st.subheader("Rappels a traiter (dus aujourd'hui ou en retard)")
if rappels_du_jour:
    for d, e in rappels_du_jour:
        cas_id = e["cas_id"]
        ligne = st.columns([3, 4, 2, 3])
        ligne[0].write(f"{e['prenom']} {e['nom']}")
        ligne[1].write(e.get("prochaine_action") or "-")
        if d < aujourd_hui:
            ligne[2].markdown(f":red[{e.get('date_echeance')}]")
        else:
            ligne[2].write(e.get("date_echeance") or "-")
        boutons = ligne[3].columns(2)
        if boutons[0].button("Fait", key=f"jour_fait_{cas_id}"):
            repo.set_suivi(cas_id, "", "")
            st.rerun()
        if boutons[1].button("+7j", key=f"jour_report_{cas_id}"):
            nouvelle = (aujourd_hui + timedelta(days=7)).strftime("%d/%m/%Y")
            repo.set_suivi(cas_id, e.get("prochaine_action") or "", nouvelle)
            st.rerun()
else:
    st.info("Aucun rappel du ou en retard. Rien a traiter.")

st.divider()

# --- Devis en attente ---------------------------------------------------------
st.subheader("Devis en attente de reponse")
if devis_attente:
    st.caption("Les textes de relance prets a copier sont dans la page Relances.")
    for c in devis_attente:
        p = patients_par_id.get(c.patient_id)
        if p is None:
            continue
        montant = f" - {c.montant_devis:.0f} EUR" if c.montant_devis else ""
        st.write(f"{p.nom_complet} - {c.dents or 'dents a preciser'}{montant}")
    st.page_link("pages/10_Relances.py", label="Ouvrir les relances du jour")
else:
    st.info("Aucun devis en attente de reponse.")
