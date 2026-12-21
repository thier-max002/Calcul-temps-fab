"""
Calculateur de temps de fabrication - Menuiserie aluminium
==========================================================

Deux modes :
  1. Menuiserie seule : temps d'une menuiserie (avec fiche PDF).
  2. Projet complet   : cumul de plusieurs menuiseries nommées, temps global,
                        PDF récapitulatif, sauvegarde / réouverture en JSON.

Organisation du fichier :
  1. Base de données des temps
  2. Fonctions de calcul
  3. Sauvegarde / chargement JSON
  4. Génération des PDF
  5. Interface Streamlit
"""

import json
import os
from datetime import date

import streamlit as st
from fpdf import FPDF

st.set_page_config(page_title="Calculateur Menuiserie", layout="centered")


# =============================================================================
# 1. BASE DE DONNÉES  (temps en heures)
# =============================================================================
# Blocs d'options communs à plusieurs séries.
STRUCTURE = {
    "1 Montant": 0.15,
    "1 Traverse": 0.15,
    "2 Montants": 0.3,
    "2 Traverses": 0.3,
    "3 Montants": 0.45,
    "3 Traverses": 0.45,
}

MAJORATIONS_LONGUEUR = {
    "Majoration lg + 1 m": 0.2,
    "Majoration lg + 2 m": 0.4,
    "Majoration lg + 3 m": 0.6,
}

TAPEE_2_3_4_COTES = {
    "Tapée + pattes de fixation 2 côtés": 0.25,
    "Tapée + pattes de fixation 3 côtés": 0.33,
    "Tapée + pattes de fixation 4 côtés": 0.5,
}

TAPEE_3_4_COTES = {
    "Tapée + pattes de fixation 3 côtés": 0.33,
    "Tapée + pattes de fixation 4 côtés": 0.5,
}

INTEGRATION_SEUIL_RC = {
    "Intégration ouvrant volma": 5.0,
    "Seuil auto": 0.5,
    "RC": 0.5,
}

# Options Schüco partagées entre séries identiques.
OPTIONS_COULISSANT_SCHUCO = {
    **STRUCTURE,
    "Bandeau serrure dans ouvrant caché": 2.0,
    "Closoir de finition coulissant": 0.16,
    "Couvre joint à cliper": 0.16,
    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
    "Fixation de composé": 0.5,
    "Grilles Air Frais": 0.33,
    **MAJORATIONS_LONGUEUR,
    "Mise en place profil en T pour composé": 0.25,
    "Seuil PMR sur coulissant": 1.0,
    "TH3 sur coulissant": 0.5,
    **TAPEE_2_3_4_COTES,
    "Vitrage ouvrant caché": 0.16,
    **INTEGRATION_SEUIL_RC,
}

OPTIONS_PORTE_SCHUCO = {
    **STRUCTURE,
    "Bandeau serrure dans ouvrant caché": 2.0,
    "Bandeau ventouse 1 vantail": 0.33,
    "Bandeau ventouse 2 vantaux": 0.75,
    "Bâton maréchal": 0.5,
    "Couvre joint à cliper": 0.16,
    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
    "Ferme porte": 0.33,
    "Fixation de composé": 0.5,
    "Grilles Air Frais": 0.33,
    "Mise en place profil en T pour composé": 0.25,
    "Serrure 3 points": 0.5,
    "Seuil PMR ou seuil plat frappe": 0.5,
    **TAPEE_2_3_4_COTES,
    "Verrouillage semi fixe": 0.5,
    "Vitrage ouvrant caché": 0.16,
    **INTEGRATION_SEUIL_RC,
}

