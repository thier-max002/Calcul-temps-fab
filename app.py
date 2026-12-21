"""
Calculateur de temps de fabrication - Menuiserie aluminium
==========================================================

Deux modes :
  1. Menuiserie seule : temps d'une menuiserie (avec fiche PDF).
  2. Projet complet   : cumul de plusieurs menuiseries nommées, temps global,
                        PDF récapitulatif, modification d'une ligne,
                        sauvegarde / réouverture en JSON.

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
# Structure :  gamme -> (sous-gamme) -> série -> {"types": {...}, "options": {...}}
#   - PAAL a un niveau de plus (PAAL 52 / PAAL 70) que SCHÜCO.
#   - Ajouter un type ou une option : ajouter une ligne   "Nom": temps_en_heures,
#   - Ajouter une série : copier un bloc existant et changer son nom.
#   - Les noms sont libres mais doivent être uniques dans une même liste.
DATABASE = {
    # --- PAAL ---
    "PAAL": {
        # --- PAAL 52 ---
        "PAAL 52": {
            # --- Coulissant ---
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
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Majoration lg + 1 m": 0.2,
                    "Majoration lg + 2 m": 0.4,
                    "Majoration lg + 3 m": 0.6,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR sur coulissant": 1.0,
                    "TH3 sur coulissant": 0.5,
                    "Tapée + pattes de fixation 2 côtés": 0.25,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    "Intégration ouvrant volma": 5.0,
                    "Seuil auto": 0.5,
                    "RC": 0.5,
                },
            },

            # --- Fenêtre ---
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
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    "Tapée + pattes de fixation 2 côtés": 0.25,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Verrouillage semi fixe": 0.1,
                    "Vitrage ouvrant caché": 0.16,
                    "Vitrage ouvrant portefeuille": 0.25,
                },
            },

            # --- Persienne ---
            "Persienne": {
                "types": {
                    "Persiennes équipées (temps par VTL)": 1.25,
                    "Persiennes nues (temps par VTL)": 1.0,
                },
                "options": {
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fermeture encastrée pour persiennes": 0.5,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                },
            },

            # --- Porte ---
            "Porte": {
                "types": {
                    "Porte 1 vantail": 4.0,
                    "Porte 2 vantaux": 6.0,
                },
                "options": {
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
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
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    "Intégration ouvrant volma": 5.0,
                    "Seuil auto": 0.5,
                    "RC": 0.5,
                },
            },
        },

        # --- PAAL 70 ---
        "PAAL 70": {
            # --- Coulissant ---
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
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
                    "Bandeau serrure dans ouvrant caché": 2.0,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Majoration lg + 1 m": 0.2,
                    "Majoration lg + 2 m": 0.4,
                    "Majoration lg + 3 m": 0.6,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR sur coulissant": 1.0,
                    "TH3 sur coulissant": 0.5,
                    "Tapée + pattes de fixation 2 côtés": 0.25,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    "Intégration ouvrant volma": 5.0,
                    "Seuil auto": 0.5,
                    "RC": 0.5,
                },
            },

            # --- Fenêtre ---
            "Fenêtre": {
                "types": {
                    "Fixe": 1.0,
                    "Française 1 vantail": 1.75,
                    "Française 2 vantaux": 2.75,
                    "Oscillo-battant 1 vantail": 2.25,
                    "Oscillo-battant 2 vantaux": 3.25,
                },
                "options": {
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
                    "Closoir de finition coulissant": 0.16,
                    "Couvre joint à cliper": 0.16,
                    "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                    "Fixation de composé": 0.5,
                    "Grilles Air Frais": 0.33,
                    "Mise en place profil en T pour composé": 0.25,
                    "Seuil PMR ou seuil plat frappe": 0.5,
                    "Tapée + pattes de fixation 2 côtés": 0.25,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                },
            },

            # --- Porte ---
            "Porte": {
                "types": {
                    "Porte 1 vantail": 4.0,
                    "Porte 2 vantaux": 7.5,
                },
                "options": {
                    "1 Montant": 0.15,
                    "1 Traverse": 0.15,
                    "2 Montants": 0.3,
                    "2 Traverses": 0.3,
                    "3 Montants": 0.45,
                    "3 Traverses": 0.45,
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
                    "Tapée + pattes de fixation 2 côtés": 0.25,
                    "Tapée + pattes de fixation 3 côtés": 0.33,
                    "Tapée + pattes de fixation 4 côtés": 0.5,
                    "Verrouillage semi fixe": 0.5,
                    "Vitrage ouvrant caché": 0.16,
                    "Intégration ouvrant volma": 5.0,
                    "Seuil auto": 0.5,
                    "RC": 0.5,
                },
            },
        },
    },

    # --- SCHÜCO ---
    "SCHÜCO": {
        # --- ASS 39 SC ---
        "ASS 39 SC": {
            "types": {
                "Coulissant 2 vantaux": 2.0,
                "Coulissant 3 vantaux": 2.5,
                "Coulissant 4 vantaux": 3.0,
                "Galandage 1 vantail": 3.5,
                "Galandage 2 vantaux sur 1 côté": 4.0,
                "Galandage 2 vantaux sur 2 côtés": 4.5,
            },
            "options": {
                "1 Montant": 0.15,
                "1 Traverse": 0.15,
                "2 Montants": 0.3,
                "2 Traverses": 0.3,
                "3 Montants": 0.45,
                "3 Traverses": 0.45,
                "Bandeau serrure dans ouvrant caché": 2.0,
                "Closoir de finition coulissant": 0.16,
                "Couvre joint à cliper": 0.16,
                "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                "Fixation de composé": 0.5,
                "Grilles Air Frais": 0.33,
                "Majoration lg + 1 m": 0.2,
                "Majoration lg + 2 m": 0.4,
                "Majoration lg + 3 m": 0.6,
                "Mise en place profil en T pour composé": 0.25,
                "Seuil PMR sur coulissant": 1.0,
                "TH3 sur coulissant": 0.5,
                "Tapée + pattes de fixation 2 côtés": 0.25,
                "Tapée + pattes de fixation 3 côtés": 0.33,
                "Tapée + pattes de fixation 4 côtés": 0.5,
                "Vitrage ouvrant caché": 0.16,
                "Intégration ouvrant volma": 5.0,
                "Seuil auto": 0.5,
                "RC": 0.5,
            },
        },

        # --- ASS 41 SC ---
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
            "options": {
                "1 Montant": 0.15,
                "1 Traverse": 0.15,
                "2 Montants": 0.3,
                "2 Traverses": 0.3,
                "3 Montants": 0.45,
                "3 Traverses": 0.45,
                "Bandeau serrure dans ouvrant caché": 2.0,
                "Closoir de finition coulissant": 0.16,
                "Couvre joint à cliper": 0.16,
                "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                "Fixation de composé": 0.5,
                "Grilles Air Frais": 0.33,
                "Majoration lg + 1 m": 0.2,
                "Majoration lg + 2 m": 0.4,
                "Majoration lg + 3 m": 0.6,
                "Mise en place profil en T pour composé": 0.25,
                "Seuil PMR sur coulissant": 1.0,
                "TH3 sur coulissant": 0.5,
                "Tapée + pattes de fixation 2 côtés": 0.25,
                "Tapée + pattes de fixation 3 côtés": 0.33,
                "Tapée + pattes de fixation 4 côtés": 0.5,
                "Vitrage ouvrant caché": 0.16,
                "Intégration ouvrant volma": 5.0,
                "Seuil auto": 0.5,
                "RC": 0.5,
            },
        },

        # --- Fenêtre AWS 60 /BD ---
        "Fenêtre AWS 60 /BD": {
            "types": {
                "Fixe": 0.75,
                "Française 1 vantail": 1.5,
                "Française 2 vantaux": 2.5,
                "Oscillo-battant 1 vantail": 2.0,
                "Oscillo-battant 2 vantaux": 3.0,
            },
            "options": {
                "1 Montant": 0.15,
                "1 Traverse": 0.15,
                "2 Montants": 0.3,
                "2 Traverses": 0.3,
                "3 Montants": 0.45,
                "3 Traverses": 0.45,
                "Bandeau serrure dans ouvrant caché": 2.0,
                "Couvre joint à cliper": 0.16,
                "Fabrication et vitrage ouvrant parcloses par vantail": 0.25,
                "Fixation de composé": 0.5,
                "Grilles Air Frais": 0.33,
                "Mise en place profil en T pour composé": 0.25,
                "Seuil PMR ou seuil plat frappe": 0.5,
                "Tapée + pattes de fixation 2 côtés": 0.25,
                "Tapée + pattes de fixation 3 côtés": 0.33,
                "Tapée + pattes de fixation 4 côtés": 0.5,
                "Verrouillage semi fixe": 0.1,
                "Vitrage ouvrant caché": 0.16,
            },
        },

        # --- Porte ADS 60 ---
        "Porte ADS 60": {
            "types": {
                "Porte 1 vantail": 4.0,
                "Porte 2 vantaux": 7.5,
            },
            "options": {
                "1 Montant": 0.15,
                "1 Traverse": 0.15,
                "2 Montants": 0.3,
                "2 Traverses": 0.3,
                "3 Montants": 0.45,
                "3 Traverses": 0.45,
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
                "Tapée + pattes de fixation 2 côtés": 0.25,
                "Tapée + pattes de fixation 3 côtés": 0.33,
                "Tapée + pattes de fixation 4 côtés": 0.5,
                "Verrouillage semi fixe": 0.5,
                "Vitrage ouvrant caché": 0.16,
                "Intégration ouvrant volma": 5.0,
                "Seuil auto": 0.5,
                "RC": 0.5,
            },
        },

        # --- Porte fenêtre ---
        "Porte fenêtre": {
            "types": {
                "1 vantail": 2.0,
                "2 vantaux": 3.0,
            },
            "options": {
                "1 Montant": 0.15,
                "1 Traverse": 0.15,
                "2 Montants": 0.3,
                "2 Traverses": 0.3,
                "3 Montants": 0.45,
                "3 Traverses": 0.45,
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
                "Tapée + pattes de fixation 2 côtés": 0.25,
                "Tapée + pattes de fixation 3 côtés": 0.33,
                "Tapée + pattes de fixation 4 côtés": 0.5,
                "Verrouillage semi fixe": 0.5,
                "Vitrage ouvrant caché": 0.16,
                "Intégration ouvrant volma": 5.0,
                "Seuil auto": 0.5,
                "RC": 0.5,
            },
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
    """Valeurs de départ de la session.

    - calcul_fait : mode « menuiserie seule », résultat affiché ou non
    - projet      : liste des lignes du projet (voir construire_ligne)
    - edition     : index de la ligne en cours de modification (None sinon)
    - form_id     : numéro du formulaire ; l'incrémenter vide tous les champs
    """
    defauts = {"calcul_fait": False, "projet": [], "edition": None, "form_id": 0}
    for cle, valeur in defauts.items():
        if cle not in st.session_state:
            st.session_state[cle] = valeur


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


def afficher_message():
    """Affiche (une seule fois) le message laissé par une action précédente."""
    message = st.session_state.pop("message", None)
    if message:
        niveau, texte = message
        getattr(st, niveau)(texte)


def index_de(valeur, liste):
    """Position de `valeur` dans `liste` (0 si absente : la case vide)."""
    return liste.index(valeur) if valeur in liste else 0


def configurateur(prefixe, initial=None):
    """Formulaire de sélection partagé par les deux modes.

    `initial` (une ligne de projet) sert à pré-remplir le formulaire pour une
    modification. Renvoie un dict : gamme, sous_gamme, serie, donnees, type,
    options, qte. `donnees` vaut None tant que la série n'est pas choisie.
    """
    initial = initial or {}
    gamme, sous_gamme, serie, donnees = "", "", "", None
    type_nom, options = "", []

    col_gauche, col_droite = st.columns(2)

    with col_gauche:
        # --- Gamme ---
        choix = [""] + list(DATABASE.keys())
        gamme = st.selectbox(
            "Gamme", choix, index=index_de(initial.get("gamme"), choix), key=f"{prefixe}_gamme"
        )

        # --- Version PAAL (uniquement pour PAAL) ---
        series_disponibles, cle_serie = None, ""
        if gamme == "PAAL":
            choix = [""] + list(DATABASE["PAAL"].keys())
            valeur_initiale = initial.get("sous_gamme") if initial.get("gamme") == gamme else None
            sous_gamme = st.selectbox(
                "Version PAAL",
                choix,
                index=index_de(valeur_initiale, choix),
                key=f"{prefixe}_sous_gamme",
            )
            if sous_gamme:
                series_disponibles = list(DATABASE["PAAL"][sous_gamme].keys())
                cle_serie = f"{prefixe}_serie_{sous_gamme}"
        elif gamme:
            series_disponibles = list(DATABASE[gamme].keys())
            cle_serie = f"{prefixe}_serie_{gamme}"

        # --- Série ---
        if series_disponibles:
            choix = [""] + series_disponibles
            meme_origine = (
                initial.get("gamme") == gamme and initial.get("sous_gamme", "") == sous_gamme
            )
            serie = st.selectbox(
                "Série",
                choix,
                index=index_de(initial.get("serie") if meme_origine else None, choix),
                key=cle_serie,
            )

        if gamme and serie:
            donnees = get_donnees(gamme, sous_gamme, serie)

        quantite = st.number_input(
            "Quantité", min_value=1, value=int(initial.get("qte", 1)), key=f"{prefixe}_qte"
        )

    if donnees:
        # La clé dépend de la série : changer de série vide type et options.
        cle = f"{prefixe}_{gamme}_{sous_gamme}_{serie}"
        meme_serie = (
            initial.get("gamme"), initial.get("sous_gamme", ""), initial.get("serie")
        ) == (gamme, sous_gamme, serie)

        with col_droite:
            types = [""] + list(donnees["types"].keys())
            type_nom = st.selectbox(
                "Type de menuiserie",
                types,
                index=index_de(initial.get("type") if meme_serie else None, types),
                key=f"{cle}_type",
            )
            options_initiales = (
                [o for o in initial.get("options", []) if o in donnees["options"]]
                if meme_serie
                else []
            )
            options = st.multiselect(
                "Options",
                list(donnees["options"].keys()),
                default=options_initiales,
                key=f"{cle}_options",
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
# Actions du projet (utilisées comme « callbacks » des boutons) -----------------
def reinitialiser_formulaire():
    """Quitte le mode modification et vide tous les champs du formulaire."""
    st.session_state.edition = None
    st.session_state.form_id += 1


def commencer_edition(index):
    """Ouvre le formulaire pré-rempli avec la ligne `index`."""
    st.session_state.edition = index
    st.session_state.form_id += 1


def supprimer_ligne(index):
    st.session_state.projet.pop(index)
    edition = st.session_state.edition
    if edition == index:
        reinitialiser_formulaire()
    elif edition is not None and edition > index:
        st.session_state.edition = edition - 1


def vider_projet():
    st.session_state.projet = []
    reinitialiser_formulaire()


def charger_projet():
    """Remplace le projet en cours par le fichier JSON choisi."""
    fichier = st.session_state.get("fichier_projet")
    if fichier is None:
        return

    try:
        nom_projet, lignes, erreurs = json_vers_projet(fichier.getvalue().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        st.session_state.message = ("error", "Ce fichier n'est pas un projet valide.")
        return

    st.session_state.projet = lignes
    st.session_state.nom_projet = nom_projet
    reinitialiser_formulaire()
    if erreurs:
        detail = "\n".join(f"- {e}" for e in erreurs)
        st.session_state.message = (
            "warning", f"Projet chargé avec des menuiseries ignorées :\n{detail}"
        )
    else:
        st.session_state.message = ("success", f"Projet chargé : {len(lignes)} menuiserie(s).")


# Blocs d'affichage --------------------------------------------------------------
def bloc_ouvrir_projet():
    with st.expander("📂 Ouvrir un projet enregistré"):
        st.file_uploader("Fichier projet (.json)", type="json", key="fichier_projet")
        st.caption("Le projet en cours sera remplacé par celui du fichier.")
        st.button("Charger ce projet", on_click=charger_projet)


def formulaire_menuiserie(index_edition=None):
    """Formulaire d'ajout (index_edition=None) ou de modification d'une ligne."""
    lignes = st.session_state.projet
    en_edition = index_edition is not None
    initial = lignes[index_edition] if en_edition else None
    prefixe = f"proj{st.session_state.form_id}"  # nouvelle valeur = champs vides

    if en_edition:
        st.markdown(f"**✏️ Modifier « {initial['nom']} »**")
    else:
        st.subheader("➕ Ajouter une menuiserie")

    nom_saisi = st.text_input(
        "Nom / repère de la menuiserie (ex : F1 salon)",
        value=initial["nom"] if en_edition else "",
        key=f"{prefixe}_nom",
    )
    selection = configurateur(prefixe, initial)

    if selection["donnees"]:
        libelle = "💾 Enregistrer les modifications" if en_edition else "➕ Ajouter au projet"
        if st.button(libelle, use_container_width=True, key=f"{prefixe}_valider"):
            nom = nom_saisi.strip()
            autres_noms = [
                ligne["nom"].lower() for i, ligne in enumerate(lignes) if i != index_edition
            ]
            if not nom:
                st.error("Donnez un nom à la menuiserie")
            elif nom.lower() in autres_noms:
                st.error("Ce nom existe déjà dans le projet")
            elif not selection["type"]:
                st.error("Sélectionnez un type")
            else:
                nouvelle_ligne = construire_ligne(nom, selection)
                if en_edition:
                    lignes[index_edition] = nouvelle_ligne
                    texte = f"« {nom} » modifiée"
                else:
                    lignes.append(nouvelle_ligne)
                    texte = f"« {nom} » ajoutée au projet"
                reinitialiser_formulaire()
                st.session_state.message = ("success", texte)
                st.rerun()

    if en_edition:
        st.button(
            "↩️ Annuler la modification",
            on_click=reinitialiser_formulaire,
            use_container_width=True,
            key=f"{prefixe}_annuler",
        )


def affichage_ligne(index, ligne):
    """Une ligne du projet : résumé, boutons modifier / supprimer, détail."""
    col_nom, col_qte, col_total, col_modif, col_suppr = st.columns([4, 1, 2, 1, 1])
    gamme = libelle_gamme(ligne["gamme"], ligne["sous_gamme"])
    col_nom.write(f"**{ligne['nom']}**  \n{gamme} · {ligne['serie']} · {ligne['type']}")
    col_qte.write(f"× {ligne['qte']}")
    col_total.write(f"**{ligne['t_total']:.2f} h**")
    col_modif.button("✏️", key=f"modif_{index}", on_click=commencer_edition, args=(index,))
    col_suppr.button("🗑️", key=f"suppr_{index}", on_click=supprimer_ligne, args=(index,))

    with st.expander(f"Détail : {ligne['nom']}"):
        st.write(f"Temps de base : {ligne['t_base']} h")
        for option in ligne["options"]:
            st.write(f"- {option}")
        st.write(f"Total par unité : {ligne['t_unit']:.2f} h")


def bloc_liste_projet():
    st.subheader("📋 Menuiseries du projet")
    lignes = st.session_state.projet

    if not lignes:
        st.info("Aucune menuiserie ajoutée pour le moment.")
        return

    for index, ligne in enumerate(lignes):
        if index == st.session_state.edition:
            # La ligne en cours de modification est remplacée par son formulaire.
            with st.container(border=True):
                formulaire_menuiserie(index)
        else:
            affichage_ligne(index, ligne)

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
    st.button("🗑️ Vider le projet", on_click=vider_projet, use_container_width=True)


def page_projet():
    # Sécurité : l'index en modification doit toujours exister.
    edition = st.session_state.edition
    if edition is not None and edition >= len(st.session_state.projet):
        reinitialiser_formulaire()

    bloc_ouvrir_projet()
    nom_projet = st.text_input("Nom du projet", key="nom_projet")
    st.markdown("---")

    afficher_message()
    if st.session_state.edition is None:
        formulaire_menuiserie()  # formulaire d'ajout (masqué pendant une modification)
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