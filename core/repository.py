"""Operations de lecture/ecriture (CRUD) sur les patients, cas et documents."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .database import get_connection
from .models import Cas, Patient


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
