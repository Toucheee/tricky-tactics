"""Le site local. Pour le lancer : double-clic sur lancer.bat."""

import hashlib
import json
import re
import time
import zlib
from pathlib import Path
from urllib.parse import quote, unquote

from flask import Flask, Response, abort, redirect, render_template, request, url_for
from markupsafe import Markup, escape

import combat
import match
import moteur as moteur_rapide
import stockage
from champs import (CHAMPS_TRICKSTER, GROUPES_TRICKSTER, SECTIONS, TERRAINS,
                    TRICKSTERS_MINIMUM)
from plateau import dessiner_portee

app = Flask(__name__)

# exporter.py fabrique deux versions du site en ligne :
# - LECTURE_SEULE : la version complète, comme sur le PC, mais sans les formulaires (rien ne peut être enregistré en ligne) ;
# - VERSION_WEB : celle des testeurs, avec seulement le Wiki, « Jouer contre Kregg » et « Mes matchs ».
app.config["LECTURE_SEULE"] = False
app.config["VERSION_WEB"] = False

# Les colonnes du tableau des unités : clé dans les données -> titre affiché.
COLONNES = {
    "nom": "Name", "cout": "Cost", "vie": "HP", "degats": "DMG",
    "intervalle_attaque": "Attack (s)", "dps": "DPS", "portee": "Range",
    "intervalle_deplacement": "Walk (s)",
    "mana_max": "Mana",
}
# Ce que dit chaque titre quand on passe la souris dessus.
AIDES_COLONNES = {
    "nom": "Its name in the game", "cout": "The energy needed to play it", "vie": "Its health points", "degats": "The damage of one hit",
    "intervalle_attaque": "The time between two hits", "dps": "Damage per second, if it never stops hitting", "portee": "How many tiles away it can hit",
    "intervalle_deplacement": "The time to walk one tile", "mana_max": "The mana it needs to use its Special",
}


@app.url_defaults
def numeroter(page, valeurs):
    """Ajoute à l'adresse des programmes et des styles un numéro qui change avec leur contenu.

    Sans lui, le navigateur garde l'ancien programme quelques minutes après une mise en ligne, et la nouvelle page ne marche pas avec.
    """
    fichier = Path(app.static_folder) / valeurs.get("filename", "")
    if page == "static" and fichier.suffix in (".js", ".css") and fichier.is_file():
        valeurs["v"] = zlib.crc32(fichier.read_bytes().replace(b"\r\n", b"\n"))


def fichiers_arene():
    """Les fichiers de l'arène s'appellent entre eux : cette liste donne au navigateur leur adresse numérotée (voir base.html)."""
    fichiers = sorted((Path(app.static_folder) / "arene").glob("*.js"))
    return {"imports": {url_for("static", filename="") + f"arene/{f.name}": url_for("static", filename=f"arene/{f.name}") for f in fichiers}}


@app.context_processor
def variables_communes():
    """Disponible dans toutes les pages."""
    return {"menu": menu(), "recherche": recherche(), "doutes_ouverts": stockage.nombre_doutes_ouverts(),
            "version_web": app.config["VERSION_WEB"], "lecture_seule": app.config["VERSION_WEB"] or app.config["LECTURE_SEULE"], "image": image,
            "ia_prete": lire_ia() is not None and not app.config["VERSION_WEB"],      # les liens vers les statistiques
            "bulles": bulles(), "arene": fichiers_arene()}


def menu():
    """Les parties du site et leurs pages : [(partie, son adresse, [(page, adresse, ancre)], est-on dedans ?)].

    Une page avec une ancre est affichée par static/donnees.js, qui allume lui-même son onglet.
    """
    if app.config["VERSION_WEB"]:
        return ranger([("Play", [("Play", url_for("jouer_contre_ia"), None)]), ("My matches", [("My matches", url_for("mes_matchs"), None)]),
                       ("Wiki", [("Units", url_for("unites"), None), ("Gears", url_for("regles", cle="gears"), None), ("Maps", url_for("cartes"), None)])])
    parties = [("Simulateur", [("Simulateur", url_for("simulateur"), None)]),
               ("Wiki", [("Unités", url_for("unites"), None), ("Gears", url_for("regles", cle="gears"), None), ("Cartes", url_for("cartes"), None),
                         ("Doutes", url_for("doutes"), None)])]
    exercices = [("Le nom des cases", url_for("exercices"), None)]
    if lire_ia():
        stats, kregg = url_for("donnees_ia"), url_for("ia")
        parties += [("Données", [("Résumé", stats, "accueil"), ("Unités et Gears", stats, "unites"), ("Decks", stats, "decks"),
                                 ("Cartes", stats, "cartes"), ("Laboratoire", stats, "labo")]),
                    ("Kregg", [("Jouer contre lui", url_for("jouer_contre_ia"), None), ("Mes matchs", url_for("mes_matchs"), None),
                               ("Matchs commentés", kregg, "matchs"), ("Ses pensées", kregg, "pensees"), ("Patchs", kregg, "patchs"), ("Ses progrès", kregg, "progres")]
                              + ([] if app.config["LECTURE_SEULE"] else [("Entraînement", url_for("direct"), None)]))]
        exercices.insert(0, ("Tes manches perdues", url_for("manches_perdues"), None))
    parties.append(("Exercices", exercices))
    return ranger(parties)


