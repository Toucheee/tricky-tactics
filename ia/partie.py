"""Un match contre l'IA, dans le navigateur. La page envoie et reçoit du texte JSON.

Toi = camp 0 (en bas), l'IA = camp 1. Les règles sont dans match.py, la vue de l'IA dans vue.py.
"""

import json
import random

import vue
from match import Match

m = None


def hasard(n):
    return random.getrandbits(24) % n


def nouvelle(texte):
    global m
    d = json.loads(texte)
    random.seed(d["graine"])
    m = Match(d["stats"], d["couts"], d["carte"], [vue.DECK, vue.DECK], hasard)
    return etat()


def etat():
    """Seulement ce que tu as le droit de voir."""
    j = m.joueurs[0]
    adverse = m.vue_adverse(0)
    return json.dumps({
        "manche": m.manche, "resultats": m.resultats, "coeurs": j.coeurs, "coeurs_adverses": adverse["coeurs"],
        "energie": j.energie, "energie_adverse": adverse["energie"], "relances": j.relances,
        "main": j.main, "gears": j.gears, "libres": m.cases_libres(0),
        "unites": [{"nom": u["nom"], "x": u["x"], "y": u["y"], "tiers": u["tiers"], "gear": u["gear"],
                    "neuve": u["manche"] == m.manche, "offerte": u["offerte"],
                    "gear_neuf": bool(u["gear"]) and u.get("gear_manche") == m.manche} for u in j.unites],
        "possibles": {nom: m.tiers_possibles(j, nom) for nom in j.main if nom},
        "adverses": adverse["equipe"] if m.manche > 1 else [],
        "fini": m.fini(), "gagnant": m.gagnant()})


def agir(texte):
    """Un de tes achats. Une action interdite est refusée par match.py."""
    a = json.loads(texte)
    getattr(m, a[0])(*([0] + a[1:]))
    return etat()


def vue_ia():
    return json.dumps([vue.voir(m, 1), [i for i, ok in enumerate(vue.permises(m, 1)) if ok]])


def jouer_ia(numero):
    """Fait la décision de l'IA. Rend [prête ?, phrase]."""
    texte = vue.phrase(m, 1, numero)
    return json.dumps([vue.jouer(m, 1, numero), texte])


def combattre():
    """Joue le combat. Rend de quoi le montrer dans le simulateur."""
    equipes = m.equipe(0) + m.equipe(1)
    gagnant = m.combattre()
    return json.dumps({"equipes": equipes, "premier": m.premier, "gagnant": gagnant})
