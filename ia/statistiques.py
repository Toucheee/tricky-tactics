"""Les statistiques de Kregg pour le site, à partir des tableaux de donnees.py.

Trois précautions, partout :
  - les decks sont tirés au hasard : « victoires quand elle est dans le deck » mesure donc vraiment sa valeur ;
  - chaque pourcentage vient avec son nombre de cas, ou sa marge (95 %) ;
  - ce qu'il choisit lui-même (Gear, amélioration, case) est comparé à manche égale : une unité
    améliorée apparaît plus tard, et gagner plus tard n'est pas gagner grâce à ça.
"""

import gzip
import itertools
import json
from pathlib import Path

import numpy as np

import donnees
import etiquettes
import modele
import pourquoi
from donnees import CARTES, CASES, GEARS, UNITES

SITE = Path(__file__).parent.parent / "static" / "ia" / "donnees"
U, G, C = 24, 12, len(CARTES)
MIROIR = [("".join(p) != "".join(p)[::-1]) for p in CARTES.values()]     # cartes en miroir : le camp 1 les voit à l'envers


def r(x, n=4):
    """Des nombres courts pour le site. None = pas assez de données."""
    if isinstance(x, np.ndarray):
        x = x.tolist()                       # un seul nombre, ou une liste
    if isinstance(x, (list, tuple)):
        return [r(v, n) for v in x]
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def part(somme, nombre, minimum=30):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.asarray(nombre) >= minimum, np.asarray(somme, float) / np.maximum(nombre, 1), np.nan)


def marge(p, n):
    """La marge à 95 % d'un pourcentage."""
    return 1.96 * np.sqrt(np.maximum(p * (1 - p), 0.0025) / np.maximum(n, 1))


def compter(*cles, tailles, poids=None):
    """Combien de lignes pour chaque combinaison de numéros."""
    plat = np.ravel_multi_index([np.asarray(c, np.int64) for c in cles], tailles)
    return np.bincount(plat, poids, int(np.prod(tailles))).reshape(tailles)


class Cotes:
    """Une ligne par joueur et par match : son deck, celui d'en face, et s'il gagne (0,5 = égalité)."""

    def __init__(self, t):
        p = t["parties"]
        self.n = len(p)
        deck, gears = p["camps"]["deck"], p["camps"]["gears"]
        ligne = np.arange(self.n)[:, None]
        self.d, self.g = np.zeros((2, self.n, U), np.float32), np.zeros((2, self.n, G), np.float32)
        self.depart = np.zeros((2, self.n, U), np.float32)
        for camp in (0, 1):
            self.d[camp][ligne, deck[:, camp]] = 1
            self.g[camp][ligne, gears[:, camp]] = 1
            self.depart[camp][ligne, deck[:, camp, :2]] = 1
        g = p["gagnant"]
        self.v = np.stack([np.select([g == 1, g == 2], [1.0, 0.0], 0.5), np.select([g == 2, g == 1], [1.0, 0.0], 0.5)]).astype(np.float32)
        self.carte = p["carte"]

    def croiser(self, a, b, face=False):
        """Victoires et nombre de cas pour chaque paire (a chez soi, b chez soi ou en face)."""
        victoires = sum((a[k] * self.v[k][:, None]).T @ b[1 - k if face else k] for k in (0, 1))
        nombre = sum(a[k].T @ b[1 - k if face else k] for k in (0, 1))
        return victoires.astype(float), nombre.astype(float)


def valeur(cotes, a):
    """Victoires quand on l'a dans son deck et pas l'adversaire : sinon les deux camps s'annulent."""
    seul = [a[k] * (1 - a[1 - k]) for k in (0, 1)]
    n = sum(s.sum(0) for s in seul)
    return part(sum((s * cotes.v[k][:, None]).sum(0) for k, s in enumerate(seul)), n), n


def deck(cotes):
    """La valeur des unités, des Gears, des duos, des duels et des trios. Le hasard des decks fait le tri."""
    c = cotes
    v, n = valeur(c, c.d)
    vg, ng = valeur(c, c.g)
    simple, _ = c.croiser(c.d, c.d)
    brut = part(np.diag(simple), np.diag(c.croiser(c.d, c.d)[1]))       # sans retirer les miroirs : pour les attentes
    brut_g = part(np.diag(c.croiser(c.g, c.g)[0]), np.diag(c.croiser(c.g, c.g)[1]))

    def bonus(paires, attendu):
        g, k = paires
        p = part(g, k, 200)
        return p, k, p - attendu
    duos = bonus(c.croiser(c.d, c.d), brut[:, None] + brut[None] - 0.5)
    duels = bonus(c.croiser(c.d, c.d, True), brut[:, None] - brut[None] + 0.5)
    gears = bonus(c.croiser(c.d, c.g), brut[:, None] + brut_g[None] - 0.5)
    trios = []
    for i in range(U):
        g, k = 0, 0
        for camp in (0, 1):
            avec = c.d[camp][:, i] > 0
            x, w = c.d[camp][avec], c.v[camp][avec]
            g, k = g + (x * w[:, None]).T @ x, k + x.T @ x
        for a, b in itertools.combinations(range(i + 1, U), 2):
            if k[a, b] >= 300:
                p = g[a, b] / k[a, b]
                attendu = brut[i] + brut[a] + brut[b] - 1 + duos[2][i, a] + duos[2][i, b] + duos[2][a, b]
                trios.append((p, k[a, b], p - attendu, i, a, b))
    # Sur 2024 trios, les meilleurs doivent un peu à la chance : on ramène chacun vers ce qu'on attendait de lui.
    ecarts, bruit = np.array([x[2] for x in trios]), np.array([0.25 / x[1] for x in trios])
    vrai = max(ecarts.var() - bruit.mean(), 1e-7) if len(trios) else 0
    trios = [{"unites": [i, a, b], "n": int(k), "victoires": r(p - e + e * vrai / (vrai + 0.25 / k)), "bonus": r(e * vrai / (vrai + 0.25 / k))}
             for p, k, e, i, a, b in trios]
    return v, n, vg, ng, duos, duels, gears, trios


