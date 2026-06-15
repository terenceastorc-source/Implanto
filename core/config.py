"""Chemins et parametres globaux de l'application.

Tout est range relativement a la racine du projet : aucune donnee ne quitte
le poste, aucun service externe n'est appele.
"""

from __future__ import annotations

import json
from pathlib import Path

# --- Version de l'outil (reportee dans le pied de page des documents) -------
APP_VERSION = "3.0"

# --- Arborescence du projet -------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
BACKUPS_DIR = DATA_DIR / "backups"
TEMPLATES_DIR = BASE_DIR / "templates"

DB_PATH = DATA_DIR / "cabinet.db"
SETTINGS_PATH = DATA_DIR / "parametres_cabinet.json"
CATALOGUE_PATH = DATA_DIR / "catalogue_actes.json"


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


# --- Catalogue d'actes et tarifs --------------------------------------------
# Liste d'actes avec honoraires et base de remboursement par defaut. Sert a
# pre-remplir automatiquement les devis. Modifiable depuis la page "Parametres"
# ou directement dans data/catalogue_actes.json.

def default_catalogue() -> list[dict]:
    """Catalogue initial : un acte par type connu, tarifs a 0 (a completer)."""
    from .models import ACTES  # import local pour eviter tout couplage circulaire
    return [
        {"acte": a, "honoraires": 0.0, "base_remboursement": 0.0} for a in ACTES
    ]


def load_catalogue() -> list[dict]:
    """Charge le catalogue d'actes/tarifs (ou le catalogue par defaut)."""
    ensure_dirs()
    if CATALOGUE_PATH.exists():
        try:
            donnees = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))
            if isinstance(donnees, list):
                return [
                    {
                        "acte": str(l.get("acte", "")).strip(),
                        "honoraires": float(l.get("honoraires") or 0),
                        "base_remboursement": float(l.get("base_remboursement") or 0),
                    }
                    for l in donnees
                    if str(l.get("acte", "")).strip()
                ]
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            pass
    return default_catalogue()


def save_catalogue(catalogue: list[dict]) -> None:
    """Enregistre le catalogue d'actes/tarifs sur le disque."""
    ensure_dirs()
    nettoye = [
        {
            "acte": str(l.get("acte", "")).strip(),
            "honoraires": float(l.get("honoraires") or 0),
            "base_remboursement": float(l.get("base_remboursement") or 0),
        }
        for l in catalogue
        if str(l.get("acte", "")).strip()
    ]
    CATALOGUE_PATH.write_text(
        json.dumps(nettoye, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def tarifs_par_acte() -> dict[str, dict]:
    """Index {nom_acte: {honoraires, base_remboursement}} pour acces rapide."""
    return {l["acte"]: l for l in load_catalogue()}