def ranger(parties):
    """Prépare le menu pour base.html, et trouve l'onglet de la page affichée."""
    # Les fiches n'ont pas d'onglet : elles allument celui de leur liste.
    ici = unquote(request.script_root + request.path)
    if request.endpoint == "trickster":
        ici = url_for("unites")
    elif request.endpoint == "regles" and request.view_args["cle"] != "gears":
        ici = url_for("toutes_les_regles")
    return [{"nom": nom, "adresse": pages[0][1], "ici": any(a == ici for _, a, _ in pages),
             "pages": [{"nom": n, "adresse": a + (f"#{ancre}" if ancre else ""), "ancre": ancre, "ici": a == ici and not ancre} for n, a, ancre in pages]}
            for nom, pages in parties]


def recherche():
    """Tout ce que trouve la recherche en haut du site : [sorte, nom, image, [(texte du lien, adresse)]]."""
    donnees, stats = stockage.charger(), url_for("donnees_ia") if lire_ia() and not app.config["VERSION_WEB"] else None
    def liens(texte, adresse, ancre):
        return [(texte, adresse)] + ([("Statistiques", f"{stats}#{ancre}")] if stats else [])
    return ([["Unit", nom, image("unites", nom), liens("Stats", url_for("trickster", nom=nom), "unite/" + quote(nom))] for nom in donnees["tricksters"]]
            + [["Gear", c["nom"], image("gears-plats", c["nom"]), liens("Effect", url_for("regles", cle="gears", _anchor=c["cle"]), "gear/" + c["cle"])]
               for c in SECTIONS["gears"]["champs"]]
            + [["Map", nom, None, liens("See it", url_for("cartes", _anchor=nom.replace(" ", "-")), "cartes/" + quote(nom))] for nom in stockage.lire_json("cartes.json", {})]
            + [["Page", page["nom"] if page["nom"] == partie["nom"] else f"{partie['nom']} : {page['nom']}", None, [("Open", page["adresse"])]]
               for partie in menu() for page in partie["pages"]])


def image(dossier, nom, suffixe=""):
    """L'adresse d'une image de static/img, ou None si elle n'existe pas.

    image("effets", "Garden Gnome", "-t1") -> static/img/effets/garden-gnome-t1.webp
    """
    fichier = f"img/{dossier}/{nom.lower().replace(' ', '-')}{suffixe}.webp"
    if not (Path(app.static_folder) / fichier).is_file():
        return None
    return url_for("static", filename=fichier)


# Les mots-clés du jeu : clé dans jeu.json -> (façon de l'écrire, titre de la bulle).
MOTS_CLES = {
    "go": ("GO!", "GO!"), "special": ("SPECIAL!", "SPECIAL!"), "crush": ("CRUSH!", "CRUSH!"),
    "wounded": ("WOUNDED!", "WOUNDED!"), "revenge": ("REVENGE!", "REVENGE!"),
    "healthy": (r"Healthy\b", "Healthy"), "isolated": (r"Isolated\b", "Isolated"),
    "speed": (r"Speed\b", "Speed"), "slow": (r"Slow\b", "Slow"),
    "defense": (r"Defense\b", "Defense"), "shield": (r"Shield\b", "Shield"),
    "unstoppable": (r"Unstoppable\b", "Unstoppable"), "taunt": (r"Taunt\b", "Taunt"),
    "root": (r"Root(?:s|ing)?\b", "Root"), "stun": (r"Stun(?:s|ning)?\b", "Stun"),
    "disarm": (r"Disarms?\b", "Disarm"), "hex": (r"Hex\b", "Hex"), "burn": (r"Burn\b", "Burn"),
    "invisible": (r"Invisib(?:le|ility)\b", "Invisible"), "anti_heal": (r"Anti-Heal\b", "Anti-Heal"),
    "skeleton": (r"Skeletons?\b", "Skeleton"), "strawman": (r"Strawman\b", "Strawman"),
}

