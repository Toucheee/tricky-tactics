"""Entraîne Kregg avec le moteur Rust et la carte graphique, sans internet et sans Claude.

    python apprendre.py 60        s'entraîne 60 minutes, en reprenant là où il en était

On peut arrêter à tout moment avec Ctrl+C : la dernière version enregistrée est gardée.
Méthode : PPO, écrit ici en entier. À chaque leçon, Kregg joue des milliers de matchs contre
lui-même et ses anciennes versions, puis renforce les décisions qui ont mieux marché que prévu.
"""

import os
import ctypes
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch

import monde
import journal
import moteur
import vue

DOSSIER = Path(__file__).parent / "resultats"
MATCHS = 4096                   # matchs par leçon
FILS = int(os.environ.get("FILS") or 11)
PAQUET = 16384                  # décisions étudiées à la fois
PASSAGES = 3                    # combien de fois il relit chaque leçon
LECONS_PAR_VERSION = 60
ENTROPIE = (0.012, 0.004)       # l'envie d'essayer autre chose, au début puis à la fin
VITESSE = (4e-4, 1e-4)          # la taille des corrections, au début puis à la fin
FORMAT = np.dtype([("nombres", "<f4", 34), ("plateau", "u1", 38), ("permises", "u1", 25),
                   ("action", "u1"), ("avantage", "<f4"), ("resultat", "<f4")])
CLES = [f"{lettre}{genre}{i}" for lettre in "cv" for i in range(3) for genre in ("", "b")]


class Reseau(torch.nn.Module):
    """Les deux petits réseaux : choisir, et estimer ses chances."""

    def __init__(self, cache):
        super().__init__()
        def couches(sorties):
            return torch.nn.Sequential(torch.nn.Linear(vue.VUE, cache), torch.nn.Tanh(),
                                       torch.nn.Linear(cache, cache), torch.nn.Tanh(), torch.nn.Linear(cache, sorties))
        self.choix, self.note = couches(vue.ACTIONS), couches(1)

    def tableaux(self):
        """Les poids, dans l'ordre de CLES."""
        return [p.detach().cpu().numpy().astype("<f4") for p in self.parameters()]

    def charger(self, fichier):
        with np.load(fichier) as f, torch.no_grad():
            for p, cle in zip(self.parameters(), CLES):
                p.copy_(torch.from_numpy(f[cle]))


def a_plat(tableaux):
    return np.concatenate([t.ravel() for t in tableaux]).astype("<f4")


def ouvrir_plat(fichier):
    with np.load(fichier) as f:
        return a_plat([f[cle] for cle in CLES])


def bits(octets, nombre):
    """Déplie les bits sur la carte graphique."""
    puissances = torch.tensor([1, 2, 4, 8, 16, 32, 64, 128], device=octets.device, dtype=torch.uint8)
    return (octets.unsqueeze(-1) & puissances).ne(0).flatten(1)[:, :nombre]


class Matchs:
    """Appelle Rust pour jouer les matchs d'une leçon."""

    def __init__(self):
        r = moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK)
        self.regles = np.array(r, np.float64)
        self.lecons = np.zeros(MATCHS * 160, FORMAT)

    def jouer(self, cerveaux, adversaires, graine):
        poids, adversaires = np.concatenate(cerveaux), np.array(adversaires, np.int32)
        notes = np.zeros(len(adversaires), np.float32)
        def ptr(t):
            return t.ctypes.data_as(ctypes.c_void_p)
        n = moteur._lib.generer(ptr(self.regles), len(self.regles), ptr(poids), len(cerveaux[0]), len(cerveaux),
                                ptr(adversaires), len(adversaires), ctypes.c_int64(graine), FILS,
                                ptr(self.lecons), len(self.lecons), ptr(notes))
        if n <= 0:
            raise RuntimeError("le moteur n'a rien joué")
        return self.lecons[:n], notes


