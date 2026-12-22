"""Le site local. Pour le lancer : double-clic sur lancer.bat."""

import re
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, url_for
from markupsafe import Markup, escape

import stockage
from champs import (CHAMPS_TRICKSTER, GROUPES_TRICKSTER, SECTIONS, TERRAINS,
                    TRICKSTERS_MINIMUM)
from plateau import dessiner_portee

app = Flask(__name__)

# True pendant la fabrication de la version web (voir exporter.py) :
# cette version est en lecture seule, les formulaires sont remplacés par des liens GitHub.
app.config["VERSION_WEB"] = False
DEPOT = "https://github.com/Toucheee/tricky-tactics"

# Les colonnes du tableau d'accueil : clé dans les données -> titre affiché.
COLONNES = {
    "nom": "Nom", "cout": "Coût", "vie": "PV", "degats": "Dégâts",
    "intervalle_attaque": "Attaque (s)", "dps": "Dégâts/s", "portee": "Portée",
    "intervalle_deplacement": "Marche (s)",
    "mana_max": "Mana",
}


@app.context_processor
def variables_communes():
    """Disponible dans toutes les pages."""
    return {"doutes_ouverts": stockage.nombre_doutes_ouverts(),
            "version_web": app.config["VERSION_WEB"], "depot": DEPOT, "image": image}


def image(dossier, nom, suffixe=""):
    """L'adresse d'une image de static/img, ou None si elle n'existe pas.

    image("effets", "Garden Gnome", "-t1") -> static/img/effets/garden-gnome-t1.webp
    """
    fichier = f"img/{dossier}/{nom.lower().replace(' ', '-')}{suffixe}.webp"
    if not (Path(app.static_folder) / fichier).is_file():
        return None
    return url_for("static", filename=fichier)


# Les morceaux de texte à colorer comme dans le jeu : [bonus], MOT-CLÉ!, nombres.
MOTIF = re.compile(r"(?P<bonus>\[[^\]]*\])|(?P<motcle>\b[A-Z]{2,}!)"
                   r"|(?P<nombre>[+-]?\b(?:X\d+|\d+(?:[.,]\d+)?X?)(?:%|s\b)?(?: (?:DMG|HP)\b)?)")


@app.template_filter("effet")
def colorer_effet(texte):
    """Met en couleur le texte d'un effet."""
    if texte is None:
        return "?"
    html, fin = Markup(), 0
    for morceau in MOTIF.finditer(texte):
        html += escape(texte[fin:morceau.start()])
        html += Markup('<span class="{}">{}</span>').format(morceau.lastgroup, morceau.group())
        fin = morceau.end()
    return html + escape(texte[fin:])


@app.template_filter("fr")
def format_francais(valeur):
    """1.5 -> 1,5 et une valeur inconnue -> ?"""
    if valeur is None:
        return "?"
    if isinstance(valeur, float):
        return f"{valeur:g}".replace(".", ",")
    return str(valeur)


def dps(fiche):
    """Dégâts par seconde de base, sans passif ni amélioration."""
    if fiche["degats"] is None or fiche["intervalle_attaque"] is None:
        return None
    return round(fiche["degats"] / fiche["intervalle_attaque"], 2)


@app.get("/")
def accueil():
    donnees = stockage.charger()
    unites = [{"nom": nom, "dps": dps(fiche), **fiche}
              for nom, fiche in donnees["tricksters"].items()]
    return render_template(
        "accueil.html", unites=unites, colonnes=COLONNES, erreur=request.args.get("erreur"),
    )


@app.get("/regles-du-jeu")
def toutes_les_regles():
    donnees = stockage.charger()
    return render_template("toutes_les_regles.html", donnees=donnees, sections=SECTIONS,
                           bilan=stockage.bilan(donnees), minimum=TRICKSTERS_MINIMUM)


@app.post("/version")
def version():
    donnees = stockage.charger()
    donnees["version_jeu"] = request.form.get("version_jeu", "").strip() or None
    stockage.enregistrer(donnees)
    return redirect(url_for("toutes_les_regles"))


