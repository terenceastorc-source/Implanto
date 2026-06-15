"""Acces a la base SQLite locale (fichier unique, aucune dependance reseau)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nom            TEXT NOT NULL,
    prenom         TEXT NOT NULL,
    date_naissance TEXT DEFAULT '',
    telephone      TEXT DEFAULT '',
    email          TEXT DEFAULT '',
    notes          TEXT DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS cas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER NOT NULL,
    dents            TEXT DEFAULT '',
    actes_prevus     TEXT DEFAULT '',
    etapes           TEXT DEFAULT '',
    date_chirurgie   TEXT DEFAULT '',
    statut           TEXT DEFAULT 'A preparer',
    notes            TEXT DEFAULT '',
    prochaine_action TEXT DEFAULT '',
    date_echeance    TEXT DEFAULT '',
    montant_devis    REAL DEFAULT 0,
    devis_statut     TEXT DEFAULT 'Non envoye',
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (patient_id) REFERENCES patients (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cas_id      INTEGER NOT NULL,
    type        TEXT NOT NULL,
    titre       TEXT DEFAULT '',
    chemin      TEXT NOT NULL,
    format      TEXT DEFAULT 'html',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (cas_id) REFERENCES cas (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paiements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cas_id        INTEGER NOT NULL,
    date_paiement TEXT DEFAULT '',
    montant       REAL DEFAULT 0,
    moyen         TEXT DEFAULT '',
    notes         TEXT DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (cas_id) REFERENCES cas (id) ON DELETE CASCADE
);
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Ouvre une connexion SQLite avec les cles etrangeres activees."""
    config.ensure_dirs()
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Colonnes ajoutees apres la v1 : on les cree au besoin sur les bases existantes.
_MIGRATIONS_CAS = {
    "prochaine_action": "TEXT DEFAULT ''",
    "date_echeance": "TEXT DEFAULT ''",
    "montant_devis": "REAL DEFAULT 0",
    "devis_statut": "TEXT DEFAULT 'Non envoye'",
}


def _migrer(conn: sqlite3.Connection) -> None:
    """Ajoute les colonnes manquantes aux bases creees avec une ancienne version."""
    colonnes = {row["name"] for row in conn.execute("PRAGMA table_info(cas)").fetchall()}
    for nom, definition in _MIGRATIONS_CAS.items():
        if nom not in colonnes:
            conn.execute(f"ALTER TABLE cas ADD COLUMN {nom} {definition}")


def init_db(db_path: Path | None = None) -> None:
    """Cree les tables si elles n'existent pas encore (et applique les migrations)."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        _migrer(conn)
        conn.commit()
    finally:
        conn.close()
