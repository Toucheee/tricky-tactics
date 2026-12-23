"""Fait le lien entre un match (match.py) et la recherche de Kregg en Rust (moteur/src/recherche.rs).

Avant chaque combat, Kregg imagine des équipes adverses, essaie ses achats et ses placements dans le
simulateur, et garde le plan qui lui laisse les meilleures chances. Ici, on lui décrit la situation en
nombres, puis on traduit sa réponse. Ce fichier tourne aussi dans le navigateur : pas de numpy.
"""

from vue import CASES, DECK, GEARS, NOMS_GEARS


def _equipe(unites, manche, deck):
    """Les unités en nombres : unité, case, améliorations, Gear, arrivée cette manche, offerte, Gear neuf."""
    l = [len(unites)]
    for u in unites:
        l += [deck["unites"].index(u["nom"]), CASES.index((u["x"], u["y"])), sum([1 << t for t in u["tiers"]]),
              deck["gears"].index(u["gear"]) + 1 if u["gear"] else 0, int(u.get("manche") == manche),
              int(u.get("offerte", False)), int(bool(u["gear"]) and u.get("gear_manche") == manche)]
    return l


def situation(match, camp):
    """Tout ce que ce joueur a le droit de savoir, et rien d'autre. Lui = 0, l'autre = 1."""
    j, adverse = match.joueurs[camp], match.vue_adverse(camp)
    resultats = [-1 if g is None else int(g != camp) for g in match.resultats[:5]]
    l = [match.manche, len(match.resultats)] + (resultats + [0] * 5)[:5]
    l += [j.coeurs, j.energie, j.relances] + [255 if nom is None else j.deck["unites"].index(nom) for nom in j.main]
    l += _equipe(j.unites, match.manche, j.deck)
    vus = []
    for i, u in enumerate(adverse["equipe"]):
        # Vu de son côté à lui. À la manche 1, ses deux unités de départ peuvent encore bouger.
        x, y = (u["x"], u["y"]) if camp else (4 - u["x"], 7 - u["y"])
        vus.append({"nom": u["nom"], "x": x, "y": y, "tiers": u["tiers"], "gear": u["gear"],
                    "manche": 1, "offerte": i < 2})
    return l + [adverse["coeurs"]] + _equipe(vus, match.manche, match.joueurs[1 - camp].deck)


class _Lecture:
    def __init__(self, nombres, deck):
        self.nombres, self.ici, self.deck = nombres, 0, deck

    def un(self):
        self.ici += 1
        return self.nombres[self.ici - 1]

    def joueur(self):
        j = {"energie": self.un(), "relances": self.un()}
        noms, gears = self.deck["unites"], self.deck["gears"]
        j["main"] = [noms[n] if n < 6 else None for n in [self.un(), self.un(), self.un()]]
        j["unites"] = []
        for _ in range(self.un()):
            nom, case, tiers, gear, neuve, offerte, gear_neuf = [self.un() for _ in range(7)]
            j["unites"].append({"nom": noms[nom], "x": CASES[case][0], "y": CASES[case][1],
                                "tiers": [t for t in (1, 2, 3) if tiers >> t & 1], "gear": gears[gear - 1] if gear else None,
                                "neuve": neuve, "offerte": bool(offerte), "gear_neuf": gear_neuf})
        return j


def lire_etapes(nombres, deck=DECK):
    """La réponse de Rust. deck : celui de Kregg. Une étape = un plan pour une main de cartes, puis « relancer » ou « prêt »."""
    l = _Lecture(nombres, deck)
    combats, etapes = l.un(), []
    for _ in range(l.un()):
        e = {"relance": bool(l.un()), "chances": l.un() / 1000, "combats": combats}
        e["avant"], e["apres"] = l.joueur(), l.joueur()
        e["compares"] = []
        for _ in range(l.un()):
            chances = l.un() / 1000
            e["compares"].append((l.joueur(), chances))
        etapes.append(e)
    return etapes


def joueur_en_nombres(match, camp):
    """Le joueur après ses achats, écrit comme Rust les écrit (voir _Lecture.joueur)."""
    j = match.joueurs[camp]
    main = [255 if nom is None else j.deck["unites"].index(nom) for nom in j.main]
    return [j.energie, j.relances] + main + _equipe(j.unites, match.manche, j.deck)


def lire_jugement(nombres, deck):
    """La réponse de « juger_manche » : le plan joué, le même mieux placé, et le meilleur trouvé.
    gain et hasard : ce que le plan gagne sur celui qui a été joué, et l'incertitude, en chances de gagner le match."""
    l = _Lecture(nombres, deck)
    return [{"chances": l.un() / 1000, "gain": l.un() / 10000, "hasard": l.un() / 10000, "joueur": l.joueur()} for _ in range(3)]


def coups_en_nombres(coups):
    """Les coups de « revue.coups_joues », écrits comme « juger_coups » les lit dans moteur/src/lib.rs."""
    l = [len(coups)]
    for c in coups:
        noms = c["match"].joueurs[0].deck["unites"]
        l += [c["genre"], noms.index(c["nom"]) if c["nom"] else 255, c["valeur"], int(c["derniere"])] + joueur_en_nombres(c["match"], 0)
    return l


