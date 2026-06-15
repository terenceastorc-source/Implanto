"""Dossier express : creer un patient, ouvrir son cas et generer les documents
en un seul ecran.

Objectif : faire gagner du temps en evitant de naviguer entre plusieurs pages
pour un nouveau dossier. Tout reste modifiable ensuite dans les pages dediees.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import streamlit as st

from core import config
from core.database import init_db
from core import documents as docgen
from core.models import ACTES, STATUTS, Cas, Patient
from core import repository as repo

st.set_page_config(page_title="Dossier express", layout="wide")
init_db()

st.title("Dossier express")
st.caption(
    "Creez un dossier complet en une fois : patient, cas implantaire et pack de "
    "documents. Vous pourrez tout ajuster ensuite dans les pages dediees."
)

patients = repo.list_patients()
templates = docgen.list_templates()
protocoles = config.protocoles_par_nom()


# ============================================================================
# 1) Patient
# ============================================================================
st.header("1. Patient")

mode_patient = st.radio(
    "Pour qui ?",
    options=["Nouveau patient", "Patient existant"],
    horizontal=True,
    disabled=not patients,
    index=0 if not patients else 1,
)

patient_existant_id = None
nouveau_patient = {}
if mode_patient == "Patient existant" and patients:
    pmap = {p.id: p.nom_complet for p in patients}
    patient_existant_id = st.selectbox(
        "Patient", options=list(pmap.keys()), format_func=lambda k: pmap[k]
    )
else:
    c1, c2 = st.columns(2)
    nouveau_patient["prenom"] = c1.text_input("Prenom")
    nouveau_patient["nom"] = c2.text_input("Nom")
    c3, c4 = st.columns(2)
    nouveau_patient["date_naissance"] = c3.text_input(
        "Date de naissance", placeholder="JJ/MM/AAAA"
    )
    nouveau_patient["telephone"] = c4.text_input("Telephone")
    nouveau_patient["email"] = st.text_input("Email")


# ============================================================================
# 2) Cas implantaire (pre-rempli par un protocole)
# ============================================================================
st.header("2. Cas implantaire")

if protocoles:
    cols_proto = st.columns([3, 1])
    proto_nom = cols_proto[0].selectbox(
        "Protocole / parcours type (optionnel)",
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
        st.session_state["express_prefill"] = {
            "actes_prevus": ", ".join(proto["actes"]),
            "etapes": proto["etapes"],
            "prochaine_action": proto["prochaine_action"],
            "date_echeance": echeance,
        }
        st.rerun()

prefill = st.session_state.get("express_prefill", {})
if prefill:
    st.info("Protocole applique : verifiez et ajustez avant de creer le dossier.")

dents = st.text_input("Dent(s) concernee(s)", placeholder="Ex. : 36")

actes_prefill = [a.strip() for a in prefill.get("actes_prevus", "").split(",") if a.strip()]
actes_connus = [a for a in actes_prefill if a in ACTES]
actes_libres = [a for a in actes_prefill if a not in ACTES]
actes_select = st.multiselect("Type d'acte envisage", options=ACTES, default=actes_connus)
actes_autres = st.text_input(
    "Autres actes (separes par des virgules)", value=", ".join(actes_libres)
)

etapes = st.text_area("Etapes prevues", value=prefill.get("etapes", ""), height=90)

c5, c6 = st.columns(2)
date_chirurgie = c5.text_input("Date de chirurgie", placeholder="JJ/MM/AAAA")
statut = c6.selectbox("Statut du dossier", options=STATUTS)

c7, c8 = st.columns([2, 1])
prochaine_action = c7.text_input(
    "Prochaine action a faire", value=prefill.get("prochaine_action", "")
)
date_echeance = c8.text_input(
    "Echeance", value=prefill.get("date_echeance", ""), placeholder="JJ/MM/AAAA"
)


# ============================================================================
# 3) Documents a generer
# ============================================================================
st.header("3. Documents")
pack_defaut = [t for t in docgen.PACK_DEFAUT if t in templates]
types_pack = st.multiselect(
    "Documents a generer (telecharges dans un seul ZIP)",
    options=list(templates.keys()),
    default=pack_defaut,
    format_func=lambda k: templates[k],
)


# ============================================================================
# Creation du dossier
# ============================================================================
st.divider()
if st.button("Creer le dossier et generer les documents", type="primary", use_container_width=True):
    erreurs = []
    if mode_patient == "Nouveau patient":
        if not nouveau_patient.get("nom", "").strip() or not nouveau_patient.get("prenom", "").strip():
            erreurs.append("Indiquez au moins le nom et le prenom du patient.")
    if not dents.strip():
        erreurs.append("Indiquez au moins la (les) dent(s) concernee(s).")
    for libelle, valeur in (("date de chirurgie", date_chirurgie), ("echeance", date_echeance)):
        if valeur.strip() and not re.match(r"^\d{2}/\d{2}/\d{4}$", valeur.strip()):
            erreurs.append(f"La {libelle} doit etre au format JJ/MM/AAAA (ou laissee vide).")

    if erreurs:
        for e in erreurs:
            st.error(e)
    else:
        # 1) Patient (creation ou reutilisation).
        if mode_patient == "Nouveau patient":
            patient_id = repo.create_patient(Patient(
                nom=nouveau_patient["nom"].strip(),
                prenom=nouveau_patient["prenom"].strip(),
                date_naissance=nouveau_patient.get("date_naissance", "").strip(),
                telephone=nouveau_patient.get("telephone", "").strip(),
                email=nouveau_patient.get("email", "").strip(),
            ))
        else:
            patient_id = patient_existant_id

        # 2) Cas.
        actes = actes_select + [a.strip() for a in actes_autres.split(",") if a.strip()]
        cas_id = repo.create_cas(Cas(
            patient_id=patient_id, dents=dents.strip(),
            actes_prevus=", ".join(actes), etapes=etapes.strip(),
            date_chirurgie=date_chirurgie.strip(), statut=statut,
            prochaine_action=prochaine_action.strip(),
            date_echeance=date_echeance.strip(),
        ))

        patient = repo.get_patient(patient_id)
        cas = repo.get_cas(cas_id)

        # 3) Documents (devis pre-rempli depuis le catalogue).
        resultats = []
        if types_pack:
            tarifs = config.tarifs_par_acte()
            lignes_devis = [
                {
                    "libelle": a, "dent": cas.dents,
                    "honoraires": float(tarifs.get(a, {}).get("honoraires", 0.0)),
                    "base_remboursement": float(tarifs.get(a, {}).get("base_remboursement", 0.0)),
                }
                for a in actes
            ]
            total_honoraires = sum(l["honoraires"] for l in lignes_devis)
            extra_devis = {
                "lignes": lignes_devis,
                "total_honoraires": total_honoraires,
                "total_base": sum(l["base_remboursement"] for l in lignes_devis),
                "validite_jours": 180,
            }
            resultats = docgen.generer_pack(
                patient, cas, types_pack, extra_par_type={"devis": extra_devis}
            )
            for r in resultats:
                repo.record_document(
                    cas_id=cas.id, type_=r["type"], titre=r["titre"],
                    chemin=r["pdf_path"] or r["html_path"], format_=r["format"],
                )
            if "devis" in types_pack and total_honoraires > 0:
                repo.set_montant_devis_si_vide(cas.id, total_honoraires)

        reference = docgen.reference_dossier(patient, cas)
        st.session_state.pop("express_prefill", None)
        st.session_state["express_resultat"] = {
            "reference": reference,
            "patient": patient.nom_complet,
            "nb": len(resultats),
            "zip": docgen.creer_zip_documents(resultats, reference) if resultats else None,
        }
        st.rerun()


# --- Resultat (persiste apres rerun) ----------------------------------------
res = st.session_state.get("express_resultat")
if res:
    st.success(
        f"Dossier cree pour {res['patient']} ({res['reference']}). "
        f"{res['nb']} document(s) genere(s)."
    )
    if res["zip"]:
        st.download_button(
            "Telecharger les documents (ZIP)",
            data=res["zip"], file_name=f"{res['reference']}_pack.zip",
            mime="application/zip", use_container_width=True,
        )
    st.page_link("pages/2_Cas_implantaires.py", label="Ouvrir le cas pour l'ajuster")
    st.page_link("pages/3_Documents.py", label="Generer d'autres documents")
