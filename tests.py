"""Vérifications automatiques. Pour les lancer : python tests.py

Elles utilisent un dossier temporaire : tes vraies données ne sont pas touchées.
"""

import json
import random
import re
import tempfile
import unittest
from pathlib import Path

import combat
import exporter
import stockage
from app import app, bulles, colorer_effet, image
from champs import CHAMPS_TRICKSTER, SECTIONS, TERRAINS, TRICKSTERS
from plateau import COLONNES, LIGNES, a_portee, dessiner_portee

# Valeurs bidon, uniquement pour les tests : ce ne sont PAS des stats du jeu.
BIDON = {"entier": "1", "nombre": "1", "texte": "test"}


def formulaire_bidon(champs):
    return {c["cle"]: c["options"][0] if c["type"] == "choix" else BIDON[c["type"]] for c in champs}


class TestSite(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.vrai_dossier = stockage.DOSSIER
        stockage.DOSSIER = Path(self.dossier.name)
        self.addCleanup(setattr, stockage, "DOSSIER", self.vrai_dossier)
        self.client = app.test_client()

    def test_tout_est_vide_au_depart(self):
        donnees = stockage.charger()
        self.assertFalse(stockage.bilan(donnees)["pret"])
        for fiche in donnees["tricksters"].values():
            self.assertTrue(all(valeur is None for valeur in fiche.values()))

    def test_toutes_les_pages_s_affichent(self):
        pages = ["/", "/combat.py", "/unites", "/regles-du-jeu", "/cartes", "/doutes"] + [f"/regles/{cle}" for cle in SECTIONS]
        pages += [f"/trickster/{nom}" for nom in stockage.charger()["tricksters"]]
        for page in pages:
            self.assertEqual(self.client.get(page).status_code, 200, page)
        self.assertEqual(self.client.get("/trickster/Inconnu").status_code, 404)

    def test_virgule_et_case_vide(self):
        self.client.post("/trickster/Archer", data={"intervalle_attaque": "1,5", "intervalle_deplacement": "0"})
        fiche = stockage.charger()["tricksters"]["Archer"]
        self.assertEqual(fiche["intervalle_attaque"], 1.5)
        self.assertEqual(fiche["intervalle_deplacement"], 0)   # 0 est une vraie valeur...
        self.assertIsNone(fiche["vie"])         # ...différente de « pas relevé »

    def test_valeur_fausse_refusee(self):
        for mauvaise in ("abc", "-5", "nan", "inf", "0"):
            reponse = self.client.post("/trickster/Archer", data={"vie": mauvaise, "notes": "gardé"})
            self.assertEqual(reponse.status_code, 400, mauvaise)
            self.assertIn("gardé", reponse.text)
        self.assertIsNone(stockage.charger()["tricksters"]["Archer"]["vie"])

    def test_changer_de_version_archive(self):
        self.client.post("/version", data={"version_jeu": "test/1"})
        self.client.post("/version", data={"version_jeu": "test/2"})
        archives = list((stockage.DOSSIER / "archives").iterdir())
        self.assertEqual(len(archives), 1)
        self.assertEqual(stockage.charger()["version_jeu"], "test/2")

    def test_ajouter_un_trickster(self):
        self.client.post("/tricksters", data={"nom": "Unité Test"})
        self.client.post("/tricksters", data={"nom": "archer"})  # existe déjà
        self.client.post("/tricksters", data={"nom": "a/b"})     # invalide
        noms = stockage.charger()["tricksters"]
        self.assertIn("Unité Test", noms)
        self.assertEqual(len(noms), len(TRICKSTERS) + 1)

    def test_pret_quand_tout_est_rempli(self):
        self.client.post("/version", data={"version_jeu": "test"})
        for cle, section in SECTIONS.items():
            self.client.post(f"/regles/{cle}", data=formulaire_bidon(section["champs"]))
        for nom in ("Archer", "Assassin"):
            self.client.post(f"/trickster/{nom}", data=formulaire_bidon(CHAMPS_TRICKSTER))
        self.assertFalse(stockage.bilan(stockage.charger())["pret"])
        self.client.post("/trickster/Farmer", data=formulaire_bidon(CHAMPS_TRICKSTER))
        self.assertTrue(stockage.bilan(stockage.charger())["pret"])

    def test_repondre_a_un_doute(self):
        stockage.ecrire_json("doutes.json", [{
            "id": "test", "categorie": "Test", "titre": "Un doute", "constat": "", "supposition": "",
            "verifier": "", "unites": ["Archer"], "prioritaire": False, "reponse": "", "resolu": False}])
        self.assertIn("Un doute", self.client.get("/doutes").text)
        self.assertIn("Un doute", self.client.get("/trickster/Archer").text)
        self.client.post("/doutes/test", data={"reponse": "ma réponse", "action": "resoudre"})
        doute = stockage.charger_doutes()[0]
        self.assertEqual((doute["reponse"], doute["resolu"]), ("ma réponse", True))
        self.assertEqual(stockage.nombre_doutes_ouverts(), 0)
        self.client.post("/doutes/test", data={"action": "rouvrir"})
        self.assertEqual(stockage.nombre_doutes_ouverts(), 1)
        self.assertEqual(self.client.post("/doutes/inconnu").status_code, 404)


class TestVraiesDonnees(unittest.TestCase):
    """Lecture seule : vérifie que les fichiers du dossier donnees sont cohérents."""

    def test_unites(self):
        for nom, fiche in stockage.charger()["tricksters"].items():
            for champ in CHAMPS_TRICKSTER:
                valeur = fiche[champ["cle"]]
                if valeur is not None:
                    # Repasser la valeur dans le formulaire doit redonner la même.
                    self.assertEqual(stockage.convertir(champ, str(valeur)), valeur, (nom, champ["cle"]))

    def test_cartes(self):
        for nom, lignes in stockage.lire_json("cartes.json", {}).items():
            self.assertEqual(len(lignes), LIGNES, nom)
            for ligne in lignes:
                self.assertEqual(len(ligne), COLONNES, nom)
                self.assertLessEqual(set(ligne), set(TERRAINS), nom)

    def test_doutes(self):
        doutes = stockage.charger_doutes()
        self.assertEqual(len({d["id"] for d in doutes}), len(doutes))
        for doute in doutes:
            self.assertLessEqual(set(doute["unites"]), set(stockage.charger()["tricksters"]))


class TestVersionWeb(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as dossier:
            sortie = Path(dossier) / "site"
            exporter.exporter(sortie)
            pages = list(sortie.rglob("*.html"))
            self.assertGreater(len(pages), 30)
            for page in pages:
                html = page.read_text(encoding="utf-8")
                self.assertNotIn("<form", html, page.name)  # lecture seule
                # Chaque lien interne doit mener à un fichier qui existe.
                for lien in re.findall(r'(?:href|src)="(/[^"#]*)', html):
                    self.assertTrue(lien.startswith(exporter.PREFIXE + "/"), lien)
                    self.assertTrue(exporter.fichier_pour(lien, sortie).is_file(), lien)
        self.assertFalse(app.config["VERSION_WEB"])


class TestAffichage(unittest.TestCase):
    def test_couleurs_des_effets(self):
        html = str(colorer_effet("GO! Hat deals 20 DMG. [+8 DMG] <b>"))
        self.assertIn('data-mot="go">GO!</span>', html)
        self.assertIn('<span class="nombre">20 DMG</span>', html)
        self.assertIn('<span class="bonus">[+8 DMG]</span>', html)
        self.assertIn("Holder&#39;s", str(colorer_effet("Holder's")))  # apostrophe intacte
        self.assertNotIn("<b>", html)  # le texte des fiches ne peut pas ajouter de HTML

    def test_images(self):
        with app.test_request_context():
            for nom, fiche in stockage.charger()["tricksters"].items():
                if fiche["passif_nom"]:
                    for suffixe in ("-base", "-t1", "-t2", "-t3"):
                        self.assertIsNotNone(image("effets", nom, suffixe), nom + suffixe)
            for champ in SECTIONS["gears"]["champs"]:
                self.assertIsNotNone(image("gears", champ["nom"]), champ["nom"])
            self.assertIsNone(image("unites", "Inconnu"))


class TestPortee(unittest.TestCase):
    def test_contact_avec_diagonales(self):
        self.assertTrue(a_portee((2, 4), (3, 5), 1))
        self.assertFalse(a_portee((2, 4), (2, 6), 1))

    def test_dessins_vus_dans_la_video(self):
        # Archer (portée 6) et Garden Gnome (portée 3), posés colonne 2, ligne 6.
        self.assertEqual(dessiner_portee(6)[:3], ["..o..", ".ooo.", "ooooo"])
        self.assertEqual(dessiner_portee(3)[2:6], [".....", "..o..", ".ooo.", "ooooo"])


class TestCombat(unittest.TestCase):
    """Le moteur, avec les vraies stats. Les temps attendus viennent des vidéos."""

    def setUp(self):
        self.donnees = stockage.charger()

    def unite(self, nom, camp, x, y, tiers=(), gear=None):
        return {"nom": nom, "camp": camp, "x": x, "y": y, "tiers": list(tiers), "gear": gear}

    def jouer(self, *equipes, **options):
        c = combat.Combat(self.donnees["tricksters"], equipes, **options)
        c.gagnant = c.jouer()
        return c

    def coups(self, c, numero):
        """Les dégâts reçus par une unité : [(temps en ms, dégâts), ...]"""
        return [(ligne[0], -ligne[6]) for ligne in c.journal
                if ligne[1] == "pv" and ligne[2] == numero and ligne[6] < 0]

    def trajet(self, c, numero):
        return [(ligne[3], ligne[4]) for ligne in c.journal if ligne[1] == "saut" and ligne[2] == numero]

    def test_video_farmer_contre_trois(self):
        c = self.jouer(self.unite("Farmer", 0, 2, 5), self.unite("Batter", 1, 1, 2),
                       self.unite("Farmer", 1, 2, 1), self.unite("Batter", 1, 3, 0))
        self.assertEqual(c.gagnant, 1)
        self.assertAlmostEqual(c.t, 5450, delta=150)
        for (temps, _), vu in zip(self.coups(c, 1), (2550, 3550, 4650)):
            self.assertAlmostEqual(temps, vu, delta=160)

    def test_video_hunter_contre_bucketeer(self):
        c = self.jouer(self.unite("Hunter", 0, 2, 7), self.unite("Bucketeer", 1, 2, 1))
        # La Defense de 50 % s'arrête après deux flèches.
        self.assertEqual([degats for _, degats in self.coups(c, 1)][:4], [2, 2, 4, 4])

    def test_video_trajets(self):
        c = self.jouer(self.unite("Batter", 0, 4, 7), self.unite("Lobber", 1, 0, 0, [1]))
        self.assertEqual(self.trajet(c, 0), [(4, 6), (4, 5), (3, 5), (3, 4), (2, 4), (2, 3), (1, 3), (1, 2), (1, 1)])

    def premier_geste(self, unite, *autres):
        """Sur la carte Hoops : « casse » ou « contourne » la haie devant l'unité."""
        c = self.jouer(unite, *autres, carte=stockage.lire_json("cartes.json", {})["Hoops"])
        geste = [ligne for ligne in c.journal if ligne[1] in ("saut", "attaque") and ligne[2] == 0][0]
        return "casse" if geste[1] == "attaque" else "contourne"

    def test_obstacles_filmes_sur_hoops(self):
        """Six essais filmés dans le Hub : un coup compte comme 2 cases de détour."""
        for nom, cible, attendu in (("Vagabond", (0, 0), "casse"),        # 2 coups, 6 cases de plus
                                    ("Vagabond", (1, 3), "casse"),        # 2 coups, 5 cases
                                    ("Vagabond", (2, 3), "contourne"),    # 2 coups, 4 cases
                                    ("Woodcarver", (0, 0), "contourne"),  # 3 coups, 6 cases
                                    ("Hunter", (0, 0), "contourne"),      # 3 coups, 6 cases
                                    ("Farmer", (0, 0), "contourne")):     # 5 coups, 6 cases
            geste = self.premier_geste(self.unite(nom, 0, 1, 6), self.unite("Lobber", 1, *cible, [1]))
            self.assertEqual(geste, attendu, (nom, cible))

    def test_cible_a_egale_distance(self):
        """Filmé : chaque Archer vise l'ennemi qui est sur sa propre droite."""
        equipes = [self.unite("Bucketeer", 1, 1, 2), self.unite("Bucketeer", 1, 3, 2),
                   self.unite("Bucketeer", 0, 1, 5), self.unite("Bucketeer", 0, 3, 5),
                   self.unite("Archer", 0, 2, 7), self.unite("Archer", 1, 2, 0)]
        c = self.jouer(*equipes)
        tirs = {}
        for ligne in c.journal:
            if ligne[1] == "attaque":
                tirs.setdefault(ligne[2], ligne[3])
        self.assertEqual((tirs[4], tirs[5]), (3, 1))

    def test_petits_combats_filmes(self):
        """Huit combats filmés dans le Hub le 22/12/2026 : les mêmes sauts, vers les mêmes cases.
        Au même instant, l'unité la plus proche du centre passe d'abord, dans les deux camps."""
        carte = stockage.lire_json("cartes.json", {})["Classic"]
        f, b, t = "Farmer", "Bucketeer", "Batter"
        for unites, sauts in (
            ([(f, 0, 2, 4), (f, 1, 2, 2)], {0: [(2, 3)]}),
            ([(f, 0, 2, 5), (f, 1, 2, 3)], {1: [(2, 4)]}),
            ([(f, 0, 0, 4), (f, 1, 0, 2), (f, 1, 2, 3)], {0: [(1, 4)], 1: [(0, 3)], 2: [(1, 3)]}),
            ([(f, 1, 0, 3), (f, 0, 0, 5), (f, 0, 2, 4)], {0: [(1, 3)], 1: [(0, 4)], 2: [(1, 4)]}),
            ([(f, 0, 2, 4), (f, 1, 1, 2), (f, 1, 4, 3)], {0: [(2, 3)], 1: [(1, 3)], 2: [(3, 3)]}),
            ([(f, 0, 0, 4), (f, 1, 0, 2), (f, 0, 2, 5), (f, 1, 2, 3), (b, 0, 4, 4), (b, 1, 4, 2)],
             {0: [(1, 4)], 1: [(0, 3)], 3: [(2, 4)], 4: [(3, 4)], 5: [(4, 3)]}),
            ([(f, 1, 0, 3), (f, 0, 0, 5), (b, 1, 2, 3), (f, 0, 2, 5), (f, 1, 4, 2), (b, 0, 4, 4)],
             {0: [(0, 4)], 2: [(2, 4)], 4: [(4, 3)], 5: [(3, 4)]}),
            ([(f, 0, 2, 5), (t, 1, 1, 2), (f, 1, 2, 1), (t, 1, 3, 0)],
             {0: [(2, 4)], 1: [(1, 3)], 2: [(2, 2), (2, 3)], 3: [(2, 0), (2, 1), (2, 2), (3, 2), (3, 3)]}),
        ):
            c = self.jouer(*[self.unite(*u) for u in unites], carte=carte)
            limite = 9000 if len(unites) == 4 else 1900      # ailleurs, on a comparé le premier saut
            vus = {}
            for ligne in c.journal:
                if ligne[1] == "saut" and ligne[0] < limite:
                    vus.setdefault(ligne[2], []).append(tuple(ligne[3:5]))
            self.assertEqual(vus, sauts, unites)

    def test_soin_de_l_herbalist(self):
        """10 % de 42 PV : 4, 4 puis 5 (filmé). Les décimales ne sont pas perdues."""
        c = self.jouer(self.unite("Bucketeer", 0, 2, 4), self.unite("Lobber", 1, 2, 0))
        u = c.unites[0]
        c.temps_ecoule, u.vivant, u.pv, u.reste_soin, soins = False, True, 1, 0, []
        for _ in range(3):
            avant = u.pv
            c.soigner(u, 4.2)
            soins.append(u.pv - avant)
        self.assertEqual(soins, [4, 4, 5])

    def cinq_contre_cinq(self):
        """L'exemple de la page, joué 3 fois dans le vrai jeu avec le même résultat."""
        u = self.unite
        return self.jouer(u("Bucketeer", 0, 2, 4, [1]), u("Farmer", 0, 1, 4, [2], "honey_band_aid"),
                       u("Archer", 0, 1, 7, [1, 3]), u("Herbalist", 0, 2, 6), u("Garden Gnome", 0, 3, 5, [2]),
                       u("Juggernut", 1, 2, 3), u("Batter", 1, 3, 3, [2]), u("Lobber", 1, 0, 0, [2]),
                       u("Frog Witch", 1, 2, 1, [1]), u("Slinger", 1, 4, 1, [1], "acorn_bomb"),
                       carte=stockage.lire_json("cartes.json", {})["Classic"])

    @unittest.expectedFailure
    def test_5_contre_5_survivants(self):
        """Pas encore réussi : dans le vrai jeu, ton Archer et ton Herbalist survivent.
        Quand ce test réussira, enlever la ligne « expectedFailure »."""
        c = self.cinq_contre_cinq()
        self.assertEqual([x.nom for x in c.unites if x.vivant], ["Archer", "Herbalist"])
        self.assertEqual(self.trajet(c, 2)[:4], [(2, 7), (3, 7), (3, 6), (3, 5)])   # Archer

    def test_5_contre_5_trajets(self):
        """Mêmes premiers trajets et mêmes cases de squelettes que dans le film."""
        c = self.cinq_contre_cinq()
        trous = [ligne for ligne in c.journal if ligne[1:3] == ["zone", "trou"]][0]
        self.assertEqual({tuple(k) for k in trous[3]}, {(1, 1), (2, 0), (2, 3), (3, 2)})
        self.assertEqual(self.trajet(c, 1)[:3], [(1, 3), (2, 3), (2, 2)])           # Farmer
        self.assertEqual(self.trajet(c, 4), [(3, 4), (3, 3)])                       # Garden Gnome

    def test_haymaker_roule_et_pousse(self):
        """Filmé : 3 cases, 5 dégâts au passage, et l'occupant de la case d'arrivée est poussé."""
        c = self.jouer(self.unite("Haymaker", 0, 2, 5), self.unite("Bucketeer", 1, 2, 3),
                       self.unite("Farmer", 1, 2, 2), self.unite("Farmer", 0, 2, 4))
        roule = [ligne for ligne in c.journal if ligne[1] == "roule"][0]
        self.assertEqual(roule[2:5], [0, 2, 2])
        recule = [ligne for ligne in c.journal if ligne[1] == "recule"][0]
        self.assertEqual(recule[2:5], [2, 2, 1])
        self.assertEqual(self.coups(c, 2)[0], (950, 5))
        self.assertEqual([t for t, _ in self.coups(c, 3) if t < 1500], [])     # pas l'allié

    def test_haymakers_qui_se_croisent(self):
        c = self.jouer(self.unite("Haymaker", 0, 2, 4), self.unite("Haymaker", 1, 2, 1))
        self.assertEqual([self.coups(c, i)[0][1] for i in (0, 1)], [5, 5])
        self.assertEqual([ligne[2:5] for ligne in c.journal if ligne[1] == "roule"], [[0, 2, 1], [1, 2, 4]])

    def test_haymaker_pousse_un_obstacle(self):
        carte = [".....", ".....", "..R..", ".....", "..H..", ".....", ".....", "....."]
        c = self.jouer(self.unite("Haymaker", 0, 2, 5), self.unite("Lobber", 1, 0, 0), carte=carte)
        self.assertIn([1000, "obstacle", 2, 2, 2, 1], c.journal)
        self.assertEqual(c.terrain[(2, 1)], "R")
        self.assertEqual(c.terrain[(2, 4)], "H")      # traversée, pas abîmée

    def test_explosion_du_seedling(self):
        """Filmé avec T2 : un losange de 3 cases. Sans allié restant, rien n'explose."""
        def zones(c):
            return [ligne for ligne in c.journal if ligne[1] == "zone" and ligne[2] == "explosion"]
        equipes = [self.unite("Seedling", 0, 2, 4, [2]), self.unite("Woodcarver", 1, 2, 3)]
        self.assertEqual(zones(self.jouer(*equipes)), [])
        c = self.jouer(*equipes, self.unite("Bucketeer", 0, 4, 7))
        self.assertIn((2, 1), zones(c)[0][3])
        self.assertNotIn((2, 0), zones(c)[0][3])

    def test_match_filme_sur_lineup(self):
        """Le Slinger adverse contourne le rocher : droite, puis deux fois vers le bas."""
        c = self.jouer(self.unite("Farmer", 0, 3, 5, [2]), self.unite("Lobber", 0, 4, 7, [1]),
                       self.unite("Slinger", 1, 0, 0, gear="shell_sprout"), self.unite("Mossy Elk", 1, 3, 2),
                       carte=stockage.lire_json("cartes.json", {})["Lineup"])
        self.assertEqual(self.trajet(c, 2)[:3], [(1, 0), (1, 1), (1, 2)])

    def test_woodcarver_abime_les_obstacles(self):
        carte = [".....", ".....", ".....", ".H...", ".....", ".....", ".....", "....."]
        c = self.jouer(self.unite("Woodcarver", 0, 2, 4), self.unite("Juggernut", 1, 2, 3), carte=carte)
        self.assertNotIn((1, 3), c.terrain)

    def test_tous_les_ennemis_invisibles(self):
        c = combat.Combat(self.donnees["tricksters"], [self.unite("Farmer", 0, 2, 4), self.unite("Hunter", 1, 2, 0)])
        c.ajouter_effet(c.unites[1], "invisible", 1, None)
        self.assertIsNone(c.prochain_pas(c.unites[0]))

    def test_fin_du_temps(self):
        # Deux unités séparées par de l'eau ne se touchent jamais : celle qui a le plus de PV gagne.
        carte = [".....", ".....", ".....", "EEEEE", "EEEEE", ".....", ".....", "....."]
        c = self.jouer(self.unite("Farmer", 0, 2, 7), self.unite("Batter", 1, 2, 0), carte=carte)
        self.assertEqual(c.gagnant, 0)
        self.assertEqual(c.t, 30000 + 15 * 50)   # 15 PV perdus à 20 PV par seconde

    def test_ameliorations_et_gears(self):
        # Garden Gnome T1 : le chapeau fait 20 dégâts au premier ennemi devant.
        c = self.jouer(self.unite("Garden Gnome", 0, 2, 7, [1]), self.unite("Juggernut", 1, 2, 2))
        self.assertEqual(self.coups(c, 1)[0][1], 20)
        # Piranha : +5 dégâts à la première attaque seulement.
        c = self.jouer(self.unite("Farmer", 0, 2, 4, gear="piranha"), self.unite("Juggernut", 1, 2, 3))
        self.assertEqual([degats for _, degats in self.coups(c, 1)][:2], [7, 2])
        # Hexcaster T1 et T2 : l'ennemi tombe 6 s après la malédiction.
        c = self.jouer(self.unite("Hexcaster", 0, 2, 7, [1, 2]), self.unite("Juggernut", 1, 2, 0))
        self.assertEqual(c.gagnant, 0)
        # Frog Witch T1 : 4 squelettes à la fois.
        c = self.jouer(self.unite("Frog Witch", 0, 2, 7, [1, 3]), self.unite("Juggernut", 1, 2, 0))
        self.assertEqual(sum(ligne[1] == "invoque" for ligne in c.journal) % 4, 0)

    def test_squelettes_filmes(self):
        """Frog Witch : la case des trous, comme dans les essais filmés par ADB."""
        essais = [   # place, améliorations, ennemi, cases vues
            ((2, 6), [3], (2, 0), {(1, 6), (3, 6)}),
            ((2, 6), [1, 3], (2, 0), {(1, 6), (3, 6), (2, 5), (2, 7)}),
            ((0, 5), [1, 3], (2, 1), {(1, 5), (0, 4), (0, 6), (1, 3)}),
            ((0, 5), [1, 3], (0, 1), {(1, 5), (0, 4), (0, 6), (0, 3)}),
            ((4, 5), [1, 3], (4, 0), {(3, 5), (4, 4), (4, 6), (4, 3)}),
        ]
        for (x, y), tiers, (ex, ey), vues in essais:
            c = self.jouer(self.unite("Frog Witch", 0, x, y, tiers), self.unite("Lobber", 1, ex, ey))
            trous = [l for l in c.journal if l[1:3] == ["zone", "trou"]][0]
            self.assertEqual({tuple(k) for k in trous[3]}, vues)
            sortie = [l for l in c.journal if l[1] == "invoque"][0]
            self.assertEqual(sortie[0] - trous[0], 600)

    def test_choix_et_vue_filmes(self):
        """À égale distance : le plus proche en ligne droite, puis le plus en avant (2 films).
        Au contact, devant passe donc avant le côté. Un tir peut frôler une haie."""
        for ennemis, cible in (([(2, 1), (1, 2)], [1, 2]), ([(1, 2), (4, 3)], [1, 2])):
            c = self.jouer(self.unite("Archer", 0, 2, 4), *[self.unite("Bucketeer", 1, x, y) for x, y in ennemis])
            self.assertEqual([l[3:5] for l in c.journal if l[1] == "attaque" and l[2] == 0][0], cible)
        c = self.jouer(self.unite("Farmer", 1, 2, 3), self.unite("Batter", 0, 1, 3), self.unite("Batter", 0, 2, 4))
        self.assertEqual([l[3:5] for l in c.journal if l[1] == "attaque" and l[2] == 0][0], [2, 4])
        carte = stockage.lire_json("cartes.json", {})["Classic"]       # haie en (3, 1)
        c = self.jouer(self.unite("Slinger", 1, 4, 1), self.unite("Bucketeer", 0, 1, 3), carte=carte)
        self.assertTrue(c.voit((4, 1), (1, 3)))

    def test_garden_gnome_filme(self):
        """Collés, le Bucketeer touche toujours juste avant le Garden Gnome (5 coups filmés)."""
        c = self.jouer(self.unite("Garden Gnome", 0, 2, 4), self.unite("Bucketeer", 1, 2, 3))
        ecarts = [g[0] - b[0] for g, b in zip(self.coups(c, 1)[1:], self.coups(c, 0))]
        self.assertTrue(all(50 <= e <= 70 for e in ecarts[:5]), ecarts)

    def test_combats_au_hasard(self):
        """Aucun mélange d'unités, de Gears et de cartes ne doit bloquer le moteur."""
        hasard = random.Random(4)
        cartes = list(stockage.lire_json("cartes.json", {}).values())
        for _ in range(150):
            carte, equipes = hasard.choice(cartes), []
            for camp, lignes in ((0, range(4, 8)), (1, range(4))):
                libres = [(x, y) for x in range(5) for y in lignes if carte[y][x] in ".P"]
                for x, y in hasard.sample(libres, hasard.randint(1, min(7, len(libres)))):
                    equipes.append(self.unite(hasard.choice(TRICKSTERS), camp, x, y,
                                              hasard.sample([1, 2, 3], hasard.randint(0, 2)),
                                              hasard.choice([None] + list(self.donnees["gears"]))))
            c = self.jouer(*equipes, carte=carte)
            self.assertLess(c.t, 40000)
            places = [u.pos for u in c.unites if u.vivant]
            self.assertEqual(len(places), len(set(places)))   # jamais deux unités sur une case
            json.dumps(c.journal)                             # lisible par la page


class TestBulles(unittest.TestCase):
    def test_chaque_mot_cle_a_sa_bulle(self):
        with app.test_request_context():
            contenu = bulles()
        self.assertLessEqual(set(stockage.charger()["mots_cles"]), set(contenu))
        for cle, bulle in contenu.items():
            self.assertNotEqual(bulle["texte"], "Pas encore relevé.", cle)
        html = str(colorer_effet("Rooting the enemy, Stuns, Invisibility, Anti-Heal"))
        for cle in ("root", "stun", "invisible", "anti_heal"):
            self.assertIn(f'data-mot="{cle}"', html)


if __name__ == "__main__":
    unittest.main()
