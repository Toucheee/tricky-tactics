"""Vérifications automatiques. Pour les lancer : python tests.py

Elles utilisent un dossier temporaire : tes vraies données ne sont pas touchées.
"""

import gzip
import json
import random
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

import bots
import combat
import exporter
import moteur
import stockage
from app import app, bulles, colorer_effet, image, lire_journal
from match import Match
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
        pages = ["/", "/combat.py", "/unites", "/regles-du-jeu", "/cartes", "/doutes",
                 "/match.py", "/vue.py", "/reflexion.py", "/partie.py", "/ia/direct", "/ia/direct.json"] + [f"/regles/{cle}" for cle in SECTIONS]
        pages += [f"/trickster/{nom}" for nom in stockage.charger()["tricksters"]]
        for page in pages:
            self.assertEqual(self.client.get(page).status_code, 200, page)
        self.assertEqual(self.client.get("/trickster/Inconnu").status_code, 404)

    def test_journal_de_l_entrainement(self):
        texte = ("01/01 20:00:00 version 9 | 1 min | 50 matchs | anciennes 10% | hasard 20% | erreur 0.1\n01/01 22:00:00 === nuit de 480 minutes\n"
                 "01/01 22:05:00 version 2 | 5 min | 4096 matchs | anciennes 71% | hasard 90% | changement 0.0035\n")
        lu = lire_journal(texte, time.time())
        self.assertEqual((lu["matchs"], lu["versions"], lu["points"]), (4096, 2, [{"x": 4096, "elle": 0.71, "hasard": 0.9}]))
        self.assertTrue(lu["en_cours"])
        self.assertFalse(lire_journal(texte + "01/01 23:00:00 === terminé, 0 panne(s), juge fait", time.time())["en_cours"])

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

    def test_soins_arrondis(self):
        """Filmé : chaque soin est arrondi tout seul. Honey Band Aid : 3 % de 20 PV, soit 1 par attaque."""
        c = self.jouer(self.unite("Bucketeer", 0, 2, 4), self.unite("Lobber", 1, 2, 0))
        u = c.unites[0]
        c.temps_ecoule, u.vivant, u.pv, soins = False, True, 1, []
        for soin in (0.6, 0.6, 0.6, 4.2, 4.6):
            avant = u.pv
            c.soigner(u, soin)
            soins.append(u.pv - avant)
        self.assertEqual(soins, [1, 1, 1, 4, 5])

    def test_gears_filmes(self):
        """Les Gears filmés dans le Hub (22/12/2026) : PV lus sur les barres de vie."""
        def pv(unites, numero, nombre):
            c = self.jouer(*[self.unite(*u) for u in unites],
                           carte=stockage.lire_json("cartes.json", {})["Classic"])
            return c, [ligne[3] for ligne in c.journal if ligne[1:3] == ["pv", numero]][:nombre]
        ennemis = [("Bucketeer", 1, x, 3) for x in (0, 2, 4)]
        allies = [("Batter", 0, 0, 4, (), "spicy_pepper"), ("Farmer", 0, 2, 4, (), "honey_band_aid"),
                  ("Assassin", 0, 4, 4, (), "piranha")]
        c, vus = pv(allies + ennemis, 3, 7)
        self.assertEqual(vus, [24, 22, 20, 15, 10, 5, 0])
        allies = [("Batter", 0, 0, 4, (), "sun_dagger"), ("Farmer", 0, 2, 4, (), "shell_sprout"),
                  ("Batter", 0, 4, 4, (), "turtle_charm")]
        c, vus = pv(allies + ennemis, 2, 6)
        self.assertEqual([v for v in vus if v < 15], [14, 13, 11, 9, 7][:len(vus) - 1])
        allies = [("Farmer", 0, 0, 6, (), "acorn_bomb"), ("Farmer", 0, 2, 7, (), "frog_charm"),
                  ("Farmer", 0, 4, 6, (), "frog_charm")]
        c, vus = pv(allies + ennemis, 3, 1)
        self.assertEqual(vus, [23])
        self.assertEqual([self.trajet(c, n)[0] for n in range(4)], [(0, 5), (2, 4), (4, 2), (0, 4)])
        self.assertEqual(self.trajet(c, 5)[0], (3, 3))

    def test_trajets_filmes_dans_le_hub(self):
        """À chemin égal, l'unité prend la case la plus proche du centre du plateau."""
        carte = stockage.lire_json("cartes.json", {})["Classic"]
        c = self.jouer(self.unite("Batter", 0, 0, 7), self.unite("Lobber", 1, 4, 0, [1]), carte=carte)
        self.assertEqual(self.trajet(c, 0), [(0, 6), (0, 5), (1, 5), (1, 4), (2, 4), (2, 3), (3, 3),
                                             (3, 2), (4, 2), (4, 1)])
        c = self.jouer(self.unite("Bucketeer", 0, 1, 4), self.unite("Archer", 0, 3, 7),
                       self.unite("Slinger", 1, 1, 3), self.unite("Lobber", 1, 4, 0), carte=carte)
        self.assertEqual(self.trajet(c, 3), [(4, 1)])
        self.assertEqual(self.trajet(c, 1), [(3, 6)])
        self.assertEqual(self.trajet(c, 0)[:4], [(2, 4), (2, 3), (3, 3), (3, 2)])

    def test_trajets_seul_vers_le_lobber(self):
        """Quatre trajets filmés sans personne pour gêner, puis q3 et q5 avec des alliés."""
        carte = stockage.lire_json("cartes.json", {})["Classic"]
        b, lob = "Bucketeer", "Lobber"
        for unites, numero, cases in (
            ([(b, 0, 4, 7), (lob, 1, 0, 0, [1])], 0, "46 45 35 34 24 23 13"),
            ([(lob, 0, 4, 7, [1]), (b, 1, 0, 0)], 1, "01 02 12 13 23 24 34"),
            ([(lob, 0, 0, 7, [1]), (b, 1, 4, 0)], 1, "41 42 32 33 23 24 14"),
            ([(lob, 0, 4, 7, [1]), (b, 1, 0, 3)], 1, "13 23 24 34 35 36"),
            ([("Archer", 0, 4, 7, [2]), (b, 1, 4, 1), (b, 1, 0, 3)], 2, "13 23 24 34"),
            ([("Slinger", 0, 2, 7), (b, 1, 2, 1), (b, 1, 0, 3), (b, 1, 4, 0)], 2, "13 14 15"),
            ([("Slinger", 0, 2, 7), (b, 1, 2, 1), (b, 1, 0, 3), (b, 1, 4, 0)], 3, "41 42 32 33"),
        ):
            c = self.jouer(*[self.unite(*u) for u in unites], carte=carte)
            attendu = [(int(k[0]), int(k[1])) for k in cases.split()]
            self.assertEqual(self.trajet(c, numero)[:len(attendu)], attendu, unites)

    def test_combats_varies_filmes(self):
        """Huit combats de 3 à 4 unités filmés en entier : même gagnant, et mêmes morts à peu près au
        même moment (temps en secondes depuis le lancement, lus sur les films).
        Seules les morts justes à 1 s près sont vérifiées. Encore fausses de plus d'une seconde :
        Root Wizard, Assassin et Herbalist du 3e combat, Slinger du 4e, Bucketeer du 5e (il
        survit ici, il meurt dans le jeu), Root Wizard du 8e (1,3 s trop tard)."""
        carte = stockage.lire_json("cartes.json", {})["Classic"]
        for texte, gagnant, morts in (
            ("Hunter 17 13, Juggernut 24 12, Beekeeper 36 2, Batter 01 2, Mossy Elk 22 1", 0,
             {"Batter": 12.3, "Mossy Elk": 10.7}),
            ("Seedling 04 12, Forest Spirit 15 12, Herbalist 36 12, Farmer 44 1, Bucketeer 03 1, "
             "Slinger 21 2, Batter 43 2", 0, {"Batter": 9.8, "Bucketeer": 14.3}),
            ("Assassin 35 1, Root Wizard 17 2, Garden Gnome 25 1, Farmer 12 13, Archer 30 2, "
             "Herbalist 20 1", 1, {"Garden Gnome": 9.1}),
            ("Mossy Elk 24 23, Lobber 07 1, Slinger 46 13, Juggernut 13 3, Hexcaster 20 1, "
             "Bucketeer 33 2", 0, {"Mossy Elk": 11.5, "Hexcaster": 14.7}),
            ("Woodcarver 15 1, Leafblower 36 2, Bucketeer 24 3, Farmer 22 2, Forest Spirit 00 1, "
             "Assassin 41 3", 0, {"Farmer": 7.8, "Forest Spirit": 11.7}),
            ("Haymaker 25 1, Dart Thrower 47 13, Herbalist 06 2, Batter 12 3, Hunter 30 2, "
             "Vagabond 21 2", 1, {"Haymaker": 6.6, "Batter": 8.6, "Dart Thrower": 12.4}),
            ("Frog Witch 26 2, Farmer 14 1, Farmer 34 2, Scarecrow 22 2, Beekeeper 10 1, "
             "Seedling 42 3", 0, {"Scarecrow": 9.0, "Seedling": 14.3, "Beekeeper": 18.1}),
            ("Hexcaster 17 23, Batter 24 12, Root Wizard 37 1, Leafblower 11 13, Mossy Elk 32 2, "
             "Lobber 40 3", 1, {"Batter": 8.8, "Mossy Elk": 13.8, "Hexcaster": 17.7}),
        ):
            unites = []
            for morceau in texte.split(", "):
                nom, case, tiers = morceau.rsplit(" ", 2)
                x, y = int(case[0]), int(case[1])
                unites.append(self.unite(nom, 0 if y > 3 else 1, x, y, [int(t) for t in tiers]))
            c = self.jouer(*unites, carte=carte)
            self.assertEqual(c.gagnant, gagnant, texte)
            vus = {c.unites[l[2]].nom: l[0] / 1000 for l in c.journal if l[1] == "mort"}
            for nom, temps in morts.items():
                self.assertAlmostEqual(vus[nom], temps, delta=1, msg=nom + " dans " + texte)

    def test_combats_filmes_autres_cartes(self):
        """Filmés sur dix-sept autres cartes, avec des Gears : même gagnant.
        Quand les survivants ne sont pas vérifiés (None), une ou plusieurs unités ne meurent pas
        encore au bon moment. Collapse est un combat très serré :
        0,1 s de retard au départ suffit à changer le gagnant."""
        for nom_carte, texte, gagnant, survivants in (
            ("Hoops", "Archer 17 13, Farmer 14 2 honey_band_aid, Forest Spirit 36 1, "
             "Juggernut 34 2 strawman, Batter 23 12, Leafblower 20 1 spicy_pepper, "
             "Hexcaster 01 3, Bucketeer 13 2 shadow_veil", 0,
             None),
            ("Funnel", "Bucketeer 24 13 frog_charm, Slinger 17 1, Herbalist 37 2 acorn_bomb, "
             "Assassin 35 2, Woodcarver 22 2 shell_sprout, Dart Thrower 10 1, "
             "Frog Witch 31 3 piranha, Mossy Elk 12 1", 1,
             ["Dart Thrower", "Frog Witch", "Mossy Elk", "Woodcarver"]),
            ("Hedge Maze", "Batter 35 2, Garden Gnome 14 3 sun_dagger, Hunter 47 2, "
             "Beekeeper 25 1 magical_hourglass, Farmer 12 1, Archer 00 2 honey_band_aid, "
             "Vagabond 33 1, Lobber 10 3 turtle_charm", 0,
             ["Batter", "Hunter"]),
            ("Fishing Spots", "Woodcarver 14 3 strawman, Leafblower 37 3, Root Wizard 16 1 spicy_pepper, "
             "Seedling 34 1, Haymaker 13 2 shadow_veil, Herbalist 31 3, "
             "Hexcaster 10 2 acorn_bomb, Juggernut 33 1", 1,
             ["Haymaker", "Herbalist", "Hexcaster"]),
            ("Windy Plains", "Haymaker 34 3 turtle_charm, Archer 17 1, Mossy Elk 14 3 sun_dagger, "
             "Hexcaster 06 1, Farmer 23 3 strawman, Garden Gnome 32 2, "
             "Assassin 13 1 honey_band_aid, Forest Spirit 41 2", 0,
             ["Archer", "Haymaker", "Hexcaster", "Mossy Elk"]),
            ("Quarry", "Scarecrow 24 1, Dart Thrower 36 2 frog_charm, Frog Witch 37 2, "
             "Vagabond 34 3 piranha, Bucketeer 13 1, Slinger 10 3 shell_sprout, "
             "Beekeeper 23 2, Hunter 11 1 magical_hourglass", 0,
             None),
            ("Collapse", "Herbalist 06 13, Farmer 25 12 shadow_veil, Juggernut 34 13, "
             "Lobber 46 2 spicy_pepper, Scarecrow 22 3, Batter 12 23 frog_charm, "
             "Root Wizard 31 12, Frog Witch 01 1 acorn_bomb", 0,
             None),
            ("Forest Drizzle", "Bucketeer 24 12 piranha, Garden Gnome 35 12, Beekeeper 25 3 shell_sprout, "
             "Slinger 16 2, Woodcarver 11 12 magical_hourglass, Seedling 13 2 sun_dagger, "
             "Hunter 20 3", 0,
             None),
            # Les six suivants ont été tirés au hasard, et le résultat prédit avant de filmer :
            # 5 gagnants justes sur 6. « A Day In The Park » a servi ensuite à corriger le moteur.
            ("Lineup", "Beekeeper 15 12 acorn_bomb, Forest Spirit 45 12 frog_charm, Woodcarver 34 23, "
             "Juggernut 44 12, Garden Gnome 40 23 strawman, Leafblower 21 3 honey_band_aid, "
             "Vagabond 12 12, Batter 13 12", 0,
             ["Beekeeper", "Juggernut", "Woodcarver"]),
            ("Gravel Patch", "Farmer 34 2 shadow_veil, Mossy Elk 25 2 turtle_charm, Lobber 07 12, "
             "Leafblower 27 3, Hexcaster 12 3 acorn_bomb, Vagabond 13 3 shell_sprout, "
             "Archer 42 3, Garden Gnome 11 23", 0,
             ["Farmer", "Leafblower", "Lobber", "Mossy Elk"]),
            ("Marsh", "Forest Spirit 47 1 acorn_bomb, Dart Thrower 06 2 strawman, Woodcarver 04 23, "
             "Seedling 25 2, Dart Thrower 20 3 shadow_veil, Assassin 32 2 frog_charm, "
             "Hunter 02 3, Hexcaster 42 3", 0,
             None),
            ("Delta", "Bucketeer 34 1 sun_dagger, Assassin 44 1 frog_charm, Root Wizard 25 3, "
             "Beekeeper 15 13, Seedling 12 12 acorn_bomb, Hunter 10 23 sun_dagger, "
             "Forest Spirit 32 2, Leafblower 11 12", 1,
             None),
            ("345 Days Later", "Mossy Elk 14 1 sun_dagger, Leafblower 16 23 spicy_pepper, Woodcarver 44 2, "
             "Hunter 35 23, Forest Spirit 30 3 magical_hourglass, Vagabond 22 3 shell_sprout, "
             "Scarecrow 43 2, Frog Witch 42 12", 0,
             None),
            ("A Day In The Park", "Archer 16 1 strawman, Vagabond 44 1 sun_dagger, Herbalist 15 13, "
             "Hunter 37 13, Bucketeer 13 3 honey_band_aid, Forest Spirit 30 3 strawman, "
             "Herbalist 32 13, Scarecrow 23 13", 0,
             ["Archer", "Herbalist", "Hunter"]),
            # Filmés sur un vrai téléphone, prédits avant : 2 justes sur 3 (Beaver Hideout corrigé ensuite).
            ("Canals", "Root Wizard 16 2 strawman, Lobber 46 23 piranha, Seedling 04 13, "
             "Batter 14 13, Mossy Elk 43 3 frog_charm, Haymaker 33 3 strawman, "
             "Beekeeper 13 13, Root Wizard 31 3", 1,
             None),
            ("Temenos", "Mossy Elk 45 1 acorn_bomb, Lobber 36 13 turtle_charm, Beekeeper 14 2, "
             "Root Wizard 26 2, Archer 21 1 honey_band_aid, Juggernut 12 1 magical_hourglass, "
             "Assassin 43 12, Hunter 11 3", 1,
             None),
            ("Beaver Hideout", "Haymaker 25 2 shell_sprout, Farmer 44 2 honey_band_aid, Assassin 35 2, "
             "Herbalist 05 1, Beekeeper 43 3 acorn_bomb, Seedling 12 1 turtle_charm, "
             "Batter 13 3, Garden Gnome 02 23", 0,
             None),
        ):
            c = self.combat_filme(nom_carte, texte)
            self.assertEqual(c.gagnant, gagnant, nom_carte)
            if survivants:
                self.assertEqual(sorted([u.nom for u in c.unites[:8] if u.vivant]), survivants)

    def combat_filme(self, nom_carte, texte):
        """Joue un combat écrit comme « Nom colonne+ligne tiers gear, ... »."""
        unites = []
        for morceau in texte.split(", "):
            nom = [n for n in self.donnees["tricksters"] if morceau.startswith(n + " ")][0]
            reste = morceau[len(nom) + 1:].split(" ")
            x, y = int(reste[0][0]), int(reste[0][1])
            unites.append(self.unite(nom, 0 if y > 3 else 1, x, y, [int(t) for t in reste[1]],
                                     reste[2] if len(reste) > 2 else None))
        return self.jouer(*unites, carte=stockage.lire_json("cartes.json", {})[nom_carte])

    def test_detour_derriere_ses_allies(self):
        """Filmé : coincé derrière ses alliés, le Beekeeper fait le tour et attaque la haie."""
        c = self.combat_filme("Forest Drizzle", "Bucketeer 24 12 piranha, Garden Gnome 35 12, "
                              "Beekeeper 25 3 shell_sprout, Slinger 16 2, Woodcarver 11 12 magical_hourglass, "
                              "Seedling 13 2 sun_dagger, Hunter 20 3")
        self.assertEqual(self.trajet(c, 2)[:7], [(3, 5), (4, 5), (4, 4), (4, 3), (4, 2), (4, 1), (3, 1)])
        coups = [tuple(ligne[3:5]) for ligne in c.journal if ligne[1:3] == ["attaque", 2]]
        self.assertEqual(coups[0], (4, 2))
        c = self.combat_filme("Quarry", "Scarecrow 24 1, Dart Thrower 36 2 frog_charm, Frog Witch 37 2, "
                              "Vagabond 34 3 piranha, Bucketeer 13 1, Slinger 10 3 shell_sprout, "
                              "Beekeeper 23 2, Hunter 11 1 magical_hourglass")
        self.assertEqual(self.trajet(c, 3)[:3], [(3, 5), (2, 5), (2, 4)])

    def test_choisit_le_vrai_chemin(self):
        """Filmé à Beaver Hideout : l'Assassin va vers le Batter, pas vers le Beekeeper caché par des haies."""
        c = self.combat_filme("Beaver Hideout", "Haymaker 25 2 shell_sprout, Farmer 44 2 honey_band_aid, "
                              "Assassin 35 2, Herbalist 05 1, Beekeeper 43 3 acorn_bomb, "
                              "Seedling 12 1 turtle_charm, Batter 13 3, Garden Gnome 02 23")
        self.assertEqual(self.trajet(c, 2)[:2], [(2, 5), (2, 4)])

    def test_rebond_et_chapeau(self):
        """Filmé à Lineup : le Forest Spirit (Frog Charm) rebondit sur l'eau, le chapeau du Garden
        Gnome casse la haie, et le Juggernut contourne aussitôt par là."""
        c = self.combat_filme("Lineup", "Beekeeper 15 12 acorn_bomb, Forest Spirit 45 12 frog_charm, "
                              "Woodcarver 34 23, Juggernut 44 12, Garden Gnome 40 23 strawman, "
                              "Leafblower 21 3 honey_band_aid, Vagabond 12 12, Batter 13 12")
        self.assertEqual(self.trajet(c, 1), [(3, 1)])
        self.assertEqual(self.trajet(c, 3)[:2], [(4, 3), (3, 3)])
        self.assertEqual([l[2:4] for l in c.journal if l[1] == "terrain" and l[4] == 0][0], [4, 3])

    def test_brulure_eteinte_par_l_herbalist(self):
        """Filmé : la brûlure s'arrête après un soin T3 et revient au contrôle des 3 s."""
        c = self.combat_filme("Training Field", "Juggernut 24 12 sun_dagger, Herbalist 26 13, Bucketeer 23 12")
        brulures = [l[0] for l in c.journal if l[1:3] == ["pv", 0] and l[7] == -1]
        self.assertEqual(brulures[:6], [2500, 3500, 4500, 7300, 8300, 9300])
        soins = [l[6] for l in c.journal if l[1:3] == ["pv", 0] and l[7] == 1]
        self.assertEqual(soins[:3], [7, 8, 3])      # au-dessus chaque seconde ; 60 % de moins ensuite

    def test_squelettes_du_5_contre_5(self):
        """Filmé : un squelette bloqué tape la haie en diagonale, puis avance (14,7 s dans le film).
        Le Farmer frappe d'abord le plus en avant, et WOUNDED! accélère l'attaque en cours."""
        c = self.cinq_contre_cinq()
        self.assertEqual(self.trajet(c, 11)[0], (2, 1))
        self.assertEqual([l[2:4] for l in c.journal if l[1] == "terrain"][0], [3, 1])
        morts = {l[2]: l[0] for l in c.journal if l[1] == "mort"}
        self.assertEqual((morts[10], morts[12], morts[13]), (15400, 15350, 12100))

    def test_attend_l_ennemi_qui_se_pose(self):
        """Filmé : le Bucketeer saute avec Frog Charm, le Woodcarver et le Mossy Elk l'attendent."""
        c = self.combat_filme("Funnel", "Bucketeer 24 13 frog_charm, Slinger 17 1, Herbalist 37 2 acorn_bomb, "
                              "Assassin 35 2, Woodcarver 22 2 shell_sprout, Dart Thrower 10 1, "
                              "Frog Witch 31 3 piranha, Mossy Elk 12 1")
        self.assertEqual(self.trajet(c, 4)[:4], [(2, 3), (2, 4), (2, 5), (2, 6)])
        self.assertEqual(self.trajet(c, 7)[:4], [(1, 3), (1, 4), (1, 5), (1, 6)])

    def test_trous_des_squelettes(self):
        """Filmé à Collapse : près du bord, les quatre trous de la Frog Witch T1."""
        c = self.combat_filme("Collapse", "Herbalist 06 13, Farmer 25 12 shadow_veil, Juggernut 34 13, "
                              "Lobber 46 2 spicy_pepper, Scarecrow 22 3, Batter 12 23 frog_charm, "
                              "Root Wizard 31 12, Frog Witch 01 1 acorn_bomb")
        trous = [ligne[3] for ligne in c.journal if ligne[1:3] == ["zone", "trou"]]
        self.assertEqual(sorted([tuple(case) for case in trous[0]]), [(0, 2), (1, 1), (1, 3), (2, 2)])

    def test_le_miel_ne_ralentit_plus_une_fois_parti(self):
        c = self.jouer(self.unite("Beekeeper", 1, 2, 3, [2]), self.unite("Dart Thrower", 0, 2, 4))
        u = c.unites[1]
        c.t = c.zones[0]["fin"] + 50
        self.assertEqual(c.bonus_vitesse(u), 0)

    def test_vol_du_lobber(self):
        """Filmé : le tir avance à 5 cases par seconde, il ne dure pas toujours 1 s."""
        c = self.jouer(self.unite("Lobber", 0, 2, 7), self.unite("Bucketeer", 1, 2, 2),
                       carte=stockage.lire_json("cartes.json", {})["Classic"])
        tir = [ligne for ligne in c.journal if ligne[1] == "tir"][0]
        cases = ((tir[3] - tir[5]) ** 2 + (tir[4] - tir[6]) ** 2) ** 0.5
        self.assertAlmostEqual(tir[7], cases * 200, delta=1)

    def test_teleportation_de_l_assassin(self):
        """Filmé 3 fois : il arrive en diagonale dans le dos de l'ennemi le plus éloigné, à gauche."""
        for x, juggernut, lobber, case in ((2, 2, (2, 1), (1, 0)), (0, 0, (2, 1), (1, 0)),
                                           (4, 4, (1, 1), (0, 0))):
            c = self.jouer(self.unite("Assassin", 0, x, 4, [2, 3]), self.unite("Juggernut", 1, juggernut, 3),
                           self.unite("Lobber", 1, *lobber, [1]),
                           carte=stockage.lire_json("cartes.json", {})["Classic"])
            self.assertEqual([tuple(l[3:5]) for l in c.journal if l[1] == "teleporte"][0], case)

    def test_demi_degats(self):
        """Filmé : 3 dégâts divisés par 2 donnent 1, et un coup fait toujours au moins 1."""
        c = self.jouer(self.unite("Juggernut", 0, 2, 4), self.unite("Bucketeer", 1, 2, 3))
        self.assertEqual([degats for _, degats in self.coups(c, 1)][:3], [1, 1, 1])
        c = self.jouer(self.unite("Farmer", 0, 2, 4), self.unite("Bucketeer", 1, 2, 3, [1]))
        self.assertEqual(self.coups(c, 1)[0][1], 1)

    def test_poussee_du_mossy_elk(self):
        """Filmé : placé en biais, il pousse en diagonale, jusqu'au bord du plateau."""
        c = self.jouer(self.unite("Mossy Elk", 0, 2, 4), self.unite("Bucketeer", 1, 3, 3),
                       carte=stockage.lire_json("cartes.json", {})["Classic"])
        poussees = [tuple(ligne[3:5]) for ligne in c.journal if ligne[1] == "recule"]
        self.assertEqual(poussees[0], (4, 2))

    def test_assassin_prend_son_elan(self):
        """Filmé : tué juste après avoir lancé son SPECIAL!, il ne s'est pas téléporté."""
        c = self.jouer(self.unite("Assassin", 0, 2, 4), self.unite("Bucketeer", 1, 2, 3),
                       self.unite("Bucketeer", 1, 4, 0),
                       carte=stockage.lire_json("cartes.json", {})["Classic"])
        genres = [ligne[1] for ligne in c.journal]
        self.assertNotIn("teleporte", genres)
        self.assertEqual(c.gagnant, 1)

    def cinq_contre_cinq(self):
        """L'exemple de la page, joué 3 fois dans le vrai jeu avec le même résultat."""
        u = self.unite
        return self.jouer(u("Bucketeer", 0, 2, 4, [1]), u("Farmer", 0, 1, 4, [2], "honey_band_aid"),
                       u("Archer", 0, 1, 7, [1, 3]), u("Herbalist", 0, 2, 6), u("Garden Gnome", 0, 3, 5, [2]),
                       u("Juggernut", 1, 2, 3), u("Batter", 1, 3, 3, [2]), u("Lobber", 1, 0, 0, [2]),
                       u("Frog Witch", 1, 2, 1, [1]), u("Slinger", 1, 4, 1, [1], "acorn_bomb"),
                       carte=stockage.lire_json("cartes.json", {})["Classic"])

    def test_5_contre_5_survivants(self):
        """Dans le vrai jeu, l'Archer et l'Herbalist survivent (joué 4 fois). Ici l'Herbalist meurt
        à la toute fin : le combat est très serré (voir la page des doutes)."""
        c = self.cinq_contre_cinq()
        self.assertEqual(c.gagnant, 0)
        self.assertEqual(self.trajet(c, 2)[0], (2, 7))      # Archer
        self.assertTrue(c.unites[2].vivant)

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

    def test_haymaker_sur_chaque_terrain(self):
        """Filmé sur 9 cartes : il franchit tout. Eau ou obstacle à l'arrivée : il rebondit plus loin."""
        cartes = stockage.lire_json("cartes.json", {})
        for carte, depart, camp, fin, suite in (
            ("Hoops", (2, 4), 0, (2, 0), (1, 0)),             # eau
            ("Hoops", (0, 3), 1, (0, 7), (1, 7)),             # deux haies de suite
            ("Forest Drizzle", (3, 5), 0, (3, 1), (2, 1)),    # deux cases d'eau de suite
            ("Quarry", (4, 4), 0, (3, 1), (3, 2)),            # rocher, et rochers derrière
            ("Quarry", (0, 2), 1, (1, 6), (1, 5)),
            ("Tea Party", (4, 6), 0, (4, 2), (4, 1)),         # baril
            ("Mouse Trap", (2, 4), 0, (2, 0), (1, 0)),
            ("Funnel", (4, 0), 1, (3, 4), (2, 4)),
        ):
            autre = {"Hoops": (0, 3) if camp == 0 else (2, 4), "Forest Drizzle": (1, 3),
                     "Quarry": (0, 2) if camp == 0 else (4, 4), "Tea Party": (1, 2),
                     "Mouse Trap": (1, 3), "Funnel": (0, 5)}[carte]
            c = self.jouer(self.unite("Haymaker", camp, *depart),
                           self.unite("Haymaker", 1 - camp, *autre), carte=cartes[carte])
            self.assertEqual(self.trajet(c, 0)[:2], [fin, suite], (carte, depart))
            self.assertEqual([k for k in c.journal if k[1] == "obstacle"], [])

    def test_haymaker_pose_sur_des_ronces(self):
        """Filmé sur Marsh : enraciné, il ne roule pas."""
        c = self.jouer(self.unite("Haymaker", 0, 1, 6), self.unite("Haymaker", 1, 3, 0),
                       carte=stockage.lire_json("cartes.json", {})["Marsh"])
        self.assertEqual([k[2:5] for k in c.journal if k[1] == "roule"], [[0, 1, 3]])

    def test_frog_charm_annule_les_go_lents(self):
        """Filmé : ils sautent en même temps que les autres, sans chapeau, ni roulade, ni miel."""
        c = self.jouer(self.unite("Haymaker", 0, 0, 5, gear="frog_charm"), self.unite("Farmer", 1, 2, 0),
                       self.unite("Garden Gnome", 0, 2, 5, gear="frog_charm"),
                       self.unite("Beekeeper", 0, 4, 5, gear="frog_charm"))
        debut = [k for k in c.journal if k[0] < 1500]
        self.assertEqual([k for k in debut if k[1] in ("roule", "tir")], [])
        self.assertEqual([k for k in debut if k[1] == "zone" and k[2] == "miel"], [])
        sauts = [k for k in debut if k[1] == "saut"]
        self.assertEqual(sorted(k[2:5] for k in sauts), [[0, 0, 2], [2, 2, 2], [3, 4, 2]])
        self.assertEqual(len({k[0] for k in sauts}), 1)

    def test_chapeau_contre_un_haymaker_qui_roule(self):
        """Filmé dans les deux sens : collés, le chapeau le rate ; avec 1 ou 3 cases d'écart, il le touche."""
        for ligne, touche in ((4, False), (5, True), (7, True)):
            c = self.jouer(self.unite("Garden Gnome", 0, 1, ligne), self.unite("Haymaker", 1, 1, 3))
            self.assertEqual([d for t, d in self.coups(c, 1) if t < 1500], [12] if touche else [], ligne)
            c = self.jouer(self.unite("Haymaker", 0, 3, 4), self.unite("Garden Gnome", 1, 3, 7 - ligne))
            self.assertEqual([d for t, d in self.coups(c, 0) if t < 1500], [12] if touche else [], ligne)

    def test_desarmer_turtle_charm(self):
        """Filmé : désarmé par un Root Wizard T2, il perd aussi la Defense déjà donnée."""
        c = self.jouer(self.unite("Root Wizard", 0, 2, 5, [2]), self.unite("Farmer", 1, 2, 1, gear="turtle_charm"))
        self.assertEqual([d for _, d in self.coups(c, 1)[:3]], [6, 3, 3])
        self.assertEqual(c.gagnant, 0)

    def test_piranha_n_est_pas_triple(self):
        """Filmé : Slinger T3 + Piranha contre un bouclier, 14 dégâts (3 x 3 + 5), puis 3."""
        c = self.jouer(self.unite("Slinger", 0, 2, 6, [3], gear="piranha"),
                       self.unite("Farmer", 1, 2, 3, gear="shell_sprout"))
        self.assertEqual([d for _, d in self.coups(c, 1)[:2]], [14, 3])

    def test_case_prise_pendant_le_vol(self):
        """Filmé : le Juggernut poussé garde sa case. Le Mossy Elk contourne par d1, lui revient en 1c."""
        c = self.jouer(self.unite("Mossy Elk", 0, 2, 4, [1, 2]), self.unite("Juggernut", 1, 2, 3),
                       self.unite("Lobber", 1, 2, 1))
        trajets = [tuple(e[1:5]) for e in c.journal if e[1] in ("saut", "recule")]
        self.assertEqual(trajets[:3], [("recule", 1, 2, 2), ("saut", 0, 3, 4), ("saut", 1, 2, 3)])

    def test_deux_provocations(self):
        """Filmé 5 fois : le Batter attaque toujours le Scarecrow posé en dernier, même plus loin."""
        for a, b in (((1, 4), (3, 4)), ((3, 4), (1, 4)), ((3, 4), (2, 4)), ((2, 4), (3, 4)), ((2, 4), (1, 5))):
            c = self.jouer(self.unite("Scarecrow", 0, *a), self.unite("Scarecrow", 0, *b), self.unite("Batter", 1, 2, 2))
            premier = self.coups(c, 1)[0][0]
            self.assertLess(premier, 3700, (a, b))      # au dernier film : 0,7 s plus tôt dans le jeu
            self.assertFalse([t for t, _ in self.coups(c, 0) if t < premier], (a, b))

    def test_squelette_a_cote_d_une_haie(self):
        """Filmé sur Classic : la case de derrière est une haie, le trou s'ouvre en c3, du côté du Batter."""
        carte = stockage.lire_json("cartes.json", {})["Classic"]
        c = combat.Combat(self.donnees["tricksters"], [self.unite("Frog Witch", 0, 1, 5, [1, 3]), self.unite("Batter", 1, 4, 3)], carte)
        c.jouer()
        trous = [e[3] for e in c.journal if e[1] == "zone" and e[2] == "trou"][0]
        self.assertEqual(sorted(map(tuple, trous)), [(0, 5), (1, 4), (2, 5), (2, 6)])

    def test_enracine_on_ne_recule_pas(self):
        """Filmé : enraciné, le Juggernut prend les 6 dégâts du Mossy Elk mais reste sur place."""
        c = self.jouer(self.unite("Mossy Elk", 0, 2, 4, [2]), self.unite("Root Wizard", 0, 2, 6, [1]),
                       self.unite("Juggernut", 1, 2, 2))
        self.assertFalse([e for e in c.journal if e[1] == "recule"])
        self.assertIn(6, [d for t, d in self.coups(c, 2) if t > 1000])

    def test_deux_assassins_disparaissent_ensemble(self):
        """Filmé : chacun arrive derrière la case que l'autre vient de quitter."""
        c = self.jouer(self.unite("Assassin", 0, 2, 4, [1]), self.unite("Assassin", 1, 2, 3, [1]))
        self.assertEqual([tuple(e[2:5]) for e in c.journal if e[1] == "teleporte"][:2], [(0, 1, 2), (1, 3, 5)])

    def test_racines_avant_la_roulade_et_le_saut(self):
        """Filmé : touché par un Root Wizard, même allié (T3), on ne roule pas et on ne saute pas."""
        c = self.jouer(self.unite("Haymaker", 0, 0, 4), self.unite("Farmer", 0, 4, 6, gear="frog_charm"),
                       self.unite("Haymaker", 1, 4, 3), self.unite("Root Wizard", 1, 0, 0))
        self.assertEqual([k[2] for k in c.journal if k[1] == "roule"], [2])
        self.assertEqual([k[2:5] for k in c.journal if k[1] == "saut"][0], [1, 4, 3])
        c = self.jouer(self.unite("Haymaker", 0, 1, 5), self.unite("Farmer", 0, 4, 4, gear="frog_charm"),
                       self.unite("Root Wizard", 0, 2, 5, [3]), self.unite("Batter", 1, 1, 2),
                       self.unite("Root Wizard", 1, 4, 0, [1]))
        self.assertEqual([k for k in c.journal if k[1] == "roule" or (k[1] == "saut" and k[0] < 1500)], [])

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



