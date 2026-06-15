# Cabinet Implanto — Gestion administrative en implantologie

Outil **local** pour gérer et générer les documents administratifs liés aux cas
d'implantologie dentaire : patients, cas implantaires, devis, consentements,
courriers, comptes rendus, instructions et checklists.

> **Important**
> Cet outil aide uniquement à **structurer, générer et suivre l'administratif**.
> Il n'établit **aucun diagnostic** et ne propose **aucune décision médicale** :
> il ne remplace pas le jugement clinique du praticien. Chaque document généré
> porte un avertissement en ce sens et doit être relu/adapté par le praticien.
>
> **Confidentialité** : toutes les données restent sur votre ordinateur (base
> SQLite locale, fichiers générés en local). Aucun service externe n'est utilisé.
> La télémétrie de Streamlit est désactivée (`.streamlit/config.toml`).

---

## 1. Ce que fait l'outil

- **Tableau de bord** : nombre de patients, de cas, cas à préparer, chirurgies
  prévues, répartition par statut, documents récents.
- **Patients** : nom, prénom, date de naissance, téléphone, email, notes,
  et historique administratif des cas (avec validation des champs).
- **Cas implantaires** : dent(s) concernée(s), type d'acte (extraction, greffe,
  implant, pilier, couronne, bridge, mise en charge immédiate…), étapes, dates,
  statut du dossier, et **référence de dossier** unique.
- **Génération de documents** (HTML, et PDF si disponible) :
  devis implantaire, consentement éclairé, courrier patient, courrier
  correspondant, compte rendu opératoire, instructions pré-opératoires,
  instructions post-opératoires, checklist administrative avant chirurgie.
  Chaque document inclut référence, date/heure de génération, version et
  avertissement standard.
- **Modèles personnalisables** : textes dans `templates/`, avec variables type
  `{{ patient_nom }}`, `{{ dents }}`, `{{ date_chirurgie }}`…
- **Sauvegardes** horodatées de la base, avec restauration sécurisée.

### Fonctions « gain de temps » (v3)

- **Pack de documents en 1 clic** (page Documents) : génère d'un coup
  l'essentiel du dossier (devis, consentement, instructions pré/post-op,
  checklist) et les télécharge dans un **seul fichier ZIP**.
- **Catalogue d'actes et tarifs** (page Paramètres) : définissez vos honoraires
  une fois ; les **devis se pré-remplissent automatiquement** à partir des actes
  du cas. Tarifs cohérents, saisie minimale.
- **Fiche patient (vue 360)** : une page unique avec **recherche rapide**,
  coordonnées, parcours de chaque cas (avancement du statut) et tous les
  documents générés.
- **Rappels et échéances** : ajoutez une « prochaine action » et une échéance
  sur un cas ; elles remontent sur l'accueil, **les retards étant signalés**.

---

## 2. Installation

Pré-requis : **Python 3.10 ou plus**.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

### Génération PDF (optionnelle)

Par défaut, les documents sont générés en **HTML** (toujours imprimables en PDF
depuis le navigateur : *Fichier → Imprimer → Enregistrer au format PDF*).

Pour une génération **PDF directe**, installez WeasyPrint :

```bash
# macOS (Homebrew)
brew install pango
pip install weasyprint

# Linux (Debian/Ubuntu)
sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0
pip install weasyprint
```

