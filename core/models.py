"""Modeles de donnees et listes de reference (statuts, types d'actes...)."""

from __future__ import annotations

from dataclasses import dataclass

# --- Listes de reference ----------------------------------------------------

# Statuts possibles d'un cas implantaire (ordre = progression naturelle).
STATUTS = [
    "A preparer",
    "Devis envoye",
    "Consentement signe",
    "Chirurgie prevue",
    "Chirurgie realisee",
    "Prothese en cours",
    "Termine",
]

# Types d'actes habituels en implantologie (modifiables / extensibles).
ACTES = [
    "Extraction",
    "Greffe osseuse",
    "Comblement de sinus",
    "Pose d'implant",
    "Pilier implantaire",
    "Couronne sur implant",
    "Bridge sur implants",
    "Mise en charge immediate",
    "Prothese provisoire",
    "Depose / revision",
]

# Rappel administratif propose automatiquement quand un cas atteint un statut
# (action par defaut, delai en jours pour l'echeance). Applique uniquement si
# aucune prochaine action n'est deja renseignee sur le cas.
SUIVI_AUTO = {
    "Devis envoye": ("Relancer pour signature du devis et du consentement", 14),
    "Consentement signe": ("Planifier la date de chirurgie", 7),
    "Chirurgie prevue": ("Verifier le dossier administratif avant la chirurgie", 7),
    "Chirurgie realisee": ("Programmer le rendez-vous de controle", 10),
    "Prothese en cours": ("Faire le point sur l'avancement de la prothese", 21),
}

# Statuts d'acceptation d'un devis (suivi financier, purement administratif).
DEVIS_STATUTS = [
    "Non envoye",
    "Envoye",
    "Accepte",
    "Refuse",
]

# Moyens de paiement courants (liste indicative, modifiable a la saisie).
MOYENS_PAIEMENT = [
    "Carte bancaire",
    "Especes",
    "Cheque",
    "Virement",
    "Prise en charge mutuelle",
    "Autre",
]

# Types de documents generables (cle technique -> libelle affiche).
TYPES_DOCUMENTS = {
    "devis": "Devis implantaire",
    "consentement": "Consentement eclaire",
    "courrier_patient": "Courrier au patient",
    "courrier_correspondant": "Courrier au correspondant",
    "compte_rendu_operatoire": "Compte rendu operatoire",
    "instructions_preop": "Instructions pre-operatoires",
    "instructions_postop": "Instructions post-operatoires",
    "checklist_preop": "Checklist administrative avant chirurgie",
    "synthese_dossier": "Synthese de dossier",
}


# --- Entites ----------------------------------------------------------------

@dataclass
class Patient:
    nom: str
    prenom: str
    date_naissance: str = ""
    telephone: str = ""
    email: str = ""
    notes: str = ""
    id: int | None = None
    created_at: str = ""

    @property
    def nom_complet(self) -> str:
        return f"{self.prenom} {self.nom}".strip()


@dataclass
class Cas:
    patient_id: int
    dents: str = ""
    actes_prevus: str = ""
    etapes: str = ""
    date_chirurgie: str = ""
    statut: str = STATUTS[0]
    notes: str = ""
    prochaine_action: str = ""
    date_echeance: str = ""
    montant_devis: float = 0.0
    devis_statut: str = DEVIS_STATUTS[0]
    id: int | None = None
    created_at: str = ""

    @property
    def libelle(self) -> str:
        dents = self.dents or "dent(s) a preciser"
        return f"Cas #{self.id} - {dents}" if self.id else f"Cas - {dents}"
