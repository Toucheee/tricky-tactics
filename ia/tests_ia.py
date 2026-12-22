"""Vérifications de l'IA, à lancer avec le Python du dossier tricky-ia : python tests_ia.py"""

import random
import unittest

import numpy as np

import monde    # en premier : il indique où se trouve le reste du projet
import bots
from duel import Duel
from match import tourner


class TestMonde(unittest.TestCase):
    def test_tout_ce_qui_est_permis_marche(self):
        """Des matchs au hasard : une décision permise ne doit jamais être refusée."""
        g, vues = np.random.default_rng(1), set()
        d = Duel(1)
        for _ in range(150):
            vue, _ = d.reset()
            fini = False
            while not fini:
                self.assertTrue(np.isfinite(vue).all() and d.observation_space.contains(vue))
                a = int(g.choice(np.flatnonzero(d.action_masks())))
                vues.add(a)
                vue, gain, fini, _, _ = d.step(a)
                for j in d.match.joueurs:
                    self.assertGreaterEqual(j.energie, 0)
                    self.assertEqual(len({(u["x"], u["y"]) for u in j.unites}), len(j.unites))
        # 15 cases libres sur 20, et les 2 unités de départ ne s'achètent pas : 128 décisions jouables.
        self.assertGreater(len(vues), 110)

    def test_ce_qui_est_interdit_est_refuse(self):
        g, essais = random.Random(2), 0
        m = monde.nouveau_match(g.randrange)
        for a in np.flatnonzero(~monde.masque(m, 0)):
            if monde.DEPLACER <= a < monde.JETER or a == monde.PRET:
                continue
            with self.assertRaises((ValueError, IndexError)):
                monde.jouer(m, 0, int(a))
            essais += 1
        self.assertGreater(essais, 50)

    def test_ne_voit_pas_les_achats_en_cours(self):
        m = monde.nouveau_match(random.Random(3).randrange)
        avant = monde.observer(m, 0)
        bots.bot_simple(m, 1)
        np.testing.assert_array_equal(avant, monde.observer(m, 0))

    def test_meme_vue_des_deux_cotes(self):
        """Deux joueurs dans la même situation voient la même chose."""
        m = monde.nouveau_match(random.Random(4).randrange)
        m.joueurs[1].main = list(m.joueurs[0].main)
        self.assertEqual(monde.PLATEAU, ["".join(monde.PLATEAU[tourner(x, y)[1]][tourner(x, y)[0]] for x in range(5))
                                         for y in range(8)] if isinstance(monde.PLATEAU[0], str) else monde.PLATEAU)
        np.testing.assert_array_equal(monde.observer(m, 0), monde.observer(m, 1))
        np.testing.assert_array_equal(monde.masque(m, 0), monde.masque(m, 1))


class TestCerveau(unittest.TestCase):
    def test_meme_reponse_que_pytorch(self):
        import tempfile
        import torch
        from pathlib import Path
        from sb3_contrib import MaskablePPO
        import entrainer
        from reseau import Cerveau
        d = Duel(5)
        modele = MaskablePPO("MlpPolicy", d, n_steps=8, batch_size=8, device="cpu",
                             policy_kwargs={"net_arch": {"pi": [256, 256], "vf": [256, 256]}})
        with tempfile.TemporaryDirectory() as dossier:
            entrainer.enregistrer_cerveau(modele, Path(dossier) / "v.npz")
            c = Cerveau.ouvrir(Path(dossier) / "v.npz")
        vue, _ = d.reset()
        m = d.action_masks()
        t = torch.as_tensor(vue[None])
        p = modele.policy.get_distribution(t, action_masks=m[None]).distribution.probs[0].detach().numpy()
        np.testing.assert_allclose(p, c.probabilites(vue, m), atol=1e-5)
        self.assertAlmostEqual((float(modele.policy.predict_values(t)) + 1) / 2, c.chances(vue), 4)


if __name__ == "__main__":
    unittest.main()
