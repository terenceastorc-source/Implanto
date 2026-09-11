"""Operations de lecture/ecriture (CRUD) sur les patients, cas et documents."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

from .database import get_connection
from .models import STATUTS, SUIVI_AUTO, Cas, Patient


# --- Patients ---------------------------------------------------------------

def _row_to_patient(row: sqlite3.Row) -> Patient:
    return Patient(
        id=row["id"],
        nom=row["nom"],
        prenom=row["prenom"],
        date_naissance=row["date_naissance"],
        telephone=row["telephone"],
        email=row["email"],
        notes=row["notes"],
        created_at=row["created_at"],
    )


def create_patient(patient: Patient, db_path: Path | None = None) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO patients (nom, prenom, date_naissance, telephone, email, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (patient.nom, patient.prenom, patient.date_naissance,
             patient.telephone, patient.email, patient.notes),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_patient(patient: Patient, db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """UPDATE patients
               SET nom=?, prenom=?, date_naissance=?, telephone=?, email=?, notes=?
               WHERE id=?""",
            (patient.nom, patient.prenom, patient.date_naissance,
             patient.telephone, patient.email, patient.notes, patient.id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_patient(patient_id: int, db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM patients WHERE id=?", (patient_id,))
        conn.commit()
    finally:
        conn.close()


def list_patients(db_path: Path | None = None) -> list[Patient]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM patients ORDER BY nom COLLATE NOCASE, prenom COLLATE NOCASE"
        ).fetchall()
        return [_row_to_patient(r) for r in rows]
    finally:
        conn.close()


def get_patient(patient_id: int, db_path: Path | None = None) -> Patient | None:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        return _row_to_patient(row) if row else None
    finally:
        conn.close()


def importer_patients(lignes: list[dict], db_path: Path | None = None) -> tuple[int, int]:
    """Cree les patients d'un import CSV en evitant les doublons.

    Un doublon = meme nom + prenom + date de naissance (insensible a la casse)
    qu'un patient deja enregistre. Retourne (crees, doublons_ignores).
    """
    existants = {
        (p.nom.strip().lower(), p.prenom.strip().lower(), p.date_naissance.strip())
        for p in list_patients(db_path)
    }
    crees, doublons = 0, 0
    for ligne in lignes:
        cle = (
            ligne.get("nom", "").strip().lower(),
            ligne.get("prenom", "").strip().lower(),
            ligne.get("date_naissance", "").strip(),
        )
        if cle in existants:
            doublons += 1
            continue
        create_patient(
            Patient(
                nom=ligne.get("nom", "").strip(),
                prenom=ligne.get("prenom", "").strip(),
                date_naissance=ligne.get("date_naissance", "").strip(),
                telephone=ligne.get("telephone", "").strip(),
                email=ligne.get("email", "").strip(),
                notes=ligne.get("notes", "").strip(),
            ),
            db_path,
        )
        existants.add(cle)
        crees += 1
    return crees, doublons


# --- Cas implantaires -------------------------------------------------------

def _row_to_cas(row: sqlite3.Row) -> Cas:
    cles = row.keys()
    return Cas(
        id=row["id"],
        patient_id=row["patient_id"],
        dents=row["dents"],
        actes_prevus=row["actes_prevus"],
        etapes=row["etapes"],
        date_chirurgie=row["date_chirurgie"],
        statut=row["statut"],
        notes=row["notes"],
        prochaine_action=row["prochaine_action"] if "prochaine_action" in cles else "",
        date_echeance=row["date_echeance"] if "date_echeance" in cles else "",
        montant_devis=row["montant_devis"] if "montant_devis" in cles and row["montant_devis"] is not None else 0.0,
        devis_statut=row["devis_statut"] if "devis_statut" in cles and row["devis_statut"] else "Non envoye",
        created_at=row["created_at"],
    )


def create_cas(cas: Cas, db_path: Path | None = None) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO cas (patient_id, dents, actes_prevus, etapes,
                                date_chirurgie, statut, notes,
                                prochaine_action, date_echeance)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (cas.patient_id, cas.dents, cas.actes_prevus, cas.etapes,
             cas.date_chirurgie, cas.statut, cas.notes,
             cas.prochaine_action, cas.date_echeance),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_cas(cas: Cas, db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """UPDATE cas
               SET dents=?, actes_prevus=?, etapes=?, date_chirurgie=?,
                   statut=?, notes=?, prochaine_action=?, date_echeance=?
               WHERE id=?""",
            (cas.dents, cas.actes_prevus, cas.etapes, cas.date_chirurgie,
             cas.statut, cas.notes, cas.prochaine_action, cas.date_echeance, cas.id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_cas(cas_id: int, db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM cas WHERE id=?", (cas_id,))
        conn.commit()
    finally:
        conn.close()


def list_cas(patient_id: int | None = None, db_path: Path | None = None) -> list[Cas]:
    conn = get_connection(db_path)
    try:
        if patient_id is None:
            rows = conn.execute("SELECT * FROM cas ORDER BY id DESC").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM cas WHERE patient_id=? ORDER BY id DESC", (patient_id,)
            ).fetchall()
        return [_row_to_cas(r) for r in rows]
    finally:
        conn.close()


def get_cas(cas_id: int, db_path: Path | None = None) -> Cas | None:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM cas WHERE id=?", (cas_id,)).fetchone()
        return _row_to_cas(row) if row else None
    finally:
        conn.close()


def set_statut(cas_id: int, statut: str, db_path: Path | None = None) -> None:
    """Met a jour uniquement le statut d'un cas (bouton 'etape suivante').

    Fonction dediee : ne touche a aucun autre champ du dossier.
    """
    conn = get_connection(db_path)
    try:
        conn.execute("UPDATE cas SET statut=? WHERE id=?", (statut, cas_id))
        conn.commit()
    finally:
        conn.close()


def avancer_statut(cas_id: int, db_path: Path | None = None) -> tuple[str, str]:
    """Passe un cas au statut suivant et propose un rappel administratif.

    Si aucune prochaine action n'est deja renseignee et que le nouveau statut
    figure dans SUIVI_AUTO, un rappel par defaut est cree avec son echeance.
    Retourne (nouveau_statut, action_creee) ; action_creee est vide si aucun
    rappel n'a ete ajoute.
    """
    cas = get_cas(cas_id, db_path)
    if cas is None:
        raise ValueError(f"Cas #{cas_id} introuvable.")
    if cas.statut not in STATUTS or cas.statut == STATUTS[-1]:
        return cas.statut, ""
    suivant = STATUTS[STATUTS.index(cas.statut) + 1]
    set_statut(cas_id, suivant, db_path)
    action_creee = ""
    if not (cas.prochaine_action or "").strip() and suivant in SUIVI_AUTO:
        action, delai = SUIVI_AUTO[suivant]
        echeance = (date.today() + timedelta(days=delai)).strftime("%d/%m/%Y")
        set_suivi(cas_id, action, echeance, db_path)
        action_creee = action
    return suivant, action_creee


def dupliquer_cas(
    cas_id: int, patient_id_cible: int | None = None, db_path: Path | None = None,
) -> int:
    """Cree un nouveau cas a partir d'un cas existant (gain de temps).

    Copie les dents, actes, etapes et la prochaine action ; remet le statut au
    depart et vide les dates (chirurgie, echeance) et les notes, qui sont
    propres a chaque dossier. Ne copie ni finance ni documents.
    Retourne l'identifiant du nouveau cas.
    """
    source = get_cas(cas_id, db_path)
    if source is None:
        raise ValueError(f"Cas #{cas_id} introuvable.")
    copie = Cas(
        patient_id=patient_id_cible or source.patient_id,
        dents=source.dents,
        actes_prevus=source.actes_prevus,
        etapes=source.etapes,
        statut=STATUTS[0],
        prochaine_action=source.prochaine_action,
    )
    return create_cas(copie, db_path)


# --- Documents generes ------------------------------------------------------

def record_document(
    cas_id: int, type_: str, titre: str, chemin: str, format_: str,
    db_path: Path | None = None,
) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO documents (cas_id, type, titre, chemin, format)
               VALUES (?, ?, ?, ?, ?)""",
            (cas_id, type_, titre, chemin, format_),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_documents(cas_id: int, db_path: Path | None = None) -> list[dict]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM documents WHERE cas_id=? ORDER BY id DESC", (cas_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def types_documents_generes(cas_id: int, db_path: Path | None = None) -> set[str]:
    """Types de documents deja generes pour un cas (controle avant chirurgie)."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT DISTINCT type FROM documents WHERE cas_id=?", (cas_id,)
        ).fetchall()
        return {r["type"] for r in rows}
    finally:
        conn.close()


def list_recent_documents(limit: int = 5, db_path: Path | None = None) -> list[dict]:
    """Derniers documents generes, avec le patient et le cas associes."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT d.titre, d.format, d.created_at, d.cas_id,
                      p.nom, p.prenom
               FROM documents d
               JOIN cas c ON c.id = d.cas_id
               JOIN patients p ON p.id = c.patient_id
               ORDER BY d.id DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --- Statistiques (tableau de bord) -----------------------------------------

