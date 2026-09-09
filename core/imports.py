"""Import de patients depuis un fichier CSV (export de tableur ou d'un autre logiciel).

Tout est traite localement : le fichier est lu en memoire, rien n'est envoye.
"""

from __future__ import annotations

import csv
import io
import unicodedata

# Noms de colonnes reconnus (apres normalisation) -> champ patient.
ALIAS_COLONNES = {
    "nom": "nom",
    "nom de famille": "nom",
    "name": "nom",
    "prenom": "prenom",
    "first name": "prenom",
    "date_naissance": "date_naissance",
    "date de naissance": "date_naissance",
    "naissance": "date_naissance",
    "ddn": "date_naissance",
    "ne le": "date_naissance",
    "nee le": "date_naissance",
    "telephone": "telephone",
    "tel": "telephone",
    "portable": "telephone",
    "mobile": "telephone",
    "phone": "telephone",
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "courriel": "email",
    "notes": "notes",
    "note": "notes",
    "commentaire": "notes",
    "commentaires": "notes",
}


def _normaliser(texte: str) -> str:
    """Minuscules, sans accents ni espaces superflus (pour comparer les entetes)."""
    texte = unicodedata.normalize("NFKD", texte or "")
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return texte.strip().lower()


def analyser_csv_patients(contenu: bytes) -> tuple[list[dict], list[str]]:
    """Analyse un fichier CSV et retourne (lignes patients, messages d'alerte).

    - Separateur detecte automatiquement (';' ou ',').
    - Entetes tolerantes : Nom, Prenom, Date de naissance, Tel, Email, Notes...
    - Les lignes sans nom ni prenom sont ignorees (comptees dans les alertes).
    """
    alertes: list[str] = []
    texte = contenu.decode("utf-8-sig", errors="replace")
    premiere_ligne = texte.splitlines()[0] if texte.splitlines() else ""
    delimiteur = ";" if premiere_ligne.count(";") >= premiere_ligne.count(",") else ","

    lecteur = csv.DictReader(io.StringIO(texte), delimiter=delimiteur)
    if not lecteur.fieldnames:
        return [], ["Fichier vide ou illisible."]

    correspondance = {}  # entete d'origine -> champ patient
    for entete in lecteur.fieldnames:
        champ = ALIAS_COLONNES.get(_normaliser(entete))
        if champ and champ not in correspondance.values():
            correspondance[entete] = champ

    champs_trouves = set(correspondance.values())
    if "nom" not in champs_trouves or "prenom" not in champs_trouves:
        return [], [
            "Colonnes 'Nom' et 'Prenom' introuvables. Entetes attendues : "
            "Nom, Prenom, Date de naissance, Telephone, Email, Notes."
        ]

    lignes: list[dict] = []
    ignorees = 0
    for ligne in lecteur:
        patient = {"nom": "", "prenom": "", "date_naissance": "",
                   "telephone": "", "email": "", "notes": ""}
        for entete, champ in correspondance.items():
            patient[champ] = (ligne.get(entete) or "").strip()
        if not patient["nom"] and not patient["prenom"]:
            ignorees += 1
            continue
        lignes.append(patient)

    if ignorees:
        alertes.append(f"{ignorees} ligne(s) sans nom ni prenom ignoree(s).")
    if not lignes:
        alertes.append("Aucun patient exploitable dans ce fichier.")
    return lignes, alertes
