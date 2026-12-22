"""Les matchs d'entraînement, au format Gymnasium, répartis sur plusieurs processus.

Récompense : +1 si elle gagne le match, -1 si elle le perd, 0 en cas d'égalité. Rien d'autre.
"""

import json
import multiprocessing
import random

import gymnasium
import numpy as np

import monde    # en premier : il indique où se trouve le reste du projet
import bots
from reseau import Cerveau


class Duel(gymnasium.Env):
    """Un match vu par l'IA. Une étape = une décision."""

    observation_space = gymnasium.spaces.Box(-10, 10, (monde.VUE,), np.float32)
    action_space = gymnasium.spaces.Discrete(monde.ACTIONS)

    def __init__(self, graine=None):
        self.hasard = random.Random(graine)
        self.generateur = np.random.default_rng(graine)
        self.anciennes = []                      # les anciennes versions d'elle-même (fichiers)
        self.ouvertes = {}

    def choisir_adversaire(self):
        """Un peu de bots, et beaucoup d'anciennes versions dès qu'il y en a."""
        t = self.hasard.random()
        if self.anciennes and t < 0.6:
            recentes = self.anciennes[-3:] if self.hasard.random() < 0.5 else self.anciennes
            fichier = self.hasard.choice(recentes)
            if fichier not in self.ouvertes:
                self.ouvertes[fichier] = Cerveau.ouvrir(fichier)
            return fichier.split("version-")[-1][:-4], self.ouvertes[fichier].bot(self.generateur)
        if t > 0.88:
            return "hasard", bots.bot_hasard
        return "simple", bots.bot_simple

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.hasard = random.Random(seed)
            self.generateur = np.random.default_rng(seed)
        self.match = monde.nouveau_match(self.hasard.randrange)
        self.camp = self.hasard.randrange(2)
        self.nom, self.adversaire = self.choisir_adversaire()
        return monde.observer(self.match, self.camp), {}

    def action_masks(self):
        return monde.masque(self.match, self.camp)

    def step(self, action):
        m, recompense, infos = self.match, 0.0, {}
        if monde.jouer(m, self.camp, int(action)):
            self.adversaire(m, 1 - self.camp)
            m.combattre()
            if m.fini():
                recompense = 0.0 if m.gagnant() is None else (1.0 if m.gagnant() == self.camp else -1.0)
                infos["match"] = (self.nom, int(recompense), len(m.resultats),
                                  m.joueurs[self.camp].coeurs, m.joueurs[1 - self.camp].coeurs,
                                  json.dumps(resume(m, self.camp)), json.dumps(resume(m, 1 - self.camp)))
        return monde.observer(m, self.camp), recompense, m.fini(), False, infos


def resume(match, camp):
    """L'équipe à la fin du match : [nom, colonne, ligne, améliorations, Gear]."""
    return [[u["nom"], u["x"], u["y"], u["tiers"], u["gear"]] for u in match.joueurs[camp].unites]


def ouvrier(tuyau, nombre, graine):
    """Un processus : il fait avancer plusieurs matchs et répond au programme principal."""
    duels = [Duel(graine * 1000 + i) for i in range(nombre)]
    while True:
        ordre, contenu = tuyau.recv()
        if ordre == "stop":
            return
        if ordre == "anciennes":
            for d in duels:
                d.anciennes = contenu
            continue
        vues, gains, finis, infos = [], [], [], []
        for i, d in enumerate(duels):
            if ordre == "debut":
                vue, gain, fini, info = d.reset()[0], 0.0, False, {}
            else:
                vue, gain, fini, _, info = d.step(contenu[i])
                if fini:
                    info["terminal_observation"] = vue
                    vue = d.reset()[0]
            vues.append(vue)
            gains.append(gain)
            finis.append(fini)
            infos.append(info)
        tuyau.send((np.stack(vues), np.stack([d.action_masks() for d in duels]), gains, finis, infos))


class Ouvriers:
    """Lance les processus et leur parle."""

    def __init__(self, processus, par_processus):
        contexte = multiprocessing.get_context("spawn")
        self.taille, self.tuyaux, self.programmes = par_processus, [], []
        for i in range(processus):
            ici, la_bas = contexte.Pipe()
            p = contexte.Process(target=ouvrier, args=(la_bas, par_processus, random.randrange(10**6)), daemon=True)
            p.start()
            self.tuyaux.append(ici)
            self.programmes.append(p)

    def envoyer(self, ordre, contenu=None):
        for i, t in enumerate(self.tuyaux):
            morceau = contenu[i * self.taille:(i + 1) * self.taille] if ordre == "jouer" else contenu
            t.send((ordre, morceau))

    def recevoir(self):
        vues, masques, gains, finis, infos = zip(*[t.recv() for t in self.tuyaux])
        return (np.concatenate(vues), np.concatenate(masques), np.concatenate(gains).astype(np.float32),
                np.concatenate(finis).astype(bool), sum(infos, []))
