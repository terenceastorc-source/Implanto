"""Recherche globale (patients, cas) et exports CSV.

Les exports facilitent vos sauvegardes et le travail avec votre comptable.
Ils contiennent des donnees nominatives : conservez-les de maniere securisee
et ne les transmettez qu'aux personnes habilitees.
"""

from __future__ import annotations

import csv
import io

import streamlit as st

from core.database import init_db
from core import repository as repo

st.set_page_config(page_title="Recherche et exports", layout="wide")
init_db()

st.title("Recherche globale et exports")


def _csv_bytes(colonnes: list[str], lignes: list[dict]) -> bytes:
    """Serialise des lignes en CSV (separateur point-virgule, lisible par Excel FR)."""
    tampon = io.StringIO()
    writer = csv.DictWriter(tampon, fieldnames=colonnes, delimiter=";", extrasaction="ignore")
    writer.writeheader()
    for ligne in lignes:
        writer.writerow(ligne)
    # BOM UTF-8 pour que les accents s'affichent correctement dans Excel.
    return ("\ufeff" + tampon.getvalue()).encode("utf-8")


patients = repo.list_patients()
cas = repo.list_cas()
finances = repo.list_finances()
patient_par_id = {p.id: p for p in patients}

# --- Recherche --------------------------------------------------------------
st.subheader("Recherche")
requete = st.text_input(
    "Rechercher un patient ou un cas",
    placeholder="Nom, prenom, telephone, email, dent, acte, statut...",
).strip().lower()

if requete:
    # Patients correspondants.
    patients_trouves = [
        p for p in patients
        if requete in " ".join([
            p.nom, p.prenom, p.telephone, p.email, p.notes
        ]).lower()
    ]
    # Cas correspondants (par contenu ou via le patient).
    cas_trouves = []
    for c in cas:
        p = patient_par_id.get(c.patient_id)
        texte = " ".join([
            c.dents, c.actes_prevus, c.etapes, c.statut, c.notes,
            c.prochaine_action,
            p.nom_complet if p else "",
        ]).lower()
        if requete in texte:
            cas_trouves.append(c)

    st.markdown(f"**Patients trouves : {len(patients_trouves)}**")
    if patients_trouves:
        st.dataframe(
            [
                {
                    "Patient": p.nom_complet,
                    "Telephone": p.telephone or "-",
                    "Email": p.email or "-",
                    "Cas": len(repo.list_cas(patient_id=p.id)),
                }
                for p in patients_trouves
            ],
            use_container_width=True, hide_index=True,
        )

    st.markdown(f"**Cas trouves : {len(cas_trouves)}**")
    if cas_trouves:
        st.dataframe(
            [
                {
                    "Dossier": f"#{c.id}",
                    "Patient": patient_par_id[c.patient_id].nom_complet
                    if c.patient_id in patient_par_id else "-",
                    "Dent(s)": c.dents or "-",
                    "Actes": c.actes_prevus or "-",
                    "Statut": c.statut,
                }
                for c in cas_trouves
            ],
            use_container_width=True, hide_index=True,
        )

    if not patients_trouves and not cas_trouves:
        st.info("Aucun resultat pour cette recherche.")
else:
    st.caption("Saisissez un terme pour lancer la recherche.")

st.divider()

# --- Exports CSV ------------------------------------------------------------
st.subheader("Exports CSV")
st.caption(
    "Telechargez vos donnees au format CSV (compatible Excel / tableur). "
    "Ces fichiers contiennent des donnees nominatives : conservez-les en lieu sur."
)

col1, col2, col3 = st.columns(3)

# Export patients.
lignes_patients = [
    {
        "id": p.id, "nom": p.nom, "prenom": p.prenom,
        "date_naissance": p.date_naissance, "telephone": p.telephone,
        "email": p.email, "notes": p.notes,
    }
    for p in patients
]
col1.download_button(
    "Exporter les patients (CSV)",
    data=_csv_bytes(
        ["id", "nom", "prenom", "date_naissance", "telephone", "email", "notes"],
        lignes_patients,
    ),
    file_name="patients.csv", mime="text/csv",
    use_container_width=True, disabled=not patients,
)

# Export cas.
lignes_cas = [
    {
        "id": c.id, "patient": patient_par_id[c.patient_id].nom_complet
        if c.patient_id in patient_par_id else "",
        "dents": c.dents, "actes_prevus": c.actes_prevus, "statut": c.statut,
        "date_chirurgie": c.date_chirurgie, "prochaine_action": c.prochaine_action,
        "date_echeance": c.date_echeance,
    }
    for c in cas
]
col2.download_button(
    "Exporter les cas (CSV)",
    data=_csv_bytes(
        ["id", "patient", "dents", "actes_prevus", "statut",
         "date_chirurgie", "prochaine_action", "date_echeance"],
        lignes_cas,
    ),
    file_name="cas.csv", mime="text/csv",
    use_container_width=True, disabled=not cas,
)

# Export financier.
lignes_finances = [
    {
        "dossier": f["cas_id"], "patient": f"{f['prenom']} {f['nom']}",
        "dents": f.get("dents") or "", "statut_devis": f["devis_statut"],
        "montant_devis": f"{f['montant_devis']:.2f}",
        "encaisse": f"{f['total_paye']:.2f}",
        "reste_du": f"{f['reste_du']:.2f}",
    }
    for f in finances
]
col3.download_button(
    "Exporter le financier (CSV)",
    data=_csv_bytes(
        ["dossier", "patient", "dents", "statut_devis",
         "montant_devis", "encaisse", "reste_du"],
        lignes_finances,
    ),
    file_name="finances.csv", mime="text/csv",
    use_container_width=True, disabled=not finances,
)