class TestMatch(unittest.TestCase):
    """Les achats, l'énergie, les cartes et les cœurs."""

    def setUp(self):
        donnees = stockage.charger()
        cles = combat.INVOCATIONS["Skeleton"]
        self.stats = {n: {c: f[c] for c in cles} for n, f in donnees["tricksters"].items()}
        self.couts = {n: f["cout"] for n, f in donnees["tricksters"].items()}
        self.gears = list(donnees["gears"])
        self.cartes = stockage.lire_json("cartes.json", {})

    def deck(self, noms, gears):
        return {"unites": noms, "gears": gears, "tiers": {n: [1, 2, 3] for n in noms}}

    def noms(self, texte):
        courts = {"Gnome": "Garden Gnome", "Dart": "Dart Thrower"}
        return [courts.get(n, n) for n in texte.split()]

    def match_filme(self, carte, noms, gears, tirages):
        """Un match où mes cartes sortent dans l'ordre du film."""
        suite = iter(self.noms(tirages))

        class Filme(Match):
            def remplir(self, j):
                if j is self.joueurs[0]:
                    j.main = [nom or next(suite) for nom in j.main]
        d = self.deck(noms, gears)
        return Filme(self.stats, self.couts, self.cartes[carte], [d, d], random.Random(1).randrange)

    def verifier(self, m, energie, relances, main):
        j = m.joueurs[0]
        self.assertEqual((j.energie, j.relances, j.main), (energie, relances, self.noms(main)))

    def test_match_filme_perdu(self):
        """Filmé le 22/12/2026 sur Lineup : même énergie, mêmes relances, mêmes cartes à chaque manche."""
        m = self.match_filme("Lineup", ["Lobber", "Farmer", "Leafblower", "Garden Gnome", "Haymaker", "Herbalist"],
                             ["honey_band_aid", "spicy_pepper"],
                             "Lobber Herbalist Gnome  Lobber  Leafblower Haymaker Haymaker  Leafblower Herbalist Gnome "
                             "Herbalist Haymaker Farmer  Gnome Farmer Leafblower  Lobber Herbalist  Gnome Haymaker Haymaker "
                             "Leafblower Herbalist  Gnome Herbalist Haymaker  Gnome  Lobber Herbalist Leafblower "
                             "Garden Gnome")
        j = m.joueurs[0]
        self.verifier(m, 3, 3, "Lobber Herbalist Gnome")
        m.ameliorer(0, 0, 1)
        m.poser_gear(0, "honey_band_aid", "Farmer")
        m.deplacer(0, "Lobber", 0, 7)
        m.deplacer(0, "Farmer", 3, 5)
        m.finir_manche(1)
        self.verifier(m, 9, 5, "Lobber Herbalist Gnome")
        m.relancer(0)
        m.acheter(0, 0, 2, 7)
        m.relancer(0)
        m.relancer(0)
        m.ameliorer(0, 2, 1)
        m.relancer(0)
        m.ameliorer(0, 1, 2)
        self.assertEqual((j.energie, j.relances), (2, 1))
        m.acheter(0, 0, 4, 7)                    # l'astuce : poser puis revendre, pour vider la place
        m.revendre(0, "Garden Gnome")
        self.assertEqual((j.energie, j.main), (2, [None, None, "Leafblower"]))
        m.finir_manche(1)
        self.verifier(m, 10, 3, "Lobber Herbalist Leafblower")
        m.acheter(0, 1, 4, 7)
        m.ameliorer(0, 2, 2)
        m.relancer(0)
        m.acheter(0, 2, 2, 4)
        m.revendre(0, "Herbalist")
        m.ameliorer(0, 1, 1)
        m.finir_manche(0)
        self.verifier(m, 8, 4, "Gnome Leafblower Herbalist")
        m.acheter(0, 2, 4, 7)
        m.acheter(0, 0, 3, 7)
        m.relancer(0)
        m.ameliorer(0, 0, 1)
        m.poser_gear(0, "spicy_pepper", "Haymaker")
        m.finir_manche(0)
        self.verifier(m, 8, 5, "Gnome Herbalist Haymaker")
        m.ameliorer(0, 2, 2)
        m.ameliorer(0, 1, 1)
        m.relancer(0)
        m.ameliorer(0, 0, 2)
        self.assertEqual((j.energie, j.relances, m.manche), (0, 4, 5))
        m.finir_manche(1)
        self.assertEqual((m.fini(), m.gagnant()), (True, 1))

    def test_match_filme_gagne(self):
        """Filmé le 22/12/2026 sur Beaver Hideout."""
        m = self.match_filme("Beaver Hideout", ["Farmer", "Archer", "Haymaker", "Dart Thrower", "Scarecrow", "Garden Gnome"],
                             ["spicy_pepper", "honey_band_aid"],
                             "Scarecrow Scarecrow Gnome  Archer Haymaker Dart  Dart Archer  Farmer Gnome "
                             "Dart Farmer Scarecrow  Haymaker Haymaker Gnome  Scarecrow  Farmer Farmer")
        self.verifier(m, 3, 3, "Scarecrow Scarecrow Gnome")
        self.assertEqual(m.terrain(1, 0, 7), "E")        # l'eau est à gauche pour le joueur d'en face
        m.relancer(0)
        m.acheter(0, 1, 2, 4)
        m.revendre(0, "Haymaker")
        m.ameliorer(0, 0, 1)
        m.deplacer(0, "Farmer", 2, 5)
        m.deplacer(0, "Archer", 0, 7)
        m.finir_manche(1)
        self.verifier(m, 9, 4, "Dart Archer Dart")
        m.acheter(0, 2, 2, 7)
        m.ameliorer(0, 0, 1)
        m.finir_manche(0)
        self.verifier(m, 8, 6, "Farmer Archer Gnome")
        m.ameliorer(0, 0, 1)
        m.acheter(0, 2, 3, 7)
        m.relancer(0)
        m.ameliorer(0, 1, 2)
        m.relancer(0)
        m.ameliorer(0, 2, 1)
        m.finir_manche(0)
        self.verifier(m, 7, 6, "Haymaker Haymaker Scarecrow")
        m.acheter(0, 0, 2, 4)
        m.ameliorer(0, 1, 1)
        self.assertEqual(m.joueurs[0].energie, 1)
        m.finir_manche(0)
        self.assertEqual(m.gagnant(), 0)

    def test_achats_interdits(self):
        m = self.match_filme("Lineup", ["Lobber", "Farmer", "Leafblower", "Garden Gnome", "Haymaker", "Herbalist"],
                             ["honey_band_aid", "spicy_pepper"], "Farmer Haymaker Gnome")
        for action in ((m.acheter, 0, 0, 0, 7), (m.acheter, 0, 1, 2, 5), (m.ameliorer, 0, 1, 1),
                       (m.revendre, 0, "Farmer"), (m.poser_gear, 0, "piranha", "Farmer")):
            with self.assertRaises(ValueError):
                action[0](*action[1:])

    def test_reprendre_un_gear(self):
        """Possible pendant la préparation, plus après le début du combat."""
        m = self.match_filme("Lineup", ["Lobber", "Farmer", "Leafblower", "Gnome", "Haymaker", "Herbalist"],
                             ["honey_band_aid", "spicy_pepper"], "Farmer Haymaker Gnome Gnome")
        m.poser_gear(0, "honey_band_aid", "Farmer")
        m.reprendre_gear(0, "Farmer")
        self.assertEqual(sorted(m.joueurs[0].gears), ["honey_band_aid", "spicy_pepper"])
        m.poser_gear(0, "spicy_pepper", "Lobber")
        m.finir_manche(0)
        with self.assertRaises(ValueError):
            m.reprendre_gear(0, "Lobber")

    def test_bots(self):
        """Des matchs entiers entre bots : les règles tiennent, et l'énergie adverse se calcule juste."""
        h = random.Random(3)
        for i in range(12):
            decks = [self.deck(h.sample(sorted(self.couts), 6), h.sample(self.gears, 2)) for _ in (0, 1)]
            m = Match(self.stats, self.couts, self.cartes[h.choice(sorted(self.cartes))], decks, h.randrange)
            while not m.fini():
                bots.bot_hasard(m, i % 2)
                bots.bot_simple(m, 1 - i % 2)
                m.combattre()
                for camp in (0, 1):
                    j = m.joueurs[camp]
                    self.assertEqual(m.vue_adverse(1 - camp)["energie"], j.energie)
                    self.assertTrue(j.energie >= 0 and j.relances >= 0 and None not in j.main)
                    cases = [(u["x"], u["y"]) for u in j.unites]
                    self.assertEqual(len(cases), len(set(cases)))
                    self.assertTrue(all(4 <= y <= 7 and len(u["tiers"]) <= 2 for u in j.unites for y in [u["y"]]))
            self.assertLessEqual(len(m.resultats), 5)


@unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué (voir moteur/fabriquer.bat)")
class TestDonneesLorelei(unittest.TestCase):
    """Les fichiers des pages « Ses données », fabriqués par ia/statistiques.py."""

    DOSSIER = Path(__file__).parent / "static" / "ia" / "donnees"

    def lire(self, nom):
        return json.loads((self.DOSSIER / f"{nom}.json").read_text(encoding="utf-8"))

    def test_la_page_et_ses_fichiers(self):
        page = app.test_client().get("/ia/donnees")
        self.assertEqual(page.status_code, 200)
        general, unites = self.lire("general"), self.lire("unites")
        self.assertEqual([u["nom"] for u in unites], general["noms"])
        self.assertEqual(set(general["noms"]), set(stockage.charger()["tricksters"]))
        self.assertEqual([c["nom"] for c in self.lire("cartes")], list(stockage.lire_json("cartes.json", {})))
        self.assertEqual([g["cle"] for g in self.lire("gears")], general["gears"])
        for ligne in general["parties"]:
            self.assertTrue((self.DOSSIER / f"match-{ligne[0]}.json").is_file())
        # Tout le monde joue contre soi-même : la moyenne des unités est donc de 50 %.
        self.assertAlmostEqual(sum(u["victoires"] for u in unites) / 24, 0.5, delta=0.01)
        for i, u in enumerate(unites):
            self.assertAlmostEqual(sum(u["cases"]), 1, delta=0.01)
            for j, autre in enumerate(unites):
                self.assertEqual(u["duos"][j], autre["duos"][i])                  # un duo n'a pas de sens
                if i != j and u["duels"][j] is not None:
                    self.assertAlmostEqual(u["duels"][j], -autre["duels"][i], delta=0.02)   # ce que l'une gagne, l'autre le perd

    def test_les_matchs_commentes_se_rejouent(self):
        """Les combats montrés donnent le même gagnant et la même durée avec combat.py."""
        general, stats = self.lire("general"), {n: f for n, f in stockage.charger()["tricksters"].items()}
        cartes = list(stockage.lire_json("cartes.json", {}).values())
        for numero in range(0, 60, 6):
            match = self.lire(f"match-{numero}")
            for c in match["manches"]:
                equipes = []
                for camp in (0, 1):
                    for u, n, tiers, gear, *_ in c["equipes"][camp]:
                        x, y = n % 5, 4 + n // 5
                        equipes.append({"nom": general["noms"][u], "camp": camp, "x": 4 - x if camp else x, "y": 7 - y if camp else y,
                                        "tiers": [t for t in (1, 2, 3) if tiers >> (t - 1) & 1], "gear": general["gears"][gear - 1] if gear else None})
                combat_ = combat.Combat(stats, equipes, cartes[match["carte"]], premier=c["premier"], journal=False)
                self.assertEqual((combat_.jouer(), combat_.t), (c["gagnant"] if c["gagnant"] >= 0 else None, c["duree"]), f"match {numero}")

    def test_le_laboratoire_dit_la_meme_chose(self):
        """Les victoires de chaque unité, recomptées à partir du fichier du laboratoire."""
        octets = gzip.decompress((self.DOSSIER / "labo.bin.gz").read_bytes())
        n, manches, poses = (int.from_bytes(octets[i:i + 4], "little") for i in (0, 4, 8))
        self.assertEqual(len(octets), 12 + 19 * n + 4 * manches + 6 * poses)
        colonnes = [octets[12 + n * i:12 + n * (i + 1)] for i in range(19)]
        self.assertEqual(sum(colonnes[2]), manches)
        for i, u in enumerate(self.lire("unites")):
            pour = contre = 0
            for match in zip(*colonnes):
                a, b = i in match[3:9], i in match[11:17]
                if a != b and match[1]:
                    gagne = match[1] == (1 if a else 2)
                    pour, contre = pour + gagne, contre + (not gagne)
            self.assertAlmostEqual(pour / (pour + contre), u["victoires"], delta=0.03, msg=u["nom"])

    def test_l_estimation_des_decks(self):
        d = self.lire("decks")
        for i in range(24):
            for j in range(24):
                self.assertEqual(d["duos"][i][j], d["duos"][j][i])
                self.assertEqual(d["duels"][i][j], -d["duels"][j][i])
        # Jugée sur des matchs mis de côté : bien mieux qu'une pièce, et des pourcentages justes à 6 points près.
        self.assertGreater(d["bilan"]["juste"], 0.65)
        self.assertLess(d["bilan"]["perte"], d["bilan"]["unites_seules"])
        for dit, vrai, n in d["bilan"]["confiance"]:
            self.assertAlmostEqual(dit, vrai, delta=0.06)

    def test_elle_s_appelle_lorelei(self):
        dossier = Path(__file__).parent
        for fichier in [*dossier.glob("templates/*.html"), *dossier.glob("static/*.js")]:
            self.assertIsNone(re.search(r"\b[lL]['’]IA\b", fichier.read_text(encoding="utf-8")), fichier.name)


