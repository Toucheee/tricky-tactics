"""Un match contre Kregg, dans le navigateur. La page envoie et reçoit du texte JSON.

Toi = camp 0 (en bas), Kregg = camp 1. Chacun a son deck, et personne ne connaît celui d'en face. Les règles sont dans match.py, Kregg dans moteur/src/recherche.rs.
"""

import json
import random

import combat
import reflexion
import revue
from match import Match

m = None
noms_gears = {}


def hasard(n):
    return random.getrandbits(24) % n


def nouvelle(texte):
    """d : stats, couts, carte, graine, noms_gears, et les deux decks (6 unités, 2 Gears ; les 2 premières sont posées).
    Un deck peut avoir « tiers » : {unité: améliorations débloquées}. Sinon, elles le sont toutes."""
    global m, noms_gears
    d = json.loads(texte)
    random.seed(d["graine"])
    noms_gears = d["noms_gears"]
    decks = [revue.deck(k) for k in d["decks"]]
    m = Match(d["stats"], d["couts"], d["carte"], decks, hasard)
    return etat()


def fiches(equipe):
    """Les stats de chaque unité posée, au début du combat : améliorations, Gear et bonus de départ compris."""
    c = combat.Combat(m.stats, equipe, m.carte, 1, 0, False)
    return [{"pv": u.pv_max, "gagnes": u.pv_max - m.stats[u.nom]["vie"], "degats": u.degats, "portee": u.portee,
             "attaque": c.temps_attaque(u) / 1000, "marche": c.duree_du_pas(u) / 1000,
             "mana": u.mana, "mana_max": u.mana_max} for u in c.unites]


def etat():
    """Seulement ce que tu as le droit de voir."""
    j = m.joueurs[0]
    adverse = m.vue_adverse(0)
    return json.dumps({
        "manche": m.manche, "resultats": m.resultats, "coeurs": j.coeurs, "coeurs_adverses": adverse["coeurs"],
        "energie": j.energie, "relances": j.relances,
        "main": j.main, "gears": j.gears, "libres": m.cases_libres(0),
        "unites": [{"nom": u["nom"], "x": u["x"], "y": u["y"], "tiers": u["tiers"], "gear": u["gear"],
                    "neuve": u["manche"] == m.manche, "offerte": u["offerte"],
                    "gear_neuf": bool(u["gear"]) and u.get("gear_manche") == m.manche} for u in j.unites],
        "possibles": {nom: m.tiers_possibles(j, nom) for nom in j.main if nom},
        "adverses": adverse["equipe"], "fiches": fiches(m.equipe(0)), "fiches_adverses": fiches(adverse["equipe"]),
        "fini": m.fini(), "gagnant": m.gagnant()})


def agir(texte):
    """Un de tes achats. Une action interdite est refusée par match.py."""
    a = json.loads(texte)
    getattr(m, a[0])(*([0] + a[1:]))
    return etat()


def situation():
    """Ce que Kregg sait, en nombres, pour sa recherche en Rust."""
    return json.dumps(reflexion.situation(m, 1))


def jouer_ia(texte):
    """Joue la manche de Kregg avec la réponse de Rust. Rend ses plans, pour les montrer après le combat."""
    etapes = reflexion.lire_etapes(json.loads(texte), m.joueurs[1].deck)
    reflexion.appliquer(m, 1, etapes)
    return json.dumps([{"chances": e["chances"], "phrases": [c["choix"] for c in reflexion.phrases(e, m.couts, noms_gears)],
                        "compares": [[reflexion.achats(e["avant"], j), c] for j, c in e["compares"]]} for e in etapes])


def a_ta_place(texte):
    """Pour « Mes matchs » : ce que tu savais au début d'une manche d'un match enregistré, avec tes vraies cartes."""
    global m, noms_gears
    d = json.loads(texte)
    noms_gears = d["noms_gears"]
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    m.joueurs[0].main = d["main"]
    return json.dumps(reflexion.situation(m, 0))


def conseil(texte):
    """Ce que Kregg aurait fait à ta place : ses coups, ses chances, et l'équipe obtenue."""
    etapes = reflexion.lire_etapes(json.loads(texte), m.joueurs[0].deck)
    reflexion.appliquer(m, 0, etapes)
    return json.dumps({"phrases": [c["choix"] for e in etapes for c in reflexion.phrases(e, m.couts, noms_gears)],
                       "chances": etapes[-1]["chances"], "equipe": m.equipe(0)})


mains = []              # l'exercice « Tes manches perdues » : les cartes que tes relances avaient données ce jour-là


def reprendre(texte):
    """Reprend une manche déjà jouée, au début, avec tes vraies cartes."""
    global m, noms_gears, mains
    d = json.loads(texte)
    manche = d["match"]["manches"][d["numero"]]
    noms_gears = d["noms_gears"]
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    m.remplir(m.joueurs[0])                          # au cas où une carte ne serait pas notée
    premiere, mains = revue.mains_de_la_manche(manche)
    distribuer(premiere)
    return etat()


