"""Reprend un match enregistré par la page « Jouer contre Kregg », juste avant une de ses manches.

Sert à l'examen de Kregg (examen.py) et à la page qui montre tes matchs. Tourne aussi dans le navigateur : pas de numpy.
"""

from match import Match, tourner


def deck(note):
    """Un deck enregistré, avec les améliorations débloquées de chaque unité (toutes, si rien ne le dit)."""
    tiers = note.get("tiers") or {}
    return {"unites": note["unites"], "gears": note["gears"], "tiers": {nom: tiers.get(nom, [1, 2, 3]) for nom in note["unites"]}}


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


def rejouer_gestes(m, manche):
    """Refait tes achats de la manche, avec tes vraies cartes. Rend le match juste après ta dernière relance."""
    j, gestes = m.joueurs[0], manche["gestes"]
    main = gestes[0][0] if gestes else manche.get("fin")
    if main:
        j.main = list(main)
    debut = m.copie()
    for i, (main, energie, action) in enumerate(gestes):
        assert j.energie == energie, "énergie différente du match enregistré"
        getattr(m, action[0])(*([0] + action[1:]))
        if action[0] == "relancer":
            # Les nouvelles cartes : celles de l'action suivante, ou de la fin (les vieux fichiers ne la donnent pas).
            j.main = list(gestes[i + 1][0]) if i + 1 < len(gestes) else list(manche.get("fin") or [None] * len(j.main))
            debut = m.copie()
    return debut


def avant_manche(note, numero, stats, couts, carte, hasard):
    """Le match juste avant la manche « numero » (0 = la première). Les cartes en main sont tirées au hasard."""
    m = Match(stats, couts, carte, [deck(note[c]) for c in ("toi", "kregg")], hasard)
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