class TestMoteurRust(unittest.TestCase):
    """Le moteur Rust doit donner exactement les mêmes combats que combat.py."""

    def test_memes_combats(self):
        sys.path.insert(0, str(Path(__file__).parent / "moteur"))
        import comparer
        for graine in range(900_000, 900_300):
            self.assertIsNone(comparer.comparer(graine))


class TestPartieContreIA(unittest.TestCase):
    """ia/partie.py et ia/reflexion.py, comme la page « Jouer contre Lorelei » les utilise."""

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent / "ia"))
        import partie
        self.partie = partie
        donnees = stockage.charger()["tricksters"]
        self.depart = {"stats": {nom: {cle: f[cle] for cle in combat.INVOCATIONS["Skeleton"]} for nom, f in donnees.items()},
                       "couts": {nom: f["cout"] for nom, f in donnees.items()},
                       "carte": stockage.lire_json("cartes.json", {})["Lineup"]}

    def verifier_plan(self, m, camp, etape):
        """Rejoue le plan de Rust avec les vraies règles de match.py : un achat interdit serait refusé."""
        avant, apres, j = etape["avant"], etape["apres"], m.joueurs[camp]
        self.assertEqual((j.energie, j.relances, j.main), (avant["energie"], avant["relances"], avant["main"]))
        fin = {u["nom"]: u for u in apres["unites"]}
        for nom in self.partie.reflexion.jetees(etape):
            m.acheter(camp, j.main.index(nom), *m.cases_libres(camp)[0])
            m.revendre(camp, nom)
        for u in j.unites:
            if u["gear"] and u["gear"] != fin[u["nom"]]["gear"]:
                m.reprendre_gear(camp, u["nom"])
        # Deux unités peuvent échanger leurs cases : on les retire toutes du plateau, puis on les repose.
        bougent = [u for u in j.unites if (u["x"], u["y"]) != (fin[u["nom"]]["x"], fin[u["nom"]]["y"])]
        for u in bougent:
            u["x"] = u["y"] = -1
        for u in bougent:
            m.deplacer(camp, u["nom"], fin[u["nom"]]["x"], fin[u["nom"]]["y"])
        for nom, u in fin.items():
            if j.unite(nom) is None:
                m.acheter(camp, j.main.index(nom), u["x"], u["y"])
            for t in u["tiers"]:
                if t not in j.unite(nom)["tiers"]:
                    m.ameliorer(camp, j.main.index(nom), t)
            if u["gear"] and not j.unite(nom)["gear"]:
                m.poser_gear(camp, u["gear"], nom)
        self.assertEqual(j.energie, apres["energie"])

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_matchs_entiers(self):
        partie, reflexion = self.partie, self.partie.reflexion
        regles = moteur.regles(self.depart["stats"], self.depart["couts"], self.depart["carte"], partie.vue.DECK)
        poids = memoryview((Path(__file__).parent / "static" / "ia" / "cerveau.bin").read_bytes()).cast("f")
        ia = moteur.Ia(regles, poids)
        for graine in range(4):
            etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": graine})))
            while not etat["fini"]:
                for place, nom in enumerate(etat["main"]):       # le joueur pose ce qu'il peut
                    if nom and self.depart["couts"][nom] <= etat["energie"] and not any(u["nom"] == nom for u in etat["unites"]):
                        etat = json.loads(partie.agir(json.dumps(["acheter", place, *etat["libres"][0]])))
                        break
                reponse = ia.reflechir(json.loads(partie.situation()), 4, 40, 1, graine)
                essai = partie.m.copie()
                for etape in reflexion.lire_etapes(reponse):
                    if essai.joueurs[1].relances > etape["avant"]["relances"]:      # après une relance
                        essai.joueurs[1].relances -= 1
                        essai.joueurs[1].main = list(etape["avant"]["main"])
                    self.verifier_plan(essai, 1, etape)
                plans = json.loads(partie.jouer_ia(json.dumps(reponse)))
                self.assertEqual(plans[-1]["phrases"][-1], "Prêt")
                self.assertEqual(partie.m.equipe(1), essai.equipe(1))
                self.assertEqual(partie.m.joueurs[1].energie, essai.joueurs[1].energie)
                fait = json.loads(partie.combattre())
                etat = json.loads(partie.etat())
                self.assertEqual(etat["resultats"][-1], fait["gagnant"])
                # Le simulateur de la page doit montrer le même gagnant.
                combat.STATS.update(self.depart["stats"])
                vu = json.loads(combat.simuler(json.dumps({"equipes": fait["equipes"], "carte": self.depart["carte"], "premier": fait["premier"]})))
                self.assertEqual(vu["gagnant"], fait["gagnant"])

    def test_personne_ne_voit_les_achats_en_cours(self):
        self.partie.nouvelle(json.dumps({**self.depart, "graine": 1}))
        avant = self.partie.etat()
        bots.bot_simple(self.partie.m, 1)
        self.assertEqual(avant, self.partie.etat())              # le joueur ne voit pas ceux de Lorelei
        avant = self.partie.situation()
        bots.bot_simple(self.partie.m, 0)
        self.assertEqual(avant, self.partie.situation())         # et Lorelei ne voit pas ceux du joueur

    def test_achat_interdit(self):
        self.partie.nouvelle(json.dumps({**self.depart, "graine": 1}))
        with self.assertRaises(ValueError):
            self.partie.agir(json.dumps(["acheter", 0, 0, 0]))   # chez l'adversaire


if __name__ == "__main__":
    unittest.main()
