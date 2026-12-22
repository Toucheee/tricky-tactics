"""Estime les chances d'un deck contre un autre, pour la page « Decks » du site.

Une régression logistique : chaque unité, chaque duo, chaque duel, chaque Gear et chaque couple unité + carte
a une valeur, en points. On les additionne, puis on en fait des chances de gagner. Les valeurs sont réduites
quand les données sont trop peu nombreuses, et tout est jugé sur des matchs mis de côté.
"""

import itertools

import numpy as np

U, G, C = 24, 11, 23
PAIRES = list(itertools.combinations(range(U), 2))
NUMERO = np.zeros((U, U), int)
for i, (a, b) in enumerate(PAIRES):
    NUMERO[a, b] = NUMERO[b, a] = i
P = len(PAIRES)
DEBUTS = {"unites": 0, "gears": U, "duos": U + G, "duels": U + G + P, "cartes": U + G + 2 * P}
TAILLE = U + G + 2 * P + U * C


def tableau(p):
    """Une ligne par match : +1 pour ce que le camp 0 a, -1 pour ce que le camp 1 a."""
    n = len(p)
    x, ligne = np.zeros((n, TAILLE), np.float32), np.arange(n)
    decks = p["camps"]["deck"].astype(int)
    for camp, signe in ((0, 1), (1, -1)):
        d = decks[:, camp]
        for i in range(6):
            np.add.at(x, (ligne, d[:, i]), signe)
            np.add.at(x, (ligne, DEBUTS["cartes"] + d[:, i] * C + p["carte"]), signe)
            for j in range(i):
                np.add.at(x, (ligne, DEBUTS["duos"] + NUMERO[d[:, i], d[:, j]]), signe)
        for i in range(2):
            np.add.at(x, (ligne, DEBUTS["gears"] + p["camps"]["gears"][:, camp, i].astype(int) - 1), signe)
    for i in range(6):                                       # duel : +1 si la plus petite des deux est dans le camp 0
        for j in range(6):
            a, b = decks[:, 0, i], decks[:, 1, j]
            np.add.at(x, (ligne, DEBUTS["duels"] + NUMERO[a, b]), np.sign(b - a))
    return x


def chances(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def frein(force):
    """Plus le frein est fort, plus il faut de preuves pour s'éloigner de zéro."""
    f = np.full(TAILLE, 1.0)
    f[DEBUTS["duos"]:DEBUTS["duels"]], f[DEBUTS["duels"]:DEBUTS["cartes"]], f[DEBUTS["cartes"]:] = force
    return f


def apprendre(p, reglages=None, paquet=20000):
    """Rend les valeurs, et ce qu'elles valent sur des matchs jamais vus (un sur cinq)."""
    p = p[p["gagnant"] > 0]
    test = np.arange(len(p)) % 5 == 4

    def sommes(lignes, w):
        """La pente et la courbure, paquet par paquet pour ne pas remplir la mémoire."""
        pente, courbure = np.zeros(TAILLE), np.zeros((TAILLE, TAILLE))
        for debut in range(0, len(lignes), paquet):
            q = p[lignes[debut:debut + paquet]]
            x = tableau(q)
            e = chances(x @ w)
            pente += x.T @ ((q["gagnant"] == 1) - e)
            courbure += (x * (e * (1 - e))[:, None].astype(np.float32)).T @ x
        return pente, courbure

    def ajuster(lignes, f):
        w = np.zeros(TAILLE, np.float64)
        for _ in range(3):
            pente, courbure = sommes(lignes, w.astype(np.float32))
            w = np.linalg.solve(courbure + np.diag(f), pente + courbure @ w)
        return w

    def juger(w):
        lus = [(chances(tableau(p[test][d:d + paquet]) @ w), p[test][d:d + paquet]["gagnant"] == 1) for d in range(0, test.sum(), paquet)]
        e, vrai = np.concatenate([a for a, _ in lus]), np.concatenate([b for _, b in lus])
        return e, vrai, -np.mean(np.log(np.where(vrai, e, 1 - e)))

    appris = np.flatnonzero(~test)
    # On choisit les freins sur les matchs mis de côté, à partir d'une seule courbure (elle bouge très peu).
    w = ajuster(appris, frein((300, 300, 300)))
    pente, courbure = sommes(appris, w.astype(np.float32))
    essais = {}
    for force in reglages or itertools.product((30, 100, 300, 1e6), repeat=3):
        f = frein(force)
        essais[force] = juger(np.linalg.solve(courbure + np.diag(f), pente + courbure @ w))[2]
    force = min(essais, key=essais.get)
    seules = juger(np.linalg.solve(courbure + np.diag(frein((1e9, 1e9, 1e9))), pente + courbure @ w))[2]
    w = np.linalg.solve(courbure + np.diag(frein(force)), pente + courbure @ w)
    e, vrai, perte = juger(w)
    tranche = np.minimum((e * 10).astype(int), 9)
    bilan = {"force": force, "perte": float(perte), "unites_seules": float(seules), "hasard": float(np.log(2)), "juste": float(np.mean((e > 0.5) == vrai)), "n": int(test.sum()),
             "confiance": [[float(e[tranche == i].mean()), float(vrai[tranche == i].mean()), int((tranche == i).sum())] for i in range(10) if (tranche == i).sum() >= 50]}
    # Les valeurs finales profitent de tous les matchs.
    pente, courbure = sommes(np.arange(len(p)), w.astype(np.float32))
    return np.linalg.solve(courbure + np.diag(frein(force)), pente + courbure @ w), bilan


def pour_le_site(p):
    w, bilan = apprendre(p)
    morceau = lambda nom, taille: w[DEBUTS[nom]:DEBUTS[nom] + taille]    # noqa: E731
    duos, duels = np.zeros((U, U)), np.zeros((U, U))
    for i, (a, b) in enumerate(PAIRES):
        duos[a, b] = duos[b, a] = morceau("duos", P)[i]
        duels[a, b], duels[b, a] = morceau("duels", P)[i], -morceau("duels", P)[i]
    return {"unites": morceau("unites", U).round(4).tolist(), "gears": morceau("gears", G).round(4).tolist(), "duos": duos.round(4).tolist(),
            "duels": duels.round(4).tolist(), "cartes": morceau("cartes", U * C).reshape(U, C).round(4).tolist(), "bilan": bilan}
