"""Le cerveau de Lorelei, en version simple et rapide (sans PyTorch), pour jouer des matchs.

Deux petits réseaux : un pour choisir, un pour estimer ses chances de gagner.
"""

import numpy as np

import monde


class Cerveau:
    def __init__(self, poids):
        self.choix = [(poids[f"c{i}"], poids[f"cb{i}"]) for i in range(3)]
        self.note = [(poids[f"v{i}"], poids[f"vb{i}"]) for i in range(3)]

    @staticmethod
    def ouvrir(fichier):
        with np.load(fichier) as f:
            return Cerveau({cle: f[cle] for cle in f.files})

    @staticmethod
    def passer(couches, x):
        for poids, biais in couches[:-1]:
            x = np.tanh(poids @ x + biais)
        poids, biais = couches[-1]
        return poids @ x + biais

    def probabilites(self, vue, masque):
        """La part de confiance donnée à chaque décision. Le total fait 1."""
        s = np.where(masque, self.passer(self.choix, vue), -1e9)
        e = np.exp(s - s.max())
        return e / e.sum()

    def chances(self, vue):
        """Ses chances de gagner le match, de 0 à 1, selon elle."""
        return float(np.clip((self.passer(self.note, vue)[0] + 1) / 2, 0, 1))

    def bot(self, generateur, sur=False):
        """Un bot utilisable comme ceux de bots.py. sur=True : toujours son choix préféré."""
        def preparer(match, camp):
            while True:
                m = monde.masque(match, camp)
                p = self.probabilites(monde.observer(match, camp), m)
                a = int(p.argmax()) if sur else int(np.searchsorted(p.cumsum(), generateur.random() * 0.999999))
                if monde.jouer(match, camp, a):
                    return
        return preparer