@app.route("/regles/<cle>", methods=["GET", "POST"])
def regles(cle):
    if cle not in SECTIONS:
        abort(404)
    donnees = stockage.charger()
    titre, champs = SECTIONS[cle]["titre"], SECTIONS[cle]["champs"]
    return page_formulaire(donnees, donnees[cle], "regles.html", {titre: champs}, titre=titre)


@app.route("/trickster/<nom>", methods=["GET", "POST"])
def trickster(nom):
    donnees = stockage.charger()
    if nom not in donnees["tricksters"]:
        abort(404)
    fiche = donnees["tricksters"][nom]
    dessin = dessiner_portee(fiche["portee"]) if fiche["portee"] else None
    noms = list(donnees["tricksters"])
    place = noms.index(nom)
    return page_formulaire(donnees, fiche, "trickster.html", GROUPES_TRICKSTER,
                           titre=nom, dps=dps(fiche), dessin=dessin,
                           precedente=noms[place - 1], suivante=noms[(place + 1) % len(noms)],
                           doutes=[d for d in stockage.charger_doutes()
                                   if nom in d["unites"] and not d["resolu"]])


def page_formulaire(donnees, fiche, modele, groupes, **variables):
    """Affiche une fiche (GET) ou l'enregistre (POST)."""
    champs = [champ for groupe in groupes.values() for champ in groupe]
    erreurs = {}
    affichage = {c["cle"]: "" if fiche[c["cle"]] is None else format_francais(fiche[c["cle"]])
                 for c in champs}
    if request.method == "POST":
        valeurs, erreurs = stockage.lire_formulaire(champs, request.form)
        if not erreurs:
            fiche.update(valeurs)
            stockage.enregistrer(donnees)
            return redirect(request.path)
        affichage = request.form  # on garde ce qui a été tapé pour le corriger
    code = 400 if erreurs else 200
    return render_template(modele, fiche=fiche, groupes=groupes, valeurs=affichage,
                           erreurs=erreurs, **variables), code


@app.post("/tricksters")
def ajouter_trickster():
    nom = " ".join(request.form.get("nom", "").split())
    donnees = stockage.charger()
    if not re.fullmatch(r"[^\W_][\w '’-]{0,39}", nom):
        return redirect(url_for("accueil", erreur="Nom invalide : lettres, chiffres, espaces et tirets seulement."))
    if nom.lower() in (n.lower() for n in donnees["tricksters"]):
        return redirect(url_for("accueil", erreur=f"{nom} est déjà dans la liste."))
    donnees["tricksters"][nom] = stockage.trickster_vide()
    stockage.enregistrer(donnees)
    return redirect(url_for("trickster", nom=nom))


@app.get("/cartes")
def cartes():
    return render_template("cartes.html", cartes=stockage.lire_json("cartes.json", {}),
                           terrains=TERRAINS)


@app.get("/doutes")
def doutes():
    # On range les doutes ouverts par catégorie, dans l'ordre du fichier.
    categories, resolus = {}, []
    for doute in stockage.charger_doutes():
        if doute["resolu"]:
            resolus.append(doute)
        else:
            categories.setdefault(doute["categorie"], []).append(doute)
    return render_template("doutes.html", categories=categories, resolus=resolus)


@app.post("/doutes/<id>")
def repondre_doute(id):
    liste = stockage.charger_doutes()
    doute = next((d for d in liste if d["id"] == id), None)
    if doute is None:
        abort(404)
    doute["reponse"] = request.form.get("reponse", "").strip().replace("\r\n", "\n")
    doute["resolu"] = request.form.get("action") == "resoudre"
    stockage.ecrire_json("doutes.json", liste)
    return redirect(url_for("doutes", _anchor=id))


if __name__ == "__main__":
    # 127.0.0.1 : le site n'est visible que depuis cet ordinateur.
    # use_reloader : le site redémarre tout seul quand on modifie le code.
    # load_dotenv=False : ne pas lire de fichier .env.
    app.run(host="127.0.0.1", port=5050, use_reloader=True, load_dotenv=False)