Si WeasyPrint n'est pas installé, l'outil bascule automatiquement en HTML et
l'affiche clairement dans l'interface (page d'accueil, page Documents).

---

## 3. Lancer l'outil

```bash
source .venv/bin/activate
streamlit run Accueil.py          # ouvre http://localhost:8501
```

Menu de gauche : **Accueil → Patients → Cas implantaires → Documents →
Paramètres → Modèles et variables**.

---

## 4. Utilisation quotidienne en cabinet

1. **Une fois** : page **Paramètres**, renseignez les coordonnées du cabinet et
   du praticien (utilisées dans les en-têtes et signatures).
2. **À chaque nouveau patient** : page **Patients**, créez la fiche (nom et
   prénom obligatoires ; email et date contrôlés).
3. **Pour chaque traitement** : page **Cas implantaires**, créez un cas (dents,
   actes, étapes, date de chirurgie, statut). Une **référence de dossier** est
   attribuée automatiquement (ex. `DOSSIER-0002-CAS-0003`).
4. **Au fil du dossier**, faites évoluer le **statut** (à préparer → devis envoyé
   → consentement signé → chirurgie prévue → réalisée → prothèse en cours →
   terminé). Le tableau de bord d'accueil reflète l'avancement.
5. **Génération** : page **Documents**, choisissez patient, cas et type de
   document, complétez les champs proposés (par ex. lignes et honoraires du
   devis), puis **Générer**. Prévisualisez et téléchargez (HTML/PDF). Le fichier
   est rangé dans `data/documents/<patient>/<cas>/` avec horodatage à la seconde
   (aucun écrasement).
6. **En fin de journée** : page **Paramètres → Sauvegardes**, créez une
   sauvegarde (voir section suivante).

---

## 5. Sauvegardes

Les données patients sont **sensibles** : sauvegardez-les régulièrement et
conservez une copie sur un support **sécurisé** (disque chiffré, etc.). La
protection du poste (verrouillage de session, chiffrement disque) vous incombe.

### Depuis l'interface (recommandé)

- Page **Paramètres → Sauvegardes → « Créer une sauvegarde maintenant »**.
- Les sauvegardes sont rangées dans `data/backups/`, nommées
  `cabinet_AAAAMMJJ_HHMMSS.db`.
- Vous pouvez **télécharger** une sauvegarde pour la copier hors du poste.
- **Restauration** : dépliez « Restaurer une sauvegarde », choisissez le fichier,
  cochez la confirmation, puis restaurez. Une **sauvegarde de sécurité de l'état
  actuel** (`avant_restauration_*.db`) est créée automatiquement avant tout
  remplacement, pour pouvoir revenir en arrière.

### Procédure manuelle équivalente

- **Sauvegarder** : copiez le dossier `data/` (en particulier `data/cabinet.db`)
  vers un support sécurisé.
- **Restaurer** : application fermée, remplacez `data/cabinet.db` par le fichier
  de sauvegarde souhaité.

---

## 6. Personnalisation des modèles

Les modèles sont des fichiers texte (Jinja2/HTML) dans `templates/`, modifiables
avec un simple éditeur. Chaque modèle commence par un commentaire listant ses
variables. La page **Modèles et variables** de l'interface affiche la liste
complète des variables (communes et spécifiques à chaque document).

| Document                         | Fichier                                     |
|----------------------------------|---------------------------------------------|
| Devis implantaire                | `templates/devis.html.j2`                   |
| Consentement éclairé             | `templates/consentement.html.j2`            |
| Courrier au patient              | `templates/courrier_patient.html.j2`        |
| Courrier au correspondant        | `templates/courrier_correspondant.html.j2`  |
| Compte rendu opératoire          | `templates/compte_rendu_operatoire.html.j2` |
| Instructions pré-opératoires     | `templates/instructions_preop.html.j2`      |
| Instructions post-opératoires    | `templates/instructions_postop.html.j2`     |
| Checklist avant chirurgie        | `templates/checklist_preop.html.j2`         |
| En-tête, pied de page, style     | `templates/_base.html.j2`                   |

**Variables communes** (extrait) : `{{ patient_nom }}`, `{{ patient_prenom }}`,
`{{ patient_nom_complet }}`, `{{ patient_date_naissance }}`, `{{ dents }}`,
`{{ actes_prevus }}`, `{{ etapes }}`, `{{ date_chirurgie }}`, `{{ statut }}`,
`{{ reference_dossier }}`, `{{ date_jour }}`, `{{ date_generation }}`,
`{{ version_outil }}`, `{{ avertissement }}`, `{{ cabinet_nom }}`,
`{{ praticien_nom }}`. La liste complète est dans la page **Modèles et variables**.

> Une variable manquante **ne casse pas** la génération : elle s'affiche vide.
> Le pied de page commun (référence, date/heure, version, avertissement) est
> défini une seule fois dans `templates/_base.html.j2`.

---

## 7. Repartir de données fictives (démo)

```bash
python -m examples.seed
```

Crée 2 patients fictifs et leurs cas. **N'utilisez jamais ce script avec de
vraies données patients.**

### Réinitialiser complètement

Pour repartir totalement de zéro : fermez l'application, supprimez le dossier
`data/` (cela efface base, documents et sauvegardes), relancez l'application
(la base est recréée vide), puis éventuellement relancez `python -m examples.seed`.
Faites une sauvegarde avant si vous avez de vraies données.

---

## 8. Structure du projet

```
.
├── Accueil.py                 # Tableau de bord (point d'entrée Streamlit)
├── pages/
│   ├── 1_Patients.py
│   ├── 2_Cas_implantaires.py
│   ├── 3_Documents.py
│   ├── 4_Parametres.py        # Coordonnées cabinet + sauvegardes
│   └── 5_Modeles_et_variables.py
├── core/
│   ├── config.py              # Chemins, version, paramètres cabinet
│   ├── database.py            # Schéma + connexion SQLite
│   ├── models.py              # Modèles + listes (statuts, actes, docs)
│   ├── repository.py          # CRUD + statistiques + documents récents
│   ├── documents.py           # Génération HTML/PDF (Jinja2), variables
│   └── backup.py              # Sauvegarde / restauration de la base
├── templates/                 # Modèles de documents (éditables, commentés)
├── data/                      # Base + documents + sauvegardes (NON versionné)
│   ├── cabinet.db
│   ├── documents/<patient>/<cas>/
│   └── backups/
├── examples/seed.py           # Données fictives de démonstration
├── tests/test_app.py          # Tests (patients, cas, docs, devis, backup, confidentialité)
├── .streamlit/config.toml     # Confidentialité (télémétrie désactivée, local)
├── requirements.txt
└── README.md
```

---

## 9. Tests

```bash
source .venv/bin/activate
pip install pytest
pytest
```

Les tests couvrent : création patient, création cas, génération de document
HTML, génération de devis avec lignes d'honoraires, robustesse aux variables
manquantes, présence de la référence/avertissement, sauvegarde et restauration
de la base, et **absence d'appel réseau** dans le code métier.

---

## 10. Limites et responsabilités

- Outil d'**aide administrative**, **pas un dispositif médical** : il ne pose pas
  de diagnostic et ne propose aucune décision clinique.
- Les textes des modèles (consentement, mentions du devis, instructions…) sont
  des **bases à relire et adapter** à votre pratique et à la réglementation en
  vigueur, sous votre responsabilité.
- Les **données patients sont sensibles** : leur sauvegarde, leur protection et
  la sécurité du poste (chiffrement, accès, mises à jour) relèvent de
  l'utilisateur.
- Aucune donnée n'est transmise à l'extérieur ; aucun exemple ne doit contenir
  de vraies données patients.
```
