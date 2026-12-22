"""Un match contre l'IA, dans le navigateur. La page envoie et reçoit du texte JSON.

Toi = camp 0 (en bas), l'IA = camp 1. Les règles sont dans match.py, l'IA dans moteur/src/recherche.rs.
"""

import json
import random

import reflexion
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


def situation():
    """Ce que l'IA sait, en nombres, pour sa recherche en Rust."""
    return json.dumps(reflexion.situation(m, 1))


def jouer_ia(texte):
    """Joue la manche de l'IA avec la réponse de Rust. Rend ses plans, pour les montrer après le combat."""
    etapes = reflexion.lire_etapes(json.loads(texte))
    reflexion.appliquer(m, 1, etapes)
    return json.dumps([{"chances": e["chances"], "phrases": [c["choix"] for c in reflexion.phrases(e, m.couts)],
                        "compares": [[reflexion.achats(e["avant"], j), c] for j, c in e["compares"]]} for e in etapes])


def combattre():
    """Joue le combat. Rend de quoi le montrer dans le simulateur."""
    equipes = m.equipe(0) + m.equipe(1)
    gagnant = m.combattre()
    return json.dumps({"equipes": equipes, "premier": m.premier, "gagnant": gagnant})