# Les morceaux de texte à colorer comme dans le jeu : [bonus], mots-clés, nombres.
MOTIF = re.compile(r"(?P<bonus>\[[^\]]*\])"
                   r"|(?P<motcle>\b(?:" + "|".join(ecriture for ecriture, _ in MOTS_CLES.values()) + "))"
                   r"|(?P<nombre>[+-]?\b(?:X\d+|\d+(?:[.,]\d+)?X?)(?:%|s\b)?(?: (?:DMG|HP)\b)?)")


@app.template_filter("effet")
def colorer_effet(texte):
    """Met en couleur le texte d'un effet."""
    if texte is None:
        return "?"
    html, fin = Markup(), 0
    for morceau in MOTIF.finditer(texte):
        html += escape(texte[fin:morceau.start()])
        if morceau.lastgroup == "motcle":
            html += Markup('<span class="motcle" tabindex="0" data-mot="{}">{}</span>').format(
                cle_du_mot(morceau.group()), morceau.group())
        else:
            html += Markup('<span class="{}">{}</span>').format(morceau.lastgroup, morceau.group())
        fin = morceau.end()
    return html + escape(texte[fin:])


def cle_du_mot(mot):
    """Rooting -> root"""
    return next(cle for cle, (ecriture, _) in MOTS_CLES.items() if re.match(ecriture, mot))


def bulles():
    """Le contenu des bulles affichées au survol des mots-clés (voir static/bulles.js)."""
    textes = dict(stockage.charger()["mots_cles"])
    for nom, stats in combat.INVOCATIONS.items():
        textes[nom.lower()] = (f"{stats['vie']} HP, {stats['degats']} DMG, "
                               f"attacks every {stats['intervalle_attaque']}s.")
    resultat = {}
    for cle, (_, titre) in MOTS_CLES.items():
        icone = f"img/effets-combat/{cle}.svg"
        existe = (Path(app.static_folder) / icone).is_file()
        resultat[cle] = {"titre": titre, "texte": textes.get(cle) or "Not known yet.",
                         "icone": url_for("static", filename=icone) if existe else None}
    return resultat


@app.template_filter("propre")
def sans_nos_notes(texte):
    """Pour la version publique : enlève les parenthèses qui disent comment on l'a su. « ... tombe en dernier (filmé). »"""
    if not isinstance(texte, str) or not app.config["VERSION_WEB"]:
        return texte
    return re.sub(r" ?\((?:[^()]*\b)?(?:film|mesur|vérifi|trajets|vue? (?:avec|sur))[^()]*\)|^Déduit [^\n]*\n", "", texte)


@app.template_filter("fr")
def format_francais(valeur):
    """1.5 -> 1,5 (1.5 dans la version publique, en anglais) et une valeur inconnue -> ?"""
    if valeur is None:
        return "?"
    if isinstance(valeur, float):
        return f"{valeur:g}" if app.config["VERSION_WEB"] else f"{valeur:g}".replace(".", ",")
    return str(valeur)


def dps(fiche):
    """Dégâts par seconde de base, sans passif ni amélioration."""
    if fiche["degats"] is None or fiche["intervalle_attaque"] is None:
        return None
    return round(fiche["degats"] / fiche["intervalle_attaque"], 2)


@app.get("/")
def simulateur():
    """La page d'accueil. Le combat est calculé dans le navigateur (static/simulateur.js)."""
    return render_template("accueil.html", page=page_match(), exemple=stockage.lire_json("exemple.json", {})) if app.config["VERSION_WEB"] else page_simulateur()


@app.get("/film")
def film():
    """Les combats montrés dans « Jouer contre Kregg » et « Mes matchs » de la version publique : le simulateur, sans rien autour."""
    return page_simulateur()


@app.get("/404")
def introuvable():
    """GitHub montre cette page quand une adresse n'existe pas (ou plus)."""
    return render_template("introuvable.html")


