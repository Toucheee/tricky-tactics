"""Fabrique la version publique du site (celle des testeurs) dans le dossier site/.

Elle contient seulement l'accueil, « Jouer contre Kregg », « Mes matchs » et le Wiki. La version complète reste sur le PC (lancer.bat).

GitHub lance ce fichier tout seul à chaque envoi (voir .github/workflows/site.yml).
Pour l'essayer sur le PC : python exporter.py
"""

import shutil
from pathlib import Path
from urllib.parse import quote, unquote

import stockage
from app import POUR_NAVIGATEUR, app

# L'adresse du site : https://toucheee.github.io/tricky-tactics/
SERVEUR, PREFIXE = "https://toucheee.github.io", "/tricky-tactics"
# Les seuls fichiers de static/ mis en ligne. Un nouveau programme utile aux testeurs doit être ajouté ici.
PROGRAMMES = ("accueil", "analyse", "avant-match", "bulles", "cases", "cerveau-match", "coups", "deck", "ensemble", "etat-match", "jouer", "jugement", "mes-matchs", "modele-decks", "moteur",
              "moteur-match", "portees", "recherche", "remarques", "simulateur", "suggestions", "tiers", "tri")
PUBLICS = [f"{nom}.js" for nom in PROGRAMMES] + ["style.css", "ia.css", "public.css", "lilita-one.woff2", "arene", "img", "ia/cerveau.bin", "ia/moteur.wasm", "ia/donnees/decks.json"]


def fichier_pour(adresse, sortie):
    """/tricky-tactics/trickster/Garden%20Gnome -> site/trickster/Garden Gnome.html"""
    chemin = unquote(adresse).removeprefix(PREFIXE).strip("/")
    if chemin.startswith("static/") or chemin.endswith(".py"):
        return sortie / chemin
    return sortie / f"{chemin or 'index'}.html"


def exporter(sortie):
    pages = ["/", "/jouer", "/mes-matchs", "/film", "/404", "/unites", "/regles/gears", "/cartes"]
    pages += [f"/{nom}.py" for nom in POUR_NAVIGATEUR]
    pages += [f"/trickster/{quote(nom)}" for nom in stockage.charger()["tricksters"]]

    for nom in PUBLICS:
        source, copie = Path(__file__).parent / "static" / nom, sortie / "static" / nom
        copie.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, copie) if source.is_dir() else shutil.copy(source, copie)
    app.config["VERSION_WEB"] = True
    try:
        for page in pages:
            reponse = app.test_client().get(page, base_url=SERVEUR + PREFIXE)
            if reponse.status_code != 200:
                raise RuntimeError(f"La page {page} ne s'affiche pas ({reponse.status_code})")
            fichier = fichier_pour(page, sortie)
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text(reponse.text, encoding="utf-8")
    finally:
        app.config["VERSION_WEB"] = False
    return len(pages)


if __name__ == "__main__":
    dossier = Path(__file__).parent / "site"
    if dossier.exists():
        shutil.rmtree(dossier)  # dossier fabriqué par ce programme : on repart de zéro
    print(exporter(dossier), "pages créées dans", dossier)
