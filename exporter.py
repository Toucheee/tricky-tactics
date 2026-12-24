"""Fabrique la version web du site (des pages HTML en lecture seule) dans le dossier site/.

GitHub lance ce fichier tout seul à chaque envoi (voir .github/workflows/site.yml).
Pour l'essayer sur le PC : python exporter.py
"""

import shutil
from pathlib import Path
from urllib.parse import quote, unquote

import stockage
from app import POUR_NAVIGATEUR, app, lire_ia
from champs import SECTIONS

# L'adresse du site : https://toucheee.github.io/tricky-tactics/
SERVEUR, PREFIXE = "https://toucheee.github.io", "/tricky-tactics"


def fichier_pour(adresse, sortie):
    """/tricky-tactics/trickster/Garden%20Gnome -> site/trickster/Garden Gnome.html"""
    chemin = unquote(adresse).removeprefix(PREFIXE).strip("/")
    if chemin.startswith("static/") or chemin.endswith(".py"):
        return sortie / chemin
    return sortie / f"{chemin or 'index'}.html"


def exporter(sortie):
    pages = ["/", "/unites", "/regles-du-jeu", "/cartes", "/doutes", "/exercices"]
    pages += [f"/{nom}.py" for nom in POUR_NAVIGATEUR]
    pages += ["/ia", "/jouer", "/mes-matchs", "/manches-perdues", "/donnees"] if lire_ia() else []
    pages += [f"/regles/{cle}" for cle in SECTIONS]
    pages += [f"/trickster/{quote(nom)}" for nom in stockage.charger()["tricksters"]]

    shutil.copytree(Path(__file__).parent / "static", sortie / "static", dirs_exist_ok=True)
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
