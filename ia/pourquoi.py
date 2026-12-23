"""Pourquoi un choix marche : ce qui change vraiment dans les combats d'une unité quand on le fait.

Pour chaque unité, on compare ses combats « avec » (cette alliée, cet ennemi, ce Gear, cette case, cette
carte...) à ses combats « sans », à situation égale : même manche, même nombre d'unités, autant
d'améliorations. Le site en fait des phrases (static/donnees-pourquoi.js).
"""

import numpy as np

from donnees import CARTES, UNITES

U, G, C = 24, 12, len(CARTES)
# Ce qu'on mesure, dans l'ordre du fichier. « suite » : les combats d'après, une fois l'unité posée pour de bon.
MESURES = ["gagne", "match", "suite", "inflige", "recu", "eliminations", "vivante", "tient", "soigne", "duree"]


def comparer(choix, mesures, groupe):
    """choix : une colonne par choix possible (1 = fait). Rend, par choix, l'écart moyen de chaque mesure et le nombre de cas."""
    choix, connues = choix.astype(np.float32), np.isfinite(mesures)
    valeurs = np.where(connues, mesures, 0).astype(np.float32)
    total, poids = np.zeros((choix.shape[1], mesures.shape[1])), np.zeros((choix.shape[1], mesures.shape[1]))
    for g in np.unique(groupe):
        ici = groupe == g
        x, m, k = choix[ici], valeurs[ici], connues[ici].astype(np.float32)
        n, s = (x.T @ k).astype(float), (x.T @ m).astype(float)
        autres_n, autres_s = k.sum(0, dtype=float) - n, m.sum(0, dtype=float) - s
        bon = (n > 0) & (autres_n >= 20)
        ecart = s / np.maximum(n, 1) - autres_s / np.maximum(autres_n, 1)
        total += np.where(bon, ecart * n, 0)
        poids += np.where(bon, n, 0)
    return np.where(poids >= 200, total / np.maximum(poids, 1), np.nan), choix.sum(0).astype(int)


def colonnes(numeros, combien):
    return (np.asarray(numeros)[:, None] == np.arange(combien)).astype(np.float32)


def tableaux(t):
    """{unité: {moyennes, allies, ennemis, gears, cases, cartes, tiers}} : des écarts avec / sans."""
    p, m, q = t["parties"], t["manches"], t["poses"]
    ou = np.searchsorted(m["partie"].astype(np.int64) * 8 + m["manche"], q["partie"].astype(np.int64) * 8 + q["manche"])
    camp, unite, manche = q["camp"].astype(int), q["unite"].astype(int), q["manche"].astype(int)
    equipes = np.zeros((len(m), 2, U), np.uint8)                          # qui se bat, pour chaque camp de chaque combat
    equipes[ou, camp, unite] = 1
    taille = equipes.sum(2)
    gagne = m["gagnant"][:, None] == np.arange(2)
    # Les combats suivants du même match : leur part de victoires.
    debut = np.flatnonzero(np.r_[True, m["partie"][1:] != m["partie"][:-1]])
    fin = np.r_[debut[1:], len(m)][np.searchsorted(debut, np.arange(len(m)), "right") - 1]
    cumul = np.vstack([np.zeros((1, 2)), np.cumsum(gagne, 0)])
    reste = fin - np.arange(len(m)) - 1
    with np.errstate(divide="ignore", invalid="ignore"):
        suite = np.where(reste[:, None] > 0, (cumul[fin] - cumul[np.arange(len(m)) + 1]) / reste[:, None], np.nan)
    duree = m["duree"][ou].astype(float)
    tient = np.where(q["vivante"] > 0, 1.0, q["mort_a"] / np.maximum(duree, 1))
    match = np.select([p["gagnant"][q["partie"]] == camp + 1, p["gagnant"][q["partie"]] == 0], [1.0, 0.5], 0.0)
    mesures = np.stack([gagne[ou, camp], match, suite[ou, camp], q["inflige"], q["recu"], q["eliminations"], q["vivante"], tient, q["soigne"], duree / 1000], 1)
    nb = np.bitwise_count(q["tiers"]).astype(int)
    sortie = {}
    for u, nom in enumerate(UNITES):
        i = np.flatnonzero(unite == u)
        base = manche[i] * 3 + nb[i]
        amis, face = equipes[ou[i], camp[i]].copy(), equipes[ou[i], 1 - camp[i]]
        amis[:, u] = 0
        n = i[q["neuve"][i] == 1]                                         # la case se choisit seulement quand on la pose
        une = i[nb[i] == 1]
        lus = {"allies": comparer(amis, mesures[i], base * 8 + taille[ou[i], camp[i]]),
               "ennemis": comparer(face, mesures[i], base * 8 + taille[ou[i], 1 - camp[i]]),
               "gears": comparer(colonnes(q["gear"][i], G), mesures[i], base * 8 + taille[ou[i], camp[i]]),
               "cases": comparer(colonnes(q["case"][n], 20), mesures[n], manche[n] * 2 + q["offerte"][n]),
               "cartes": comparer(colonnes(p["carte"][q["partie"][i]], C), mesures[i], base),
               "tiers": comparer(colonnes(np.log2(q["tiers"][une]).astype(int), 3), mesures[une], manche[une])}
        sortie[nom] = {"n": len(i), "moyennes": np.nanmean(mesures[i], 0), "varie": np.nanstd(mesures[i], 0), **{cle: {"n": nombre, "ecarts": ecarts} for cle, (ecarts, nombre) in lus.items()}}
    return sortie


def pour_le_site(t, r):
    """r : la fonction qui raccourcit les nombres (statistiques.r)."""
    # « varie » : de combien une mesure change d'un combat à l'autre. Il sert à savoir si un écart dépasse le hasard.
    return {"mesures": MESURES, "unites": [{"n": f["n"], "moyennes": r(f["moyennes"], 3), "varie": r(f["varie"], 3),
            **{cle: {"n": f[cle]["n"].tolist(), "ecarts": r(f[cle]["ecarts"], 3)} for cle in ("allies", "ennemis", "gears", "cases", "cartes", "tiers")}}
            for f in tableaux(t).values()]}
