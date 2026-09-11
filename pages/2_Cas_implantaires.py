"""Page de gestion des cas implantaires."""

from __future__ import annotations

import re
from datetime import date, timedelta

import streamlit as st

from core import config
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

# Preselection eventuelle depuis les rappels de l'accueil ("Ouvrir le dossier").
focus_patient_id = st.session_state.pop("focus_patient_id", None)
focus_cas_id = st.session_state.pop("focus_cas_id", None)

patient_ids = list(patient_map := {p.id: p.nom_complet for p in patients})
patient_index = patient_ids.index(focus_patient_id) if focus_patient_id in patient_ids else 0
patient_id = st.selectbox(
    "Patient", options=patient_ids, index=patient_index,
    format_func=lambda k: patient_map[k],
)

cas_existants = repo.list_cas(patient_id=patient_id)
options = {0: "+ Nouveau cas"}
options.update({c.id: c.libelle for c in cas_existants})
cas_ids = list(options.keys())
cas_index = cas_ids.index(focus_cas_id) if focus_cas_id in cas_ids else 0
choix = st.selectbox(
    "Cas", options=cas_ids, index=cas_index, format_func=lambda k: options[k]
)

cas = repo.get_cas(choix) if choix else Cas(patient_id=patient_id)

if cas.id:
    patient = repo.get_patient(patient_id)
    st.caption(f"Reference du dossier : **{docgen.reference_dossier(patient, cas)}**")
    if st.session_state.pop("cas_duplique", None):
        st.success(
            "Cas duplique : verifiez les dents et les dates, puis enregistrez."
        )
    flash = st.session_state.pop("statut_flash", None)
    if flash:
        st.success(flash)
    # Avancement du statut en 1 clic, sans passer par le formulaire.
    if cas.statut in STATUTS and cas.statut != STATUTS[-1]:
        statut_suivant = STATUTS[STATUTS.index(cas.statut) + 1]
        cols_statut = st.columns([2, 2])
        cols_statut[0].write(f"Statut actuel : **{cas.statut}**")
        if cols_statut[1].button(
            f"Passer a l'etape suivante : {statut_suivant}",
            use_container_width=True,
        ):
            nouveau, action_creee = repo.avancer_statut(cas.id)
            message = f"Statut mis a jour : {nouveau}."
            if action_creee:
                message += f" Rappel ajoute : {action_creee}."
            st.session_state["statut_flash"] = message
            st.rerun()
    # Un dossier existant est selectionne : on oublie un eventuel pre-remplissage.
    st.session_state.pop("cas_prefill", None)
else:
    # --- Demarrage rapide depuis un protocole / parcours type ----------------
    protocoles = config.protocoles_par_nom()
    if protocoles:
        cols_proto = st.columns([3, 1])
        proto_nom = cols_proto[0].selectbox(
            "Demarrer depuis un protocole (optionnel)",
            options=["Aucun"] + list(protocoles.keys()),
            help="Pre-remplit actes, etapes et prochaine action. Tout reste modifiable.",
        )
        if cols_proto[1].button(
            "Appliquer", disabled=(proto_nom == "Aucun"), use_container_width=True
        ):
            proto = protocoles[proto_nom]
            echeance = ""
            if proto["delai_echeance_jours"]:
                echeance = (
                    date.today() + timedelta(days=proto["delai_echeance_jours"])
                ).strftime("%d/%m/%Y")
            st.session_state["cas_prefill"] = {
                "actes_prevus": ", ".join(proto["actes"]),
                "etapes": proto["etapes"],
                "prochaine_action": proto["prochaine_action"],
                "date_echeance": echeance,
            }
            st.rerun()

    prefill = st.session_state.get("cas_prefill")
    if prefill:
        cas.actes_prevus = prefill["actes_prevus"]
        cas.etapes = prefill["etapes"]
        cas.prochaine_action = prefill["prochaine_action"]
        cas.date_echeance = prefill["date_echeance"]
        st.info("Protocole applique : verifiez et ajustez avant d'enregistrer.")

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
        st.session_state.pop("cas_prefill", None)
        st.rerun()

# --- Duplication en 1 clic ---------------------------------------------------
if choix:
    with st.expander("Dupliquer ce cas (gain de temps)"):
        st.caption(
            "Cree un nouveau cas avec les memes dents, actes et etapes, pour ce "
            "patient ou un autre. Le statut repart au debut ; dates, notes, "
            "finances et documents ne sont pas copies."
        )
        cible_id = st.selectbox(
            "Dupliquer pour le patient",
            options=patient_ids,
            index=patient_ids.index(patient_id),
            format_func=lambda k: patient_map[k],
            key="dupli_cible",
        )
        if st.button("Dupliquer ce cas", use_container_width=True):
            nouveau_id = repo.dupliquer_cas(choix, cible_id)
            st.session_state["focus_patient_id"] = cible_id
            st.session_state["focus_cas_id"] = nouveau_id
            st.session_state["cas_duplique"] = True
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
