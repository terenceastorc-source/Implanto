"""Relances pretes a copier (signature de devis, mutuelle, rappel de RDV...).

Genere des textes administratifs pre-remplis, a copier-coller dans votre SMS,
email ou logiciel. L'outil n'envoie rien lui-meme : tout reste sur votre poste.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import streamlit as st

from core import config
from core.database import init_db
from core import repository as repo

st.set_page_config(page_title="Relances", layout="wide")
init_db()

st.title("Relances pretes a copier")
st.caption(
    "Selectionnez un dossier : les textes ci-dessous sont pre-remplis avec le nom "
    "du patient et les coordonnees du cabinet. Copiez-collez ce dont vous avez besoin."
)

patients = repo.list_patients()
if not patients:
    st.warning("Creez d'abord un patient.")
    st.stop()

settings = config.load_settings()
cabinet = settings.get("cabinet_nom", "le cabinet")
tel = settings.get("cabinet_telephone", "")
praticien = settings.get("praticien_nom", "")

signature_cabinet = f"{praticien}\n{cabinet}" + (f"\nTel : {tel}" if tel else "")

# --- Relances detectees automatiquement --------------------------------------
st.subheader("A relancer aujourd'hui (detecte automatiquement)")
st.caption(
    "Devis envoyes sans reponse et echeances depassees, avec le texte pret a "
    "copier pour chaque patient. Mettez a jour le statut du devis (page Suivi "
    "financier) ou l'echeance (accueil) une fois la relance faite."
)

patients_par_id = {p.id: p for p in patients}
tous_cas = repo.list_cas()
aujourd_hui = date.today()

devis_en_attente = [c for c in tous_cas if c.devis_statut == "Envoye"]
echeances_depassees = []
for c in tous_cas:
    if c.date_echeance:
        try:
            d = datetime.strptime(c.date_echeance, "%d/%m/%Y").date()
        except ValueError:
            continue
        if d < aujourd_hui:
            echeances_depassees.append((d, c))
echeances_depassees.sort(key=lambda x: x[0])

if not devis_en_attente and not echeances_depassees:
    st.info("Rien a relancer : aucun devis en attente de reponse ni echeance depassee.")

for c in devis_en_attente:
    p = patients_par_id.get(c.patient_id)
    if p is None:
        continue
    montant = f" ({c.montant_devis:.0f} euros)" if c.montant_devis else ""
    with st.expander(f"Devis en attente de reponse - {p.nom_complet} - {c.dents or 'dents a preciser'}{montant}"):
        st.code(
            f"""Bonjour {p.prenom or p.nom_complet},

Nous revenons vers vous au sujet du devis qui vous a ete remis concernant
{c.dents or 'votre traitement'}. Afin d'organiser la suite de votre prise en
charge, pourriez-vous nous retourner le devis et le consentement signes, ou
nous indiquer si vous souhaitez en discuter ?

Nous restons a votre disposition pour toute question.

Cordialement,
{signature_cabinet}""".strip(),
            language=None,
        )
        boutons = st.columns(2)
        if boutons[0].button("Le devis a ete accepte", key=f"devis_ok_{c.id}"):
            repo.set_finance(c.id, c.montant_devis, "Accepte")
            st.rerun()
        if boutons[1].button("Le devis a ete refuse", key=f"devis_ko_{c.id}"):
            repo.set_finance(c.id, c.montant_devis, "Refuse")
            st.rerun()

for d, c in echeances_depassees:
    p = patients_par_id.get(c.patient_id)
    if p is None:
        continue
    with st.expander(
        f"Echeance depassee ({d.strftime('%d/%m/%Y')}) - {p.nom_complet} - "
        f"{c.prochaine_action or 'action a preciser'}"
    ):
        st.write(f"Action prevue : **{c.prochaine_action or 'non renseignee'}**")
        st.code(
            f"""Bonjour {p.prenom or p.nom_complet},

Nous souhaitons faire le point avec vous sur la suite de votre prise en charge
({c.dents or 'votre traitement'}). Pourriez-vous nous recontacter{f' au {tel}' if tel else ''}
afin de convenir d'un rendez-vous ou de la marche a suivre ?

Cordialement,
{signature_cabinet}""".strip(),
            language=None,
        )
        boutons = st.columns(2)
        if boutons[0].button("Relance faite", key=f"ech_fait_{c.id}"):
            repo.set_suivi(c.id, "", "")
            st.rerun()
        if boutons[1].button("Reporter de 7 jours", key=f"ech_report_{c.id}"):
            nouvelle = (aujourd_hui + timedelta(days=7)).strftime("%d/%m/%Y")
            repo.set_suivi(c.id, c.prochaine_action, nouvelle)
            st.rerun()

# --- Relances manuelles par patient ------------------------------------------
st.divider()
st.subheader("Relances manuelles par patient")

pmap = {p.id: p.nom_complet for p in patients}
patient_id = st.selectbox("Patient", options=list(pmap.keys()), format_func=lambda k: pmap[k])
patient = repo.get_patient(patient_id)

cas_list = repo.list_cas(patient_id=patient_id)
cas = None
if cas_list:
    cmap = {c.id: c.libelle for c in cas_list}
    cas_id = st.selectbox("Cas (optionnel)", options=list(cmap.keys()), format_func=lambda k: cmap[k])
    cas = repo.get_cas(cas_id)

prenom = patient.prenom or patient.nom_complet
dents = (cas.dents if cas else "") or "votre traitement"
date_chir = (cas.date_chirurgie if cas else "") or "[date a confirmer]"
signature = f"{praticien}\n{cabinet}" + (f"\nTel : {tel}" if tel else "")


def bloc(titre: str, texte: str) -> None:
    """Affiche un texte de relance dans une zone facile a copier."""
    st.subheader(titre)
    st.code(texte.strip(), language=None)


bloc(
    "Relance : signature du devis et du consentement",
    f"""Bonjour {prenom},

Nous revenons vers vous concernant {dents}. Afin de planifier la suite de votre
prise en charge, pourriez-vous nous retourner le devis et le consentement signes ?

Nous restons a votre disposition pour toute question.

Cordialement,
{signature}""",
)

bloc(
    "Relance : prise en charge mutuelle",
    f"""Bonjour {prenom},

Pour finaliser l'estimation du reste a charge de {dents}, pensez a transmettre
le devis a votre mutuelle et a nous communiquer leur retour (prise en charge).

Nous restons disponibles pour vous accompagner dans cette demarche.

Cordialement,
{signature}""",
)

bloc(
    "Rappel : rendez-vous de chirurgie",
    f"""Bonjour {prenom},

Nous vous rappelons votre rendez-vous prevu le {date_chir} pour {dents}.
Merci de respecter les consignes pre-operatoires qui vous ont ete remises.

En cas d'empechement, merci de nous prevenir au plus tot{f' au {tel}' if tel else ''}.

A bientot,
{signature}""",
)

bloc(
    "Rappel : controle post-operatoire",
    f"""Bonjour {prenom},

Dans le cadre du suivi de {dents}, il est temps de programmer votre rendez-vous
de controle. Pourriez-vous nous recontacter{f' au {tel}' if tel else ''} pour
convenir d'une date ?

Cordialement,
{signature}""",
)

st.caption(
    "Ces messages sont des modeles a adapter. Verifiez leur contenu avant tout "
    "envoi : l'outil ne transmet aucune information automatiquement."
)
