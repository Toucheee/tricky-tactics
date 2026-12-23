"""Reprend un match enregistré par la page « Jouer contre Kregg », juste avant une de ses manches.

Sert à l'examen de Kregg (examen.py) et à la page qui montre tes matchs. Tourne aussi dans le navigateur : pas de numpy.
"""

from match import Match, tourner


def equipe(manche, camp):
    """Les unités d'un camp au combat de cette manche, vues de son côté."""
    l = []
    for u in manche["equipes"]:
        if u["camp"] == camp:
            x, y = tourner(u["x"], u["y"]) if camp else (u["x"], u["y"])
            l.append({"nom": u["nom"], "x": x, "y": y, "tiers": list(u["tiers"]), "gear": u["gear"],
                      "manche": 0, "offerte": False, "gear_manche": 0})
    return l


def relances(manche, camp):
    """Combien de fois ce camp a changé ses cartes, ou None si le fichier ne le dit pas (vieux matchs de Kregg)."""
    if camp == 0:
        return len([g for g in manche["gestes"] if g[2][0] == "relancer"])
    return manche["coups_kregg"].count("Relancer les cartes") if "coups_kregg" in manche else None


def avant_manche(note, numero, stats, couts, carte, hasard):
    """Le match juste avant la manche « numero » (0 = la première). Les cartes en main sont tirées au hasard."""
    decks = [{"unites": note[c]["unites"], "gears": note[c]["gears"], "tiers": {nom: [1, 2, 3] for nom in note[c]["unites"]}}
             for c in ("toi", "kregg")]
    m = Match(stats, couts, carte, decks, hasard)
    for manche in note["manches"][:numero]:
        for camp, j in enumerate(m.joueurs):
            j.unites = equipe(manche, camp)
            j.gears = [g for g in j.deck["gears"] if g not in [u["gear"] for u in j.unites]]
            utilisees = relances(manche, camp)
            j.relances -= min(2, j.relances) if utilisees is None else utilisees      # pas noté : on suppose 2
            j.main = [None] * len(j.main)
        m.finir_manche(manche["gagnant"])
    for camp, j in enumerate(m.joueurs):
        # Tout ce qu'il a reçu, moins ce qu'il a posé.
        j.energie = m.vue_adverse(1 - camp)["energie"]
        assert numero == 0 or j.energie >= 0, "énergie impossible"
    return m