DATABASE = {
    # -------------------------------------------------------------------------
    "PAAL": {
        "PAAL 52": {
            "Coulissant": {
                "types": {
                    "Coulissant 2 vantaux": 2.0,
                    "Coulissant 3 vantaux": 2.5,
                    "Coulissant 4 vantaux": 3.0,
                    "Galandage 1 vantail": 3.5,
                    "Galandage 2 vantaux sur 1 côté": 4.0,
                    "Galandage 2 vantaux sur 2 côtés": 4.5,
                },
                "options": {
                    **STRUCTURE,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    **MAJORATIONS_LONGUEUR,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR sur coulissant": 1.0,
                    "TH3 sur coulissant": 0.5,
                    **TAPEE_2_3_4_COTES,
                    "Vitrage ouvrant caché": 0.16,
                    **INTEGRATION_SEUIL_RC,
                },
            },
            "Fenêtre": {
                "types": {
                    "Fixe": 0.75,
                    "Française 1 vantail": 1.5,
                    "Française 2 vantaux": 2.5,
                    "Oscillo-battant 1 vantail": 2.0,
                    "Oscillo-battant 2 vantaux": 3.0,
                    "Séparation": 0.5,
                },
                "options": {
                    **STRUCTURE,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    **TAPEE_2_3_4_COTES,
                    "Verrouillage semi fixe": 0.1,
                    "Vitrage ouvrant caché": 0.16,
                    "Vitrage ouvrant portefeuille": 0.25,
                },
            },
            "Persienne": {
                "types": {
                    "Persiennes équipées (temps par VTL)": 1.25,
                    "Persiennes nues (temps par VTL)": 1.0,
                },
                "options": {
                    **STRUCTURE,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fermeture encastrée pour persiennes": 0.5,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    **TAPEE_3_4_COTES,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                },
            },
            "Porte": {
                "types": {
                    "Porte 1 vantail": 4.0,
                    "Porte 2 vantaux": 6.0,
                },
                "options": {
                    **STRUCTURE,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Bandeau ventouse 1 vantail": 0.33,
                    "Bandeau ventouse 2 vantaux": 0.75,
                    "Bâton maréchal": 0.5,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Ferme porte": 0.33,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Serrure 3 points": 0.5,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    **TAPEE_3_4_COTES,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    **INTEGRATION_SEUIL_RC,
                },
            },
        },
        "PAAL 70": {
            "Coulissant": {
                "types": {
                    "Coulissant 2 vantaux": 2.25,
                    "Coulissant 3 vantaux": 2.75,
                    "Coulissant 4 vantaux": 3.25,
                    "Galandage 1 vantail": 3.5,
                    "Galandage 2 vantaux sur 1 côté": 4.0,
                    "Galandage 2 vantaux sur 2 côtés": 4.5,
                },
                "options": {
                    **STRUCTURE,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    **MAJORATIONS_LONGUEUR,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR sur coulissant": 1.0,
                    "TH3 sur coulissant": 0.5,
                    **TAPEE_2_3_4_COTES,
                    "Vitrage ouvrant caché": 0.16,
                    **INTEGRATION_SEUIL_RC,
                },
            },
            "Fenêtre": {
                "types": {
                    "Fixe": 1.0,
                    "Française 1 vantail": 1.75,
                    "Française 2 vantaux": 2.75,
                    "Oscillo-battant 1 vantail": 2.25,
                    "Oscillo-battant 2 vantaux": 3.25,
                },
                "options": {
                    **STRUCTURE,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    **TAPEE_2_3_4_COTES,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                },
            },
            "Porte": {
                "types": {
                    "Porte 1 vantail": 4.0,
                    "Porte 2 vantaux": 7.5,
                },
                "options": {
                    **STRUCTURE,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Bandeau ventouse 1 vantail": 0.33,
                    "Bandeau ventouse 2 vantaux": 0.75,
                    "Bâton maréchal": 0.5,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Ferme porte": 0.33,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Serrure 3 points": 0.5,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    **TAPEE_2_3_4_COTES,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    **INTEGRATION_SEUIL_RC,
                },
            },
        },
    },
    # -------------------------------------------------------------------------
    "SCHÜCO": {
        "ASS 39 SC": {
            "types": {
                "Coulissant 2 vantaux": 2.0,
                "Coulissant 3 vantaux": 2.5,
                "Coulissant 4 vantaux": 3.0,
                "Galandage 1 vantail": 3.5,
                "Galandage 2 vantaux sur 1 côté": 4.0,
                "Galandage 2 vantaux sur 2 côtés": 4.5,
            },
            "options": OPTIONS_COULISSANT_SCHUCO,
        },
        "ASS 41 SC": {
            "types": {
                "Coulissant 2 vantaux": 2.0,
                "Coulissant 3 vantaux": 2.5,
                "Coulissant 4 vantaux": 3.0,
                "Coulissant 6 vantaux": 4.0,
                "Galandage 1 vantail": 3.5,
                "Galandage 2 vantaux sur 1 côté": 4.0,
                "Galandage 2 vantaux sur 2 côtés": 4.5,
            },
            "options": OPTIONS_COULISSANT_SCHUCO,
        },
        "Fenêtre AWS 60 /BD": {
            "types": {
                "Fixe": 0.75,
                "Française 1 vantail": 1.5,
                "Française 2 vantaux": 2.5,
                "Oscillo-battant 1 vantail": 2.0,
                "Oscillo-battant 2 vantaux": 3.0,
            },
            "options": {
                **STRUCTURE,
                "Bandeau serrure dans ouvrant caché": 2.0,
                "Couvre joint à cliper": 0.16,
                "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                "Fixation de composé": 0.5,
                "Grilles Air Frais": 0.33,
                "Mise en place profil en T pour composé": 0.25,
                "Seuil PMR ou seuil plat frappe": 0.5,
                **TAPEE_2_3_4_COTES,
                "Verrouillage semi fixe": 0.1,
                "Vitrage ouvrant caché": 0.16,
            },
        },
        "Porte ADS 60": {
            "types": {
                "Porte 1 vantail": 4.0,
                "Porte 2 vantaux": 7.5,
            },
            "options": OPTIONS_PORTE_SCHUCO,
        },
        "Porte fenêtre": {
            "types": {
                "1 vantail": 2.0,
                "2 vantaux": 3.0,
            },
            "options": OPTIONS_PORTE_SCHUCO,
        },
    },
}


# =============================================================================
# 2. FONCTIONS DE CALCUL
# =============================================================================
def get_donnees(gamme, sous_gamme, serie):
    """Renvoie le dictionnaire {"types": ..., "options": ...} d'une série.

    Lève une KeyError si la combinaison n'existe pas dans la base.
    """
    if gamme == "PAAL":
        return DATABASE["PAAL"][sous_gamme][serie]
    return DATABASE[gamme][serie]


def libelle_gamme(gamme, sous_gamme):
    """Ex : « PAAL (PAAL 52) » ou « SCHÜCO »."""
    return f"{gamme} ({sous_gamme})" if sous_gamme else gamme


def calcul_temps(donnees, type_nom, options, quantite):
    """Renvoie (temps de base, temps par unité, temps total) en heures."""
    t_base = donnees["types"][type_nom]
    t_options = sum(donnees["options"][option] for option in options)
    t_unitaire = t_base + t_options
    return t_base, t_unitaire, t_unitaire * quantite


def construire_ligne(nom, selection):
    """Construit une « ligne » de menuiserie complète avec ses temps calculés.

    `selection` doit contenir : gamme, sous_gamme, serie, type, options, qte.
    C'est la structure utilisée dans les deux modes et dans le projet.
    """
    donnees = get_donnees(selection["gamme"], selection["sous_gamme"], selection["serie"])
    options = list(selection["options"])
    quantite = int(selection["qte"])
    if quantite < 1:
        raise ValueError("La quantité doit être au moins 1")

    t_base, t_unitaire, t_total = calcul_temps(donnees, selection["type"], options, quantite)
    return {
        "nom": nom,
        "gamme": selection["gamme"],
        "sous_gamme": selection["sous_gamme"],
        "serie": selection["serie"],
        "type": selection["type"],
        "options": options,
        "qte": quantite,
        "t_base": t_base,
        "t_unit": t_unitaire,
        "t_total": t_total,
    }


def total_projet(lignes):
    return sum(ligne["t_total"] for ligne in lignes)


def sous_totaux_par_serie(lignes):
    """Renvoie {« gamme - série » : heures} pour le récapitulatif."""
    resultat = {}
    for ligne in lignes:
        cle = f"{libelle_gamme(ligne['gamme'], ligne['sous_gamme'])} - {ligne['serie']}"
        resultat[cle] = resultat.get(cle, 0) + ligne["t_total"]
    return resultat


# =============================================================================
# 3. SAUVEGARDE / CHARGEMENT D'UN PROJET (JSON)
# =============================================================================
# On ne sauvegarde que les CHOIX de l'utilisateur, pas les temps : à la
# réouverture, les temps sont recalculés avec la base de données à jour.
CHAMPS_SAUVEGARDES = ("nom", "gamme", "sous_gamme", "serie", "type", "options", "qte")


def projet_vers_json(nom_projet, lignes):
    contenu = {
        "version": 1,
        "nom_projet": nom_projet,
        "menuiseries": [{champ: ligne[champ] for champ in CHAMPS_SAUVEGARDES} for ligne in lignes],
    }
    return json.dumps(contenu, ensure_ascii=False, indent=2)


def json_vers_projet(contenu):
    """Lit un projet JSON. Renvoie (nom_projet, lignes, erreurs).

    Les menuiseries qui n'existent plus dans la base sont ignorées et listées
    dans `erreurs`. Lève ValueError si le fichier n'est pas un projet valide.
    """
    try:
        donnees = json.loads(contenu)
        menuiseries = donnees["menuiseries"]
        nom_projet = str(donnees.get("nom_projet", ""))
    except (ValueError, KeyError, TypeError, AttributeError) as erreur:
        raise ValueError("Fichier de projet invalide") from erreur

    lignes, erreurs = [], []
    for brut in menuiseries:
        try:
            lignes.append(construire_ligne(brut["nom"], brut))
        except (KeyError, TypeError, ValueError, AttributeError):
            nom = brut.get("nom", "?") if isinstance(brut, dict) else "?"
            erreurs.append(f"« {nom} » ignorée (série, type ou option introuvable dans la base)")
    return nom_projet, lignes, erreurs


def nom_de_fichier(texte):
    """Transforme un nom de projet en nom de fichier sûr."""
    propre = "".join(c if c.isalnum() or c in "-_" else "_" for c in texte.strip())
    return propre or "sans_nom"


# =============================================================================
# 4. GÉNÉRATION DES PDF
# =============================================================================
def safe(texte):
    """La police standard du PDF ne gère que le latin-1."""
    return str(texte).encode("latin-1", "replace").decode("latin-1")


def pdf_ligne(pdf, texte, hauteur=8, align="L", fond=False):
    """Écrit une ligne de texte pleine largeur puis passe à la suivante."""
    pdf.cell(0, hauteur, safe(texte), new_x="LMARGIN", new_y="NEXT", align=align, fill=fond)


def pdf_entete(pdf, titre):
    if os.path.exists("logo.png"):
        pdf.image("logo.png", 10, 8, 33)
    pdf.set_font("Helvetica", "B", 16)
    pdf_ligne(pdf, titre, hauteur=10, align="C")
    pdf.ln(10)


def create_pdf_menuiserie(ligne):
    """Fiche d'estimation d'une seule menuiserie."""
    donnees = get_donnees(ligne["gamme"], ligne["sous_gamme"], ligne["serie"])

    pdf = FPDF()
    pdf.add_page()
    pdf_entete(pdf, "FICHE D'ESTIMATION TEMPS ATELIER")

    pdf.set_font("Helvetica", "", 12)
    pdf_ligne(pdf, f"Gamme : {libelle_gamme(ligne['gamme'], ligne['sous_gamme'])}")
    pdf_ligne(pdf, f"Serie : {ligne['serie']}")
    pdf_ligne(pdf, f"Menuiserie : {ligne['type']}")
    pdf_ligne(pdf, f"Quantite : {ligne['qte']}")
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 12)
    pdf.set_fill_color(240, 240, 240)
    pdf_ligne(pdf, " DETAIL DES TEMPS :", hauteur=10, fond=True)

    pdf.set_font("Helvetica", "", 11)
    pdf_ligne(pdf, f" - Temps de base : {ligne['t_base']} h")
    for option in ligne["options"]:
        pdf_ligne(pdf, f" - Option {option} : +{donnees['options'][option]} h")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 11)
    pdf_ligne(pdf, f" >> TOTAL PAR UNITE : {ligne['t_unit']:.2f} h")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 14)
    if ligne["qte"] > 1:
        pdf.set_text_color(100, 100, 100)
        pdf_ligne(pdf, f"Calcul : {ligne['t_unit']:.2f} h x {ligne['qte']} unites", 10, "R")
    pdf.set_text_color(200, 0, 0)
    pdf_ligne(pdf, f"TOTAL : {ligne['t_total']:.2f} HEURES", 10, "R")

    return bytes(pdf.output())