def page_simulateur():
    donnees = stockage.charger()
    unites, stats = {}, {}
    for nom, fiche in donnees["tricksters"].items():
        utiles = {cle: fiche[cle] for cle in combat.INVOCATIONS["Skeleton"]}
        if None in utiles.values() or fiche["cout"] is None:
            continue   # stats incomplètes : l'unité n'est pas proposée
        stats[nom] = utiles
        capacites = [("Passif", "passif", "-base"), ("Passif 2", "passif2", "-passif2"),
                     ("T1", "t1", "-t1"), ("T2", "t2", "-t2"), ("T3", "t3", "-t3")]
        unites[nom] = {
            "cout": fiche["cout"], "image": image("unites", nom), "rendu": image("rendus", nom),
            "lien": url_for("trickster", nom=nom),
            "capacites": [{"nom": titre, "titre": fiche.get(cle + "_nom"), "texte": colorer_effet(fiche[cle]),
                           "image": image("effets", nom, suffixe)}
                          for titre, cle, suffixe in capacites if fiche.get(cle)],
        }
    gears = {champ["cle"]: {"nom": champ["nom"], "image": image("gears-plats", champ["nom"]),
                            "texte": colorer_effet(donnees["gears"][champ["cle"]])}
             for champ in SECTIONS["gears"]["champs"]}
    kregg = None
    if lire_ia() and not app.config["VERSION_WEB"]:      # pour l'analyse en direct
        tout = page_match()
        kregg = {cle: tout[cle] for cle in ("noms", "cles_gears", "cerveau", "moteur", "regles")}
    page = {"unites": unites, "stats": stats, "gears": gears, "kregg": kregg,
            "cartes": stockage.lire_json("cartes.json", {}), "terrains": TERRAINS,
            "moteur": url_for("moteur", nom="combat"), "static": url_for("static", filename=""), "arene": url_for("static", filename="arene/plateau.js")}
    return render_template("simulateur.html", page=page)


# Combien Kregg réfléchit dans /jouer : équipes adverses imaginées, plans essayés, relances imaginées. Puis sa logique :
# plans revérifiés à la fin, équipes comparées pour garder la plus forte, prévoit ses relances, cherche l'unité inutile,
# marge en plus, et essaie toutes les cases à la fin. Puis : essais de l'adversaire imaginé quand il réfléchit aussi, fois où il joue
# la suite, manches de plus, plans essayés dans ces manches, idées du joueur, achats différents dont il essaie d'autres cases
# (voir « regler » dans moteur/src/lib.rs). Un Kregg par cœur du processeur réfléchit ainsi, et ils choisissent ensemble (static/ensemble.js).
REFLEXION = {"vite": [20, 160, 4, 6, 3, 1, 1, 0, 1, 0, 0, 0, 0, 0, 8], "longue": [20, 160, 4, 6, 1, 1, 1, 0, 1, 16, 2, 1, 0, 1, 8],
             "encore": [40, 320, 5, 6, 1, 1, 1, 0, 1, 16, 2, 1, 0, 1, 8],     # tant que tu fais tes achats
             "juger": [32, 240, 200],     # pour noter tes manches : équipes imaginées, plans essayés, équipes neuves
             "coups": [32, 40, 10, 300],     # pour noter chaque coup : équipes imaginées, plans essayés après une relance, mains imaginées, équipes neuves
             "limite": 6, "patience": 5}     # secondes : au-delà, pas de longue réflexion ; et l'attente au plus après « Combat ! »
# Les fichiers Python lus par le navigateur. Tous sauf combat.py servent à jouer contre Kregg.
POUR_NAVIGATEUR = {"combat": "combat.py", "match": "match.py", "vue": "ia/vue.py",
                   "reflexion": "ia/reflexion.py", "revue": "ia/revue.py", "partie": "ia/partie.py"}


@app.get("/<any(" + ", ".join(POUR_NAVIGATEUR) + "):nom>.py")
def moteur(nom):
    """Le moteur de combat et les règles du match."""
    texte = (Path(__file__).parent / POUR_NAVIGATEUR[nom]).read_text(encoding="utf-8")
    return Response(texte, mimetype="text/plain")


