"""Generation des documents administratifs a partir des modeles Jinja2.

Chaque document est rendu en HTML (toujours disponible) puis, si la
bibliotheque WeasyPrint est installee, egalement en PDF. Les fichiers sont
ranges par patient et par cas dans data/documents/.
"""

from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path

from jinja2 import (
    ChainableUndefined,
    Environment,
    FileSystemLoader,
    select_autoescape,
)

from . import config
from .models import Cas, Patient, TYPES_DOCUMENTS

# Avertissement standard repris dans le pied de page de tous les documents.
AVERTISSEMENT_STANDARD = (
    "Document administratif genere automatiquement, a verifier et adapter par le "
    "praticien. Il ne constitue pas un avis medical et ne remplace pas le jugement "
    "clinique."
)

# Source UNIQUE de documentation des variables (utilisee par la page d'aide).
# (nom de variable, description).
DOCUMENT_VARIABLES: list[tuple[str, str]] = [
    ("patient_nom", "Nom de famille du patient"),
    ("patient_prenom", "Prenom du patient"),
    ("patient_nom_complet", "Prenom + nom du patient"),
    ("patient_date_naissance", "Date de naissance du patient"),
    ("patient_telephone", "Telephone du patient"),
    ("patient_email", "Email du patient"),
    ("patient_notes", "Notes libres de la fiche patient"),
    ("dents", "Dent(s) ou secteur concerne(s)"),
    ("actes_prevus", "Liste des actes prevus pour le cas"),
    ("etapes", "Etapes prevues du traitement"),
    ("date_chirurgie", "Date de chirurgie prevue"),
    ("statut", "Statut administratif du dossier"),
    ("cas_notes", "Notes libres du cas"),
    ("reference_dossier", "Reference unique du dossier (ex. DOSSIER-0002-CAS-0003)"),
    ("date_jour", "Date du jour (JJ/MM/AAAA)"),
    ("date_generation", "Date et heure de generation du document"),
    ("version_outil", "Version de l'outil"),
    ("avertissement", "Avertissement standard (pied de page)"),
    ("cabinet_nom", "Nom du cabinet"),
    ("cabinet_adresse", "Adresse du cabinet"),
    ("cabinet_telephone", "Telephone du cabinet"),
    ("cabinet_email", "Email du cabinet"),
    ("praticien_nom", "Nom du praticien"),
    ("praticien_titre", "Titre du praticien"),
    ("praticien_rpps", "Numero RPPS du praticien"),
]

# Variables specifiques a certains documents (saisies au moment de la generation).
VARIABLES_SPECIFIQUES: dict[str, list[tuple[str, str]]] = {
    "devis": [
        ("lignes", "Lignes du devis (acte, dent, honoraires, base de remboursement)"),
        ("total_honoraires", "Total des honoraires"),
        ("total_base", "Total des bases de remboursement"),
        ("validite_jours", "Duree de validite du devis en jours"),
    ],
    "courrier_patient": [
        ("formule_appel", "Formule d'appel"),
        ("corps_libre", "Corps du courrier personnalise"),
        ("formule_politesse", "Formule de politesse finale"),
    ],
    "courrier_correspondant": [
        ("correspondant_nom", "Nom du correspondant"),
        ("correspondant_adresse", "Adresse du correspondant"),
        ("corps_libre", "Corps du courrier personnalise"),
    ],
    "compte_rendu_operatoire": [
        ("anesthesie", "Type d'anesthesie"),
        ("deroulement", "Deroulement de l'intervention"),
        ("materiel", "Materiel implante (tracabilite)"),
        ("suites", "Suites et consignes"),
    ],
    "instructions_preop": [("consignes_specifiques", "Consignes specifiques")],
    "instructions_postop": [("consignes_specifiques", "Consignes specifiques")],
    "synthese_dossier": [
        ("prochaine_action", "Prochaine action administrative prevue"),
        ("date_echeance", "Echeance de la prochaine action"),
        ("montant_devis", "Montant du devis (suivi financier)"),
        ("devis_statut", "Statut du devis (envoye, accepte...)"),
        ("total_paye", "Total des paiements enregistres"),
        ("reste_du", "Reste du (devis - paiements)"),
        ("documents_generes", "Liste des documents deja generes pour le cas"),
    ],
}

# Detection de WeasyPrint (optionnel). En cas d'absence, on reste en HTML.
try:  # pragma: no cover - depend de l'environnement
    from weasyprint import HTML as _WeasyHTML  # type: ignore
    PDF_DISPONIBLE = True
    PDF_ERREUR_IMPORT = ""
except Exception as exc:  # noqa: BLE001 - toute erreur d'import = pas de PDF
    _WeasyHTML = None
    PDF_DISPONIBLE = False
    PDF_ERREUR_IMPORT = str(exc)


def statut_pdf() -> dict:
    """Retourne l'etat de la generation PDF pour affichage dans l'interface."""
    return {
        "disponible": PDF_DISPONIBLE,
        "moteur": "WeasyPrint" if PDF_DISPONIBLE else None,
        "detail": (
            "Generation PDF directe active (WeasyPrint)."
            if PDF_DISPONIBLE
            else "WeasyPrint non disponible : sortie HTML (imprimable en PDF "
                 "depuis le navigateur via Fichier > Imprimer > Enregistrer en PDF)."
        ),
    }


