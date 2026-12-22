"""Entraîne l'IA sur ce PC, sans internet et sans Claude.

    python entrainer.py 60        s'entraîne 60 minutes, en reprenant là où elle en était

On peut arrêter à tout moment avec Ctrl+C : la dernière version enregistrée est gardée.
Méthode : PPO (Stable-Baselines3), avec les décisions interdites cachées (sb3-contrib).
"""

import ctypes
import sys
import time
from datetime import datetime
from pathlib import Path

DOSSIER = Path(__file__).parent / "resultats"
PROCESSUS, MATCHS_PAR_PROCESSUS = 11, 80      # 880 matchs avancent en même temps
ETAPES = 40                                   # décisions par match entre deux leçons
LECONS_PAR_VERSION = 12                       # une version enregistrée toutes les 12 leçons


def fabriquer_envs():
    """Les matchs d'entraînement, dans le format attendu par Stable-Baselines3."""
    import numpy as np
    from stable_baselines3.common.vec_env import VecEnv
    from duel import Duel, Ouvriers

    class Matchs(VecEnv):
        def __init__(self):
            self.ouvriers = Ouvriers(PROCESSUS, MATCHS_PAR_PROCESSUS)
            self.termines = []                # les matchs finis, à écrire dans la base
            super().__init__(PROCESSUS * MATCHS_PAR_PROCESSUS, Duel.observation_space, Duel.action_space)

        def reset(self):
            self.ouvriers.envoyer("debut")
            vues, self.masques, *_ = self.ouvriers.recevoir()
            return vues

        def step_async(self, actions):
            self.ouvriers.envoyer("jouer", actions)

        def step_wait(self):
            vues, self.masques, gains, finis, infos = self.ouvriers.recevoir()
            self.termines += [i["match"] for i in infos if "match" in i]
            return vues, gains, finis, infos

        def env_method(self, nom, *a, **k):   # la seule demandée : les décisions permises
            return list(self.masques)

        def has_attr(self, nom):
            return nom == "action_masks"

        def get_attr(self, nom, indices=None):
            return [None] * self.num_envs

        def set_attr(self, *a, **k):
            pass

        def env_is_wrapped(self, classe, indices=None):
            return [False] * self.num_envs

        def close(self):
            self.ouvriers.envoyer("stop")

    return Matchs()


def enregistrer_cerveau(modele, fichier):
    """Copie les poids dans un petit fichier lisible sans PyTorch (voir reseau.py)."""
    import numpy as np
    p, poids = modele.policy, {}
    for lettre, corps, fin in (("c", p.mlp_extractor.policy_net, p.action_net),
                               ("v", p.mlp_extractor.value_net, p.value_net)):
        for i, couche in enumerate([corps[0], corps[2], fin]):
            poids[f"{lettre}{i}"] = couche.weight.detach().numpy().copy()
            poids[f"{lettre}b{i}"] = couche.bias.detach().numpy().copy()
    np.savez(fichier, **poids)


def main(minutes):
    import torch
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.callbacks import BaseCallback
    import journal

    # Priorité haute, pour aller plus vite (0x4000 à la place de 0x80 : priorité basse).
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x80)
    torch.set_num_threads(6)
    base = journal.ouvrir()
    (DOSSIER / "versions").mkdir(exist_ok=True)
    envs = fabriquer_envs()
    sauvegarde = DOSSIER / "cerveau.zip"
    if sauvegarde.exists():
        modele = MaskablePPO.load(sauvegarde, env=envs)
    else:
        modele = MaskablePPO("MlpPolicy", envs, n_steps=ETAPES, batch_size=2048, n_epochs=4, learning_rate=3e-4,
                             gamma=1.0, gae_lambda=0.95, ent_coef=0.01, device="cpu",
                             policy_kwargs={"net_arch": {"pi": [256, 256], "vf": [256, 256]}})
    version = base.execute("select coalesce(max(numero), 0) from versions").fetchone()[0]
    matchs, minutes_avant = base.execute("select coalesce(max(matchs), 0), coalesce(max(minutes), 0) from versions").fetchone()
    anciennes = [str(f) for f in sorted((DOSSIER / "versions").glob("version-*.npz"))]
    envs.ouvriers.envoyer("anciennes", anciennes)
    debut = time.time()

    class Suivi(BaseCallback):
        """Après chaque leçon : écrit les matchs joués. Régulièrement : garde une version."""
        lecons, recents = 0, []

        def _on_step(self):
            return time.time() - debut < minutes * 60

        def _on_rollout_end(self):
            nonlocal version, matchs
            joues, envs.termines = envs.termines, []
            matchs += len(joues)
            self.recents += joues
            base.executemany("insert into matchs values (null,?,?,'entrainement',?,?,?,?,?,?)",
                             [(version + 1, *m) for m in joues])
            base.commit()
            self.lecons += 1
            if self.lecons % LECONS_PAR_VERSION == 0:
                self.garder()

        def garder(self):
            nonlocal version
            version += 1
            fichier = DOSSIER / "versions" / f"version-{version:04d}.npz"
            enregistrer_cerveau(modele, fichier)
            modele.save(sauvegarde)
            passe = minutes_avant + (time.time() - debut) / 60
            base.execute("insert into versions values (?,?,?,?,?,null,null,null,null,?)",
                         (version, datetime.now().isoformat(" ", "seconds"), modele.num_timesteps, matchs,
                          round(passe, 1), fichier.name))
            base.commit()
            anciennes.append(str(fichier))
            envs.ouvriers.envoyer("anciennes", anciennes)
            scores = {}
            for nom in ("hasard", "simple"):
                r = [m[1] for m in self.recents if m[0] == nom]
                scores[nom] = f"{100 * r.count(1) / max(1, len(r)):.0f} %"
            print(f"version {version} | {passe:.0f} min | {matchs} matchs | victoires a l'entrainement : {scores}", flush=True)
            self.recents = []

    try:
        modele.learn(10**12, callback=Suivi(), reset_num_timesteps=False)
    except KeyboardInterrupt:
        print("Arrêt demandé.")
    modele.save(sauvegarde)
    envs.close()


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60)