def compter_cas_par_statut(db_path: Path | None = None) -> dict[str, int]:
    """Compte les cas regroupes par statut."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT statut, COUNT(*) AS n FROM cas GROUP BY statut"
        ).fetchall()
        return {r["statut"]: r["n"] for r in rows}
    finally:
        conn.close()


def list_echeances(db_path: Path | None = None) -> list[dict]:
    """Cas ayant une echeance renseignee, avec le patient associe.

    Le tri chronologique est effectue par l'appelant (les dates sont stockees
    au format texte JJ/MM/AAAA).
    """
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT c.id AS cas_id, c.dents, c.statut,
                      c.prochaine_action, c.date_echeance,
                      p.id AS patient_id, p.nom, p.prenom
               FROM cas c
               JOIN patients p ON p.id = c.patient_id
               WHERE COALESCE(c.date_echeance, '') <> ''
                  OR COALESCE(c.prochaine_action, '') <> ''"""
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def set_suivi(
    cas_id: int, prochaine_action: str, date_echeance: str,
    db_path: Path | None = None,
) -> None:
    """Met a jour uniquement le suivi (action + echeance) d'un cas.

    Fonction dediee aux rappels actionnables de l'accueil (marquer fait,
    reporter) : elle ne touche pas aux autres champs du cas.
    """
    conn = get_connection(db_path)
    try:
        conn.execute(
            "UPDATE cas SET prochaine_action=?, date_echeance=? WHERE id=?",
            (prochaine_action, date_echeance, cas_id),
        )
        conn.commit()
    finally:
        conn.close()