def etudier(reseau, optimiseur, lecons, entropie, carte):
    """Une leçon de PPO. Rend de quoi surveiller que l'apprentissage se passe bien."""
    def envoyer(champ):
        return torch.from_numpy(np.ascontiguousarray(lecons[champ])).to(carte)
    x = torch.cat([envoyer("nombres"), bits(envoyer("plateau"), 300).float()], 1)
    permises = bits(envoyer("permises"), vue.ACTIONS)
    action, avantage, resultat = envoyer("action").long(), envoyer("avantage"), envoyer("resultat")
    avantage = (avantage - avantage.mean()) / (avantage.std() + 1e-8)

    def lire(i):
        s = reseau.choix(x[i]).masked_fill(~permises[i], -1e9)
        return torch.log_softmax(s, 1)

    with torch.no_grad():
        morceaux = torch.arange(len(x), device=carte).split(65536)
        avant = torch.cat([lire(i).gather(1, action[i, None])[:, 0] for i in morceaux])
    ecarts, melanges = [], []
    for _ in range(PASSAGES):
        for i in torch.randperm(len(x), device=carte).split(PAQUET):
            if len(i) < PAQUET // 4:
                continue
            log = lire(i)
            rapport = log.gather(1, action[i, None])[:, 0] - avant[i]
            r = rapport.exp()
            gain = torch.min(r * avantage[i], r.clamp(0.8, 1.2) * avantage[i]).mean()
            melange = -(log.exp() * log.clamp(min=-50)).sum(1).mean()
            erreur = (reseau.note(x[i])[:, 0] - resultat[i]).square().mean()
            perte = -gain - entropie * melange + 0.5 * erreur
            optimiseur.zero_grad(set_to_none=True)
            perte.backward()
            torch.nn.utils.clip_grad_norm_(reseau.parameters(), 0.5)
            optimiseur.step()
            ecarts.append(((r - 1) - rapport).mean().detach())
            melanges.append(torch.stack([melange.detach(), erreur.detach()]))
        if torch.stack(ecarts[-5:]).mean() > 0.03:      # il change trop vite : on passe à la suite
            break
    m = torch.stack(melanges).mean(0)
    return float(torch.stack(ecarts).mean()), float(m[0]), float(m[1])


def main(minutes):
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x80)     # priorité haute
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    base = journal.ouvrir()
    version, matchs, avant = base.execute(
        "select coalesce(max(numero),0), coalesce(max(matchs),0), coalesce(max(minutes),0) from versions").fetchone()
    fichiers = sorted((DOSSIER / "versions").glob("version-*.npz"))
    reseau = Reseau(256).to(carte)
    if fichiers:
        reseau.charger(fichiers[-1])
    optimiseur = torch.optim.Adam(reseau.parameters(), lr=VITESSE[0], eps=1e-5)
    anciennes = [ouvrir_plat(f) for f in fichiers[-20:]]
    hasard = np.zeros_like(a_plat(reseau.tableaux()))       # un cerveau vide joue au hasard
    jeu, debut, lecon = Matchs(), time.time(), 0
    contre = []
    print(f"depart : version {version}, {carte}", flush=True)
    try:
        while time.time() - debut < minutes * 60:
            part = (time.time() - debut) / (minutes * 60)
            for g in optimiseur.param_groups:
                g["lr"] = VITESSE[0] + (VITESSE[1] - VITESSE[0]) * part
            # Un match sur deux contre lui-même, sinon contre une ancienne version (souvent récente).
            choisies = [hasard] + random.sample(anciennes[-4:], min(2, len(anciennes))) + random.sample(anciennes, min(5, len(anciennes)))
            adversaires = [0 if random.random() < 0.5 else 1 if random.random() < 0.05 else random.randint(2, len(choisies))
                           for _ in range(MATCHS)]
            lecons, notes = jeu.jouer([a_plat(reseau.tableaux())] + choisies, adversaires, random.getrandbits(60))
            t = np.array(adversaires)
            contre.append((float((notes[t > 1].mean() + 1) / 2), float((notes[t == 1].mean() + 1) / 2)))
            matchs += MATCHS
            suivi = etudier(reseau, optimiseur, lecons, ENTROPIE[0] + (ENTROPIE[1] - ENTROPIE[0]) * part, carte)
            lecon += 1
            base.execute("insert into lecons values (null,?,?,?,?)", (time.time(), matchs, *contre[-1]))
            base.commit()
            if lecon % LECONS_PAR_VERSION == 0:
                version += 1
                tableaux = reseau.tableaux()
                fichier = DOSSIER / "versions" / f"version-{version:04d}.npz"
                np.savez(fichier, **dict(zip(CLES, tableaux)))
                anciennes.append(a_plat(tableaux))
                passe = avant + (time.time() - debut) / 60
                base.execute("insert into versions values (?,?,?,?,?,null,null,null,null,?)",
                             (version, datetime.now().isoformat(" ", "seconds"), lecon, matchs, round(passe, 1), fichier.name))
                base.commit()
                c = np.array(contre)
                contre = []
                print(f"version {version} | {passe:.0f} min | {matchs} matchs | anciennes {c[:, 0].mean():.0%} | hasard "
                      f"{c[:, 1].mean():.0%} | changement {suivi[0]:.4f} | variete {suivi[1]:.2f} | erreur {suivi[2]:.3f}", flush=True)
    except KeyboardInterrupt:
        print("Arrêt demandé.")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60)