def create_pdf_projet(nom_projet, lignes):
    """Récapitulatif d'un projet complet."""
    pdf = FPDF()
    pdf.add_page()
    pdf_entete(pdf, "RECAPITULATIF TEMPS ATELIER - PROJET")

    pdf.set_font("Helvetica", "B", 13)
    pdf_ligne(pdf, f"Projet : {nom_projet or 'Sans nom'}")
    pdf.set_font("Helvetica", "", 11)
    pdf_ligne(pdf, f"Date : {date.today().strftime('%d/%m/%Y')}")
    pdf_ligne(pdf, f"Nombre de menuiseries : {len(lignes)}")
    pdf.ln(4)

    # Détail de chaque menuiserie
    for numero, ligne in enumerate(lignes, start=1):
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_fill_color(240, 240, 240)
        pdf_ligne(pdf, f" {numero}. {ligne['nom']}", fond=True)

        pdf.set_font("Helvetica", "", 10)
        gamme = libelle_gamme(ligne["gamme"], ligne["sous_gamme"])
        pdf_ligne(pdf, f"   {gamme} - {ligne['serie']} - {ligne['type']}", hauteur=6)
        if ligne["options"]:
            pdf.multi_cell(
                0, 6, safe("   Options : " + ", ".join(ligne["options"])),
                new_x="LMARGIN", new_y="NEXT",
            )
        pdf_ligne(
            pdf,
            f"   {ligne['t_unit']:.2f} h x {ligne['qte']} = {ligne['t_total']:.2f} h",
            hauteur=6,
        )
        pdf.ln(2)

    # Sous-totaux par série
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 11)
    pdf_ligne(pdf, "REPARTITION PAR GAMME / SERIE :")
    pdf.set_font("Helvetica", "", 10)
    for cle, heures in sous_totaux_par_serie(lignes).items():
        pdf_ligne(pdf, f"   - {cle} : {heures:.2f} h", hauteur=6)

    # Total
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(200, 0, 0)
    pdf_ligne(pdf, f"TEMPS GLOBAL DU PROJET : {total_projet(lignes):.2f} HEURES", 10, "R")

    return bytes(pdf.output())


