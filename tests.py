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

    def test_obstacle_casse_si_le_tour_est_long(self):
        # Le mur a un trou à droite. De la colonne 0, le tour est long : on casse la haie.
        mur = [".....", ".....", ".....", "HHHH.", ".....", ".....", ".....", "....."]
        c = self.jouer(self.unite("Farmer", 0, 0, 4), self.unite("Lobber", 1, 0, 0), carte=mur)
        self.assertNotIn((0, 3), c.terrain)
        # Avec un trou juste à côté du chemin, on passe par le trou.
        mur[3] = "H.HHH"
        c = self.jouer(self.unite("Farmer", 0, 0, 4), self.unite("Lobber", 1, 1, 0), carte=mur)
        self.assertIn((0, 3), c.terrain)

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
        self.assertFalse(c.recule(c.unites[0], (2, 5)))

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