def _env() -> Environment:
    # ChainableUndefined : une variable manquante n'interrompt pas le rendu
    # (elle s'affiche vide), ce qui evite de casser la generation d'un document.
    return Environment(
        loader=FileSystemLoader(str(config.TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=ChainableUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def reference_dossier(patient: Patient, cas: Cas) -> str:
    """Construit la reference unique d'un dossier/cas."""
    pid = f"{patient.id:04d}" if patient.id else "XXXX"
    cid = f"{cas.id:04d}" if cas.id else "XXXX"
    return f"DOSSIER-{pid}-CAS-{cid}"


def slugify(value: str) -> str:
    """Transforme un texte en nom de fichier/dossier sur (sans accents/espaces)."""
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    value = re.sub(r"[-\s]+", "_", value)
    return value or "sans_nom"


def list_templates() -> dict[str, str]:
    """Retourne les types de documents disposant d'un modele present sur le disque."""
    disponibles = {}
    for cle, libelle in TYPES_DOCUMENTS.items():
        if (config.TEMPLATES_DIR / f"{cle}.html.j2").exists():
            disponibles[cle] = libelle
    return disponibles


def build_context(
    patient: Patient,
    cas: Cas,
    settings: dict | None = None,
    extra: dict | None = None,
) -> dict:
    """Construit le dictionnaire de variables passe aux modeles.

    Toutes ces cles sont utilisables dans les templates, par ex. {{ patient_nom }}.
    """
    settings = settings or config.load_settings()
    maintenant = datetime.now()
    contexte = {
        # Patient
        "patient_nom": patient.nom,
        "patient_prenom": patient.prenom,
        "patient_nom_complet": patient.nom_complet,
        "patient_date_naissance": patient.date_naissance,
        "patient_telephone": patient.telephone,
        "patient_email": patient.email,
        "patient_notes": patient.notes,
        # Cas
        "dents": cas.dents,
        "actes_prevus": cas.actes_prevus,
        "etapes": cas.etapes,
        "date_chirurgie": cas.date_chirurgie,
        "statut": cas.statut,
        "cas_notes": cas.notes,
        "cas_id": cas.id,
        # Reference / tracabilite administrative
        "reference_dossier": reference_dossier(patient, cas),
        "date_jour": maintenant.strftime("%d/%m/%Y"),
        "date_generation": maintenant.strftime("%d/%m/%Y a %H:%M"),
        "version_outil": config.APP_VERSION,
        "avertissement": AVERTISSEMENT_STANDARD,
        # Cabinet / praticien (issus des parametres)
        **settings,
    }
    if extra:
        contexte.update(extra)
    return contexte


def render_html(type_document: str, contexte: dict) -> str:
    """Rend le modele HTML d'un type de document avec le contexte fourni."""
    template = _env().get_template(f"{type_document}.html.j2")
    return template.render(**contexte)


def _dossier_cas(patient: Patient, cas: Cas) -> Path:
    nom = f"{patient.id:04d}_{slugify(patient.nom_complet)}" if patient.id else slugify(patient.nom_complet)
    sous = f"cas_{cas.id:04d}" if cas.id else "cas"
    chemin = config.DOCUMENTS_DIR / nom / sous
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin


def generer_document(
    patient: Patient,
    cas: Cas,
    type_document: str,
    settings: dict | None = None,
    extra: dict | None = None,
) -> dict:
    """Genere un document et l'enregistre sur le disque.

    Retourne un dict : {type, titre, html_path, pdf_path|None, format, html}.
    """
    contexte = build_context(patient, cas, settings, extra)
    html = render_html(type_document, contexte)

    dossier = _dossier_cas(patient, cas)
    # Horodatage a la seconde : evite d'ecraser un document genere le meme jour.
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"{horodatage}_{type_document}"

    html_path = dossier / f"{base}.html"
    html_path.write_text(html, encoding="utf-8")

    pdf_path: Path | None = None
    if PDF_DISPONIBLE:
        try:  # pragma: no cover - depend de l'environnement
            pdf_path = dossier / f"{base}.pdf"
            _WeasyHTML(string=html, base_url=str(config.BASE_DIR)).write_pdf(str(pdf_path))
        except Exception:  # noqa: BLE001 - si echec PDF, on garde le HTML
            pdf_path = None

    return {
        "type": type_document,
        "titre": TYPES_DOCUMENTS.get(type_document, type_document),
        "html_path": str(html_path),
        "pdf_path": str(pdf_path) if pdf_path else None,
        "format": "pdf" if pdf_path else "html",
        "html": html,
    }


# --- Pack de documents (generation groupee en 1 clic) -----------------------

# Pack par defaut propose pour un cas : l'essentiel du dossier administratif.
PACK_DEFAUT = [
    "devis",
    "consentement",
    "instructions_preop",
    "instructions_postop",
    "checklist_preop",
]


def generer_pack(
    patient: Patient,
    cas: Cas,
    types: list[str],
    settings: dict | None = None,
    extra_par_type: dict | None = None,
) -> list[dict]:
    """Genere plusieurs documents d'un coup pour un meme cas.

    `extra_par_type` permet de passer des variables specifiques par type
    (ex. {"devis": {"lignes": [...]}}). Retourne la liste des resultats.
    """
    settings = settings or config.load_settings()
    extra_par_type = extra_par_type or {}
    resultats = []
    for type_document in types:
        extra = extra_par_type.get(type_document)
        resultats.append(
            generer_document(patient, cas, type_document, settings=settings, extra=extra)
        )
    return resultats


def creer_zip_documents(resultats: list[dict], reference: str = "dossier") -> bytes:
    """Assemble les documents generes (HTML et PDF si presents) dans un ZIP.

    Retourne le contenu binaire du ZIP, pret a etre propose au telechargement.
    """
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as zf:
        for resultat in resultats:
            for cle in ("html_path", "pdf_path"):
                chemin = resultat.get(cle)
                if chemin and Path(chemin).exists():
                    zf.write(chemin, arcname=Path(chemin).name)
    return tampon.getvalue()
