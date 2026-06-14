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
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    dents          TEXT DEFAULT '',
    actes_prevus   TEXT DEFAULT '',
    etapes         TEXT DEFAULT '',
    date_chirurgie TEXT DEFAULT '',
    statut         TEXT DEFAULT 'A preparer',
    notes          TEXT DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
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
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Ouvre une connexion SQLite avec les cles etrangeres activees."""
    config.ensure_dirs()
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Cree les tables si elles n'existent pas encore."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
