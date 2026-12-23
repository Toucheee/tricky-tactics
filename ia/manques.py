"""Apprend au juge de Kregg ce que coûtent les améliorations pas débloquées, pour la suite du match.

    python manques.py 10          pendant 10 minutes, avec le Kregg du site

Kregg joue contre lui-même, et un des deux joueurs n'a pas toutes ses améliorations. Le juge d'aujourd'hui ne change pas : on
lui ajoute seulement une petite table, une ligne par unité et par amélioration. Quand rien ne manque, il répond donc comme avant.
Le résultat va dans resultats/tous/manques.bin : le cerveau du site, avec sa table à la fin.
À refaire après chaque nouveau cerveau mis sur le site.
"""

import ctypes
import os
import random
import sys
import threading
import queue
import time
from pathlib import Path

import numpy as np
import torch

import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur
import tous

SITE = Path(__file__).parent.parent / "static" / "ia" / "cerveau.bin"
FILS = int(os.environ.get("FILS") or 7)
MATCHS = 8192


def ouvrir(carte, fichier=SITE):
    """Le cerveau du site sans sa table, son juge et sa table (des zéros s'il n'en a pas encore)."""
    poids = np.fromfile(fichier, "<f4")
    reseau = tous.Reseau(int(poids[1]), int(poids[2]))
    ici = 3 + sum(p.numel() for p in reseau.parameters())
    juge = tous.Note(reseau.e, reseau.c).to(carte)
    with torch.no_grad():
        for p in juge.parameters():
            p.copy_(torch.from_numpy(poids[ici:ici + p.numel()].copy()).view_as(p))
            ici += p.numel()
    return poids[:ici], juge, reseau.e


def matchs(poids, graine):
    lecons, r = np.zeros(MATCHS * 6, tous.FORMAT), tous.regles()
    n = moteur._lib.generer_apres(tous.ptr(r), len(r), tous.ptr(poids), len(poids), MATCHS, ctypes.c_int64(graine), FILS, tous.ptr(lecons), len(lecons), 1)
    return lecons[:n]


def main(minutes, fichier=SITE, sortie=tous.DOSSIER / "manques.bin", dire=lambda t: print(t, flush=True)):
    """fichier : le cerveau de départ. sortie : le même, avec sa nouvelle table."""
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    poids, juge, e = ouvrir(carte, fichier)
    for p in juge.parameters():
        p.requires_grad_(False)
    table = torch.zeros(72, e, device=carte, requires_grad=True)
    # Le juge a pu apprendre avec des joueurs plus forts que l'instinct, qui joue ici : ce décalage, le même pour tous, est mis à part.
    niveau = torch.zeros(1, device=carte, requires_grad=True)
    fin, file = time.time() + minutes * 60, queue.Queue(2)

    def produire():
        while time.time() < fin:
            file.put(matchs(poids, random.getrandbits(60)))
        file.put(None)

    def envoyer(l):
        return {c: torch.from_numpy(np.ascontiguousarray(l[c])).to(carte) for c in ("unites", "commun", "carte", "resultat")}

    temoin = envoyer(np.concatenate([matchs(poids, g) for g in range(1, 7)]))         # jamais appris
    combien = sum((temoin["unites"][:, :6, 1] >> t & 1).sum(1) for t in (4, 5, 6))

    def avis(d, i, t):
        return juge(d["unites"][i], d["commun"][i], d["carte"][i], t)

    def bilan(t):
        with torch.no_grad():
            v = torch.cat([avis(temoin, i, t).clamp(-1, 1) for i in torch.arange(len(combien), device=carte).split(16384)])
        texte = f"erreur {float((v - temoin['resultat']).square().mean()):.4f} | annoncé - vrai (points de chances) :"
        for a, b in ((0, 0), (1, 4), (5, 9), (10, 14), (15, 18)):
            ici = (combien >= a) & (combien <= b)
            texte += f"  {a}-{b} manquantes {float((v - temoin['resultat'])[ici].mean()) * 50:+.1f}"
        return texte
    dire(f"{len(combien)} situations témoins | sans la table : {bilan(None)}")
    threading.Thread(target=produire, daemon=True).start()
    optimiseur, debut, reserve, tour = torch.optim.Adam([table, niveau], lr=1e-2), time.time(), [], 0
    while (l := file.get()) is not None:
        reserve = (reserve + [envoyer(l)])[-60:]                 # les derniers matchs, relus plusieurs fois
        part = min(1, (time.time() - debut) / (minutes * 60))
        for g in optimiseur.param_groups:
            g["lr"] = 1e-2 * (1 - part) + 1e-4
        for d in [reserve[-1]] + random.sample(reserve, min(3, len(reserve))):
            for i in torch.randperm(len(d["resultat"]), device=carte).split(4096):
                perte = (avis(d, i, table) + niveau - d["resultat"][i]).square().mean() + 1e-5 * table.square().sum() / 72
                optimiseur.zero_grad(set_to_none=True)
                perte.backward()
                optimiseur.step()
        tour += 1
        if tour % 10 == 0:
            print(f"{tour * MATCHS} matchs, {time.time() - debut:.0f} s | {bilan(table)}", flush=True)
    dire(f"fin, {tour * MATCHS} matchs | décalage de niveau {float(niveau.detach()) * 50:+.1f} | {bilan(table)}")
    # Une couche comme les autres pour Rust : les poids rangés par sortie, puis les biais (à zéro).
    np.concatenate([poids, table.detach().t().cpu().numpy().astype("<f4").ravel(), np.zeros(e, "<f4")]).tofile(sortie)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 10)