def distribuer(cartes):
    """Donne ces cartes. Une carte pas notée reste celle tirée au hasard."""
    for i, nom in enumerate(cartes):
        if nom:
            m.joueurs[0].main[i] = nom


def agir_exercice(texte):
    """Comme « agir », mais une relance redonne les cartes de ce jour-là, dans le même ordre. Après la dernière : au hasard."""
    etat_apres = agir(texte)
    if json.loads(texte)[0] != "relancer" or not mains:
        return etat_apres
    distribuer(mains.pop(0))
    return etat()


def en_face(texte):
    """Ce que Kregg savait à cette manche, avec d'autres cartes : pour voir ce qu'il pose vraiment dans cette situation."""
    global m
    d = json.loads(texte)
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    return json.dumps(reflexion.situation(m, 1))


def reponse_en_face(texte):
    """L'équipe qu'il pose alors."""
    reflexion.appliquer(m, 1, reflexion.lire_etapes(json.loads(texte), m.joueurs[1].deck))
    return json.dumps(m.equipe(1))


def plan_fini():
    """Ton équipe et ce qu'il te reste, écrits pour « comparer_plans » (moteur/src/lib.rs)."""
    return json.dumps({"equipe": m.equipe(0), "nombres": reflexion.joueur_en_nombres(m, 0)})


def plan_de_ce_jour(texte):
    """Le début de la manche, et ce que tu avais vraiment joué."""
    global m
    d = json.loads(texte)
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    situation = reflexion.situation(m, 0)
    revue.rejouer_gestes(m, d["match"]["manches"][d["numero"]])
    return json.dumps({"situation": situation, "equipe": m.equipe(0), "nombres": reflexion.joueur_en_nombres(m, 0)})


def a_noter(texte):
    """Pour noter ta manche : ce que tu savais après ta dernière relance, puis ce que tu as joué."""
    global m
    d = json.loads(texte)
    manche = d["match"]["manches"][d["numero"]]
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    debut = revue.rejouer_gestes(m, manche)
    return json.dumps(reflexion.situation(debut, 0) + reflexion.joueur_en_nombres(m, 0))


def jugement(texte):
    """Les trois plans comparés : le tien, le tien mieux placé, le meilleur trouvé. Chacun avec son équipe."""
    plans = reflexion.lire_jugement(json.loads(texte), m.joueurs[0].deck)
    return json.dumps([{"gain": p["gain"], "hasard": p["hasard"], "chances": p["chances"],
                        "equipe": [{"nom": u["nom"], "camp": 0, "x": u["x"], "y": u["y"], "tiers": u["tiers"], "gear": u["gear"]}
                                   for u in p["joueur"]["unites"]]} for p in plans])


coups = []               # tes coups de la manche à noter


def a_noter_coup_par_coup(texte):
    """Comme « a_noter », mais avec chacun de tes coups, dans l'ordre."""
    global m, coups
    d = json.loads(texte)
    manche = d["match"]["manches"][d["numero"]]
    m = revue.avant_manche(d["match"], d["numero"], d["stats"], d["couts"], d["carte"], hasard)
    photos = []
    revue.rejouer_gestes(m, manche, photos)
    coups = revue.coups_joues(photos, manche["gestes"], d["noms_gears"])
    return json.dumps(reflexion.situation(photos[0], 0) + reflexion.joueur_en_nombres(m, 0) + reflexion.coups_en_nombres(coups))


def notes_des_coups(texte):
    """Pour chaque coup : ce que la meilleure autre idée aurait ajouté, et l'équipe d'avant et d'après cette idée."""
    simple = lambda unites: [{"nom": u["nom"], "camp": 0, "x": u["x"], "y": u["y"], "tiers": u["tiers"], "gear": u["gear"]} for u in unites]
    l = []
    for c, n in zip(coups, reflexion.lire_notes(json.loads(texte), m.joueurs[0].deck, len(coups))):
        depart = c["match"] if c["genre"] == 4 else m         # une relance se compare à ce que tu avais avant elle
        l.append({"genre": c["genre"], "texte": c["texte"], "gain": n["gain"], "hasard": n["hasard"], "apport": n["apport"],
                  "relance": n["relance"], "avant": simple(depart.joueurs[0].unites), "mieux": simple(n["mieux"]["unites"])})
    return json.dumps(l)


def combattre():
    """Joue le combat. Rend de quoi le montrer dans le simulateur."""
    equipes = m.equipe(0) + m.equipe(1)
    gagnant = m.combattre()
    return json.dumps({"equipes": equipes, "premier": m.premier, "gagnant": gagnant})
