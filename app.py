"""Le site local. Pour le lancer : double-clic sur lancer.bat."""

import re

from flask import Flask, abort, redirect, render_template, request, url_for

import stockage
from champs import (CHAMPS_TRICKSTER, GROUPES_TRICKSTER, SECTIONS, TERRAINS,
                    TRICKSTERS_MINIMUM)
from plateau import dessiner_portee

app = Flask(__name__)

# Les colonnes du tableau d'accueil : clé dans les données -> titre affiché.
COLONNES = {
    "nom": "Nom", "cout": "Coût", "vie": "PV", "degats": "Dégâts",
    "intervalle_attaque": "Attaque (s)", "dps": "Dégâts/s", "portee": "Portée",
    "mana_max": "Mana",
}


@app.context_processor
def variables_communes():
    """Disponible dans toutes les pages : le compteur du bouton d'avertissement."""
    return {"doutes_ouverts": stockage.nombre_doutes_ouverts()}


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

    # Tri du tableau quand on clique sur un titre de colonne.
    tri = request.args.get("tri", "")
    inverse = request.args.get("sens") == "desc"
    if tri in COLONNES:
        connues = [u for u in unites if u[tri] is not None]
        inconnues = [u for u in unites if u[tri] is None]
        unites = sorted(connues, key=lambda u: u[tri], reverse=inverse) + inconnues

    return render_template(
        "accueil.html", donnees=donnees, bilan=stockage.bilan(donnees), unites=unites,
        colonnes=COLONNES, tri=tri, inverse=inverse, sections=SECTIONS,
        minimum=TRICKSTERS_MINIMUM, erreur=request.args.get("erreur"),
    )


@app.post("/version")
def version():
    donnees = stockage.charger()
    donnees["version_jeu"] = request.form.get("version_jeu", "").strip() or None
    stockage.enregistrer(donnees)
    return redirect(url_for("accueil"))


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
    return page_formulaire(donnees, fiche, "trickster.html", GROUPES_TRICKSTER,
                           titre=nom, dps=dps(fiche), dessin=dessin,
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
