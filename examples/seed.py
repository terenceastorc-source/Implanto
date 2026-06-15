"""Charge des donnees FICTIVES de demonstration dans la base.

ATTENTION : ces donnees sont totalement inventees. N'utilisez jamais ce script
avec de vraies donnees patients.

Usage :  python -m examples.seed
"""

from __future__ import annotations

from core import config
from core.database import init_db
from core.models import Cas, Patient
from core import repository as repo


PATIENTS_FICTIFS = [
    Patient(
        nom="Martin", prenom="Claire", date_naissance="12/04/1971",
        telephone="06 11 22 33 44", email="claire.martin@example.test",
        notes="Patiente non fumeuse. Demande remplacement 36.",
    ),
    Patient(
        nom="Dubois", prenom="Hugo", date_naissance="03/09/1985",
        telephone="06 55 66 77 88", email="hugo.dubois@example.test",
        notes="Adresse par le Dr Lemoine.",
    ),
]


def run() -> None:
    init_db()
    existing = {(p.nom, p.prenom) for p in repo.list_patients()}

    for patient in PATIENTS_FICTIFS:
        if (patient.nom, patient.prenom) in existing:
            print(f"- Patient deja present, ignore : {patient.nom_complet}")
            continue
        pid = repo.create_patient(patient)
        print(f"+ Patient cree : {patient.nom_complet} (#{pid})")

        if patient.nom == "Martin":
            cid = repo.create_cas(Cas(
                patient_id=pid, dents="36",
                actes_prevus="Pose d'implant, Pilier implantaire, Couronne sur implant",
                etapes="Extraction deja realisee. Pose implant J0, cicatrisation 3 mois, "
                        "puis pilier et couronne.",
                date_chirurgie="15/09/2026", statut="Devis envoye",
                notes="Cone beam disponible.",
                prochaine_action="Relancer pour signature du devis et consentement",
                date_echeance="01/09/2026",
            ))
            # Devis fictif accepte avec un acompte deja regle.
            repo.set_finance(cid, 2200.0, "Accepte")
            repo.add_paiement(cid, "20/08/2026", 700.0, "Carte bancaire", "Acompte")
        else:
            cid = repo.create_cas(Cas(
                patient_id=pid, dents="11",
                actes_prevus="Extraction, Greffe osseuse, Pose d'implant",
                etapes="Extraction + comblement, cicatrisation, pose differee de l'implant.",
                date_chirurgie="", statut="A preparer",
                notes="Secteur esthetique, prevoir provisoire.",
                prochaine_action="Planifier la date de chirurgie",
                date_echeance="",
            ))
            # Devis fictif envoye, en attente de reponse.
            repo.set_finance(cid, 1790.0, "Envoye")

    # Catalogue de tarifs fictif (pre-remplit les devis).
    config.save_catalogue([
        {"acte": "Extraction", "honoraires": 90.0, "base_remboursement": 33.44},
        {"acte": "Greffe osseuse", "honoraires": 600.0, "base_remboursement": 0.0},
        {"acte": "Comblement de sinus", "honoraires": 800.0, "base_remboursement": 0.0},
        {"acte": "Pose d'implant", "honoraires": 1100.0, "base_remboursement": 0.0},
        {"acte": "Pilier implantaire", "honoraires": 350.0, "base_remboursement": 0.0},
        {"acte": "Couronne sur implant", "honoraires": 750.0, "base_remboursement": 107.50},
    ])
    print("+ Catalogue de tarifs fictif charge.")

    print("\nDonnees fictives chargees. Lancez : streamlit run Accueil.py")


if __name__ == "__main__":
    run()
