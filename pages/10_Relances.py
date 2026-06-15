"""Relances pretes a copier (signature de devis, mutuelle, rappel de RDV...).

Genere des textes administratifs pre-remplis, a copier-coller dans votre SMS,
email ou logiciel. L'outil n'envoie rien lui-meme : tout reste sur votre poste.
"""

from __future__ import annotations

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
