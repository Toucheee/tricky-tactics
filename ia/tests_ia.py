"""Vérifications de Kregg, à lancer avec le Python du dossier tricky-ia-gpu : python tests_ia.py"""

import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

import monde    # en premier : il indique où se trouve le reste du projet
import bots
import donnees
import tous
from match import tourner


class TestMonde(unittest.TestCase):
    def test_tout_ce_qui_est_permis_marche(self):
        """Des matchs au hasard : une décision permise ne doit jamais être refusée."""
        g, vues = np.random.default_rng(1), set()
        for graine in range(75):
            m = monde.nouveau_match(random.Random(graine).randrange)
            while not m.fini():
                for camp in (0, 1):
                    prete = False
                    while not prete:
                        self.assertTrue(np.isfinite(monde.observer(m, camp)).all())
                        a = int(g.choice(np.flatnonzero(monde.masque(m, camp))))
                        vues.add(a)
                        prete = monde.jouer(m, camp, a)
                        j = m.joueurs[camp]
                        self.assertGreaterEqual(j.energie, 0)
                        self.assertEqual(len({(u["x"], u["y"]) for u in j.unites}), len(j.unites))
                m.combattre()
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

    def test_deplacer(self):
        """Manche 1 : les deux unités de départ bougent, trois déplacements en tout. Ensuite, plus jamais."""
        m = monde.nouveau_match(random.Random(6).randrange)
        libre = [c for c in monde.CASES if c in m.cases_libres(0)]
        for i, c in ((0, libre[0]), (0, libre[2])):
            a = monde.DEPLACER + i * 20 + monde.CASES.index(c)
            self.assertTrue(monde.masque(m, 0)[a])
            monde.jouer(m, 0, a)
            self.assertEqual((m.joueurs[0].unites[i]["x"], m.joueurs[0].unites[i]["y"]), c)
        self.assertEqual(monde.deplacements(m, 1), 0)
        retour = monde.DEPLACER + monde.CASES.index(libre[0])
        self.assertFalse(monde.masque(m, 0)[retour])          # pas d'aller-retour inutile...
        monde.jouer(m, 0, monde.RELANCER)
        self.assertTrue(monde.masque(m, 0)[retour])           # ... mais permis après une autre décision
        monde.jouer(m, 0, monde.DEPLACER + 20 + monde.CASES.index(libre[1]))
        self.assertFalse(monde.masque(m, 0)[monde.DEPLACER:monde.JETER].any())      # c'était le troisième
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


class TestRust(unittest.TestCase):
    def test_memes_matchs(self):
        """Les règles du match et la vue de Kregg sont les mêmes en Rust et en Python."""
        import comparer_match
        for graine in range(900_000, 900_020):
            self.assertIsInstance(comparer_match.un_match(graine), int)


class TestDonnees(unittest.TestCase):
    def test_base_et_controles(self):
        """Une petite base complète : si un seul contrôle échoue, remplir_base s'arrête sur une erreur."""
        t = donnees.observer(tous.a_plat(tous.Reseau()), 200, 40, 10)
        ancienne = donnees.BASE
        with tempfile.TemporaryDirectory() as dossier:
            donnees.BASE = Path(dossier) / "essai.db"
            try:
                infos = donnees.remplir_base(t, 0, 0)
            finally:
                donnees.BASE = ancienne
        self.assertEqual({x["nom"]: x["lignes"] for x in infos["tables"]}["parties"], 200)
        self.assertGreaterEqual(len(infos["controles"]), 11)


class TestCerveau(unittest.TestCase):
    def test_meme_reponse_que_pytorch(self):
        import torch
        import apprendre
        from reseau import Cerveau
        r = apprendre.Reseau(256)
        with tempfile.TemporaryDirectory() as dossier:
            np.savez(Path(dossier) / "v.npz", **dict(zip(apprendre.CLES, r.tableaux())))
            c = Cerveau.ouvrir(Path(dossier) / "v.npz")
        m = monde.nouveau_match(random.Random(5).randrange)
        vue, ok = monde.observer(m, 0), monde.masque(m, 0)
        with torch.no_grad():
            s = r.choix(torch.tensor(vue)).masked_fill(~torch.tensor(ok), -1e9)
            np.testing.assert_allclose(torch.softmax(s, 0).numpy(), c.probabilites(vue, ok), atol=1e-5)
            self.assertAlmostEqual((float(r.note(torch.tensor(vue))[0]) + 1) / 2, c.chances(vue), 4)


if __name__ == "__main__":
    unittest.main()