def cles(t, nom="poses"):
    """Un numéro par joueur et par combat."""
    q = t[nom]
    return q["partie"].astype(np.int64) * 16 + q["manche"] * 2 + q["camp"]


def combats(t):
    """Pour chaque unité de chaque combat : gagné ou non, et la manche."""
    m, q = t["manches"], t["poses"]
    cle = m["partie"].astype(np.int64) * 8 + m["manche"]
    ou = np.searchsorted(cle, q["partie"].astype(np.int64) * 8 + q["manche"])
    return (m["gagnant"][ou] == q["camp"]).astype(float), ou


def a_manche_egale(gagne, manche, groupe, unite, choix, nombre, minimum=80):
    """Victoires des combats avec ce choix, moins celles des autres choix de la même unité, à la même manche
    et dans le même groupe (par exemple : autant d'améliorations). Rend l'écart et le nombre de cas."""
    tailles = (U, 6, 8, nombre)
    n = compter(unite, manche, groupe, choix, tailles=tailles)
    g = compter(unite, manche, groupe, choix, tailles=tailles, poids=gagne)
    autres_n, autres_g = n.sum(3, keepdims=True) - n, g.sum(3, keepdims=True) - g
    with np.errstate(divide="ignore", invalid="ignore"):
        ecart = g / n - autres_g / autres_n
    poids = np.where(np.isfinite(ecart) & (autres_n >= 20), n, 0)
    total = poids.sum((1, 2))
    return np.where(total >= minimum, (np.nan_to_num(ecart) * poids).sum((1, 2)) / np.maximum(total, 1), np.nan), n.sum((1, 2))


