"""Chemins et parametres globaux de l'application.

Tout est range relativement a la racine du projet : aucune donnee ne quitte
le poste, aucun service externe n'est appele.
"""

from __future__ import annotations

import json
from pathlib import Path

# --- Version de l'outil (reportee dans le pied de page des documents) -------
APP_VERSION = "2.0"

# --- Arborescence du projet -------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
BACKUPS_DIR = DATA_DIR / "backups"
TEMPLATES_DIR = BASE_DIR / "templates"

DB_PATH = DATA_DIR / "cabinet.db"
SETTINGS_PATH = DATA_DIR / "parametres_cabinet.json"


# --- Parametres du cabinet (editables) --------------------------------------
# Ces valeurs alimentent les en-tetes de documents (devis, courriers...).
# Elles sont modifiables depuis la page "Parametres" ou directement dans le
# fichier data/parametres_cabinet.json.
DEFAULT_SETTINGS = {
    "cabinet_nom": "Cabinet dentaire",
    "cabinet_adresse": "1 rue de l'Exemple, 75000 Paris",
    "cabinet_telephone": "01 23 45 67 89",
    "cabinet_email": "contact@cabinet-exemple.fr",
    "praticien_nom": "Dr Nom Prenom",
    "praticien_titre": "Chirurgien-dentiste",
    "praticien_rpps": "00000000000",
}


def ensure_dirs() -> None:
    """Cree les dossiers de donnees s'ils n'existent pas."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> dict:
    """Charge les parametres du cabinet, en completant avec les valeurs par defaut."""
    ensure_dirs()
    settings = dict(DEFAULT_SETTINGS)
    if SETTINGS_PATH.exists():
        try:
            settings.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return settings


def save_settings(settings: dict) -> None:
    """Enregistre les parametres du cabinet sur le disque."""
    ensure_dirs()
    SETTINGS_PATH.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
    )