# =============================================================================
# 5. INTERFACE STREAMLIT
# =============================================================================
STYLE_CSS = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
.stImage { margin-top: -60px; }
</style>
"""

SIGNATURE_HTML = """
<div style="text-align: right; padding-right: 20px; padding-bottom: 20px;">
    <span style="font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
                 font-size: 11px; font-weight: 200; letter-spacing: 1.5px; color: #a0a0a0;">
        @TMMN
    </span>
</div>
"""


def initialiser_etat():
    if "calcul_fait" not in st.session_state:
        st.session_state.calcul_fait = False
    if "projet" not in st.session_state:
        st.session_state.projet = []  # liste de lignes (voir construire_ligne)


def afficher_entete():
    st.markdown(STYLE_CSS, unsafe_allow_html=True)

    if os.path.exists("logo.png"):
        _, _, col_logo, _, _ = st.columns([2, 1, 2, 1, 2])
        with col_logo:
            st.image("logo.png", width=140)

    st.markdown(
        "<h1 style='text-align: center; margin-top: -5px; margin-bottom: 0px;'>"
        "Estimation Temps de Fabrication</h1>",
        unsafe_allow_html=True,
    )
    st.markdown("---")


def configurateur(prefixe):
    """Formulaire de sélection partagé par les deux modes.

    Renvoie un dict : gamme, sous_gamme, serie, donnees, type, options, qte.
    `donnees` vaut None tant que la série n'est pas choisie.
    """
    gamme, sous_gamme, serie, donnees = "", "", "", None
    type_nom, options = "", []

    col_gauche, col_droite = st.columns(2)

    with col_gauche:
        gamme = st.selectbox("Gamme", [""] + list(DATABASE.keys()), key=f"{prefixe}_gamme")

        if gamme == "PAAL":
            sous_gamme = st.selectbox(
                "Version PAAL", [""] + list(DATABASE["PAAL"].keys()), key=f"{prefixe}_sous_gamme"
            )
            if sous_gamme:
                serie = st.selectbox(
                    "Série",
                    [""] + list(DATABASE["PAAL"][sous_gamme].keys()),
                    key=f"{prefixe}_serie_{sous_gamme}",
                )
        elif gamme:
            serie = st.selectbox(
                "Série", [""] + list(DATABASE[gamme].keys()), key=f"{prefixe}_serie_{gamme}"
            )

        if gamme and serie:
            donnees = get_donnees(gamme, sous_gamme, serie)

        quantite = st.number_input("Quantité", min_value=1, value=1, key=f"{prefixe}_qte")

    if donnees:
        # La clé dépend de la série : changer de série réinitialise type et options.
        cle = f"{prefixe}_{gamme}_{sous_gamme}_{serie}"
        with col_droite:
            type_nom = st.selectbox(
                "Type de menuiserie", [""] + list(donnees["types"].keys()), key=f"{cle}_type"
            )
            options = st.multiselect(
                "Options", list(donnees["options"].keys()), key=f"{cle}_options"
            )

    return {
        "gamme": gamme,
        "sous_gamme": sous_gamme,
        "serie": serie,
        "donnees": donnees,
        "type": type_nom,
        "options": options,
        "qte": quantite,
    }


# ----------------------------- Mode 1 : menuiserie seule ---------------------
def page_menuiserie_seule():
    selection = configurateur("solo")
    if not selection["donnees"]:
        return

    st.write("---")
    col_calcul, col_reset = st.columns(2)
    if col_calcul.button("🚀 Calculer le temps", use_container_width=True):
        if selection["type"]:
            st.session_state.calcul_fait = True
        else:
            st.error("Sélectionnez un type")
    if col_reset.button("🔄 Recommencer", use_container_width=True):
        st.session_state.calcul_fait = False
        st.rerun()

    if not (st.session_state.calcul_fait and selection["type"]):
        return

    ligne = construire_ligne(selection["type"], selection)

    st.success(f"### Résultat : {ligne['t_total']:.2f} heures")
    if ligne["qte"] > 1:
        st.info(f"💡 Détail : {ligne['t_unit']:.2f}h par unité × {ligne['qte']} unités")

    with st.expander("🔍 Détail du calcul", expanded=True):
        st.write(f"**Gamme :** {libelle_gamme(ligne['gamme'], ligne['sous_gamme'])}")
        st.write(f"**Série :** {ligne['serie']}")
        st.write(f"**Type choisi :** {ligne['type']} ({ligne['t_base']}h)")
        if ligne["options"]:
            st.write("**Options sélectionnées :**")
            for option in ligne["options"]:
                st.write(f"  - {option} : +{selection['donnees']['options'][option]}h")
        else:
            st.write("*Aucune option sélectionnée*")

    st.download_button(
        "📥 Télécharger la Fiche PDF",
        data=create_pdf_menuiserie(ligne),
        file_name=f"Fiche_{ligne['type'].replace(' ', '_')}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )


# ----------------------------- Mode 2 : projet complet -----------------------
def charger_projet():
    """Callback du bouton « Charger » : remplace le projet en cours par le fichier."""
    fichier = st.session_state.get("fichier_projet")
    if fichier is None:
        return

    try:
        nom_projet, lignes, erreurs = json_vers_projet(fichier.getvalue().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        st.session_state.message_chargement = ("error", "Ce fichier n'est pas un projet valide.")
        return

    st.session_state.projet = lignes
    st.session_state.nom_projet = nom_projet
    if erreurs:
        detail = "\n".join(f"- {e}" for e in erreurs)
        st.session_state.message_chargement = (
            "warning", f"Projet chargé avec des menuiseries ignorées :\n{detail}"
        )
    else:
        st.session_state.message_chargement = (
            "success", f"Projet chargé : {len(lignes)} menuiserie(s)."
        )


def afficher_message_chargement():
    message = st.session_state.pop("message_chargement", None)
    if message:
        niveau, texte = message
        getattr(st, niveau)(texte)


def bloc_ouvrir_projet():
    with st.expander("📂 Ouvrir un projet enregistré"):
        st.file_uploader("Fichier projet (.json)", type="json", key="fichier_projet")
        st.caption("Le projet en cours sera remplacé par celui du fichier.")
        st.button("Charger ce projet", on_click=charger_projet)


def bloc_ajouter_menuiserie():
    st.subheader("➕ Ajouter une menuiserie")
    nom_saisi = st.text_input(
        "Nom / repère de la menuiserie (ex : F1 salon)", key="nom_menuiserie"
    )
    selection = configurateur("proj")
    if not selection["donnees"]:
        return

    if not st.button("➕ Ajouter au projet", use_container_width=True):
        return

    nom = nom_saisi.strip()
    noms_existants = [ligne["nom"].lower() for ligne in st.session_state.projet]
    if not nom:
        st.error("Donnez un nom à la menuiserie")
    elif nom.lower() in noms_existants:
        st.error("Ce nom existe déjà dans le projet")
    elif not selection["type"]:
        st.error("Sélectionnez un type")
    else:
        st.session_state.projet.append(construire_ligne(nom, selection))
        st.success(f"« {nom} » ajoutée au projet")


def bloc_liste_projet():
    st.subheader("📋 Menuiseries du projet")
    lignes = st.session_state.projet

    if not lignes:
        st.info("Aucune menuiserie ajoutée pour le moment.")
        return

    for index, ligne in enumerate(lignes):
        col_nom, col_qte, col_total, col_suppr = st.columns([4, 1, 2, 1])
        gamme = libelle_gamme(ligne["gamme"], ligne["sous_gamme"])
        col_nom.write(f"**{ligne['nom']}**  \n{gamme} · {ligne['serie']} · {ligne['type']}")
        col_qte.write(f"× {ligne['qte']}")
        col_total.write(f"**{ligne['t_total']:.2f} h**")
        if col_suppr.button("🗑️", key=f"suppr_{index}"):
            lignes.pop(index)
            st.rerun()

        with st.expander(f"Détail : {ligne['nom']}"):
            st.write(f"Temps de base : {ligne['t_base']} h")
            for option in ligne["options"]:
                st.write(f"- {option}")
            st.write(f"Total par unité : {ligne['t_unit']:.2f} h")

    st.markdown("---")
    st.success(f"### Temps global du projet : {total_projet(lignes):.2f} heures")

    with st.expander("📊 Répartition par gamme / série"):
        for cle, heures in sous_totaux_par_serie(lignes).items():
            st.write(f"- {cle} : **{heures:.2f} h**")


def bloc_exports(nom_projet):
    lignes = st.session_state.projet
    if not lignes:
        return

    nom_fichier_base = nom_de_fichier(nom_projet)
    col_pdf, col_json = st.columns(2)
    col_pdf.download_button(
        "📥 PDF du projet",
        data=create_pdf_projet(nom_projet, lignes),
        file_name=f"Projet_{nom_fichier_base}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )
    col_json.download_button(
        "💾 Enregistrer le projet (.json)",
        data=projet_vers_json(nom_projet, lignes),
        file_name=f"Projet_{nom_fichier_base}.json",
        mime="application/json",
        use_container_width=True,
    )

    if st.button("🗑️ Vider le projet", use_container_width=True):
        st.session_state.projet = []
        st.rerun()


def page_projet():
    afficher_message_chargement()
    bloc_ouvrir_projet()
    nom_projet = st.text_input("Nom du projet", key="nom_projet")
    st.markdown("---")
    bloc_ajouter_menuiserie()
    st.markdown("---")
    bloc_liste_projet()
    bloc_exports(nom_projet)


# ----------------------------- Programme principal ---------------------------
def main():
    initialiser_etat()
    afficher_entete()

    mode = st.radio(
        "Mode",
        ["Menuiserie seule", "Projet complet"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.markdown("---")

    if mode == "Menuiserie seule":
        page_menuiserie_seule()
    else:
        page_projet()

    st.write("<br>" * 3, unsafe_allow_html=True)
    st.markdown(SIGNATURE_HTML, unsafe_allow_html=True)


main()