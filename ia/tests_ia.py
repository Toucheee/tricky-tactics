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

    def test_deplacer_autant_quon_veut(self):
        """Manche 1 : les deux unités de départ bougent plusieurs fois. Ensuite, plus jamais."""
        m = monde.nouveau_match(random.Random(6).randrange)
        libre = [c for c in monde.CASES if c in m.cases_libres(0)]
        for i, c in ((0, libre[0]), (1, libre[1]), (0, libre[2]), (0, libre[3]), (1, libre[4])):
            a = monde.DEPLACER + i * 20 + monde.CASES.index(c)
            self.assertTrue(monde.masque(m, 0)[a])
            monde.jouer(m, 0, a)
            self.assertEqual((m.joueurs[0].unites[i]["x"], m.joueurs[0].unites[i]["y"]), c)
        self.assertEqual(monde.deplacements(m, 1), 0)
        retour = monde.DEPLACER + monde.CASES.index(libre[0])
        self.assertFalse(monde.masque(m, 0)[retour])          # pas d'aller-retour inutile...
        monde.jouer(m, 0, monde.RELANCER)
        self.assertTrue(monde.masque(m, 0)[retour])           # ... mais permis après une autre décision
        m.finir_manche(0)
        self.assertFalse(monde.masque(m, 0)[monde.DEPLACER:monde.JETER].any())

    def test_nom_des_cases(self):
        """a1 = devant à gauche, e4 = au fond à droite."""
        m = monde.nouveau_match(random.Random(6).randrange)
        noms = {c: monde.phrase(m, 0, monde.DEPLACER + i) for i, c in enumerate(monde.CASES)}
        self.assertEqual(noms[(0, 4)], "Déplacer Farmer en a1")
        self.assertEqual(noms[(4, 7)], "Déplacer Farmer en e4")
        self.assertEqual(noms[(3, 5)], "Déplacer Farmer en d2")

    def test_deplacer_une_unite_achetee(self):
        m = monde.nouveau_match(random.Random(6).randrange)
        j = m.joueurs[0]
        j.main[0], j.energie = "Haymaker", 9
        debut, libre = monde.ACHETER + 2 * 20, m.cases_libres(0)
        for c in libre[:3]:                      # une fois pour l'acheter, deux fois pour la bouger
            a = debut + monde.CASES.index(c)
            self.assertTrue(monde.masque(m, 0)[a])
            self.assertTrue(monde.phrase(m, 0, a).startswith("Poser" if c == libre[0] else "Déplacer"))
            monde.jouer(m, 0, a)
        self.assertEqual(j.energie, 9 - monde.COUTS["Haymaker"])
        self.assertEqual((j.unite("Haymaker")["x"], j.unite("Haymaker")["y"]), libre[2])
        m.finir_manche(0)
        self.assertFalse(monde.masque(m, 0)[debut:debut + 20].any())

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
