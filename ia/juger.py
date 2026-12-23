"""Entraîne le « juge » d'une version : il estime les chances de gagner juste après un combat.

    python juger.py 25 5        le juge de la version 25, pendant 5 minutes

La réflexion (moteur/src/recherche.rs) s'en sert pour savoir ce que vaut un plan après le combat :
gagner la manche ne suffit pas, il faut aussi garder une bonne équipe, de l'énergie et des relances.
"""

import ctypes
import random
import sys
import time

import numpy as np
import torch

import apprendre
import moteur
import monde
import vue

MATCHS = 8192


def main(numero, minutes):
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    reseau = apprendre.Reseau(256).to(carte)
    reseau.charger(apprendre.DOSSIER / "versions" / f"version-{numero:04d}.npz")
    poids = apprendre.a_plat(reseau.tableaux())
    juge = reseau.note                              # on part de ce qu'il estime déjà
    optimiseur = torch.optim.Adam(juge.parameters(), lr=1e-3)
    regles = np.array(moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK), np.float64)
    lecons = np.zeros(MATCHS * 10, apprendre.FORMAT)

    def ptr(t):
        return t.ctypes.data_as(ctypes.c_void_p)

    def nouvelles(graine):
        n = moteur._lib.generer_apres(ptr(regles), len(regles), ptr(poids), len(poids), MATCHS, ctypes.c_int64(graine),
                                      apprendre.FILS, ptr(lecons), len(lecons), 0)
        l = lecons[:n]
        def envoyer(champ):
            return torch.from_numpy(l[champ].copy()).to(carte)
        return torch.cat([envoyer("nombres"), apprendre.bits(envoyer("plateau"), 300).float()], 1), envoyer("resultat")

    x0, y0 = nouvelles(1)                           # jamais appris : pour mesurer honnêtement
    def erreur():
        with torch.no_grad():
            return float((juge(x0)[:, 0] - y0).square().mean())
    debut, tour, suivant = time.time(), 0, 0
    print(f"version {numero} | erreur au départ {erreur():.4f} | sans rien savoir {float(y0.var()):.4f}", flush=True)
    while time.time() - debut < minutes * 60:
        part = (time.time() - debut) / (minutes * 60)
        for g in optimiseur.param_groups:
            g["lr"] = 1e-3 * (1 - part) + 2e-5
        x, y = nouvelles(random.getrandbits(60))
        for _ in range(2):
            for i in torch.randperm(len(x), device=carte).split(4096):
                perte = (juge(x[i])[:, 0] - y[i]).square().mean()
                optimiseur.zero_grad(set_to_none=True)
                perte.backward()
                optimiseur.step()
        tour += 1
        if time.time() - debut > suivant:
            suivant += 30
            print(f"{tour * MATCHS} matchs | erreur {erreur():.4f}", flush=True)
    tableaux = reseau.tableaux()[6:]
    np.savez(apprendre.DOSSIER / "versions" / f"juge-{numero:04d}.npz", **dict(zip(apprendre.CLES[6:], tableaux)))
    print(f"fini : {tour * MATCHS} matchs | erreur {erreur():.4f}")


if __name__ == "__main__":
    main(int(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 5)
