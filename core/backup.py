"""Sauvegarde et restauration locales de la base SQLite.

Tout reste sur le poste : les sauvegardes sont des copies coherentes de la base
rangees dans data/backups/. La restauration cree d'abord une sauvegarde de
securite de la base actuelle avant de la remplacer (aucune perte silencieuse).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from . import config

PREFIXE = "cabinet_"
PREFIXE_SECURITE = "avant_restauration_"


def _copie_coherente(source: Path, destination: Path) -> None:
    """Copie une base SQLite de maniere coherente via l'API de sauvegarde."""
    src = sqlite3.connect(source)
    try:
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def create_backup(
    db_path: Path | None = None, backups_dir: Path | None = None
) -> Path:
    """Cree une sauvegarde horodatee de la base et renvoie son chemin.

    Si la base n'existe pas encore, une base vide est d'abord initialisee.
    """
    db_path = db_path or config.DB_PATH
    backups_dir = backups_dir or config.BACKUPS_DIR
    backups_dir.mkdir(parents=True, exist_ok=True)

    if not Path(db_path).exists():
        # Importe ici pour eviter une dependance circulaire au chargement.
        from .database import init_db
        init_db(db_path)

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = backups_dir / f"{PREFIXE}{horodatage}.db"
    _copie_coherente(Path(db_path), destination)
    return destination


def list_backups(backups_dir: Path | None = None) -> list[dict]:
    """Liste les sauvegardes disponibles, de la plus recente a la plus ancienne."""
    backups_dir = backups_dir or config.BACKUPS_DIR
    if not Path(backups_dir).exists():
        return []
    fichiers = sorted(
        Path(backups_dir).glob(f"{PREFIXE}*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    resultats = []
    for f in fichiers:
        stat = f.stat()
        resultats.append({
            "nom": f.name,
            "chemin": str(f),
            "taille_ko": round(stat.st_size / 1024, 1),
            "date": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M"),
        })
    return resultats


def restore_backup(
    backup_path: Path | str, db_path: Path | None = None
) -> Path:
    """Restaure une sauvegarde dans la base active.

    Avant tout remplacement, une sauvegarde de securite de la base actuelle est
    creee (prefixe 'avant_restauration_'). Renvoie le chemin de cette sauvegarde
    de securite afin de pouvoir revenir en arriere si besoin.
    """
    db_path = Path(db_path or config.DB_PATH)
    backup_path = Path(backup_path)

    if not backup_path.exists():
        raise FileNotFoundError(f"Sauvegarde introuvable : {backup_path}")

    config.BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Sauvegarde de securite de l'etat actuel (si une base existe deja).
    securite = config.BACKUPS_DIR / (
        f"{PREFIXE_SECURITE}{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    )
    if db_path.exists():
        _copie_coherente(db_path, securite)

    # 2) Remplacement de la base active par la sauvegarde choisie.
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _copie_coherente(backup_path, db_path)

    return securite
