"""Fabrique le site en ligne dans le dossier site/. Il contient deux versions :

- à l'accueil, la version complète, comme sur le PC mais en lecture seule ;
- dans testeurs/, la version des testeurs : un accueil, « Jouer contre Kregg », « Mes matchs » et le Wiki.

GitHub lance ce fichier tout seul à chaque envoi (voir .github/workflows/site.yml).
Pour l'essayer sur le PC : python exporter.py
"""

import shutil
from pathlib import Path
from urllib.parse import quote, unquote

import stockage
from app import POUR_NAVIGATEUR, app
from champs import SECTIONS

# L'adresse du site : https://toucheee.github.io/tricky-tactics/
SERVEUR, PREFIXE = "https://toucheee.github.io", "/tricky-tactics"
TESTEURS = PREFIXE + "/testeurs"
# Les seuls fichiers de static/ mis dans la version des testeurs. Un nouveau programme utile aux testeurs doit être ajouté ici.
PROGRAMMES = ("accueil", "analyse", "avant-match", "bulles", "cases", "cerveau-match", "coups", "deck", "ensemble", "etat-match", "jouer", "jugement", "mes-matchs", "modele-decks", "moteur",
              "moteur-match", "portees", "recherche", "remarques", "simulateur", "suggestions", "tiers", "tri")
PUBLICS = [f"{nom}.js" for nom in PROGRAMMES] + ["style.css", "ia.css", "public.css", "lilita-one.woff2", "arene", "img", "ia/cerveau.bin", "ia/moteur.wasm", "ia/donnees/decks.json"]


def fichier_pour(adresse, sortie, prefixe=PREFIXE):
    """/tricky-tactics/trickster/Garden%20Gnome -> site/trickster/Garden Gnome.html"""
    chemin = unquote(adresse).removeprefix(prefixe).strip("/")
    if chemin.startswith("static/") or chemin.endswith(".py"):
        return sortie / chemin
    return sortie / f"{chemin or 'index'}.html"


def exporter(sortie):
    """Les deux versions : la complète à l'accueil, celle des testeurs dans son dossier."""
    return exporter_complet(sortie) + exporter_testeurs(sortie / "testeurs")


def pages_du_wiki():
    """Les programmes lus par le navigateur et les fiches des unités : les deux versions en ont besoin."""
    return [f"/{nom}.py" for nom in POUR_NAVIGATEUR] + [f"/trickster/{quote(nom)}" for nom in stockage.charger()["tricksters"]]


def exporter_complet(sortie):
    # Pas l'entraînement en direct : ses résultats sont seulement sur le PC.
    pages = ["/", "/404", "/unites", "/regles-du-jeu", "/cartes", "/doutes", "/exercices", "/ia", "/jouer", "/mes-matchs", "/manches-perdues", "/donnees"]
    pages += [f"/regles/{cle}" for cle in SECTIONS] + pages_du_wiki()
    shutil.copytree(Path(__file__).parent / "static", sortie / "static", dirs_exist_ok=True)
    return ecrire_pages(pages, sortie, PREFIXE, "LECTURE_SEULE")


def exporter_testeurs(sortie):
    pages = ["/", "/jouer", "/mes-matchs", "/film", "/404", "/unites", "/regles/gears", "/cartes"] + pages_du_wiki()
    for nom in PUBLICS:
        source, copie = Path(__file__).parent / "static" / nom, sortie / "static" / nom
        copie.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, copie) if source.is_dir() else shutil.copy(source, copie)
    return ecrire_pages(pages, sortie, TESTEURS, "VERSION_WEB")


def ecrire_pages(pages, sortie, prefixe, version):
    """Enregistre chaque page dans un fichier. version : le réglage de app.py à allumer pendant ce temps."""
    app.config[version] = True
    try:
        for page in pages:
            reponse = app.test_client().get(page, base_url=SERVEUR + prefixe)
            if reponse.status_code != 200:
                raise RuntimeError(f"La page {page} ne s'affiche pas ({reponse.status_code})")
            fichier = fichier_pour(page, sortie, prefixe)
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text(reponse.text, encoding="utf-8")
    finally:
        app.config[version] = False
    return len(pages)


if __name__ == "__main__":
    dossier = Path(__file__).parent / "site"
    if dossier.exists():
        shutil.rmtree(dossier)  # dossier fabriqué par ce programme : on repart de zéro
    print(exporter(dossier), "pages créées dans", dossier)