def lire_notes(nombres, deck, combien):
    """La réponse de « juger_coups ». gain : ce que la meilleure autre idée ajoute aux chances de gagner le match.
    apport : ce que le coup vaut de plus qu'un autre pris au hasard. mieux : le joueur avec cette autre idée."""
    l = _Lecture(nombres, deck)
    return [{"gain": l.un() / 10000, "hasard": l.un() / 10000, "apport": l.un() / 10000, "relance": bool(l.un()),
             "mieux": l.joueur()} for _ in range(combien)]


def _unite(joueur, nom):
    for u in joueur["unites"]:
        if u["nom"] == nom:
            return u
    return None


def achats(avant, apres):
    """Ce qui a été payé entre les deux : « Dart Thrower, Farmer T2 »."""
    l = []
    for u in apres["unites"]:
        a = _unite(avant, u["nom"])
        neufs = [t for t in u["tiers"] if a is None or t not in a["tiers"]]
        if a is None:
            l.append(u["nom"] + "".join([" T%d" % t for t in neufs]))
        elif neufs:
            l.append(u["nom"] + "".join([" T%d" % t for t in neufs]))
    return ", ".join(l) or "Ne rien acheter"


def jetees(etape):
    """Les cartes posées puis revendues tout de suite, pour vider leur place (l'énergie est rendue)."""
    reste = [nom for nom in etape["avant"]["main"] if nom]
    for nom in etape["apres"]["main"]:
        if nom:
            reste.remove(nom)
    for u in etape["apres"]["unites"]:        # les cartes vraiment utilisées
        a = _unite(etape["avant"], u["nom"])
        for _ in range(len(u["tiers"]) - len(a["tiers"]) if a else 1 + len(u["tiers"])):
            reste.remove(u["nom"])
    return reste


def nom_case(x, y):
    return "abcde"[x] + str(y - 3)           # a1 = devant à gauche, e4 = au fond à droite


def phrases(etape, couts, noms_gears=dict(zip(GEARS, NOMS_GEARS))):
    """Le plan, coup par coup. Chaque coup : le texte, et ce qu'il a juste avant (équipe, énergie, cartes)."""
    avant, apres = etape["avant"], etape["apres"]
    ici = [dict(u) for u in avant["unites"]]
    main, energie, coups = list(avant["main"]), avant["energie"], []

    def noter(texte):
        coups.append({"choix": texte, "unites": [dict(u) for u in ici], "main": list(main), "energie": energie})

    for nom in jetees(etape):
        noter("Poser puis revendre %s, pour vider sa place" % nom)
        main[main.index(nom)] = None
    for u in ici:                             # un Gear posé plus tôt dans la manche, puis repris
        fin = _unite(apres, u["nom"])
        if u["gear"] and fin["gear"] != u["gear"]:
            noter("Reprendre %s" % noms_gears[u["gear"]])
            u["gear"] = None
    for u in ici:
        fin = _unite(apres, u["nom"])
        if (fin["x"], fin["y"]) != (u["x"], u["y"]):
            noter("Déplacer %s en %s" % (u["nom"], nom_case(fin["x"], fin["y"])))
            u["x"], u["y"] = fin["x"], fin["y"]
    for fin in apres["unites"]:
        if _unite(avant, fin["nom"]) is None:
            noter("Poser %s en %s" % (fin["nom"], nom_case(fin["x"], fin["y"])))
            u = dict(fin)
            u["tiers"], u["gear"] = [], None
            ici.append(u)
            main[main.index(u["nom"])] = None
            energie -= couts[u["nom"]]
    for u in ici:
        for t in _unite(apres, u["nom"])["tiers"]:
            if t not in u["tiers"]:
                noter("Améliorer %s en T%d" % (u["nom"], t))
                u["tiers"] = sorted(u["tiers"] + [t])
                main[main.index(u["nom"])] = None
                energie -= couts[u["nom"]]
    for u in ici:
        gear = _unite(apres, u["nom"])["gear"]
        if gear and gear != u["gear"]:
            noter("Mettre %s sur %s" % (noms_gears[gear], u["nom"]))
            u["gear"] = gear
    noter("Relancer les cartes" if etape["relance"] else "Prêt")
    return coups


def appliquer(match, camp, etapes):
    """Joue vraiment le résultat dans le match."""
    j, fin = match.joueurs[camp], etapes[-1]["apres"]
    anciennes = {u["nom"]: u for u in j.unites}
    j.energie, j.relances, j.main = fin["energie"], fin["relances"], list(fin["main"])
    j.unites = []
    for u in fin["unites"]:
        ancienne = anciennes.get(u["nom"])
        v = {"nom": u["nom"], "x": u["x"], "y": u["y"], "tiers": list(u["tiers"]), "gear": u["gear"],
             "manche": ancienne["manche"] if ancienne else match.manche, "offerte": u["offerte"]}
        if u["gear"]:
            v["gear_manche"] = match.manche if u["gear_neuf"] else 0
        j.unites.append(v)
    poses = [u["gear"] for u in j.unites]
    j.gears = [g for g in j.deck["gears"] if g not in poses]
