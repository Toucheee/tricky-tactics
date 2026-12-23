"""Estime les chances d'un deck contre un autre, pour la page « Decks » du site.

Une régression logistique : chaque unité, duo, duel, Gear, couple unité + carte et couple unité + Gear a une
valeur, en points, et l'équilibre du deck aussi (combien de tanks, de tireurs...). On les additionne, puis on
en fait des chances de gagner. Les valeurs sont réduites quand les données sont trop peu nombreuses, et tout
est jugé sur des matchs mis de côté.
"""

import itertools

import numpy as np

U, G, C, R = 24, 11, 23, 5
PAIRES = list(itertools.combinations(range(U), 2))
NUMERO = np.zeros((U, U), int)
for i, (a, b) in enumerate(PAIRES):
    NUMERO[a, b] = NUMERO[b, a] = i
P = len(PAIRES)
# Les sortes de valeurs, dans l'ordre. « equilibre » : 0 à 6 unités de chaque rôle.
TAILLES = {"unites": U, "gears": G, "duos": P, "duels": P, "cartes": U * C, "porteurs": U * G, "equilibre": R * 7}
DEBUTS = dict(zip(TAILLES, np.cumsum([0, *TAILLES.values()]).tolist()))
TAILLE = sum(TAILLES.values())
LIBRES = ["duos", "duels", "cartes", "porteurs", "equilibre"]          # celles dont on règle le frein


def tableau(p, roles):
    """Une ligne par match : +1 pour ce que le camp 0 a, -1 pour ce que le camp 1 a."""
    n = len(p)
    x, ligne = np.zeros((n, TAILLE), np.float32), np.arange(n)
    decks, gears, roles = p["camps"]["deck"].astype(int), p["camps"]["gears"].astype(int) - 1, np.asarray(roles)
    for camp, signe in ((0, 1), (1, -1)):
        d = decks[:, camp]
        for i in range(6):
            np.add.at(x, (ligne, d[:, i]), signe)
            np.add.at(x, (ligne, DEBUTS["cartes"] + d[:, i] * C + p["carte"]), signe)
            for j in range(i):
                np.add.at(x, (ligne, DEBUTS["duos"] + NUMERO[d[:, i], d[:, j]]), signe)
            for g in range(2):
                np.add.at(x, (ligne, DEBUTS["porteurs"] + d[:, i] * G + gears[:, camp, g]), signe)
        for g in range(2):
            np.add.at(x, (ligne, DEBUTS["gears"] + gears[:, camp, g]), signe)
        for r in range(R):
            np.add.at(x, (ligne, DEBUTS["equilibre"] + r * 7 + (roles[d] == r).sum(1)), signe)
    for i in range(6):                                       # duel : +1 si la plus petite des deux est dans le camp 0
        for j in range(6):
            a, b = decks[:, 0, i], decks[:, 1, j]
            np.add.at(x, (ligne, DEBUTS["duels"] + NUMERO[a, b]), np.sign(b - a))
    return x


