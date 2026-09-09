"""Page de gestion des patients."""

from __future__ import annotations

import re

import streamlit as st

from core.database import init_db
from core.imports import analyser_csv_patients
from core.models import Patient
from core import repository as repo

st.set_page_config(page_title="Patients", layout="wide")
init_db()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

st.title("Patients")
st.caption("Creez, modifiez ou consultez les fiches patients. Les champs marques d'un * sont obligatoires.")

patients = repo.list_patients()

# --- Selection patient / creation -------------------------------------------
options = {0: "+ Nouveau patient"}
options.update({p.id: p.nom_complet for p in patients})
choix = st.selectbox(
    "Selectionner un patient ou en creer un",
    options=list(options.keys()),
    format_func=lambda k: options[k],
)

patient = repo.get_patient(choix) if choix else Patient(nom="", prenom="")

# --- Formulaire de saisie ---------------------------------------------------
with st.form("form_patient"):
    c1, c2 = st.columns(2)
    nom = c1.text_input("Nom *", value=patient.nom)
    prenom = c2.text_input("Prenom *", value=patient.prenom)
    c3, c4 = st.columns(2)
    date_naissance = c3.text_input(
        "Date de naissance", value=patient.date_naissance,
        placeholder="JJ/MM/AAAA",
        help="Format jour/mois/annee, par ex. 12/04/1971.",
    )
    telephone = c4.text_input("Telephone", value=patient.telephone, placeholder="06 12 34 56 78")
    email = st.text_input("Email", value=patient.email, placeholder="prenom.nom@exemple.fr")
    notes = st.text_area("Notes libres", value=patient.notes, height=120)

    enregistrer = st.form_submit_button("Enregistrer", use_container_width=True, type="primary")

if enregistrer:
    erreurs = []
    if not nom.strip():
        erreurs.append("Le nom est obligatoire.")
    if not prenom.strip():
        erreurs.append("Le prenom est obligatoire.")
    if email.strip() and not EMAIL_RE.match(email.strip()):
        erreurs.append("L'email saisi ne semble pas valide.")
    if date_naissance.strip() and not re.match(r"^\d{2}/\d{2}/\d{4}$", date_naissance.strip()):
        erreurs.append("La date de naissance doit etre au format JJ/MM/AAAA.")

    if erreurs:
        for e in erreurs:
            st.error(e)
    else:
        p = Patient(
            id=patient.id, nom=nom.strip(), prenom=prenom.strip(),
            date_naissance=date_naissance.strip(), telephone=telephone.strip(),
            email=email.strip(), notes=notes.strip(),
        )
        if patient.id:
            repo.update_patient(p)
            st.success(f"Fiche de {p.nom_complet} mise a jour.")
        else:
            new_id = repo.create_patient(p)
            st.success(f"Patient cree : {p.nom_complet} (#{new_id}).")
        st.rerun()

# --- Suppression securisee (hors formulaire, avec confirmation) -------------
if choix:
    with st.expander("Supprimer ce patient"):
        st.warning(
            "La suppression efface definitivement le patient, ses cas et "
            "l'historique de ses documents. Cette action est irreversible."
        )
        confirme = st.checkbox(
            f"Je confirme vouloir supprimer {patient.nom_complet} et tous ses cas."
        )
        if st.button("Supprimer definitivement", disabled=not confirme):
            repo.delete_patient(choix)
            st.success("Patient supprime.")
            st.rerun()

# --- Historique administratif du patient ------------------------------------
if choix:
    st.divider()
    st.subheader("Historique administratif des cas")
    cas_patient = repo.list_cas(patient_id=choix)
    if not cas_patient:
        st.info("Aucun cas implantaire pour ce patient. Creez-en un dans la page Cas implantaires.")
    else:
        st.dataframe(
            [
                {
                    "Cas": f"#{c.id}",
                    "Dent(s)": c.dents,
                    "Actes prevus": c.actes_prevus,
                    "Date chirurgie": c.date_chirurgie,
                    "Statut": c.statut,
                }
                for c in cas_patient
            ],
            use_container_width=True,
            hide_index=True,
        )

# --- Import CSV (gain de temps : recuperer une liste existante) --------------
st.divider()
with st.expander("Importer des patients depuis un fichier CSV"):
    st.caption(
        "Recuperez d'un coup votre liste de patients depuis un tableur "
        "(Excel : Enregistrer sous > CSV) ou l'export d'un autre logiciel. "
        "Colonnes reconnues : Nom, Prenom, Date de naissance, Telephone, Email, Notes. "
        "Le fichier est lu localement, rien n'est envoye a l'exterieur."
    )
    resultat_import = st.session_state.pop("import_resultat", None)
    if resultat_import:
        crees, doublons = resultat_import
        message = f"{crees} patient(s) importe(s)."
        if doublons:
            message += f" {doublons} doublon(s) ignore(s)."
        st.success(message)

    fichier = st.file_uploader("Fichier CSV", type=["csv", "txt"])
    if fichier is not None:
        lignes, alertes = analyser_csv_patients(fichier.getvalue())
        for a in alertes:
            st.warning(a)
        if lignes:
            st.write(f"**{len(lignes)} patient(s)** detecte(s) dans le fichier :")
            st.dataframe(
                [
                    {
                        "Nom": l["nom"], "Prenom": l["prenom"],
                        "Naissance": l["date_naissance"],
                        "Tel": l["telephone"], "Email": l["email"],
                    }
                    for l in lignes
                ],
                use_container_width=True,
                hide_index=True,
            )
            st.caption(
                "Les doublons (meme nom + prenom + date de naissance qu'un patient "
                "deja enregistre) seront ignores automatiquement."
            )
            if st.button("Importer ces patients", type="primary"):
                st.session_state["import_resultat"] = repo.importer_patients(lignes)
                st.rerun()

# --- Liste complete ---------------------------------------------------------
st.divider()
st.subheader("Tous les patients")
if patients:
    st.dataframe(
        [
            {
                "Nom": p.nom, "Prenom": p.prenom,
                "Naissance": p.date_naissance, "Tel": p.telephone, "Email": p.email,
            }
            for p in patients
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("Aucun patient enregistre pour le moment.")
