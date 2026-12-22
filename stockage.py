"""Lecture, vérification et enregistrement des données du jeu."""

import json
import math
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from champs import CHAMPS_TRICKSTER, SECTIONS, TRICKSTERS, TRICKSTERS_MINIMUM

DOSSIER = Path(__file__).parent / "donnees"


def ecrire_json(nom, contenu):
    """Écrit un fichier du dossier donnees."""
    DOSSIER.mkdir(parents=True, exist_ok=True)
    # On écrit à côté puis on remplace : pas de fichier à moitié écrit en cas de coupure.
    temporaire = DOSSIER / f"{nom}.tmp"
    texte = json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
    temporaire.write_text(texte, encoding="utf-8", newline="\n")
    os.replace(temporaire, DOSSIER / nom)


def lire_json(nom, defaut):
    """Lit un fichier du dossier donnees, ou renvoie « defaut » s'il n'existe pas."""
    chemin = DOSSIER / nom
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else defaut


def donnees_vides():
    """Toutes les cases existent, mais valent None (= « pas encore relevé »)."""
    donnees = {"version_jeu": None, "modifie_le": None}
    for cle_section, section in SECTIONS.items():
        donnees[cle_section] = {champ["cle"]: None for champ in section["champs"]}
    donnees["tricksters"] = {nom: trickster_vide() for nom in TRICKSTERS}
    return donnees


def trickster_vide():
    return {champ["cle"]: None for champ in CHAMPS_TRICKSTER}


def charger():
    """Lit le fichier. Un champ ajouté dans champs.py apparaît vide."""
    donnees = donnees_vides()
    lues = lire_json("jeu.json", {})
    donnees["version_jeu"] = lues.get("version_jeu")
    donnees["modifie_le"] = lues.get("modifie_le")
    for cle_section in SECTIONS:
        donnees[cle_section].update(lues.get(cle_section, {}))
    for nom, valeurs in lues.get("tricksters", {}).items():
        donnees["tricksters"][nom] = {**trickster_vide(), **valeurs}
    return donnees


def enregistrer(donnees):
    """Écrit le fichier. Si la version du jeu a changé, archive l'ancien."""
    ancienne = lire_json("jeu.json", {}).get("version_jeu")
    if ancienne and ancienne != donnees["version_jeu"]:
        archiver(ancienne)
    donnees["modifie_le"] = datetime.now().isoformat(timespec="seconds")
    ecrire_json("jeu.json", donnees)


def archiver(version):
    dossier = DOSSIER / "archives"
    dossier.mkdir(exist_ok=True)
    version_propre = re.sub(r"[^\w.-]", "_", version)
    moment = datetime.now().strftime("%Y%m%d-%H%M%S")
    for nom in ("jeu", "cartes"):
        if (DOSSIER / f"{nom}.json").exists():
            shutil.copy2(DOSSIER / f"{nom}.json", dossier / f"{nom}_{version_propre}_{moment}.json")


def charger_doutes():
    """Les doutes à vérifier : une liste, dans donnees/doutes.json."""
    return lire_json("doutes.json", [])


def nombre_doutes_ouverts():
    return sum(not doute["resolu"] for doute in charger_doutes())


def convertir(champ, texte):
    """Transforme le texte du formulaire en valeur. Lève ValueError si c'est faux."""
    texte = texte.strip().replace("\r\n", "\n")
    if texte == "":
        return None  # case vide = pas encore relevé
    if champ["type"] == "texte":
        return texte
    if champ["type"] == "choix":
        if texte not in champ["options"]:
            raise ValueError("choix inconnu")
        return texte
    if champ["type"] == "entier":
        try:
            nombre = int(texte)
        except ValueError:
            raise ValueError("il faut un nombre entier, par exemple 8") from None
        if nombre < 1:
            raise ValueError("il faut au moins 1")
        return nombre
    # Type "nombre" : on accepte la virgule française.
    try:
        nombre = float(texte.replace(",", "."))
    except ValueError:
        raise ValueError("il faut un nombre, par exemple 1,5") from None
    if not math.isfinite(nombre) or nombre < 0:
        raise ValueError("il faut un nombre positif")
    if champ["cle"] in ("vie", "intervalle_attaque") and nombre == 0:
        raise ValueError("la valeur ne peut pas être 0")
    return int(nombre) if nombre.is_integer() else nombre


def lire_formulaire(champs, formulaire):
    """Renvoie (valeurs, erreurs) pour une liste de champs."""
    valeurs, erreurs = {}, {}
    for champ in champs:
        try:
            valeurs[champ["cle"]] = convertir(champ, formulaire.get(champ["cle"], ""))
        except ValueError as erreur:
            erreurs[champ["cle"]] = str(erreur)
    return valeurs, erreurs


def champs_manquants(champs, valeurs):
    return [c["nom"] for c in champs if c["requis"] and valeurs[c["cle"]] is None]


def bilan(donnees):
    """Dit ce qui manque encore avant de pouvoir coder le combat."""
    sections = {
        cle: champs_manquants(section["champs"], donnees[cle])
        for cle, section in SECTIONS.items()
    }
    tricksters = {
        nom: champs_manquants(CHAMPS_TRICKSTER, valeurs)
        for nom, valeurs in donnees["tricksters"].items()
    }
    complets = [nom for nom, manque in tricksters.items() if not manque]
    pret = (
        donnees["version_jeu"] is not None
        and not any(sections.values())
        and len(complets) >= TRICKSTERS_MINIMUM
    )
    return {"sections": sections, "tricksters": tricksters, "complets": complets, "pret": pret}