def fiches_unites(t, cotes, resume):
    """Tout ce qui concerne une unité, pour les 24."""
    v, n, _, _, duos, duels, gears_deck, _ = resume
    q, m = t["poses"], t["manches"]
    gagne, ou = combats(t)
    unite, manche = q["unite"], q["manche"]
    nb = np.bitwise_count(q["tiers"])
    presence = compter(unite, manche, tailles=(U, 6))
    # Combien de fois chaque unité aurait pu être là : elle est dans le deck, et le match arrive à cette manche.
    p = t["parties"]
    possible = np.array([[sum((cotes.d[k][:, u] * (p["manches"] >= x)).sum() for k in (0, 1)) for x in range(1, 6)] for u in range(U)])
    choisie = (q["neuve"] == 1) & (q["offerte"] == 0)
    arrivee = compter(unite[choisie], manche[choisie], tailles=(U, 6))[:, 1:]
    placee = q["neuve"] == 1
    cases_n = compter(unite[placee], q["case"][placee], tailles=(U, 20))
    cases_g, _ = a_manche_egale(gagne[placee], manche[placee], q["offerte"][placee], unite[placee], q["case"][placee], 20)
    gears_n = compter(unite, q["gear"], tailles=(U, G))
    equipee = q["gear"] > 0
    gears_g, _ = a_manche_egale(gagne[equipee], manche[equipee], nb[equipee], unite[equipee], q["gear"][equipee], G)
    fin = manche == p["manches"][q["partie"]]
    tiers_n = np.stack([compter(unite[fin], q["tiers"][fin] >> k & 1, tailles=(U, 2))[:, 1] for k in range(3)], 1)
    fin_n = compter(unite[fin], tailles=(U,))
    une, deux = nb == 1, nb == 2
    rang = np.array([0, 0, 1, 0, 2, 0, 1, 2])                       # une amélioration : 1, 2, 4 ; deux : 3 (T1 T2), 5 (T1 T3), 6 (T2 T3)
    tiers_g, tiers_c = a_manche_egale(gagne[une], manche[une], une[une] * 0, unite[une], rang[q["tiers"][une]], 3)
    paires_g, paires_c = a_manche_egale(gagne[deux], manche[deux], une[deux] * 0, unite[deux], rang[q["tiers"][deux]], 3)
    total = compter(unite, tailles=(U,))
    moyenne = {c: compter(unite, tailles=(U,), poids=q[c].astype(float)) / np.maximum(total, 1) for c in ("inflige", "recu", "soigne", "eliminations", "vivante")}
    equipe = np.bincount(np.unique(cles(t), return_inverse=True)[1], q["inflige"])[np.unique(cles(t), return_inverse=True)[1]]
    dans_equipe = compter(unite, tailles=(U,), poids=q["inflige"] / np.maximum(equipe, 1)) / np.maximum(total, 1)
    couts = np.array([donnees.monde.COUTS[nom] for nom in UNITES])
    energie = compter(unite, tailles=(U,), poids=couts[unite] * (1.0 + nb))
    morts = q["vivante"] == 0
    tient = compter(unite[morts], tailles=(U,), poids=q["mort_a"][morts] / m["duree"][ou][morts]) / np.maximum(compter(unite[morts], tailles=(U,)), 1)
    ligne = compter(unite[placee], tailles=(U,), poids=q["case"][placee] // 5 + 1.0) / np.maximum(cases_n.sum(1), 1)
    seul = [cotes.d[k] * (1 - cotes.d[1 - k]) for k in (0, 1)]
    carte_n = sum(np.stack([s[cotes.carte == i].sum(0) for i in range(C)], 1) for s in seul)
    carte_v = part(sum(np.stack([(s * cotes.v[k][:, None])[cotes.carte == i].sum(0) for i in range(C)], 1) for k, s in enumerate(seul)), carte_n, 100)
    depart_v, depart_n = valeur(cotes, cotes.depart)
    par_manche_v = part(compter(unite, manche, tailles=(U, 6), poids=gagne), presence)[:, 1:]
    combats_v = part(compter(unite, tailles=(U,), poids=gagne), total)
    offres = proposees(t)
    sortie = []
    for u, nom in enumerate(UNITES):
        sortie.append({
            "nom": nom, **etiquettes.fiche(nom), "victoires": r(v[u]), "marge": r(marge(v[u], n[u])), "n": int(n[u]),
            "usage": r(total[u] / total.sum()), "combat_ecart": r(combats_v[u] - 0.5),      # comme le graphique officiel
            "depart": r(depart_v[u]), "presence": r(presence[u, 1:] / np.maximum(possible[u], 1), 3), "arrivee": r(arrivee[u] / max(1, arrivee[u].sum()), 3),
            "combats": int(total[u]), "gagne_par_manche": r(par_manche_v[u]), **{c: r(x[u], 2) for c, x in moyenne.items()},
            "part_degats": r(dans_equipe[u], 3), "degats_par_energie": r(moyenne["inflige"][u] * total[u] / max(1, energie[u]), 2), "tient": r(tient[u], 3),
            "ligne": r(ligne[u], 2), "cases": r(cases_n[u] / max(1, cases_n[u].sum()), 4), "cases_effet": r(cases_g[u], 3),
            "gears": r(gears_n[u] / max(1, total[u]), 4), "gears_effet": r(gears_g[u], 3), "gears_deck": r(gears_deck[2][u], 3),
            "tiers": r(tiers_n[u] / max(1, fin_n[u]), 3), "tiers_effet": r(tiers_g[u], 3), "tiers_n": tiers_c[u].astype(int).tolist(),
            "paires_effet": r(paires_g[u], 3), "paires_n": paires_c[u].astype(int).tolist(),
            "cartes": r(carte_v[u]), "cartes_n": carte_n[u].astype(int).tolist(),
            "duos": r(duos[2][u], 3), "duos_v": r(duos[0][u], 3), "duos_n": duos[1][u].astype(int).tolist(),
            "duels": r(duels[2][u], 3), "duels_v": r(duels[0][u], 3), "duels_n": duels[1][u].astype(int).tolist(),
            **{cle: r(x[u], 3) for cle, x in offres.items()}})
    comportements(sortie)
    return sortie


def proposees(t):
    """Ce qu'il fait d'une carte quand il l'a en main et peut la payer."""
    k, q = t["coups"], t["poses"]
    vide = {"pose_si_proposee": np.full(U, np.nan), "ameliore_si_proposee": np.full(U, np.nan), "jetee": np.full(U, np.nan)}
    if not len(k):
        return vide
    q = q[q["partie"] < k["partie"].max() + 1]
    tours, tour = np.unique(cles(t, "coups"), return_inverse=True)
    vues, energie = np.zeros((len(tours), U), bool), np.zeros(len(tours))
    np.maximum.at(energie, tour, k["energie"])
    for i in range(3):
        ok = k["main"][:, i] < U
        vues[tour[ok], k["main"][ok, i]] = True
    couts = np.array([donnees.monde.COUTS[nom] for nom in UNITES])
    vues &= energie[:, None] >= couts
    ici = np.searchsorted(tours, q["partie"].astype(np.int64) * 16 + q["manche"] * 2 + q["camp"])
    posee, avant = np.zeros_like(vues), np.zeros_like(vues)
    achat = (q["neuve"] == 1) & (q["offerte"] == 0)
    posee[ici[achat], q["unite"][achat]] = True
    avant[ici[~achat], q["unite"][~achat]] = True
    mieux, jetee = np.zeros_like(vues), np.zeros_like(vues)
    a = k["genre"] == 3
    mieux[tour[a], k["unite"][a]] = True
    a = k["genre"] == 6
    jetee[tour[a], k["unite"][a]] = True
    return {"pose_si_proposee": part((vues & posee).sum(0), (vues & ~avant).sum(0)), "ameliore_si_proposee": part((vues & avant & mieux).sum(0), (vues & avant).sum(0)),
            "jetee": part(jetee.sum(0), vues.sum(0))}


def comportements(unites):
    """Des tags tirés de ce que Kregg fait vraiment, et la mesure qui les justifie."""
    def rang(cle, haut=True):
        valeurs = [cle(u) if cle(u) is not None else (-9 if haut else 9) for u in unites]
        return sorted(range(U), key=lambda i: -valeurs[i] if haut else valeurs[i])
    tags = [[] for _ in unites]

    def donner(tag, aide, choisies):
        for i in choisies:
            tags[i].append([tag, aide])
    donner("Première ligne", "Il la pose devant : lignes 1 et 2", [i for i, u in enumerate(unites) if u["ligne"] and u["ligne"] < 2.1])
    donner("Au fond", "Il la pose derrière : lignes 3 et 4", [i for i, u in enumerate(unites) if u["ligne"] and u["ligne"] > 2.9])
    donner("Gros dégâts", "Parmi les 5 plus grosses parts des dégâts de l'équipe", rang(lambda u: u["part_degats"])[:5])
    donner("Survivante", "Parmi les 5 qui finissent le plus souvent en vie", rang(lambda u: u["vivante"])[:5])
    donner("Porte un Gear", "Parmi les 5 qu'il équipe le plus", rang(lambda u: 1 - u["gears"][0])[:5])
    # Une unité chère est moins souvent posée : on la compare aux unités du même coût.
    def envie(u):
        memes = [x["pose_si_proposee"] for x in unites if x["cout"] == u["cout"] and x["pose_si_proposee"] is not None]
        return None if u["pose_si_proposee"] is None else u["pose_si_proposee"] - sum(memes) / len(memes)
    donner("Achat réflexe", "Parmi les 5 qu'il pose le plus quand il les voit, à coût égal", rang(envie)[:5])
    donner("Boudée", "Parmi les 5 qu'il pose le moins quand il les voit, à coût égal", rang(envie, False)[:5])

    def ecart_cartes(u):
        """L'écart entre les cartes, une fois retiré ce que le hasard suffit à expliquer."""
        v, n = np.array([x if x is not None else np.nan for x in u["cartes"]], float), np.array(u["cartes_n"], float)
        return float(np.nanvar(v) - np.nanmean(0.25 / np.maximum(n, 1)))
    donner("Dépend de la carte", "Parmi les 5 dont la valeur change le plus d'une carte à l'autre", [i for i in rang(ecart_cartes)[:5] if ecart_cartes(unites[i]) > 0])
    for u, liste in zip(unites, tags):
        u["comportement"] = liste


def case_carte(cartes, camps, cases):
    """La case, retournée si besoin pour que les deux camps voient les mêmes obstacles au même endroit."""
    retourner = np.array(MIROIR)[cartes] & (camps == 1)
    return np.where(retourner, cases // 5 * 5 + 4 - cases % 5, cases)


def fiches_cartes(t, cotes, unites):
    q, m, p = t["poses"], t["manches"], t["parties"]
    gagne, _ = combats(t)
    sienne = p["carte"][q["partie"]]
    placee = q["neuve"] == 1
    places = compter(sienne[placee], case_carte(sienne[placee], q["camp"][placee], q["case"][placee]), tailles=(C, 20))
    carte_m = p["carte"][m["partie"]]
    n_m = compter(carte_m, tailles=(C,))
    duree = compter(carte_m, tailles=(C,), poids=m["duree"] / 1000) / np.maximum(n_m, 1)
    change = compter(carte_m, tailles=(C,), poids=(m["gagnant"] != m["gagnant_autre"]).astype(float)) / np.maximum(n_m, 1)
    n = compter(p["carte"], tailles=(C,))
    longueur = compter(p["carte"], tailles=(C,), poids=p["manches"].astype(float)) / np.maximum(n, 1)
    # Où gagne-t-on ? Victoires des unités neuves de chaque case, comparées aux autres cases de la même carte et de la même manche.
    cle, ou = case_carte(sienne[placee], q["camp"][placee], q["case"][placee]), q["manche"][placee]
    nn, gg = (compter(sienne[placee], ou, cle, tailles=(C, 6, 20), poids=w) for w in (None, gagne[placee]))
    with np.errstate(divide="ignore", invalid="ignore"):
        e = gg / nn - gg.sum(2, keepdims=True) / nn.sum(2, keepdims=True)
    effet = np.where(nn.sum(1) >= 200, np.nansum(np.nan_to_num(e) * nn, 1) / np.maximum(nn.sum(1), 1), np.nan)
    return [{"nom": nom, "plateau": plateau, "n": int(n[i]), "manches": r(longueur[i], 2), "duree": r(duree[i], 1), "premier_change": r(change[i], 3),
             "cases": r(places[i] / max(1, places[i].sum()), 4), "cases_effet": r(effet[i], 3),
             "unites": [r(None if u["cartes"][i] is None else u["cartes"][i] - (u["victoires"] or 0.5), 3) for u in unites]}
            for i, (nom, plateau) in enumerate(CARTES.items())]


def fiches_gears(t, cotes, resume, unites):
    _, _, vg, ng, _, _, deck_, _ = resume
    q = t["poses"]
    gagne, _ = combats(t)
    porte = q["gear"] > 0
    manche = compter(q["gear"][porte], q["manche"][porte], tailles=(G, 6))
    fin = porte & (q["manche"] == t["parties"]["manches"][q["partie"]])
    qui = compter(q["gear"][fin], q["unite"][fin], tailles=(G, U))
    ligne = compter(q["gear"][porte], tailles=(G,), poids=q["case"][porte] // 5 + 1.0) / np.maximum(manche.sum(1), 1)
    pose = qui.sum(1) / np.maximum(sum(cotes.g[k].sum(0) for k in (0, 1)), 1)
    gear, total = q["gear"], manche.sum(1)
    combats_v = part(compter(gear[porte], tailles=(G,), poids=gagne[porte]), total)
    par_manche = part(compter(gear[porte], q["manche"][porte], tailles=(G, 6), poids=gagne[porte]), manche)[:, 1:]
    places = compter(gear[porte], q["case"][porte], tailles=(G, 20))
    # La case, comparée aux autres cases du même Gear, à la même manche.
    nn, gg = (compter(gear[porte], q["manche"][porte], q["case"][porte], tailles=(G, 6, 20), poids=w) for w in (None, gagne[porte]))
    with np.errstate(divide="ignore", invalid="ignore"):
        e = np.nan_to_num(gg / nn - gg.sum(2, keepdims=True) / nn.sum(2, keepdims=True))
    effet_cases = np.where(nn.sum(1) >= 200, (e * nn).sum(1) / np.maximum(nn.sum(1), 1), np.nan)
    # Selon la carte, puis contre chaque unité, avec et contre chaque autre Gear. Les decks sont tirés au hasard.
    seul = [cotes.g[k] * (1 - cotes.g[1 - k]) for k in (0, 1)]
    carte_n = sum(np.stack([s[cotes.carte == i].sum(0) for i in range(C)], 1) for s in seul)
    carte_v = part(sum(np.stack([(s * cotes.v[k][:, None])[cotes.carte == i].sum(0) for i in range(C)], 1) for k, s in enumerate(seul)), carte_n, 100)
    simple, combien = cotes.croiser(cotes.g, cotes.g)
    brut = part(np.diag(simple), np.diag(combien))
    simple_d, combien_d = cotes.croiser(cotes.d, cotes.d)
    brut_d = part(np.diag(simple_d), np.diag(combien_d))
    def ecart(paires, attendu):
        v, n = paires
        return part(v, n, 200) - attendu
    contre = ecart(cotes.croiser(cotes.g, cotes.d, True), brut[:, None] - brut_d[None] + 0.5)
    duos = ecart((simple, combien), brut[:, None] + brut[None] - 0.5)
    duels = ecart(cotes.croiser(cotes.g, cotes.g, True), brut[:, None] - brut[None] + 0.5)
    return [{"cle": GEARS[g], "victoires": r(vg[g]), "marge": r(marge(vg[g], ng[g])), "n": int(ng[g]), "posee": r(pose[g], 3), "ligne": r(ligne[g], 2),
             "manches": r(manche[g, 1:] / max(1, manche[g].sum()), 3),
             "usage": r(total[g] / total.sum()), "combat_ecart": r(combats_v[g] - 0.5), "combats": int(total[g]), "gagne_par_manche": r(par_manche[g]),
             "cases": r(places[g] / max(1, places[g].sum())), "cases_effet": r(effet_cases[g], 3), "cartes": r(carte_v[g]), "cartes_n": carte_n[g].astype(int).tolist(),
             "contre": r(contre[g], 3), "duos": r(duos[g, 1:], 3), "duels": r(duels[g, 1:], 3),
             "vivante": r(q["vivante"][q["gear"] == g].mean(), 3), "inflige": r(q["inflige"][q["gear"] == g].mean(), 2), "recu": r(q["recu"][q["gear"] == g].mean(), 2), "porteurs": r(qui[g] / max(1, qui[g].sum()), 4),
             "effets": [u["gears_effet"][g] for u in unites], "avec": r(deck_[2][:, g], 3)} for g in range(1, G)]


def pensees(t):
    """Ce qui se passe dans sa tête : confiance, hésitations, raisons, erreurs."""
    m, k, x, p = t["manches"], t["coups"], t["raisons"], t["parties"]
    note = np.select([p["gagnant"][m["partie"]] == 1, p["gagnant"][m["partie"]] == 2], [1.0, 0.0], 0.5)
    chance = np.concatenate([m["camps"]["chance"][:, 0], m["camps"]["chance"][:, 1]])
    issue = np.concatenate([note, 1 - note])
    tranche = np.minimum((chance * 20).astype(int), 19)
    nb = compter(tranche, tailles=(20,))
    sortie = {"confiance": [{"dit": r(compter(tranche, tailles=(20,), poids=chance.astype(float))[i] / max(1, nb[i])), "vrai": r(part(np.bincount(tranche, issue, 20)[i], nb[i])), "n": int(nb[i])} for i in range(20)],
              "erreur": r(np.mean((chance - issue) ** 2)), "sans_savoir": r(np.var(issue))}
    # Selon les cœurs des deux joueurs : les vraies chances de gagner le match.
    a, b = m["camps"]["coeurs"][:, 0], m["camps"]["coeurs"][:, 1]
    n = compter(a, b, tailles=(4, 4)) + compter(b, a, tailles=(4, 4))
    g = compter(a, b, tailles=(4, 4), poids=note) + compter(b, a, tailles=(4, 4), poids=1 - note)
    sortie["coeurs"] = r(part(g, n)[1:, 1:], 3)
    # Les combats qu'une seule unité, posée ailleurs, aurait fait gagner.
    essais = m["camps"]["essais"] > 0
    perdu = np.stack([(m["gagnant"] == 1), (m["gagnant"] == 0)], 1) & essais
    sauve = perdu & (m["camps"]["reussis"] > 0)
    sortie["erreurs"] = {"combats_perdus": int(perdu.sum()), "sauvables": r(sauve.sum() / max(1, perdu.sum()), 3),
                         "par_manche": [r(sauve[m["manche"] == i].sum() / max(1, perdu[m["manche"] == i].sum()), 3) for i in range(1, 6)],
                         "solidite": r(np.mean((m["camps"]["reussis"] / np.maximum(m["camps"]["essais"], 1))[np.stack([(m["gagnant"] == 0), (m["gagnant"] == 1)], 1) & essais]), 3)}
    if len(k):
        genres = compter(k["manche"], k["genre"], tailles=(6, 7))[1:]
        tours = np.array([len(np.unique(cles(t, "coups")[k["manche"] == i])) for i in range(1, 6)])
        sortie["genres"] = r(genres / np.maximum(tours[:, None], 1), 3)
        doute = compter(k["manche"], k["genre"], tailles=(6, 7), poids=k["entropie"].astype(float))[1:]
        sortie["hesitation"] = r(part(doute, genres), 2)
        sortie["hesitation_unite"] = r(part(np.bincount(k["unite"][k["genre"] == 2], k["entropie"][k["genre"] == 2], U), np.bincount(k["unite"][k["genre"] == 2], minlength=U)), 2)
        sortie["coups"] = len(k)
    if len(x):
        c = k[:len(x)]                                      # même ordre que les raisons
        for cle, champ in (("envie", "envie"), ("espoir", "espoir")):
            v = np.nan_to_num(x[champ])
            ok = np.isfinite(x[champ])
            pose = c["genre"] == 2
            matrice, combien = np.zeros((U, U)), np.zeros((U, U))
            soi, soi_n = np.zeros((2, U)), np.zeros((2, U))
            for e in range(12):
                camp, vue = e // 6, ok[:, e]
                if champ == "envie":                        # quel ennemi (ou allié) lui donne envie de poser quelle unité
                    if camp == 1:
                        np.add.at(matrice, (c["unite"][pose & vue], x["noms"][pose & vue, e]), v[pose & vue, e] / np.maximum(c["part"][pose & vue], 0.02))
                        np.add.at(combien, (c["unite"][pose & vue], x["noms"][pose & vue, e]), 1)
                np.add.at(soi[camp], x["noms"][vue, e], v[vue, e])
                np.add.at(soi_n[camp], x["noms"][vue, e], 1)
            sortie[f"{cle}_allies"], sortie[f"{cle}_ennemis"] = r(part(soi[0], soi_n[0]), 4), r(part(soi[1], soi_n[1]), 4)
            if champ == "envie":
                sortie["contre_qui"] = r(part(matrice, combien, 40), 3)
            # Le poids de chaque sorte d'élément, par genre de décision : la taille moyenne de l'effet.
            groupes = [range(0, 6), range(6, 12), [12], [13], [14], [15]]
            sortie[f"poids_{cle}"] = r([[np.abs(v[c["genre"] == g][:, list(groupe)]).sum(1).mean() if (c["genre"] == g).sum() > 30 else np.nan for groupe in groupes] for g in range(7)], 4)
        sortie["raisons"] = len(x)
    return sortie


def economie(t):
    """L'énergie, les relances, la taille des équipes, et ce qui rapporte : poser ou améliorer ?"""
    m, q = t["manches"], t["poses"]
    cle, inv = np.unique(cles(t), return_inverse=True)
    couts = np.array([donnees.monde.COUTS[nom] for nom in UNITES])
    nb, forces = np.bincount(inv), np.bincount(inv, np.bitwise_count(q["tiers"])).astype(int)
    manche, camp = cle % 16 // 2, cle % 2
    ou = np.searchsorted(m["partie"].astype(np.int64) * 8 + m["manche"], cle // 16 * 8 + manche)
    gagne = (m["gagnant"][ou] == camp).astype(float)
    garde, relances = m["camps"]["energie"][ou, camp], m["camps"]["relances"][ou, camp]
    depense = np.bincount(inv, couts[q["unite"]] * (1.0 + np.bitwise_count(q["tiers"])))
    par_manche = []
    for i in range(1, 6):
        ici = manche == i
        n = max(1, ici.sum())
        par_manche.append({"manche": i, "n": int(ici.sum()), "unites": r(nb[ici].sum() / n, 2), "ameliorations": r(forces[ici].sum() / n, 2), "energie_gardee": r(garde[ici].sum() / n, 2),
                           "relances_gardees": r(relances[ici].sum() / n, 2), "energie_posee": r(depense[ici].sum() / n, 2),
                           "duree": r(m["duree"][m["manche"] == i].mean() / 1000 if (m["manche"] == i).any() else np.nan, 1),
                           "premier": r(np.mean(m["gagnant"][m["manche"] == i] == m["premier"][m["manche"] == i]) if (m["manche"] == i).any() else np.nan, 3),
                           "premier_change": r(np.mean(m["gagnant"][m["manche"] == i] != m["gagnant_autre"][m["manche"] == i]) if (m["manche"] == i).any() else np.nan, 3)})
    n = compter(manche, np.minimum(nb, 6), np.minimum(forces, 12), tailles=(6, 7, 13))
    g = compter(manche, np.minimum(nb, 6), np.minimum(forces, 12), tailles=(6, 7, 13), poids=gagne)
    roles = list(etiquettes.ROLES)
    role = np.array([roles.index(etiquettes.fiche(nom)["role"]) for nom in UNITES])
    composition = {}
    for j, nom in enumerate(roles):
        combien = np.minimum(np.bincount(inv, role[q["unite"]] == j), 3).astype(int)
        tard = manche >= 2
        composition[nom] = {"n": compter(combien[tard], tailles=(4,)).tolist(), "victoires": r(part(compter(combien[tard], tailles=(4,), poids=gagne[tard]), compter(combien[tard], tailles=(4,)), 200), 3)}
    return {"manches": par_manche, "taille": r(part(g, n, 100)[1:], 3), "taille_n": n[1:].tolist(), "roles": composition}


def resume_version(t):
    """Une version en quelques nombres, pour suivre ses goûts au fil de l'entraînement."""
    cotes, q = Cotes(t), t["poses"]
    v, _ = valeur(cotes, cotes.d)
    total = np.maximum(compter(q["unite"], tailles=(U,)), 1)
    fin = q["manche"] == t["parties"]["manches"][q["partie"]]
    dans_deck = sum(cotes.d[k].sum(0) for k in (0, 1))
    placee = q["neuve"] == 1
    k = t["coups"]
    return {"victoires": r(v, 3), "presence": r(compter(q["unite"][fin], tailles=(U,)) / dans_deck, 3), "equipee": r(compter(q["unite"], tailles=(U,), poids=(q["gear"] > 0) * 1.0) / total, 3),
            "ligne": r(compter(q["unite"][placee], tailles=(U,), poids=q["case"][placee] // 5 + 1.0) / np.maximum(compter(q["unite"][placee], tailles=(U,)), 1), 2),
            "gears": r(valeur(cotes, cotes.g)[0][1:], 3), "duree": r(t["manches"]["duree"].mean() / 1000, 2), "manches": r(t["parties"]["manches"].mean(), 2),
            "hesitation": r(k["entropie"].mean() if len(k) else np.nan, 3), "relances": r((k["genre"] == 1).sum() / max(1, 2 * len(np.unique(k["partie"]))), 2),
            "confiance": r(1 - pensees({**t, "coups": k[:0], "raisons": t["raisons"][:0]})["erreur"] / 0.25, 3)}


def etat_initial(partie, cartes):
    """Les deux unités de départ, sur les cases du jeu (voir Partie::nouvelle)."""
    fond = [17, 16, 18, 15, 19, 12, 11, 13, 10, 14, 7, 6, 8, 5, 9, 2, 1, 3, 0, 4]
    plateau, equipes = "".join(cartes[partie["carte"]]), []
    for camp in (0, 1):
        libres = [c for c in fond if plateau[20 + c if camp == 0 else 19 - c] in ".P"]
        equipes.append({int(partie["camps"]["deck"][camp][i]): [int(partie["camps"]["deck"][camp][i]), libres[i], 0, 0, 1, 1] for i in (0, 1)})
    return equipes


def ecrire(nom, objet):
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / nom).write_text(json.dumps(objet, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8", newline="\n")


def parties_detaillees(t, nombre=300):
    """Des matchs à revoir coup par coup, avec ses pensées. Rejoue chaque décision et vérifie qu'on retombe sur les équipes du combat."""
    x, k, m, q, liste = t["raisons"], t["coups"], t["manches"], t["poses"], []
    cartes = list(CARTES.values())
    if not len(x):
        return []
    bornes = {nom: np.searchsorted(tab["partie"], np.arange(int(x["partie"].max()) + 2)) for nom, tab in (("coups", k), ("manches", m), ("poses", q))}
    for ancien in SITE.glob("match-*.json"):                 # fabriqués par ce programme
        ancien.unlink()
    for n in range(min(nombre, int(x["partie"].max()) + 1)):
        p = t["parties"][n]
        equipes, coups, combats_, suspens = etat_initial(p, cartes), [], [], 0
        ks, ms, qs, debut = k[slice(*bornes["coups"][n:n + 2])], m[slice(*bornes["manches"][n:n + 2])], q[slice(*bornes["poses"][n:n + 2])], bornes["coups"][n]
        for i, c in enumerate(ks):
            e, camp = x[debut + i], int(c["camp"])
            equipe = equipes[camp]
            # Il essaie souvent plusieurs places dans le même tour : on ne garde que la dernière de chaque unité.
            suite = [b for b in itertools.takewhile(lambda b: b["manche"] == c["manche"] and b["camp"] == c["camp"], ks[i + 1:]) if b["genre"] == 5]
            if c["genre"] == 5 and any(b["unite"] == c["unite"] for b in suite):
                equipe[int(c["unite"])][1] = int(c["quoi"])
                continue
            raisons = [[int(j), int(e["noms"][j]) if j < 12 else -1, r(e["envie"][j], 3), r(e["espoir"][j], 3)] for j in range(16) if np.isfinite(e["envie"][j])]
            raisons = sorted(raisons, key=lambda a: -abs(a[2]) - abs(a[3]))[:6]
            coups.append([int(c["manche"]), camp, int(c["genre"]), int(c["unite"]), int(c["quoi"]), int(c["energie"]), int(c["relances"]), c["main"].tolist(), r(c["chance"], 3),
                          r(c["part"], 3), r(c["entropie"], 2), [[*map(int, a), r(w, 3)] for a, w in zip(c["autres"].tolist(), c["autres_parts"]) if a[0] != 255], raisons,
                          [v for a in equipe.values() for v in a[:4]]])
            u, v = int(c["unite"]), int(c["quoi"])
            if c["genre"] == 2:
                equipe[u] = [u, v, 0, 0, 1, 0]
            elif c["genre"] == 5:
                equipe[u][1] = v
            elif c["genre"] == 3:
                equipe[u][2] |= 1 << (v - 1)
            elif c["genre"] == 4:
                equipe[u][3] = v
            if c["genre"] == 0 and camp == 1:                # les deux sont prêts : le combat
                z = ms[len(combats_)]
                lu = [[[int(a[f]) for f in ("unite", "case", "tiers", "gear", "neuve", "vivante", "inflige", "recu", "soigne", "eliminations", "pv", "pv_max")] for a in qs[(qs["manche"] == z["manche"]) & (qs["camp"] == j)]] for j in (0, 1)]
                for j in (0, 1):
                    assert sorted(a[:4] for a in lu[j]) == sorted(a[:4] for a in equipes[j].values()), f"match {n} : les coups ne mènent pas aux équipes du combat"
                    for a in equipes[j].values():
                        a[4] = 0
                combats_.append({"gagnant": int(z["gagnant"]), "premier": int(z["premier"]), "autre": int(z["gagnant_autre"]), "duree": int(z["duree"]), "equipes": lu,
                                 "camps": [[int(z["camps"][f][j]) for f in ("coeurs", "energie", "relances", "essais", "reussis", "ailleurs_unite", "ailleurs_case")] + [r(z["camps"]["chance"][j], 3)] for j in (0, 1)]})
        assert len(combats_) == p["manches"]
        chances = [c["camps"][0][7] for c in combats_]
        suspens = float(np.ptp(chances)) if chances else 0
        surprise = max(abs((1 if c["gagnant"] == 0 else 0) - c["camps"][0][7]) for c in combats_)
        ecrire(f"match-{n}.json", {"carte": int(p["carte"]), "gagnant": int(p["gagnant"]), "decks": p["camps"]["deck"].tolist(), "gears": p["camps"]["gears"].tolist(), "depart": [list(a.values()) for a in etat_initial(p, cartes)], "coups": coups, "manches": combats_})
        liste.append([n, int(p["carte"]), int(p["gagnant"]), int(p["manches"]), *[[a[0] for a in combats_[-1]["equipes"][j]] for j in (0, 1)], len(coups), r(suspens, 2), r(surprise, 2),
                      "".join("01="[c["gagnant"]] if c["gagnant"] >= 0 else "=" for c in combats_)])
    return liste


def departs(t):
    """Les deux unités de départ : ce qu'elles donnent à la manche 1 et au match, et ce que ça change de commencer avec.

    Les decks sont tirés au hasard, et leurs deux premières unités aussi : on peut donc comparer directement."""
    p, m = t["parties"], t["manches"]
    premiere = m[m["manche"] == 1]
    manche1 = np.full(len(p), -1)
    manche1[np.searchsorted(p["partie"], premiere["partie"])] = premiere["gagnant"]
    decks = np.concatenate([p["camps"]["deck"][:, c] for c in (0, 1)]).astype(int)
    # 1 = gagné, 0 = perdu, 0,5 = égalité. Attention : le gagnant d'un match est noté 1 ou 2 (0 = égalité), celui d'une manche 0 ou 1.
    bilan = lambda g: np.concatenate([np.where(g < 0, 0.5, g == c) for c in (0, 1)])
    gagne = {"manche1": bilan(manche1), "match": bilan(p["gagnant"].astype(int) - 1)}
    a, b = np.sort(decks[:, :2], 1).T
    n = compter(a, b, tailles=(U, U))
    couts = [donnees.monde.COUTS[nom] for nom in UNITES]
    seules = [{"n": int((n[u] + n[:, u]).sum())} for u in range(U)]
    paires = [{"unites": [i, j], "cout": couts[i] + couts[j], "n": int(n[i, j])} for i, j in itertools.combinations(range(U), 2) if n[i, j] >= 300]
    for cle, g in gagne.items():
        depart = sum(np.bincount(decks[:, k], g, U) for k in (0, 1)) / np.maximum(1, sum(np.bincount(decks[:, k], minlength=U) for k in (0, 1)))
        reserve = sum(np.bincount(decks[:, k], g, U) for k in range(2, 6)) / np.maximum(1, sum(np.bincount(decks[:, k], minlength=U) for k in range(2, 6)))
        for u in range(U):
            seules[u][cle] = r(depart[u])
            seules[u][cle + "_ecart"] = r(depart[u] - reserve[u])
        # Environ 1 500 départs par paire : les extrêmes doivent un peu à la chance. On ramène chacune vers ce que ses
        # deux unités laissaient attendre.
        brut = compter(a, b, tailles=(U, U), poids=g) / np.maximum(n, 1)
        ici = np.array([x["unites"] for x in paires])
        vu, attendu = brut[ici[:, 0], ici[:, 1]], depart[ici[:, 0]] + depart[ici[:, 1]] - g.mean()
        bruit = 0.25 / n[ici[:, 0], ici[:, 1]]
        vrai = max((vu - attendu).var() - bruit.mean(), 1e-7)
        for x, v in zip(paires, attendu + (vu - attendu) * vrai / (vrai + bruit)):
            x[cle] = r(v)
    return {"unites": seules, "paires": paires}


def laboratoire(t, nombre=30000):
    """Des matchs entiers, très compacts, pour que le navigateur calcule lui-même (voir static/labo.js)."""
    p = t["parties"][:nombre]
    n = len(p)
    m, q = t["manches"][t["manches"]["partie"] < n], t["poses"][t["poses"]["partie"] < n]
    parties = np.concatenate([p["carte"][:, None], p["gagnant"][:, None], p["manches"][:, None], p["camps"]["deck"][:, 0], p["camps"]["gears"][:, 0], p["camps"]["deck"][:, 1], p["camps"]["gears"][:, 1]], 1).astype(np.uint8)
    combien = compter(np.searchsorted(m["partie"].astype(np.int64) * 8 + m["manche"], q["partie"].astype(np.int64) * 8 + q["manche"]), q["camp"], tailles=(len(m), 2))
    manches = np.stack([m["premier"] | (m["gagnant"] + 1) << 1, np.minimum(m["duree"] // 250, 255), combien[:, 0], combien[:, 1]], 1).astype(np.uint8)
    poses = np.stack([q["unite"], q["case"] | q["neuve"] << 5 | q["offerte"] << 6 | q["vivante"] << 7, q["tiers"] | q["gear"] << 3,
                      np.minimum(q["inflige"], 255), np.minimum(q["recu"], 255), np.minimum(q["eliminations"], 255)], 1).astype(np.uint8)
    # Rangées colonne par colonne : elles se compressent beaucoup mieux.
    octets = np.array([n, len(m), len(q)], "<u4").tobytes() + parties.T.tobytes() + manches.T.tobytes() + poses.T.tobytes()
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "labo.bin.gz").write_bytes(gzip.compress(octets, 9, mtime=0))
    return n


def fabriquer(t, infos, evolution):
    """Tous les fichiers du site."""
    cotes = Cotes(t)
    resume = deck(cotes)
    unites = fiches_unites(t, cotes, resume)
    p, m = t["parties"], t["manches"]
    tete = pensees(t)
    duos = [{"unites": [a, b], "victoires": unites[a]["duos_v"][b], "bonus": unites[a]["duos"][b], "n": unites[a]["duos_n"][b]} for a, b in itertools.combinations(range(U), 2)]
    trios = sorted(resume[7], key=lambda x: -(x["bonus"] or 0))
    general = {**infos, "matchs": len(p), "manches": len(m), "poses": len(t["poses"]), "coups": len(t["coups"]), "raisons": len(t["raisons"]),
               "longueur": r(np.bincount(p["manches"], minlength=6)[1:] / max(1, len(p)), 3), "duree": r(m["duree"].mean() / 1000, 2),
               "premier": r(np.mean(m["gagnant"] == m["premier"]), 4), "premier_change": r(np.mean(m["gagnant"] != m["gagnant_autre"]), 4), "egalites": r(np.mean(p["gagnant"] == 0), 4),
               "noms": UNITES, "gears": GEARS[1:], "cartes": list(CARTES), "roles": list(etiquettes.ROLES), "capacites": {a: b[1] for a, b in etiquettes.CAPACITES.items()}}
    general["parties"] = parties_detaillees(t)
    general["labo"] = laboratoire(t)
    ecrire("general.json", general)
    ecrire("unites.json", unites)
    ecrire("gears.json", fiches_gears(t, cotes, resume, unites))
    ecrire("cartes.json", fiches_cartes(t, cotes, unites))
    ecrire("combos.json", {"duos": duos, "trios": trios[:60] + trios[-20:], "trios_total": len(trios)})
    ecrire("departs.json", departs(t))
    ecrire("pensees.json", {**tete, "economie": economie(t)})
    ecrire("evolution.json", evolution)
    ecrire("pourquoi.json", pourquoi.pour_le_site(t, r))
    ecrire("decks.json", modele.pour_le_site(t["parties"], [list(etiquettes.ROLES).index(u["role"]) for u in unites]))
