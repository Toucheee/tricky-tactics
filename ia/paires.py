"""Combien de fois Kregg met chaque Gear sur chaque unité, à l'instinct, dans des matchs au hasard.

    python paires.py [version-0143.bin] [matchs]
"""

import ctypes
import sys

import numpy as np

import tous
import vue
import moteur


def paires(poids, matchs=20000, fils=6):
    """Tableau 11 Gears x 24 unités : quand ce Gear peut aller sur cette unité (toutes deux posables), sa part de choix."""
    regles, compte, possible = tous.regles(), np.zeros((11, 24)), np.zeros((11, 24))
    lecons, notes = np.zeros(4096 * 200, tous.FORMAT), np.zeros(4096, np.float32)
    adversaires = np.zeros(4096, np.int32)
    for tour in range(max(1, matchs // 4096)):
        n = moteur._lib.generer(tous.ptr(regles), len(regles), tous.ptr(poids), len(poids), 1, tous.ptr(adversaires), 4096,
                                ctypes.c_int64(100 + tour), fils, tous.ptr(lecons), len(lecons), tous.ptr(notes))
        l = lecons[:n]
        l = l[(l["action"] >= vue.GEAR) & (l["action"] < vue.GEAR + 12)]
        place, unite = np.divmod(l["action"].astype(int) - vue.GEAR, 6)
        gears = l["commun"][:, 26:48].reshape(-1, 2, 11).argmax(2)
        gear, noms = gears[np.arange(len(l)), place], l["unites"][:, :6, 0].astype(int)
        permises = np.unpackbits(l["permises"], axis=1, bitorder="little")
        np.add.at(compte, (gear, noms[np.arange(len(l)), unite]), 1)
        for i in range(6):
            ok = permises[np.arange(len(l)), vue.GEAR + place * 6 + i] > 0
            np.add.at(possible, (gear[ok], noms[ok, i]), 1)
    return compte / np.maximum(possible, 1), possible


if __name__ == "__main__":
    fichier = tous.DOSSIER / (sys.argv[1] if len(sys.argv) > 1 else "cerveau.bin")
    parts, possible = paires(np.fromfile(fichier, "<f4"), int(sys.argv[2]) if len(sys.argv) > 2 else 20000)
    print(f"{(parts >= 0.01).sum()} paires sur {parts.size} sont jouées au moins 1 fois sur 100 quand elles sont possibles (au moins {possible.min():.0f} occasions chacune)")
    for k in np.argsort(parts.ravel())[:12]:
        g, u = divmod(k, 24)
        print(f"   {tous.GEARS[g]:18} sur {tous.UNITES[u]:14} {parts[g, u]:.2%}")
