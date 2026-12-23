"""
Calculateur de temps de fabrication - Menuiserie aluminium
==========================================================

Deux modes :
  1. Menuiserie seule : temps d'une menuiserie (avec fiche PDF).
  2. Projet complet   : cumul de plusieurs menuiseries nommées, temps global,
                        PDF récapitulatif avec diagramme de répartition,
                        modification d'une ligne,
                        sauvegarde / réouverture en JSON.

Organisation du fichier :
  1. Base de données des temps
  2. Fonctions de calcul
  3. Sauvegarde / chargement JSON
  4. Génération des PDF
  5. Interface Streamlit
"""

import base64
import json
import math
import os
import time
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

        # --- ASS 41/46 SC ---
        "ASS 41/46 SC": {
            "types": {
                "Coulissant 2 vantaux": 2.5,
                "Coulissant 3 vantaux": 3.0,
                "Coulissant 4 vantaux": 3.5,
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
                "Souflet / PF" : 1.0,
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


# Couleurs des menuiseries (identiques dans l'appli et dans le PDF).
PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5",
    "#c49c94", "#f7b6d2", "#c7c7c7", "#dbdb8d", "#9edae5",
]


def libelle_menuiserie(ligne):
    """Libellé de légende. Ex : « A - SCHÜCO - Porte ADS 60 - Porte 1 vantail »
    (pour PAAL, on met la sous-gamme : « A - PAAL 52 - Fenêtre - Fixe »)."""
    gamme = ligne["sous_gamme"] or ligne["gamme"]
    return f"{ligne['nom']} - {gamme} - {ligne['serie']} - {ligne['type']}"


def nombre_total_menuiseries(lignes):
    """Nombre total de menuiseries = somme des quantités de toutes les lignes."""
    return sum(ligne["qte"] for ligne in lignes)


def cle_caracteristiques(ligne):
    """Clé de regroupement par caractéristiques (gamme/sous-gamme, série, type)."""
    gamme = ligne["sous_gamme"] or ligne["gamme"]
    return (gamme, ligne["serie"], ligne["type"])


def repartition_par_menuiserie(lignes):
    """Part de chaque groupe de menuiseries (mêmes caractéristiques) dans le temps total.

    Regroupe les lignes partageant (gamme/sous-gamme, série, type), cumule leurs
    noms/repères, quantités et heures, puis renvoie une liste de dicts :
    nom, heures, pct, couleur (hex), libelle.
    """
    total = total_projet(lignes)
    groupes = []
    index_par_cle = {}

    for ligne in lignes:
        cle = cle_caracteristiques(ligne)
        if cle not in index_par_cle:
            index_par_cle[cle] = len(groupes)
            gamme, serie, type_nom = cle
            groupes.append({
                "noms": [ligne["nom"]],
                "qte": ligne["qte"],
                "heures": ligne["t_total"],
                "base_libelle": f"{gamme} - {serie} - {type_nom}",
            })
        else:
            groupe = groupes[index_par_cle[cle]]
            if ligne["nom"] not in groupe["noms"]:
                groupe["noms"].append(ligne["nom"])
            groupe["qte"] += ligne["qte"]
            groupe["heures"] += ligne["t_total"]

    resultat = []
    for index, groupe in enumerate(groupes):
        pct = groupe["heures"] / total * 100 if total else 0
        noms_str = ", ".join(groupe["noms"])
        libelle = f"{noms_str} - {groupe['base_libelle']} (x{groupe['qte']})"
        resultat.append({
            "nom": noms_str,
            "heures": groupe["heures"],
            "pct": pct,
            "couleur": PALETTE[index % len(PALETTE)],
            "libelle": libelle,
        })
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

    lignes, erreurs, noms_vus = [], [], set()
    for brut in menuiseries:
        try:
            ligne = construire_ligne(brut["nom"], brut)
            if ligne["nom"].lower() in noms_vus:
                erreurs.append(f"« {ligne['nom']} » ignorée (nom en double)")
                continue
            noms_vus.add(ligne["nom"].lower())
            lignes.append(ligne)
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
    marge_gauche_initiale = pdf.l_margin
    if os.path.exists("logo.png"):
        logo_largeur = 33
        pdf.image("logo.png", 10, 8, logo_largeur)
        pdf.set_left_margin(10 + logo_largeur + 6)
        pdf.set_xy(pdf.l_margin, 10)
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(0, 8, safe(titre), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_left_margin(marge_gauche_initiale)
    pdf.ln(8)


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


def hex_vers_rgb(couleur):
    return tuple(int(couleur[i:i + 2], 16) for i in (1, 3, 5))


def points_arc(cx, cy, rayon, angle_debut, angle_fin, pas_degres=3):
    """Points d'un arc de cercle (angles en degrés, 0 = en haut, sens horaire)."""
    nombre = max(2, int(abs(angle_fin - angle_debut) / pas_degres) + 1)
    points = []
    for k in range(nombre + 1):
        angle = math.radians(angle_debut + (angle_fin - angle_debut) * k / nombre)
        points.append((cx + rayon * math.sin(angle), cy - rayon * math.cos(angle)))
    return points


def pdf_diagramme_repartition(pdf, repartition):
    """Diagramme en anneau (couleurs + pourcentages) et sa légende."""
    rayon_ext, rayon_int = 32, 17
    legende_a_cote = len(repartition) <= 11
    hauteur_bloc = 82 if legende_a_cote else 2 * rayon_ext + 20
    if pdf.get_y() + hauteur_bloc > pdf.h - 20:
        pdf.add_page()

    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "B", 11)
    pdf_ligne(pdf, "REPARTITION DU TEMPS PAR MENUISERIE :")
    pdf.ln(2)

    cx = pdf.l_margin + rayon_ext + 2
    cy = pdf.get_y() + rayon_ext + 2

    # Anneau : une part par menuiserie
    pdf.set_draw_color(255, 255, 255)
    pdf.set_line_width(0.4)
    angle = 0
    for part in repartition:
        ouverture = 360 * part["pct"] / 100
        if ouverture <= 0:
            continue
        fin = angle + ouverture
        pdf.set_fill_color(*hex_vers_rgb(part["couleur"]))
        if ouverture >= 359.99:  # une seule menuiserie : anneau complet
            pdf.ellipse(cx - rayon_ext, cy - rayon_ext, 2 * rayon_ext, 2 * rayon_ext, style="F")
            pdf.set_fill_color(255, 255, 255)
            pdf.ellipse(cx - rayon_int, cy - rayon_int, 2 * rayon_int, 2 * rayon_int, style="F")
        else:
            points = points_arc(cx, cy, rayon_ext, angle, fin) + points_arc(cx, cy, rayon_int, fin, angle)
            pdf.polygon(points, style="DF")

        if part["pct"] >= 6:  # pourcentage écrit sur la part (si elle est assez grande)
            milieu = math.radians((angle + fin) / 2)
            rayon_texte = (rayon_ext + rayon_int) / 2
            texte = f"{part['pct']:.0f}%"
            rouge, vert, bleu = hex_vers_rgb(part["couleur"])
            clair = 0.299 * rouge + 0.587 * vert + 0.114 * bleu > 170
            pdf.set_font("Helvetica", "B", 8)
            pdf.set_text_color(*((40, 40, 40) if clair else (255, 255, 255)))
            pdf.text(
                cx + rayon_texte * math.sin(milieu) - pdf.get_string_width(texte) / 2,
                cy - rayon_texte * math.cos(milieu) + 1,
                texte,
            )
        angle = fin
    pdf.set_draw_color(0, 0, 0)
    pdf.set_line_width(0.2)

    # Légende : carré de couleur + nom, heures, pourcentage
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(0, 0, 0)
    if legende_a_cote:
        x_legende, y = cx + rayon_ext + 12, cy - rayon_ext
    else:
        x_legende, y = pdf.l_margin, cy + rayon_ext + 4
    for part in repartition:
        if not legende_a_cote and y + 6.5 > pdf.page_break_trigger:
            pdf.add_page()
            y = pdf.t_margin
        pdf.set_fill_color(*hex_vers_rgb(part["couleur"]))
        pdf.rect(x_legende, y + 1, 3.5, 3.5, style="F")
        pdf.set_xy(x_legende + 6, y)
        pdf.cell(0, 5.5, safe(part["libelle"][:100]))
        y += 6.5

    pdf.set_xy(pdf.l_margin, max(cy + rayon_ext, y) + 4)


def create_pdf_projet(nom_projet, lignes):
    """Récapitulatif d'un projet complet."""
    pdf = FPDF()
    pdf.add_page()
    titre_projet = nom_projet or "Sans nom"
    pdf_entete(pdf, f"Recapitulatif temps de fabrication - Projet {titre_projet}")

    pdf.set_font("Helvetica", "B", 13)
    pdf_ligne(pdf, f"Projet : {nom_projet or 'Sans nom'}")
    pdf.set_font("Helvetica", "", 11)
    pdf_ligne(pdf, f"Date : {date.today().strftime('%d/%m/%Y')}")
    pdf_ligne(pdf, f"Nombre de menuiseries : {nombre_total_menuiseries(lignes)}")
    pdf.ln(4)

    # Détail de chaque menuiserie : quantité, temps unitaire, temps total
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
        pdf_ligne(pdf, f"   Quantite : {ligne['qte']}", hauteur=6)
        pdf_ligne(pdf, f"   Temps unitaire : {ligne['t_unit']:.2f} h", hauteur=6)
        pdf.set_font("Helvetica", "B", 10)
        pdf_ligne(pdf, f"   Temps total : {ligne['t_total']:.2f} h", hauteur=6)
        pdf.set_font("Helvetica", "", 10)
        pdf.ln(2)

    # Diagramme de répartition
    pdf.ln(2)
    pdf_diagramme_repartition(pdf, repartition_par_menuiserie(lignes))

    # Total
    pdf.set_x(pdf.l_margin)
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


# Script exécuté dans la page juste après le clic sur un bouton « Enregistrer sous ».
SCRIPT_ENREGISTRER_SOUS = """
<script>
// clic n° __NONCE__ (rend chaque script unique : il est donc rejoué à chaque clic)
(async function () {
  const DONNEES = "__DONNEES__";
  const NOM = __NOM__;
  const MIME = __MIME__;
  const EXTENSION = __EXTENSION__;

  function message(texte) {
    const bulle = document.createElement("div");
    bulle.textContent = texte;
    bulle.style.cssText = "position:fixed;bottom:24px;right:24px;z-index:99999;padding:10px 16px;"
      + "border-radius:8px;background:#262730;color:#fff;font:15px sans-serif;"
      + "box-shadow:0 2px 8px rgba(0,0,0,.3)";
    document.body.appendChild(bulle);
    setTimeout(() => bulle.remove(), 3000);
  }

  const binaire = atob(DONNEES);
  const octets = new Uint8Array(binaire.length);
  for (let i = 0; i < binaire.length; i++) octets[i] = binaire.charCodeAt(i);
  const blob = new Blob([octets], { type: MIME });

  // 1. « Enregistrer sous » : le navigateur demande où enregistrer (Chrome, Edge)
  if (window.showSaveFilePicker) {
    try {
      const fichier = await window.showSaveFilePicker({
        suggestedName: NOM,
        types: [{ description: NOM, accept: { [MIME]: [EXTENSION] } }],
      });
      const flux = await fichier.createWritable();
      await flux.write(blob);
      await flux.close();
      message("✅ Fichier enregistré");
      return;
    } catch (erreur) {
      if (erreur.name === "AbortError") return;  // fenêtre fermée : on ne fait rien
      // autre erreur : on bascule sur le téléchargement classique
    }
  }

  // 2. Repli : téléchargement classique (autres navigateurs)
  const url = URL.createObjectURL(blob);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = NOM;
  document.body.appendChild(lien);
  lien.click();
  lien.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  message("📥 Fichier téléchargé");
})();
</script>
"""


def js_texte(valeur):
    """Texte sûr à insérer dans le JavaScript de la page."""
    return json.dumps(valeur, ensure_ascii=False).replace("</", "<\\/")


def bouton_enregistrer_sous(label, creer_contenu, nom_fichier, mime, cle):
    """Bouton Streamlit qui ouvre la fenêtre « Enregistrer sous » (choix de l'emplacement).

    C'est un vrai bouton Streamlit : un seul clic suffit, et le fichier est
    généré au moment du clic avec les valeurs à jour (nom du projet validé en
    même temps). `creer_contenu` est une fonction qui renvoie les bytes (PDF)
    ou le texte (JSON). Sur les navigateurs sans « Enregistrer sous », le
    fichier est téléchargé normalement.
    """
    if not st.button(label, key=cle, width="stretch"):
        return

    contenu = creer_contenu()
    if isinstance(contenu, str):
        contenu = contenu.encode("utf-8")
    script = (
        SCRIPT_ENREGISTRER_SOUS
        .replace("__NONCE__", str(time.time_ns()))
        .replace("__DONNEES__", base64.b64encode(contenu).decode("ascii"))
        .replace("__NOM__", js_texte(nom_fichier))
        .replace("__MIME__", js_texte(mime))
        .replace("__EXTENSION__", js_texte(os.path.splitext(nom_fichier)[1]))
    )
    st.html(script, unsafe_allow_javascript=True)


def note_enregistrer_sous():
    st.caption(
        "💡 Sur Chrome / Edge, une fenêtre « Enregistrer sous » permet de choisir l'emplacement. "
        "Sur les autres navigateurs, le fichier est téléchargé dans le dossier habituel "
        "(réglage du navigateur : « Toujours demander où enregistrer »)."
    )


def afficher_repartition(lignes):
    """Diagramme en anneau : part de chaque menuiserie dans le temps total."""
    repartition = repartition_par_menuiserie(lignes)
    donnees = [
        {
            "ordre": index,
            "libelle": part["libelle"],
            "heures": part["heures"],
            "pct": part["pct"],
            "etiquette": f"{part['pct']:.0f} %" if part["pct"] >= 5 else "",
        }
        for index, part in enumerate(repartition)
    ]
    encodage_commun = {
        "theta": {"field": "heures", "type": "quantitative", "stack": True},
        "order": {"field": "ordre", "type": "quantitative"},
    }
    st.vega_lite_chart(
        donnees,
        {
            "height": 320,
            "view": {"stroke": None},
            "layer": [
                {   # l'anneau coloré
                    "mark": {"type": "arc", "innerRadius": 70, "outerRadius": 135,
                             "stroke": "#ffffff", "strokeWidth": 1.5},
                    "encoding": {
                        **encodage_commun,
                        "color": {
                            "field": "libelle",
                            "type": "nominal",
                            "scale": {
                                "domain": [p["libelle"] for p in repartition],
                                "range": [p["couleur"] for p in repartition],
                            },
                            "legend": {"title": None, "orient": "right",
                                       "symbolType": "circle", "labelLimit": 320},
                        },
                        "tooltip": [
                            {"field": "libelle", "title": "Menuiserie"},
                            {"field": "heures", "title": "Temps (h)", "format": ".2f"},
                            {"field": "pct", "title": "Part (%)", "format": ".1f"},
                        ],
                    },
                },
                {   # les pourcentages sur l'anneau
                    "mark": {"type": "text", "radius": 102, "fontSize": 13,
                             "fontWeight": "bold", "color": "#ffffff"},
                    "encoding": {
                        **encodage_commun,
                        "text": {"field": "etiquette", "type": "nominal"},
                    },
                },
            ],
        },
        width="stretch",
    )


# ----------------------------- Mode 1 : menuiserie seule ---------------------
def page_menuiserie_seule():
    selection = configurateur("solo")
    if not selection["donnees"]:
        return

    st.write("---")
    col_calcul, col_reset = st.columns(2)
    if col_calcul.button("🚀 Calculer le temps", width="stretch"):
        if selection["type"]:
            st.session_state.calcul_fait = True
        else:
            st.error("Sélectionnez un type")
    if col_reset.button("🔄 Recommencer", width="stretch"):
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

    bouton_enregistrer_sous(
        "📥 Enregistrer la fiche PDF sous…",
        lambda: create_pdf_menuiserie(ligne),
        f"Fiche_{nom_de_fichier(ligne['type'])}.pdf",
        "application/pdf",
        cle="enregistrer_fiche_pdf",
    )
    note_enregistrer_sous()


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
        st.session_state.message = ("success", f"Projet {nom_projet or 'Sans nom'}")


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
        if st.button(libelle, width="stretch", key=f"{prefixe}_valider"):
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
            width="stretch",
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
    st.write(f"**Nombre total de menuiseries : {nombre_total_menuiseries(lignes)}**")

    with st.expander("📊 Répartition du temps par menuiserie", expanded=True):
        afficher_repartition(lignes)


def bloc_exports(nom_projet):
    lignes = st.session_state.projet
    if not lignes:
        return

    nom_fichier_base = nom_de_fichier(nom_projet)
    col_pdf, col_json = st.columns(2)
    with col_pdf:
        bouton_enregistrer_sous(
            "📥 Enregistrer le PDF sous…",
            lambda: create_pdf_projet(nom_projet, lignes),
            f"Projet_{nom_fichier_base}.pdf",
            "application/pdf",
            cle="enregistrer_projet_pdf",
        )
    with col_json:
        bouton_enregistrer_sous(
            "💾 Enregistrer le projet (.json) sous…",
            lambda: projet_vers_json(nom_projet, lignes),
            f"Projet_{nom_fichier_base}.json",
            "application/json",
            cle="enregistrer_projet_json",
        )
    note_enregistrer_sous()
    st.button("🗑️ Vider le projet", on_click=vider_projet, width="stretch")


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