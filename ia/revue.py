"""Reprend un match enregistré par la page « Jouer contre Kregg », juste avant une de ses manches.

Sert à l'examen de Kregg (examen.py) et à la page qui montre tes matchs. Tourne aussi dans le navigateur : pas de numpy.
"""

from match import Match, tourner
from reflexion import nom_case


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


def rejouer_gestes(m, manche, photos=None):
    """Refait tes achats de la manche, avec tes vraies cartes. Rend le match juste après ta dernière relance.
    photos : une liste qui recevra une copie du match avant chaque geste, puis une de la fin."""
    j, gestes = m.joueurs[0], manche["gestes"]
    main = gestes[0][0] if gestes else manche.get("fin")
    if main:
        j.main = list(main)
    debut = m.copie()
    for i, (main, energie, action) in enumerate(gestes):
        assert j.energie == energie, "énergie différente du match enregistré"
        if photos is not None:
            j.main = list(main)
            photos.append(m.copie())
        getattr(m, action[0])(*([0] + action[1:]))
        if action[0] == "relancer":
            # Les nouvelles cartes : celles de l'action suivante, ou de la fin (les vieux fichiers ne la donnent pas).
            j.main = list(gestes[i + 1][0]) if i + 1 < len(gestes) else list(manche.get("fin") or [None] * len(j.main))
            debut = m.copie()
    if photos is not None:
        photos.append(m.copie())
    return debut


def mains_de_la_manche(manche):
    """Tes cartes au début de la manche, puis celles que chaque relance t'a données ([] si le fichier ne le dit pas)."""
    gestes = manche["gestes"]
    premiere = manche.get("main") or (gestes[0][0] if gestes else manche.get("fin")) or []
    suites = [g[0] for g in gestes[1:]] + [manche.get("fin") or []]
    return list(premiere), [list(suite) for g, suite in zip(gestes, suites) if g[2][0] == "relancer"]


def coups_joues(photos, gestes, noms_gears):
    """Tes coups de la manche, sans les hésitations : une unité promenée trois fois ne fait qu'un coup, à sa place finale.

    photos : voir rejouer_gestes. Chaque coup : genre (voir recherche.rs), nom, valeur, texte, derniere, et le match à ce
    moment. Ses cartes sont alors celles que tu n'as pas utilisées avant ta relance suivante (revendues comprises)."""
    fin = photos[-1].joueurs[0]
    actions = [g[2] for g in gestes]
    relancers = [i for i, a in enumerate(actions) if a[0] == "relancer"]
    l = []

    def plus_tard(i, noms, unite):
        return any(a[0] in noms and a[-1 if a[0] == "poser_gear" else 1] == unite for a in actions[i + 1:])

    def ajouter(i, genre, nom, valeur, texte):
        suivante = min([r for r in relancers if r >= i] or [len(actions)])
        m = photos[i].copie()
        if genre != 4:
            j = m.joueurs[0]
            debut = max([r + 1 for r in relancers if r < i] or [0])
            j.main = list(photos[suivante].joueurs[0].main)
            for k in range(debut, suivante):            # une carte posée puis revendue pouvait encore servir
                if actions[k][0] == "acheter" and None in j.main:
                    vendue = photos[k].joueurs[0].main[actions[k][1]]
                    if any(a[0] == "revendre" and a[1] == vendue for a in actions[k + 1:suivante]) and vendue not in j.main:
                        j.main[j.main.index(None)] = vendue
        l.append({"genre": genre, "nom": nom, "valeur": valeur, "texte": texte, "derniere": suivante == len(actions), "match": m})

    for i, a in enumerate(actions):
        main = photos[i].joueurs[0].main
        if a[0] == "relancer":
            ajouter(i, 4, None, 0, "Relancer les cartes")
        elif a[0] == "acheter" and not plus_tard(i, ("revendre",), main[a[1]]):
            u = fin.unite(main[a[1]])
            ajouter(i, 1, u["nom"], 0, "Poser %s en %s" % (u["nom"], nom_case(u["x"], u["y"])))
        elif a[0] == "ameliorer" and not plus_tard(i, ("revendre",), main[a[1]]):
            ajouter(i, 2, main[a[1]], a[2], "Améliorer %s en T%d" % (main[a[1]], a[2]))
        elif a[0] == "poser_gear" and not plus_tard(i, ("revendre", "reprendre_gear"), a[2]):
            ajouter(i, 3, a[2], fin.deck["gears"].index(a[1]) + 1, "Mettre %s sur %s" % (noms_gears.get(a[1], a[1]), a[2]))
        elif a[0] == "deplacer" and not plus_tard(i, ("deplacer",), a[1]):
            u, avant = fin.unite(a[1]), photos[0].joueurs[0].unite(a[1])
            if avant and (avant["x"], avant["y"]) != (u["x"], u["y"]):      # sinon, sa case est déjà dans « Poser »
                ajouter(i, 0, a[1], 0, "Déplacer %s en %s" % (a[1], nom_case(u["x"], u["y"])))
    ajouter(len(actions), 5, None, 0, "Prêt")
    return l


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