# --- Suivi financier (devis + paiements) ------------------------------------

def set_finance(
    cas_id: int, montant_devis: float, devis_statut: str,
    db_path: Path | None = None,
) -> None:
    """Met a jour le montant et le statut du devis d'un cas.

    Fonction dediee : la page Cas n'ecrit pas ces colonnes pour ne pas
    ecraser le suivi financier saisi ailleurs.
    """
    conn = get_connection(db_path)
    try:
        conn.execute(
            "UPDATE cas SET montant_devis=?, devis_statut=? WHERE id=?",
            (float(montant_devis or 0), devis_statut, cas_id),
        )
        conn.commit()
    finally:
        conn.close()


def set_montant_devis_si_vide(
    cas_id: int, montant: float, db_path: Path | None = None,
) -> None:
    """Renseigne le montant du devis seulement s'il n'a pas encore ete saisi.

    Utilise a la generation d'un devis : on pre-remplit le suivi financier
    sans ecraser un montant deja ajuste manuellement par le praticien.
    """
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT montant_devis FROM cas WHERE id=?", (cas_id,)
        ).fetchone()
        if row is not None and not (row["montant_devis"] or 0):
            conn.execute(
                "UPDATE cas SET montant_devis=? WHERE id=?",
                (float(montant or 0), cas_id),
            )
            conn.commit()
    finally:
        conn.close()


def add_paiement(
    cas_id: int, date_paiement: str, montant: float, moyen: str = "",
    notes: str = "", db_path: Path | None = None,
) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """INSERT INTO paiements (cas_id, date_paiement, montant, moyen, notes)
               VALUES (?, ?, ?, ?, ?)""",
            (cas_id, date_paiement, float(montant or 0), moyen, notes),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def delete_paiement(paiement_id: int, db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM paiements WHERE id=?", (paiement_id,))
        conn.commit()
    finally:
        conn.close()


def list_paiements(cas_id: int, db_path: Path | None = None) -> list[dict]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM paiements WHERE cas_id=? ORDER BY id DESC", (cas_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def total_paye(cas_id: int, db_path: Path | None = None) -> float:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(montant), 0) AS total FROM paiements WHERE cas_id=?",
            (cas_id,),
        ).fetchone()
        return float(row["total"] or 0)
    finally:
        conn.close()


def list_finances(db_path: Path | None = None) -> list[dict]:
    """Synthese financiere par cas : devis, total paye, reste du, patient."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """SELECT c.id AS cas_id, c.dents, c.statut,
                      COALESCE(c.montant_devis, 0) AS montant_devis,
                      COALESCE(c.devis_statut, 'Non envoye') AS devis_statut,
                      COALESCE((SELECT SUM(montant) FROM paiements
                                WHERE cas_id = c.id), 0) AS total_paye,
                      p.id AS patient_id, p.nom, p.prenom
               FROM cas c
               JOIN patients p ON p.id = c.patient_id
               ORDER BY c.id DESC"""
        ).fetchall()
        resultats = []
        for r in rows:
            d = dict(r)
            d["reste_du"] = float(d["montant_devis"] or 0) - float(d["total_paye"] or 0)
            resultats.append(d)
        return resultats
    finally:
        conn.close()
