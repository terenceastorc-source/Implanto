"""Page des parametres du cabinet et des sauvegardes."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core import backup as bk
from core import config
from core import documents as docgen

st.set_page_config(page_title="Parametres", layout="wide")

st.title("Parametres")

# ============================================================================
# 1) Coordonnees du cabinet
# ============================================================================
st.header("Coordonnees du cabinet")
st.caption("Ces informations alimentent l'en-tete et la signature de tous les documents generes.")

settings = config.load_settings()

with st.form("form_parametres"):
    c1, c2 = st.columns(2)
    cabinet_nom = c1.text_input("Nom du cabinet", value=settings.get("cabinet_nom", ""))
    cabinet_telephone = c2.text_input("Telephone", value=settings.get("cabinet_telephone", ""))
    cabinet_adresse = st.text_input("Adresse", value=settings.get("cabinet_adresse", ""))
    cabinet_email = st.text_input("Email", value=settings.get("cabinet_email", ""))

    st.divider()
    c3, c4 = st.columns(2)
    praticien_nom = c3.text_input("Nom du praticien", value=settings.get("praticien_nom", ""))
    praticien_titre = c4.text_input("Titre", value=settings.get("praticien_titre", "Chirurgien-dentiste"))
    praticien_rpps = st.text_input("Numero RPPS", value=settings.get("praticien_rpps", ""))

    if st.form_submit_button("Enregistrer les parametres", type="primary"):
        config.save_settings({
            "cabinet_nom": cabinet_nom,
            "cabinet_adresse": cabinet_adresse,
            "cabinet_telephone": cabinet_telephone,
            "cabinet_email": cabinet_email,
            "praticien_nom": praticien_nom,
            "praticien_titre": praticien_titre,
            "praticien_rpps": praticien_rpps,
        })
        st.success("Parametres enregistres.")

# ============================================================================
# 2) Catalogue d'actes et tarifs
# ============================================================================
st.divider()
st.header("Catalogue d'actes et tarifs")
st.caption(
    "Definissez ici vos actes avec leurs honoraires et base de remboursement. "
    "Lors de la creation d'un devis, les lignes se pre-remplissent automatiquement "
    "a partir de ce catalogue : vous gagnez du temps et gardez des tarifs coherents."
)

catalogue = config.load_catalogue()
catalogue_edite = st.data_editor(
    catalogue,
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "acte": st.column_config.TextColumn("Acte", required=True),
        "honoraires": st.column_config.NumberColumn(
            "Honoraires (EUR)", min_value=0.0, step=10.0, format="%.2f"
        ),
        "base_remboursement": st.column_config.NumberColumn(
            "Base remb. (EUR)", min_value=0.0, step=10.0, format="%.2f"
        ),
    },
    key="editeur_catalogue",
)

col_cat1, col_cat2 = st.columns([1, 2])
with col_cat1:
    if st.button("Enregistrer le catalogue", type="primary", use_container_width=True):
        config.save_catalogue(catalogue_edite)
        st.success("Catalogue enregistre.")
with col_cat2:
    if st.button("Reinitialiser au catalogue par defaut", use_container_width=True):
        config.save_catalogue(config.default_catalogue())
        st.info("Catalogue reinitialise. Les tarifs sont a renseigner.")
        st.rerun()

# ============================================================================
# 3) Protocoles / parcours types
# ============================================================================
st.divider()
st.header("Protocoles / parcours types")
st.caption(
    "Definissez vos sequences de soins habituelles (actes, etapes, prochaine "
    "action). Lors de la creation d'un cas ou d'un dossier express, un protocole "
    "pre-remplit tout en un clic. Ce sont des bases administratives a adapter : "
    "le praticien reste seul juge des indications cliniques."
)

protocoles = config.load_protocoles()
lignes_proto = [
    {
        "nom": p["nom"],
        "actes": ", ".join(p["actes"]),
        "etapes": p["etapes"],
        "prochaine_action": p["prochaine_action"],
        "delai_echeance_jours": p["delai_echeance_jours"],
    }
    for p in protocoles
]
protocoles_edite = st.data_editor(
    lignes_proto,
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "nom": st.column_config.TextColumn("Nom du protocole", required=True),
        "actes": st.column_config.TextColumn(
            "Actes (separes par des virgules)", width="medium"
        ),
        "etapes": st.column_config.TextColumn("Etapes", width="large"),
        "prochaine_action": st.column_config.TextColumn("Prochaine action"),
        "delai_echeance_jours": st.column_config.NumberColumn(
            "Echeance (jours)", min_value=0, step=7,
            help="Delai en jours pour calculer l'echeance de la prochaine action.",
        ),
    },
    key="editeur_protocoles",
)

col_proto1, col_proto2 = st.columns([1, 2])
with col_proto1:
    if st.button("Enregistrer les protocoles", type="primary", use_container_width=True):
        config.save_protocoles(protocoles_edite)
        st.success("Protocoles enregistres.")
with col_proto2:
    if st.button("Reinitialiser aux protocoles par defaut", use_container_width=True):
        config.save_protocoles(config.default_protocoles())
        st.info("Protocoles reinitialises aux exemples par defaut.")
        st.rerun()

# ============================================================================
# 4) Sauvegardes de la base
# ============================================================================
st.divider()
st.header("Sauvegardes")
st.caption(
    "Une sauvegarde est une copie complete de votre base (patients, cas, documents) "
    "rangee dans data/backups/. Realisez des sauvegardes regulieres et conservez-en "
    "une copie sur un support sécurise (disque chiffre, etc.)."
)

col_a, col_b = st.columns([1, 2])
with col_a:
    if st.button("Creer une sauvegarde maintenant", type="primary", use_container_width=True):
        chemin = bk.create_backup()
        st.success(f"Sauvegarde creee : {Path(chemin).name}")

sauvegardes = bk.list_backups()
if sauvegardes:
    st.subheader("Sauvegardes disponibles")
    st.dataframe(
        [{"Fichier": s["nom"], "Date": s["date"], "Taille (Ko)": s["taille_ko"]} for s in sauvegardes],
        use_container_width=True, hide_index=True,
    )

    # Telechargement d'une sauvegarde (copie hors du poste, sous responsabilite du praticien)
    noms = {s["nom"]: s["chemin"] for s in sauvegardes}
    choix_dl = st.selectbox("Telecharger une sauvegarde", options=list(noms.keys()))
    if choix_dl:
        st.download_button(
            "Telecharger le fichier de sauvegarde",
            data=Path(noms[choix_dl]).read_bytes(),
            file_name=choix_dl, mime="application/octet-stream",
        )

    # Restauration (action sensible : confirmation explicite requise)
    with st.expander("Restaurer une sauvegarde"):
        st.warning(
            "La restauration remplace la base actuelle par la sauvegarde choisie. "
            "Une sauvegarde de securite de l'etat actuel est automatiquement creee avant "
            "le remplacement, afin de pouvoir revenir en arriere."
        )
        choix_restore = st.selectbox(
            "Sauvegarde a restaurer", options=list(noms.keys()), key="restore_select"
        )
        confirme = st.checkbox("Je confirme vouloir restaurer cette sauvegarde.")
        if st.button("Restaurer maintenant", disabled=not confirme):
            securite = bk.restore_backup(noms[choix_restore])
            st.success(
                f"Restauration effectuee. Sauvegarde de securite de l'ancien etat : "
                f"{Path(securite).name}"
            )
            st.info("Rechargez les pages pour voir les donnees restaurees.")
else:
    st.info("Aucune sauvegarde pour l'instant. Cliquez sur 'Creer une sauvegarde maintenant'.")

st.caption(
    "Procedure manuelle equivalente : copiez le dossier data/ (notamment data/cabinet.db) "
    "vers un support sécurise. Pour restaurer manuellement, remplacez data/cabinet.db par "
    "le fichier de sauvegarde souhaite (application fermee)."
)

# ============================================================================
# 5) Etat technique
# ============================================================================
st.divider()
st.header("Etat de l'outil")
etat = docgen.statut_pdf()
st.write(f"- Version de l'outil : **{config.APP_VERSION}**")
st.write(f"- Generation PDF : **{'active (WeasyPrint)' if etat['disponible'] else 'inactive (sortie HTML)'}**")
st.caption(etat["detail"])
st.write(f"- Dossier des donnees : `{config.DATA_DIR}`")
st.write(f"- Dossier des sauvegardes : `{config.BACKUPS_DIR}`")
st.caption("Consultez la page **Modeles et variables** pour personnaliser les documents.")