def chances(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def frein(forces):
    """Plus le frein est fort, plus il faut de preuves pour s'éloigner de zéro."""
    f = np.full(TAILLE, 1.0)
    for nom, force in forces.items():
        f[DEBUTS[nom]:DEBUTS[nom] + TAILLES[nom]] = force
    return f


def apprendre(p, roles, paquet=20000):
    """Rend les valeurs, et ce qu'elles valent sur des matchs jamais vus (un sur cinq)."""
    p = p[p["gagnant"] > 0]
    test = np.arange(len(p)) % 5 == 4

    def sommes(lignes, w):
        """La pente et la courbure, paquet par paquet pour ne pas remplir la mémoire."""
        pente, courbure = np.zeros(TAILLE), np.zeros((TAILLE, TAILLE))
        for debut in range(0, len(lignes), paquet):
            q = p[lignes[debut:debut + paquet]]
            x = tableau(q, roles)
            e = chances(x @ w)
            pente += x.T @ ((q["gagnant"] == 1) - e)
            courbure += (x * (e * (1 - e))[:, None].astype(np.float32)).T @ x
        return pente, courbure

    essai_p = p[test]
    essai_x, vrai = tableau(essai_p, roles), essai_p["gagnant"] == 1

    def juger(w):
        e = chances(essai_x @ w.astype(np.float32))
        return e, -np.mean(np.log(np.where(vrai, e, 1 - e)))

    appris = np.flatnonzero(~test)
    forces = dict.fromkeys(LIBRES, 100)
    w = np.zeros(TAILLE)
    for _ in range(2):
        pente, courbure = sommes(appris, w.astype(np.float32))
        w = np.linalg.solve(courbure + np.diag(frein(forces)), pente + courbure @ w)
    pente, courbure = sommes(appris, w.astype(np.float32))
    depart = pente + courbure @ w

    def resoudre(forces):
        return np.linalg.solve(courbure + np.diag(frein(forces)), depart)
    # On règle les freins l'un après l'autre sur les matchs mis de côté.
    for nom in LIBRES * 2:
        forces[nom] = min((10, 30, 100, 300, 1000, 1e7), key=lambda f: juger(resoudre({**forces, nom: f}))[1])
    e, perte = juger(resoudre(forces))
    sans = {nom: float(juger(resoudre({**forces, nom: 1e9}))[1]) for nom in LIBRES}          # ce qu'on perd sans chaque sorte
    seules = juger(resoudre(dict.fromkeys(LIBRES, 1e9)))[1]
    tranche = np.minimum((e * 10).astype(int), 9)
    bilan = {"forces": forces, "perte": float(perte), "sans": sans, "unites_seules": float(seules), "hasard": float(np.log(2)), "juste": float(np.mean((e > 0.5) == vrai)), "n": int(test.sum()),
             "confiance": [[float(e[tranche == i].mean()), float(vrai[tranche == i].mean()), int((tranche == i).sum())] for i in range(10) if (tranche == i).sum() >= 50]}
    # Les valeurs finales profitent de tous les matchs.
    w = resoudre(forces)
    pente, courbure = sommes(np.arange(len(p)), w.astype(np.float32))
    return np.linalg.solve(courbure + np.diag(frein(forces)), pente + courbure @ w), bilan


def pour_le_site(p, roles):
    w, bilan = apprendre(p, roles)
    morceau = {nom: w[DEBUTS[nom]:DEBUTS[nom] + n] for nom, n in TAILLES.items()}
    duos, duels = np.zeros((U, U)), np.zeros((U, U))
    for i, (a, b) in enumerate(PAIRES):
        duos[a, b] = duos[b, a] = morceau["duos"][i]
        duels[a, b], duels[b, a] = morceau["duels"][i], -morceau["duels"][i]
    # Équilibre : une moyenne nulle sur les decks tirés au hasard, pour lire « mieux » ou « moins bien » que d'habitude.
    equilibre = morceau["equilibre"].reshape(R, 7)
    decks = np.concatenate([p["camps"]["deck"][:, k] for k in (0, 1)]).astype(int)
    combien = np.stack([np.bincount((np.asarray(roles)[decks] == r).sum(1), minlength=7) for r in range(R)])
    equilibre = np.where(combien >= 300, equilibre - ((equilibre * combien).sum(1) / combien.sum(1))[:, None], np.nan)
    propre = {"unites": morceau["unites"], "gears": morceau["gears"], "duos": duos, "duels": duels, "cartes": morceau["cartes"].reshape(U, C), "porteurs": morceau["porteurs"].reshape(U, G)}
    return {**{nom: v.round(4).tolist() for nom, v in propre.items()}, "roles": list(roles),
            "equilibre": [[None if np.isnan(v) else round(float(v), 4) for v in ligne] for ligne in equilibre], "bilan": bilan}
