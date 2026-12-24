"""Écrit moteur/src/departs.rs : ce que vaut chaque unité quand on commence avec, pour que Kregg choisisse ses deux unités de départ.

On regarde les matchs réfléchis des nuits (resultats/reflexion) : qui commence avec quoi, et qui gagne. À relancer après une
nouvelle nuit, puis refabriquer le moteur. Les matchs à l'instinct ne servent pas : personne n'y punit un Haymaker au départ.
"""

import itertools

import numpy as np

import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur
import tous
from meta import BASE, nombres

DOSSIER = BASE / "ia" / "resultats" / "reflexion"
PAIRES = {p: i for i, p in enumerate(itertools.combinations(range(24), 2))}
# Plus c'est grand, plus une note reste proche de 0 quand il y a peu de matchs.
PRUDENCE_UNITE, PRUDENCE_PAIRE = 30, 150


def lire():
    """Une ligne par joueur et par match : ce qu'il voyait après la manche 1 (son deck, le départ d'en face), et son résultat (-1 à 1)."""
    lignes = []
    for f in sorted([*DOSSIER.glob("lecons-*.bin"), *DOSSIER.glob("rapides-*.bin")]):
        if f.stat().st_size % tous.FORMAT.itemsize == 0:
            l = np.fromfile(f, tous.FORMAT)
            lignes.append(l[l["commun"][:, 1] == 1])         # la manche 2 : une seule fois par match
    lignes = np.concatenate(lignes)
    return lignes["unites"][:, :, 0].astype(int), lignes["resultat"].astype(float)


def notes(noms, resultats):
    """Sépare ce qui vient du deck et ce qui vient du départ. Rend, en points de % de matchs gagnés, (par unité, par paire)."""
    ici = np.arange(len(noms))
    x = np.zeros((len(noms), 72 + len(PAIRES)), np.float32)
    for i in range(6):
        x[ici, noms[:, i]] = 1                               # les 6 unités du deck
    for i in (0, 1):
        x[ici, 24 + noms[:, i]] = 1                          # ses 2 unités de départ
        x[ici, 48 + noms[:, 6 + i]] = 1                      # celles d'en face
    x[ici, 72 + np.array([PAIRES[min(a, b), max(a, b)] for a, b in noms[:, :2]])] = 1
    prudence = np.diag([PRUDENCE_UNITE] * 72 + [PRUDENCE_PAIRE] * len(PAIRES)).astype(float)
    poids = np.linalg.solve(x.T @ x + prudence, x.T @ (resultats - resultats.mean())) * 50
    paires = np.zeros((24, 24))
    for (a, b), i in PAIRES.items():
        paires[a, b] = paires[b, a] = poids[72 + i]
    return poids[24:48], paires


if __name__ == "__main__":
    noms, resultats = lire()
    seules, paires = notes(noms, resultats)
    tableau = "[\n" + "".join(f"    {nombres(l)},\n" for l in paires) + "]"
    (BASE / "moteur" / "src" / "departs.rs").write_text(f"""//! Fabriqué par ia/departs.py : ne pas modifier à la main. D'après {len(noms) // 2} matchs réfléchis.

/// Ce que vaut chaque unité au départ, en points de % de matchs gagnés, puis ce que chaque paire vaut en plus.
pub const SEULES: [f32; 24] = {nombres(seules)};
pub const PAIRES: [[f32; 24]; 24] = {tableau};
""", encoding="utf-8", newline="\n")
    print(len(noms) // 2, "matchs :", ", ".join(f"{moteur.NOMS[n]} {seules[n]:+.1f}" for n in np.argsort(-seules)))
