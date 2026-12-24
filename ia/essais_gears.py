"""Essaie chacun des 11 Gears sur chacune des 24 unités : ia/resultats/essais-gears.npz, puis les pages du site.

    python essais_gears.py                 100 000 situations par unité (chacune rejouée 12 fois)
    python essais_gears.py --par-unite 5000  moins de situations
    python essais_gears.py site            seulement les fichiers du site, sans rejouer

Kregg donne ses Gears toujours aux mêmes unités : 124 des 264 combos étaient presque jamais joués. Ici, on reprend de vrais
combats de sa base (donnees.py), et on ne change qu'une chose : le Gear d'une unité. Même carte, mêmes places, mêmes unités :
l'écart vient donc du Gear. Il ne dit que ce qui change dans ce combat, pas dans la suite du match.
"""

import argparse
import os
import subprocess

import numpy as np

import donnees
import moteur
from donnees import CARTES, DOSSIER, GEARS, UNITES

RESULTAT = DOSSIER / "essais-gears.npz"
PROGRAMME = moteur.FICHIER.parent / "essais.exe"
GENERAL = ["n", "sans", "ecart", "carre", "sauves", "gaches", "inflige", "recu", "soigne", "eliminations", "vivante", "duree"]
GROUPES = {"manche": 6, "tiers": 8, "ligne": 4, "carte": 23, "ennemi": 24, "allie": 24, "gear_adverse": 12}      # même ordre que essais.rs

CAS_MINIMUM = 300                     # en dessous, un détail n'est pas montré


def combats():
    """Tous les combats de la base, au format de essais.rs, et pour chaque unité posée : (combat, sa place, son nom)."""
    t = np.load(donnees.TABLEAUX)
    m, q = t["manches"], t["poses"]
    cle = lambda l: l["partie"].astype(np.int64) * 8 + l["manche"]
    combat = np.searchsorted(cle(m), cle(q))
    place = np.arange(len(q)) - np.searchsorted(combat, combat)                 # 0, 1, 2... dans son combat
    octets = np.zeros((len(m), 76), np.uint8)
    octets[:, 0], octets[:, 1], octets[:, 2] = t["parties"]["carte"][m["partie"]], m["premier"], m["manche"]
    octets[:, 3] = np.bincount(combat, minlength=len(m))
    x, y, haut = q["case"] % 5, q["case"] // 5, q["camp"] == 1
    pions = np.stack([q["unite"], q["camp"], np.where(haut, 4 - x, x), np.where(haut, 3 - y, 4 + y), q["tiers"] << 1, q["gear"]], 1)
    for i in range(6):
        octets[combat, 4 + 6 * place + i] = pions[:, i]
    # Un deck n'a que 2 Gears : si ses coéquipières en portent déjà 2, elle ne peut pas en recevoir un troisième.
    portes = np.zeros((len(m), 2), int)
    np.add.at(portes, (combat, q["camp"]), q["gear"] > 0)
    possible = portes[combat, q["camp"]] - (q["gear"] > 0) <= 1
    return octets, combat[possible], place[possible], q["unite"][possible], m


def lancer(par_unite, secondes, graine=1):
    octets, combat, place, unite, _ = combats()
    h = np.random.default_rng(graine)
    choix = np.concatenate([h.choice(ici, min(par_unite, len(ici)), replace=False) for u in range(24) for ici in [np.flatnonzero(unite == u)]])
    h.shuffle(choix)
    essais = np.zeros(len(choix), [("combat", "<u4"), ("place", "u1")])
    essais["combat"], essais["place"] = combat[choix], place[choix]
    fichiers = [DOSSIER / f"essais-{nom}.tmp" for nom in ("regles", "combats", "liste", "totaux")]
    donnees.tous.regles().astype("<f8").tofile(fichiers[0])      # f4 arrondirait les vitesses : quelques combats changeraient
    octets.tofile(fichiers[1])
    essais.tofile(fichiers[2])
    r = subprocess.run([str(PROGRAMME), *map(str, fichiers), os.environ.get("FILS", "10"), str(secondes)], capture_output=True, text=True, check=True,
                       creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    faits, duree = r.stdout.split()
    totaux = np.fromfile(fichiers[3], "<f8").reshape(24, 12, -1)
    for f in fichiers:
        f.unlink()
    print(f"{int(faits)} situations sur {len(essais)}, {totaux[:, :, 0].sum():.0f} essais de Gears en {float(duree):.0f} s", flush=True)
    return totaux


def ranger(totaux):
    """Les totaux par nom : general[nom][unité, Gear], groupes[nom][unité, Gear, choix, (essais, écart, carré)]."""
    general = {nom: totaux[:, :, i] for i, nom in enumerate(GENERAL)}
    groupes, ici = {}, len(GENERAL)
    for nom, n in GROUPES.items():
        groupes[nom] = totaux[:, :, ici:ici + 3 * n].reshape(24, 12, n, 3)
        ici += 3 * n
    return general, groupes


def ecart(n, somme, carre):
    """L'écart moyen de combats gagnés, et sa marge à 95 %."""
    n = np.maximum(n, 1)
    moyenne = somme / n
    return moyenne, 1.96 * np.sqrt(np.maximum(carre / n - moyenne ** 2, 0) / n)


def pour_le_site(totaux):
    """essais-gears.json : l'effet de chaque Gear sur chaque unité. essais-details.json : le même, selon la manche, la carte, les ennemis..."""
    from statistiques import ecrire
    general, groupes = ranger(totaux)
    effet, marge = ecart(general["n"], general["ecart"], general["carre"])
    n = np.maximum(general["n"], 1)
    fiche = lambda u, g: {"effet": round(effet[u, g], 4), "marge": round(marge[u, g], 4), "n": int(general["n"][u, g]),
                          **{nom: round(general[nom][u, g] / n[u, g], 4) for nom in ("sans", *GENERAL[4:])}}
    ecrire("essais-gears.json", {"essais": int(general["n"].sum()), "unites": [[fiche(u, g) for g in range(1, 12)] for u in range(24)]})

    def details(u, g):
        """Pour chaque choix : [effet, marge] en millièmes, ou None s'il y a trop peu de cas."""
        sortie = {}
        for nom, t in groupes.items():
            v, m = ecart(*[t[u, g, :, i] for i in range(3)])
            sortie[nom] = [[round(1000 * a), max(1, round(1000 * b))] if k >= CAS_MINIMUM else None for a, b, k in zip(v, m, t[u, g, :, 0])]
        return sortie
    ecrire("essais-details.json", [[details(u, g) for g in range(1, 12)] for u in range(24)])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("quoi", nargs="?", default="tout")
    a.add_argument("--par-unite", type=int, default=100_000)
    a.add_argument("--secondes", type=float, default=3600)
    o = a.parse_args()
    if o.quoi != "site":
        np.savez_compressed(RESULTAT, totaux=lancer(o.par_unite, o.secondes))
    totaux = np.load(RESULTAT)["totaux"]
    pour_le_site(totaux)
    general, _ = ranger(totaux)
    e, m = ecart(general["n"], general["ecart"], general["carre"])
    print("essais par combo : de", int(general["n"][:, 1:].min()), "à", int(general["n"][:, 1:].max()))
    for u in np.argsort(-e[:, 1:].max(1)):
        l = np.argsort(-e[u, 1:])
        print(f"{UNITES[u]:14}", ", ".join(f"{GEARS[g + 1]} {100 * e[u, g + 1]:+.1f}" for g in (*l[:3], *l[-2:])), f"(± {100 * m[u, 1:].max():.1f})")
