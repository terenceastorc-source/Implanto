"""Tests : couche donnees, generation de documents, sauvegardes, confidentialite.

Lancement :  pytest
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

# Permet d'importer le paquet "core" quand pytest est lance depuis la racine.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import backup as bk
from core import config, documents as docgen
from core.database import init_db
from core.models import Cas, Patient
from core import repository as repo


@pytest.fixture()
def db(tmp_path):
    """Base SQLite temporaire isolee pour chaque test."""
    db_path = tmp_path / "test.db"
    init_db(db_path)
    return db_path


# --- Patients / cas ---------------------------------------------------------

def test_creation_patient(db):
    pid = repo.create_patient(
        Patient(nom="Test", prenom="Patient", telephone="0102030405"), db_path=db
    )
    patient = repo.get_patient(pid, db_path=db)
    assert patient is not None
    assert patient.nom_complet == "Patient Test"
    assert len(repo.list_patients(db_path=db)) == 1


def test_creation_cas_implantaire(db):
    pid = repo.create_patient(Patient(nom="Doe", prenom="Jane"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", actes_prevus="Pose d'implant"), db_path=db
    )
    cas = repo.get_cas(cid, db_path=db)
    assert cas.dents == "36"
    assert len(repo.list_cas(patient_id=pid, db_path=db)) == 1


def test_suppression_patient_cascade(db):
    pid = repo.create_patient(Patient(nom="A", prenom="B"), db_path=db)
    repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    repo.delete_patient(pid, db_path=db)
    assert repo.list_cas(patient_id=pid, db_path=db) == []


def test_statistiques_par_statut(db):
    pid = repo.create_patient(Patient(nom="Stat", prenom="Test"), db_path=db)
    repo.create_cas(Cas(patient_id=pid, dents="11", statut="A preparer"), db_path=db)
    repo.create_cas(Cas(patient_id=pid, dents="21", statut="Chirurgie prevue"), db_path=db)
    stats = repo.compter_cas_par_statut(db_path=db)
    assert stats.get("A preparer") == 1
    assert stats.get("Chirurgie prevue") == 1


# --- Generation de documents ------------------------------------------------

def test_generation_document_html_remplace_les_variables():
    patient = Patient(id=1, nom="Martin", prenom="Claire", date_naissance="12/04/1971")
    cas = Cas(id=1, patient_id=1, dents="36", actes_prevus="Pose d'implant")
    contexte = docgen.build_context(patient, cas, settings=config.DEFAULT_SETTINGS)
    html = docgen.render_html("consentement", contexte)
    assert "Claire Martin" in html
    assert "36" in html
    assert "{{" not in html  # aucune variable non resolue


def test_reference_dossier_et_avertissement_dans_document():
    patient = Patient(id=2, nom="Dubois", prenom="Hugo")
    cas = Cas(id=3, patient_id=2, dents="11")
    contexte = docgen.build_context(patient, cas, settings=config.DEFAULT_SETTINGS)
    html = docgen.render_html("checklist_preop", contexte)
    assert "DOSSIER-0002-CAS-0003" in html
    assert "ne remplace pas le jugement" in html.lower()
    assert config.APP_VERSION in html


def test_generation_devis_avec_lignes(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DOCUMENTS_DIR", tmp_path / "documents")
    patient = Patient(id=2, nom="Dubois", prenom="Hugo")
    cas = Cas(id=2, patient_id=2, dents="11", actes_prevus="Pose d'implant")
    extra = {
        "lignes": [{"libelle": "Pose d'implant", "dent": "11",
                    "honoraires": 1200, "base_remboursement": 0}],
        "total_honoraires": 1200, "total_base": 0,
    }
    res = docgen.generer_document(
        patient, cas, "devis", settings=config.DEFAULT_SETTINGS, extra=extra
    )
    assert Path(res["html_path"]).exists()
    assert "1200.00" in Path(res["html_path"]).read_text(encoding="utf-8")


def test_variables_manquantes_ne_cassent_pas_la_generation():
    """Un contexte minimal (sans les variables specifiques) doit rendre sans erreur."""
    patient = Patient(id=3, nom="Nom", prenom="Prenom")
    cas = Cas(id=3, patient_id=3, dents="26", actes_prevus="Greffe osseuse")
    contexte = docgen.build_context(patient, cas, settings=config.DEFAULT_SETTINGS)
    for type_doc in docgen.list_templates():
        html = docgen.render_html(type_doc, contexte)  # devis sans 'lignes', etc.
        assert "<html" in html.lower()


# --- Sauvegardes ------------------------------------------------------------

def test_backup_cree_un_fichier(tmp_path):
    db_path = tmp_path / "cabinet.db"
    backups = tmp_path / "backups"
    init_db(db_path)
    repo.create_patient(Patient(nom="Sauv", prenom="Garde"), db_path=db_path)

    chemin = bk.create_backup(db_path=db_path, backups_dir=backups)
    assert Path(chemin).exists()

    listes = bk.list_backups(backups_dir=backups)
    assert len(listes) == 1

    # La sauvegarde contient bien le patient.
    conn = sqlite3.connect(chemin)
    n = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    conn.close()
    assert n == 1


def test_restauration_remplace_la_base(tmp_path, monkeypatch):
    db_path = tmp_path / "cabinet.db"
    backups = tmp_path / "backups"
    monkeypatch.setattr(config, "BACKUPS_DIR", backups)
    init_db(db_path)

    repo.create_patient(Patient(nom="Avant", prenom="Backup"), db_path=db_path)
    sauvegarde = bk.create_backup(db_path=db_path, backups_dir=backups)

    # On ajoute un patient APRES la sauvegarde.
    repo.create_patient(Patient(nom="Apres", prenom="Backup"), db_path=db_path)
    assert len(repo.list_patients(db_path=db_path)) == 2

    # La restauration doit revenir a l'etat sauvegarde (1 patient).
    bk.restore_backup(sauvegarde, db_path=db_path)
    assert len(repo.list_patients(db_path=db_path)) == 1


# --- Catalogue d'actes / tarifs ---------------------------------------------

def test_catalogue_sauvegarde_et_relecture(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "CATALOGUE_PATH", tmp_path / "catalogue_actes.json")
    config.save_catalogue([
        {"acte": "Pose d'implant", "honoraires": 1100, "base_remboursement": 0},
        {"acte": "", "honoraires": 50, "base_remboursement": 0},  # ignore (vide)
    ])
    catalogue = config.load_catalogue()
    assert len(catalogue) == 1
    tarifs = config.tarifs_par_acte()
    assert tarifs["Pose d'implant"]["honoraires"] == 1100.0


# --- Suivi : echeances / rappels --------------------------------------------

def test_champs_suivi_persistes(db):
    pid = repo.create_patient(Patient(nom="Suivi", prenom="Test"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="11", prochaine_action="Relancer mutuelle",
            date_echeance="01/09/2026"),
        db_path=db,
    )
    cas = repo.get_cas(cid, db_path=db)
    assert cas.prochaine_action == "Relancer mutuelle"
    assert cas.date_echeance == "01/09/2026"


def test_list_echeances(db):
    pid = repo.create_patient(Patient(nom="Ech", prenom="Test"), db_path=db)
    repo.create_cas(
        Cas(patient_id=pid, dents="11", date_echeance="01/09/2026",
            prochaine_action="Planifier"),
        db_path=db,
    )
    repo.create_cas(Cas(patient_id=pid, dents="21"), db_path=db)  # sans echeance
    echeances = repo.list_echeances(db_path=db)
    assert len(echeances) == 1
    assert echeances[0]["prenom"] == "Test"


def test_migration_ajoute_colonnes_sur_ancienne_base(tmp_path):
    """Une base creee sans les colonnes de suivi doit etre migree par init_db."""
    db_path = tmp_path / "ancienne.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """CREATE TABLE patients (id INTEGER PRIMARY KEY, nom TEXT, prenom TEXT,
               date_naissance TEXT, telephone TEXT, email TEXT, notes TEXT,
               created_at TEXT DEFAULT '');
           CREATE TABLE cas (id INTEGER PRIMARY KEY, patient_id INTEGER, dents TEXT,
               actes_prevus TEXT, etapes TEXT, date_chirurgie TEXT, statut TEXT,
               notes TEXT, created_at TEXT DEFAULT '');"""
    )
    conn.commit()
    conn.close()

    init_db(db_path)  # doit ajouter prochaine_action et date_echeance

    pid = repo.create_patient(Patient(nom="X", prenom="Y"), db_path=db_path)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="11", prochaine_action="Test"), db_path=db_path
    )
    assert repo.get_cas(cid, db_path=db_path).prochaine_action == "Test"


# --- Pack de documents (generation groupee + ZIP) ---------------------------

def test_generation_pack_et_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DOCUMENTS_DIR", tmp_path / "documents")
    patient = Patient(id=5, nom="Pack", prenom="Test")
    cas = Cas(id=5, patient_id=5, dents="36", actes_prevus="Pose d'implant")
    types = ["consentement", "checklist_preop", "instructions_postop"]
    resultats = docgen.generer_pack(
        patient, cas, types, settings=config.DEFAULT_SETTINGS
    )
    assert len(resultats) == 3
    for r in resultats:
        assert Path(r["html_path"]).exists()

    contenu_zip = docgen.creer_zip_documents(resultats, "DOSSIER-0005-CAS-0005")
    assert contenu_zip[:2] == b"PK"  # signature d'un fichier ZIP

    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(contenu_zip)) as zf:
        assert len(zf.namelist()) == 3


# --- Suivi financier : devis et paiements -----------------------------------

def test_devis_montant_et_statut(db):
    pid = repo.create_patient(Patient(nom="Fin", prenom="Test"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    repo.set_finance(cid, 2200.0, "Accepte", db_path=db)
    cas = repo.get_cas(cid, db_path=db)
    assert cas.montant_devis == 2200.0
    assert cas.devis_statut == "Accepte"


def test_paiements_et_reste_du(db):
    pid = repo.create_patient(Patient(nom="Pay", prenom="Test"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    repo.set_finance(cid, 1000.0, "Accepte", db_path=db)
    repo.add_paiement(cid, "01/09/2026", 400.0, "Carte bancaire", db_path=db)
    repo.add_paiement(cid, "15/09/2026", 350.0, "Cheque", db_path=db)
    assert repo.total_paye(cid, db_path=db) == 750.0
    assert len(repo.list_paiements(cid, db_path=db)) == 2

    finances = repo.list_finances(db_path=db)
    fiche = next(f for f in finances if f["cas_id"] == cid)
    assert fiche["reste_du"] == 250.0


def test_set_montant_devis_si_vide_ne_ecrase_pas(db):
    pid = repo.create_patient(Patient(nom="Vide", prenom="Test"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    repo.set_montant_devis_si_vide(cid, 1500.0, db_path=db)
    assert repo.get_cas(cid, db_path=db).montant_devis == 1500.0
    # Un second appel ne doit pas ecraser le montant existant.
    repo.set_montant_devis_si_vide(cid, 9999.0, db_path=db)
    assert repo.get_cas(cid, db_path=db).montant_devis == 1500.0


def test_suppression_cas_supprime_les_paiements(db):
    pid = repo.create_patient(Patient(nom="Cascade", prenom="Test"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    repo.add_paiement(cid, "01/09/2026", 100.0, "Especes", db_path=db)
    repo.delete_cas(cid, db_path=db)
    assert repo.list_paiements(cid, db_path=db) == []


def test_migration_ajoute_colonnes_finance(tmp_path):
    """Une base sans les colonnes financieres doit etre migree par init_db."""
    db_path = tmp_path / "ancienne_fin.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """CREATE TABLE patients (id INTEGER PRIMARY KEY, nom TEXT, prenom TEXT,
               date_naissance TEXT, telephone TEXT, email TEXT, notes TEXT,
               created_at TEXT DEFAULT '');
           CREATE TABLE cas (id INTEGER PRIMARY KEY, patient_id INTEGER, dents TEXT,
               actes_prevus TEXT, etapes TEXT, date_chirurgie TEXT, statut TEXT,
               notes TEXT, created_at TEXT DEFAULT '');"""
    )
    conn.commit()
    conn.close()

    init_db(db_path)  # doit ajouter montant_devis, devis_statut et la table paiements

    pid = repo.create_patient(Patient(nom="X", prenom="Y"), db_path=db_path)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db_path)
    repo.set_finance(cid, 800.0, "Envoye", db_path=db_path)
    repo.add_paiement(cid, "01/09/2026", 200.0, "Virement", db_path=db_path)
    cas = repo.get_cas(cid, db_path=db_path)
    assert cas.montant_devis == 800.0
    assert repo.total_paye(cid, db_path=db_path) == 200.0


# --- Protocoles / parcours types --------------------------------------------

def test_protocoles_sauvegarde_et_relecture(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "PROTOCOLES_PATH", tmp_path / "protocoles.json")
    config.save_protocoles([
        {"nom": "Test", "actes": "Pose d'implant, Couronne sur implant",
         "etapes": "Etape 1.", "prochaine_action": "Planifier",
         "delai_echeance_jours": 30},
        {"nom": "", "actes": "Ignore", "etapes": "", "prochaine_action": ""},  # ignore
    ])
    protocoles = config.load_protocoles()
    assert len(protocoles) == 1
    p = protocoles[0]
    assert p["actes"] == ["Pose d'implant", "Couronne sur implant"]
    assert p["delai_echeance_jours"] == 30
    assert config.protocoles_par_nom()["Test"]["prochaine_action"] == "Planifier"


def test_protocoles_defaut_non_vides():
    protos = config.default_protocoles()
    assert len(protos) >= 1
    for p in protos:
        assert p["nom"] and isinstance(p["actes"], list)


# --- Rappels actionnables (set_suivi) ---------------------------------------

def test_set_suivi_marque_fait_et_reporte(db):
    pid = repo.create_patient(Patient(nom="Suivi", prenom="Action"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="11", prochaine_action="Relancer",
            date_echeance="01/09/2026"),
        db_path=db,
    )
    # Reporter : on change uniquement l'echeance.
    repo.set_suivi(cid, "Relancer", "08/09/2026", db_path=db)
    cas = repo.get_cas(cid, db_path=db)
    assert cas.date_echeance == "08/09/2026"
    assert cas.prochaine_action == "Relancer"
    # Marquer fait : on vide action et echeance.
    repo.set_suivi(cid, "", "", db_path=db)
    cas = repo.get_cas(cid, db_path=db)
    assert cas.prochaine_action == ""
    assert cas.date_echeance == ""


# --- Import CSV de patients -------------------------------------------------

def test_analyser_csv_patients_entetes_tolerantes():
    from core.imports import analyser_csv_patients

    contenu = (
        "Nom;Prénom;Date de naissance;Tél;E-mail\n"
        "Martin;Claire;12/04/1971;0601020304;claire@exemple.fr\n"
        ";;;;\n"  # ligne vide -> ignoree
        "Dubois;Hugo;03/09/1985;;\n"
    ).encode("utf-8")
    lignes, alertes = analyser_csv_patients(contenu)
    assert len(lignes) == 2
    assert lignes[0]["nom"] == "Martin"
    assert lignes[0]["prenom"] == "Claire"
    assert lignes[0]["date_naissance"] == "12/04/1971"
    assert lignes[0]["telephone"] == "0601020304"
    assert lignes[0]["email"] == "claire@exemple.fr"
    assert any("ignoree" in a for a in alertes)


def test_analyser_csv_patients_sans_colonnes_obligatoires():
    from core.imports import analyser_csv_patients

    lignes, alertes = analyser_csv_patients(b"Age,Ville\n50,Paris\n")
    assert lignes == []
    assert alertes  # message d'erreur explicite


def test_importer_patients_ignore_les_doublons(db):
    repo.create_patient(
        Patient(nom="Martin", prenom="Claire", date_naissance="12/04/1971"), db_path=db
    )
    crees, doublons = repo.importer_patients(
        [
            {"nom": "Martin", "prenom": "Claire", "date_naissance": "12/04/1971"},
            {"nom": "Nouveau", "prenom": "Patient", "date_naissance": ""},
            {"nom": "Nouveau", "prenom": "Patient", "date_naissance": ""},  # doublon interne
        ],
        db_path=db,
    )
    assert crees == 1
    assert doublons == 2
    assert len(repo.list_patients(db_path=db)) == 2


# --- Duplication de cas -----------------------------------------------------

def test_dupliquer_cas(db):
    pid = repo.create_patient(Patient(nom="Dup", prenom="Test"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", actes_prevus="Pose d'implant",
            etapes="Etape 1", statut="Termine", notes="prive",
            date_chirurgie="01/06/2026", prochaine_action="Controle",
            date_echeance="01/07/2026"),
        db_path=db,
    )
    nouveau_id = repo.dupliquer_cas(cid, db_path=db)
    copie = repo.get_cas(nouveau_id, db_path=db)
    assert copie.dents == "36"
    assert copie.actes_prevus == "Pose d'implant"
    assert copie.etapes == "Etape 1"
    assert copie.prochaine_action == "Controle"
    # Champs propres au dossier : remis a zero.
    assert copie.statut == "A preparer"
    assert copie.notes == ""
    assert copie.date_chirurgie == ""
    assert copie.date_echeance == ""


def test_dupliquer_cas_vers_autre_patient(db):
    pid1 = repo.create_patient(Patient(nom="Source", prenom="A"), db_path=db)
    pid2 = repo.create_patient(Patient(nom="Cible", prenom="B"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid1, dents="11"), db_path=db)
    nouveau_id = repo.dupliquer_cas(cid, patient_id_cible=pid2, db_path=db)
    assert repo.get_cas(nouveau_id, db_path=db).patient_id == pid2
    assert len(repo.list_cas(patient_id=pid2, db_path=db)) == 1


# --- Etape suivante / controle avant chirurgie ------------------------------

def test_set_statut_ne_touche_que_le_statut(db):
    pid = repo.create_patient(Patient(nom="Statut", prenom="Test"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", statut="A preparer",
            prochaine_action="Envoyer devis", notes="memo"),
        db_path=db,
    )
    repo.set_statut(cid, "Devis envoye", db_path=db)
    cas = repo.get_cas(cid, db_path=db)
    assert cas.statut == "Devis envoye"
    assert cas.prochaine_action == "Envoyer devis"
    assert cas.notes == "memo"


def test_types_documents_generes(db):
    pid = repo.create_patient(Patient(nom="Doc", prenom="Test"), db_path=db)
    cid = repo.create_cas(Cas(patient_id=pid, dents="11"), db_path=db)
    assert repo.types_documents_generes(cid, db_path=db) == set()
    repo.record_document(cid, "consentement", "Consentement", "x.html", "html", db_path=db)
    repo.record_document(cid, "consentement", "Consentement v2", "y.html", "html", db_path=db)
    repo.record_document(cid, "instructions_preop", "Pre-op", "z.html", "html", db_path=db)
    assert repo.types_documents_generes(cid, db_path=db) == {
        "consentement", "instructions_preop"
    }


# --- Avancement de statut avec rappel automatique ---------------------------

def test_avancer_statut_cree_un_rappel_auto(db):
    pid = repo.create_patient(Patient(nom="Auto", prenom="Rappel"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", statut="A preparer"), db_path=db
    )
    nouveau, action = repo.avancer_statut(cid, db_path=db)
    assert nouveau == "Devis envoye"
    assert action  # un rappel a ete propose
    cas = repo.get_cas(cid, db_path=db)
    assert cas.statut == "Devis envoye"
    assert cas.prochaine_action == action
    assert cas.date_echeance  # echeance calculee


def test_avancer_statut_ne_remplace_pas_une_action_existante(db):
    pid = repo.create_patient(Patient(nom="Auto", prenom="Existant"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", statut="A preparer",
            prochaine_action="Action deja prevue", date_echeance="01/10/2026"),
        db_path=db,
    )
    nouveau, action = repo.avancer_statut(cid, db_path=db)
    assert nouveau == "Devis envoye"
    assert action == ""  # pas de rappel ajoute
    cas = repo.get_cas(cid, db_path=db)
    assert cas.prochaine_action == "Action deja prevue"
    assert cas.date_echeance == "01/10/2026"


def test_avancer_statut_sans_effet_sur_dernier_statut(db):
    pid = repo.create_patient(Patient(nom="Auto", prenom="Fin"), db_path=db)
    cid = repo.create_cas(
        Cas(patient_id=pid, dents="36", statut="Termine"), db_path=db
    )
    nouveau, action = repo.avancer_statut(cid, db_path=db)
    assert nouveau == "Termine"
    assert action == ""
    assert repo.get_cas(cid, db_path=db).statut == "Termine"


# --- Synthese de dossier ------------------------------------------------------

def test_synthese_dossier_contient_suivi_et_finance():
    patient = Patient(id=4, nom="Martin", prenom="Claire")
    cas = Cas(id=5, patient_id=4, dents="36", actes_prevus="Pose d'implant",
              statut="Devis envoye")
    extra = {
        "prochaine_action": "Relancer le patient",
        "date_echeance": "01/10/2026",
        "montant_devis": 2200.0,
        "devis_statut": "Accepte",
        "total_paye": 700.0,
        "reste_du": 1500.0,
        "documents_generes": ["Devis implantaire", "Consentement eclaire"],
    }
    contexte = docgen.build_context(
        patient, cas, settings=config.DEFAULT_SETTINGS, extra=extra
    )
    html = docgen.render_html("synthese_dossier", contexte)
    assert "Claire Martin" in html
    assert "Relancer le patient" in html
    assert "2200.00" in html
    assert "1500.00" in html
    assert "Devis implantaire" in html
    assert "{{" not in html


# --- Feuille de journee -------------------------------------------------------

def test_feuille_jour_rendu_complet():
    contexte = {
        **config.DEFAULT_SETTINGS,
        "date_jour_complet": "Jeudi 11 septembre 2026",
        "date_jour": "11/09/2026",
        "chirurgies": [
            {"patient": "Claire Martin", "dents": "36",
             "actes": "Pose d'implant", "etat_dossier": "Complet"},
        ],
        "rappels": [
            {"patient": "Hugo Dubois", "action": "Relancer le devis",
             "echeance": "10/09/2026"},
        ],
        "devis_attente": [
            {"patient": "Hugo Dubois", "dents": "11", "montant": 1790.0},
        ],
    }
    html = docgen.render_html("feuille_jour", contexte)
    assert "Jeudi 11 septembre 2026" in html
    assert "Claire Martin" in html
    assert "Relancer le devis" in html
    assert "1790.00" in html
    assert "{{" not in html


def test_feuille_jour_rendu_vide():
    """Une journee sans rien a faire doit rendre sans erreur."""
    contexte = {
        **config.DEFAULT_SETTINGS,
        "date_jour_complet": "Jeudi 11 septembre 2026",
        "date_jour": "11/09/2026",
        "chirurgies": [], "rappels": [], "devis_attente": [],
    }
    html = docgen.render_html("feuille_jour", contexte)
    assert "Aucune chirurgie prevue aujourd'hui." in html
    assert "Aucun rappel a traiter." in html
    assert "Aucun devis en attente de reponse." in html


# --- Confidentialite : aucun appel externe dans le code metier --------------

def test_aucun_appel_externe_dans_le_code():
    """Le code metier et l'interface n'importent aucune lib de reseau."""
    racine = Path(__file__).resolve().parent.parent
    interdits = ("import requests", "import urllib", "import socket",
                 "import http.client", "from urllib", "import httpx",
                 "smtplib", "ftplib")
    cibles = [racine / "Accueil.py"]
    cibles += list((racine / "core").glob("*.py"))
    cibles += list((racine / "pages").glob("*.py"))
    cibles += list((racine / "examples").glob("*.py"))

    fautifs = []
    for f in cibles:
        contenu = f.read_text(encoding="utf-8")
        for motif in interdits:
            if motif in contenu:
                fautifs.append(f"{f.name}: {motif}")
    assert not fautifs, f"Appel externe potentiel detecte : {fautifs}"