@app.get("/unites")
def unites():
    donnees = stockage.charger()
    liste = [{"nom": nom, "dps": dps(fiche), **fiche}
             for nom, fiche in donnees["tricksters"].items()]
    return render_template(
        "unites.html", unites=liste, colonnes=COLONNES, aides=AIDES_COLONNES, erreur=request.args.get("erreur"),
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
        return redirect(url_for("unites", erreur="Nom invalide : lettres, chiffres, espaces et tirets seulement."))
    if nom.lower() in (n.lower() for n in donnees["tricksters"]):
        return redirect(url_for("unites", erreur=f"{nom} est déjà dans la liste."))
    donnees["tricksters"][nom] = stockage.trickster_vide()
    stockage.enregistrer(donnees)
    return redirect(url_for("trickster", nom=nom))


@app.get("/cartes")
def cartes():
    return render_template("cartes.html", cartes=stockage.lire_json("cartes.json", {}),
                           terrains=TERRAINS)


@app.get("/exercices")
def exercices():
    return render_template("exercices.html")


@app.get("/manches-perdues")
def manches_perdues():
    """L'exercice qui te fait rejouer les manches perdues contre Kregg (voir static/manches-perdues.js)."""
    return render_template("manches-perdues.html", page=page_match())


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


# --- Kregg -----------------------------------------------------------------------------

ENTRAINEMENT = Path(__file__).parent / "ia" / "resultats" / "avance"        # l'entraînement en cours (ia/nuit_avance.py)


def images_ia(donnees, noms):
    """Les images dont les pages de Kregg ont besoin."""
    return {"images": {nom: image("unites", nom) for nom in noms}, "rendus": {nom: image("rendus", nom) for nom in noms},
            "tiers": {nom: [image("effets", nom, f"-t{t}") for t in (1, 2, 3)] for nom in noms},
            "portees": {nom: donnees["tricksters"][nom]["portee"] for nom in noms},
            "gears": {champ["cle"]: {"nom": champ["nom"], "image": image("gears-plats", champ["nom"])}
                      for champ in SECTIONS["gears"]["champs"]}}


def lire_ia():
    """Le deck et la carte du premier Kregg (ia/evaluer.py), ou None si Kregg n'a pas encore été mesuré."""
    fichier = Path(app.static_folder) / "ia" / "index.json"
    return json.loads(fichier.read_text(encoding="utf-8")) if fichier.is_file() else None


def version_moteur():
    """Un code court qui change dès que les règles du combat ou du match changent : tes matchs sont rangés avec."""
    regles = [(Path(__file__).parent / nom).read_bytes().replace(b"\r\n", b"\n") for nom in ("combat.py", "match.py")]
    return hashlib.sha1(b"".join(regles)).hexdigest()[:4]


def page_match():
    """Ce qu'il faut aux pages « Jouer contre Kregg » et « Mes matchs »."""
    donnees, index = stockage.charger(), lire_ia()
    if index is None:
        abort(404)
    noms, gears, cartes = moteur_rapide.NOMS[:24], moteur_rapide.GEARS[1:], stockage.lire_json("cartes.json", {})
    fiches = {nom: donnees["tricksters"][nom] for nom in noms}
    couts = {nom: f["cout"] for nom, f in fiches.items()}
    version = json.loads((Path(app.static_folder) / "ia" / "donnees" / "general.json").read_text(encoding="utf-8"))["version"]
    return {"noms": noms, "cles_gears": gears, "cartes": cartes, "version": version, "version_moteur": version_moteur(), "energie": match.ENERGIE,
            "modele": url_for("static", filename="ia/donnees/decks.json"),
            "stats": {nom: {cle: f[cle] for cle in combat.INVOCATIONS["Skeleton"]} for nom, f in fiches.items()},
            "couts": couts,
            "textes": {nom: [f[f"t{t}"] for t in (1, 2, 3)] for nom, f in fiches.items()},
            "passifs": {nom: [f[cle] for cle in ("passif", "passif2") if f[cle]] for nom, f in fiches.items()},
            "effets_gears": {cle: donnees["gears"][cle] for cle in gears},
            "python": {nom: url_for("moteur", nom=nom) for nom in POUR_NAVIGATEUR},
            "moteur": url_for("static", filename="ia/moteur.wasm"), "reflexion": REFLEXION,
            # Un deck et une carte pour commencer, puis les coûts de toutes les unités : chaque match donne ensuite les siens.
            "regles": moteur_rapide.regles(donnees["tricksters"], couts, cartes.get(index["carte"]) or ["....."] * 8,
                                           {"unites": index["deck"], "gears": index["gears"]}) + [couts[nom] for nom in noms],
            "cerveau": url_for("static", filename="ia/cerveau.bin"), "static": url_for("static", filename=""), "arene": url_for("static", filename="arene/plateau.js"),
            "rejeu": url_for("static", filename="arene/rejeu.js"), "publique": app.config["VERSION_WEB"], "simulateur": url_for("film" if app.config["VERSION_WEB"] else "simulateur"), **images_ia(donnees, noms)}


@app.get("/jouer")
def jouer_contre_ia():
    return render_template("jouer.html", page=page_match())


@app.get("/mes-matchs")
def mes_matchs():
    """Tes matchs contre Kregg, gardés dans ton navigateur (voir static/mes-matchs.js)."""
    return render_template("mes-matchs.html", page=page_match())


def page_statistiques(partie):
    """Les statistiques de Kregg (voir ia/statistiques.py et static/donnees.js). partie : « donnees » ou « kregg »."""
    dossier = Path(app.static_folder) / "ia" / "donnees"
    if not (dossier / "general.json").is_file():
        abort(404)
    donnees = stockage.charger()
    fiches = donnees["tricksters"]
    # Le navigateur garde ces fichiers en mémoire : ce numéro change dès que l'un d'eux est refait.
    version = zlib.crc32(b"".join((dossier / nom).read_bytes() for nom in ("general.json", "essais-gears.json")))
    page = {"partie": partie, "adresses": {"donnees": url_for("donnees_ia"), "kregg": url_for("ia")},
            "deck": lire_ia()["deck"], "dossier": url_for("static", filename="ia/donnees/"), "version": version,
            "static": url_for("static", filename=""), "arene": url_for("static", filename="arene/plateau.js"),
            "vies": {nom: [f[cle] for cle in ("vie", "amelioration_vie", "mana_depart", "mana_max")] for nom, f in fiches.items()},
            "simulateur": url_for("simulateur"), "fiches": {nom: url_for("trickster", nom=nom) for nom in fiches},
            "textes": {nom: [f[f"t{t}"] for t in (1, 2, 3)] for nom, f in fiches.items()},
            "plateaux": stockage.lire_json("cartes.json", {}), "officiel": stockage.lire_json("officiel.json", {}),
            "effets_gears": {champ["cle"]: donnees["gears"][champ["cle"]] for champ in SECTIONS["gears"]["champs"]}, **images_ia(donnees, fiches)}
    return render_template("donnees.html", page=page)


@app.get("/donnees")
def donnees_ia():
    """Ce que valent les unités, les Gears, les decks et les cartes."""
    return page_statistiques("donnees")


@app.get("/ia")
def ia():
    """Kregg lui-même : ses matchs commentés, ses pensées, ses progrès."""
    return page_statistiques("kregg")


@app.get("/ia/direct")
def direct():
    """L'entraînement en cours. Seulement sur le PC : ses résultats ne sont pas sur internet."""
    return render_template("direct.html", source=url_for("direct_json"))


def lire_entrainement(notes, journal, modifie):
    """Où en est l'entraînement de nuit-avance.bat : les duels du cycle, et les dernières lignes utiles du journal."""
    duels = [{"facon": cle.split(",", 4)[-1], "finale": cle.startswith("20,"), "matchs": d["matchs"], "victoires": d["points"] / d["matchs"],
              "marge": 0.98 / d["matchs"] ** 0.5} for cle, d in notes["duels"].items() if d["matchs"] and "," in cle]
    return {"cycle": notes["cycles"] + 1, "matchs": sum(d["matchs"] for d in duels), "duels": sorted(duels, key=lambda d: -d["victoires"]),
            "examens": notes["examens"], "journal": [l for l in journal.splitlines() if l.strip()][-12:],
            "minutes": round((time.time() - modifie) / 60), "en_cours": time.time() - modifie < 3600}      # un bloc peut durer longtemps


@app.get("/ia/direct.json")
def direct_json():
    notes, journal = ENTRAINEMENT / "tournoi.json", ENTRAINEMENT / "journal.txt"
    if not (notes.is_file() and journal.is_file()):
        return {"cycle": 0, "matchs": 0, "duels": [], "examens": {}, "journal": [], "minutes": 0, "en_cours": False}
    return lire_entrainement(json.loads(notes.read_text(encoding="utf-8")), journal.read_text(encoding="utf-8"),
                             max(notes.stat().st_mtime, journal.stat().st_mtime))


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
