"""Vérifications automatiques. Pour les lancer : python tests.py

Elles utilisent un dossier temporaire : tes vraies données ne sont pas touchées.
"""

import gzip
import json
import random
import re
import shutil
import subprocess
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
from app import REFLEXION, app, bulles, colorer_effet, image, lire_entrainement, lire_ia, menu, recherche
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
        pages = ["/", "/film", "/404", "/combat.py", "/unites", "/regles-du-jeu", "/cartes", "/doutes", "/exercices", "/manches-perdues",
                 "/match.py", "/vue.py", "/reflexion.py", "/revue.py", "/partie.py", "/ia/direct", "/ia/direct.json"] + [f"/regles/{cle}" for cle in SECTIONS]
        pages += [f"/trickster/{nom}" for nom in stockage.charger()["tricksters"]]
        for page in pages:
            self.assertEqual(self.client.get(page).status_code, 200, page)
        self.assertEqual(self.client.get("/trickster/Inconnu").status_code, 404)

    def test_page_entrainement(self):
        notes = {"cycles": 1, "examens": {"comme le site": 0.6}, "duels": {"10,80,3,4,idées": {"matchs": 100, "points": 45}, "20,160,4,6,idées": {"matchs": 400, "points": 240},
                                                                           "10,80,3,4,pas encore": {"matchs": 0, "points": 0}}}
        lu = lire_entrainement(notes, "a\n\nb\n", time.time())
        self.assertEqual([(d["facon"], d["finale"], d["victoires"]) for d in lu["duels"]], [("idées", True, 0.6), ("idées", False, 0.45)])
        self.assertEqual((lu["cycle"], lu["matchs"], lu["journal"], lu["en_cours"]), (2, 500, ["a", "b"], True))
        self.assertFalse(lire_entrainement(notes, "", time.time() - 7200)["en_cours"])

    @unittest.skipUnless(lire_ia(), "Kregg pas encore mesuré")
    def test_menu(self):
        """Chaque lien du menu et de la recherche mène quelque part, et chaque page allume un onglet, un seul."""
        with app.test_request_context("/"):
            parties, trouve = menu(), recherche()
        adresses = {p["adresse"].split("#")[0] for partie in parties for p in partie["pages"]} | {a.split("#")[0] for *_, liens in trouve for _, a in liens}
        for adresse in adresses:
            page = self.client.get(adresse)
            self.assertEqual(page.status_code, 200, adresse)
            haut = page.text.split('id="recherche"')[0]
            self.assertEqual(haut.count('class="ici"'), 1, adresse)
        for page in ("/unites", "/cartes", "/doutes", "/regles/gears", "/regles/capacites", "/trickster/Garden Gnome", "/jouer", "/mes-matchs"):
            if self.client.get(page).status_code == 200:
                sous_menu = self.client.get(page).text.split('class="sous-menu"')[1].split("</nav>")[0]
                self.assertEqual(sous_menu.count('aria-current="page"'), 1, page)
        self.assertEqual(len(trouve), len({(sorte, nom) for sorte, nom, *_ in trouve}))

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
            testeurs = sortie / "testeurs"
            pages = list(sortie.rglob("*.html"))
            self.assertGreater(len(pages), 60)
            for page in pages:
                html = page.read_text(encoding="utf-8")
                self.assertNotIn("<form", html, page.name)  # lecture seule
                # Chaque lien interne doit mener à un fichier qui existe, dans la même version du site.
                version, prefixe = (testeurs, exporter.TESTEURS) if testeurs in page.parents else (sortie, exporter.PREFIXE)
                for lien in re.findall(r'(?:href|src)="(/[^"#]*)', html):
                    self.assertTrue(lien.startswith(prefixe + "/"), lien)
                    self.assertTrue(exporter.fichier_pour(lien.split("?")[0], version, prefixe).is_file(), lien)
            self.verifier_public(testeurs)
            self.verifier_complet(sortie)
        self.assertFalse(app.config["VERSION_WEB"] or app.config["LECTURE_SEULE"])

    def verifier_complet(self, sortie):
        """À l'accueil du site : la version complète, avec le simulateur, mais sans rien qui n'existe que sur le PC."""
        self.assertTrue({"index", "404", "unites", "cartes", "doutes", "exercices", "donnees", "ia", "jouer", "mes-matchs", "manches-perdues"} <= {f.stem for f in sortie.glob("*.html")})
        accueil = (sortie / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="simu"', accueil)
        self.assertNotIn('class="publique"', accueil)
        for page in sortie.glob("*.html"):
            self.assertNotIn("/ia/direct", page.read_text(encoding="utf-8"), page.name)

    def verifier_public(self, sortie):
        """La version des testeurs ne contient que le Wiki, « Jouer contre Kregg » et « Mes matchs »."""
        self.assertEqual({f.stem for f in sortie.glob("*.html")}, {"index", "404", "film", "jouer", "mes-matchs", "unites", "cartes"})
        self.assertEqual({f.name for f in sortie.iterdir() if f.is_dir()}, {"static", "trickster", "regles"})
        self.assertEqual([f.name for f in (sortie / "regles").iterdir()], ["gears.html"])
        self.assertEqual([f.name for f in (sortie / "static" / "ia" / "donnees").iterdir()], ["decks.json"])      # il compose son deck avec
        self.assertFalse([f.name for f in (sortie / "static").glob("donnees*")])
        for page in sortie.rglob("*.html"):
            html = page.read_text(encoding="utf-8")
            for mot in ("/donnees", "/doutes", "/exercices", "/ia/direct", "manches-perdues", "github.com", "statistiques", "Laboratoire"):
                self.assertNotIn(mot, re.sub(r"static/ia/donnees/decks", "", html), page.name)
            self.assertEqual(html.count('class="ici">'), 0 if page.stem in ("index", "404", "film") else 1, page.name)
            # Tout est en anglais : pas de mot français, et pas d'accent en dehors des données pour les programmes.
            texte = re.sub(r"<script.*?</script>|<[^>]+>", " ", html, flags=re.S)
            if page.stem != "film":          # le film cache tout ce qui n'est pas le combat, et ne s'ouvre pas seul (voir simulateur.html)
                self.assertNotRegex(texte, r"[éèêàâçùîôœ]|\b(les|des|une|avec|pour|dans|est|sur)\b", page.name)
            self.assertNotIn("fan-kit", html, page.name)
        self.assertIsNone(json.loads(re.search(r'id="donnees">(.*?)</script>', (sortie / "film.html").read_text(encoding="utf-8"), re.S)[1])["kregg"])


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
        """Filmé : un soin rend au moins 1 PV (Honey Band Aid : 3 % de 15 PV, soit 1 par attaque).
        Au-dessus, il garde ses virgules : le Farmer T1 rend 5,44 PV."""
        c = self.jouer(self.unite("Bucketeer", 0, 2, 4), self.unite("Lobber", 1, 2, 0))
        u = c.unites[0]
        c.temps_ecoule, u.vivant, u.pv, soins = False, True, 1, []
        for soin in (0.6, 0.6, 0.6, 4.2, 4.6):
            avant = u.pv
            c.soigner(u, soin)
            soins.append(round(u.pv - avant, 3))
        self.assertEqual(soins, [1, 1, 1, 4.2, 4.6])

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
            # Collapse a son propre test : le simulateur le suit jusqu'à 14 s, puis donne l'autre gagnant.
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
        for numero, film in ((10, 15350), (12, 15350), (13, 12100)):
            self.assertAlmostEqual(morts[numero], film, delta=60)

    def test_attend_l_ennemi_qui_se_pose(self):
        """Filmé : le Bucketeer saute avec Frog Charm, le Woodcarver et le Mossy Elk l'attendent."""
        c = self.combat_filme("Funnel", "Bucketeer 24 13 frog_charm, Slinger 17 1, Herbalist 37 2 acorn_bomb, "
                              "Assassin 35 2, Woodcarver 22 2 shell_sprout, Dart Thrower 10 1, "
                              "Frog Witch 31 3 piranha, Mossy Elk 12 1")
        self.assertEqual(self.trajet(c, 4)[:4], [(2, 3), (2, 4), (2, 5), (2, 6)])
        self.assertEqual(self.trajet(c, 7)[:4], [(1, 3), (1, 4), (1, 5), (1, 6)])

    def test_collapse_coup_par_coup(self):
        """Filmé deux fois, relu image par image le 23/12/2026 : tout concorde jusqu'à 14 s. Ensuite un
        squelette passe par 1a dans le film et par b1 ici, et le gagnant n'est plus le même (doute noté)."""
        c = self.combat_filme("Collapse", "Herbalist 06 13, Farmer 25 12 shadow_veil, Juggernut 34 13, "
                              "Lobber 46 2 spicy_pepper, Scarecrow 22 3, Batter 12 23 frog_charm, "
                              "Root Wizard 31 12, Frog Witch 01 1 acorn_bomb")
        # Le Batter accélère à chaque coup, et le bonus agit déjà sur la fin du geste.
        batter = [t / 1000 for t, degats in self.coups(c, 0) if degats == 3]
        film = [2.39, 3.64, 4.74, 5.74, 6.59, 7.49, 8.34, 8.99, 9.69, 10.29, 10.94, 11.49, 12.09, 12.64]
        self.assertEqual(len(batter), len(film))
        for ici, vu in zip(batter, film):
            self.assertAlmostEqual(ici, vu, delta=0.1)
        # Le Scarecrow frappe le Juggernut, choisi pendant son saut, et pas le Farmer arrivé entre-temps.
        coup = [l for l in c.journal if l[1] == "pv" and l[7] == 4 and l[6] < 0][0]
        self.assertEqual(coup[2], 2)
        self.assertAlmostEqual(coup[0], 3050, delta=100)
        # Toutes les places sont prises autour du Farmer : le squelette va vers l'Herbalist et l'achève.
        self.assertEqual(self.trajet(c, 8)[:5], [(1, 2), (0, 2), (0, 3), (0, 4), (0, 5)])
        fin = [l for l in c.journal if l[1:4] == ["pv", 0, 0]][0]
        self.assertEqual(fin[7], 8)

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

    def test_teleportation_contre_le_bord(self):
        """Filmé 11 fois : dans le dos de l'ennemi, en diagonale. S'il est contre le bord : à côté de lui,
        à droite, et à gauche seulement dans le coin."""
        for camp, ennemi, case in ((0, (0, 0), (1, 0)), (0, (1, 0), (2, 0)), (0, (2, 0), (3, 0)), (0, (3, 0), (4, 0)),
                                   (0, (4, 0), (3, 0)), (0, (0, 1), (1, 0)), (0, (2, 1), (1, 0)), (0, (4, 1), (3, 0)),
                                   (1, (2, 7), (1, 7)), (1, (3, 6), (4, 7)), (1, (0, 7), (1, 7))):
            c = self.jouer(self.unite("Assassin", camp, 2, 4 - camp, [2, 3]), self.unite("Farmer", 1 - camp, 2, 3 + camp),
                           self.unite("Herbalist", 1 - camp, *ennemi))
            self.assertEqual([tuple(l[3:5]) for l in c.journal if l[1] == "teleporte"][0], case, ennemi)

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

    def test_la_projection_passe_au_dessus_du_terrain(self):
        """Filmé 4 fois le 23/12/2026 : par-dessus le buisson, le rocher et l'eau. Trop court, elle retombe devant."""
        for carte, x, tiers, arrivee in (("Classic", 3, [1, 2], 0), ("Classic", 3, [2], 2),
                                         ("Gravel Patch", 0, [2], 1), ("Fishing Spots", 4, [1, 2], 0)):
            c = self.jouer(self.unite("Mossy Elk", 0, x, 4, tiers), self.unite("Bucketeer", 1, x, 3, [3]),
                           carte=stockage.lire_json("cartes.json", {})[carte])
            poussees = [tuple(ligne[3:5]) for ligne in c.journal if ligne[1] == "recule"]
            self.assertEqual(poussees[0], (x, arrivee), carte)

    def test_deux_coups_au_meme_instant(self):
        """Filmé 7 fois le 24/12/2026 : au même instant, les deux coups comptent et les deux unités meurent,
        même si l'une est plus proche du centre, et même si ce coup-là devait soigner le Farmer."""
        for nom, x, autre in (("Batter", 2, 2), ("Batter", 1, 2), ("Batter", 2, 3), ("Vagabond", 1, 2),
                              ("Farmer", 2, 2), ("Slinger", 2, 3)):
            c = self.jouer(self.unite(nom, 0, x, 4), self.unite(nom, 1, autre, 3))
            morts = [ligne[0] for ligne in c.journal if ligne[1] == "mort"]
            self.assertEqual(len(morts), 2, nom)
            self.assertEqual(morts[0], morts[1], nom)
            self.assertIsNone(c.gagnant, nom)

    def test_vitesse_des_tirs(self):
        """Filmé (12 combats) : deux tireurs visent la même unité, l'un collé, l'autre plus loin.
        On compare l'heure du premier coup et l'écart entre les deux."""
        for nom, x, y, premier, ecart in (("Slinger", 2, 6, 2.30, 0.25), ("Slinger", 2, 7, 2.30, 0.355),
                                          ("Slinger", 1, 7, 2.32, 0.385), ("Dart Thrower", 2, 6, 2.29, 0.21),
                                          ("Dart Thrower", 2, 7, 2.29, 0.29), ("Root Wizard", 2, 6, 2.45, 0.34),
                                          ("Root Wizard", 2, 7, 2.45, 0.48), ("Garden Gnome", 2, 6, 2.15, 0.36),
                                          ("Garden Gnome", 0, 4, 2.15, 0.27)):
            c = self.jouer(self.unite(nom, 0, 2, 4), self.unite(nom, 0, x, y), self.unite("Juggernut", 1, 2, 3))
            temps = [ligne[0] / 1000 for ligne in c.journal
                     if ligne[1:3] == ["pv", 2] and ligne[6] < 0 and ligne[0] > 1500]
            self.assertAlmostEqual(temps[0], premier, delta=0.051, msg=nom)
            self.assertAlmostEqual(temps[1] - temps[0], ecart, delta=0.051, msg=nom)

    def test_un_tireur_garde_sa_cible_a_egalite(self):
        """Filmé deux fois : l'Hexcaster marche vers le Mossy Elk. Arrivé à portée, le Woodcarver est aussi
        proche, mais il vise le Mossy Elk. Si on échange les deux ennemis, il vise le Woodcarver."""
        for gauche, droite in (("Woodcarver", "Mossy Elk"), ("Mossy Elk", "Woodcarver"), ("Farmer", "Farmer")):
            c = self.jouer(self.unite("Hexcaster", 0, 0, 6), self.unite(gauche, 1, 3, 0),
                           self.unite(droite, 1, 4, 1))
            coup = [ligne for ligne in c.journal if ligne[1] == "pv" and ligne[7] == 0][0]
            self.assertEqual(coup[2], 2, droite)
            self.assertAlmostEqual(coup[0] / 1000, 3.82, delta=0.06)

    def test_strawman_filme(self):
        """Filmé : le Strawman part aussitôt, saute toutes les 0,7 s et frappe comme prévu."""
        c = self.jouer(self.unite("Batter", 0, 2, 4, gear="strawman"), self.unite("Archer", 1, 2, 3),
                       self.unite("Hexcaster", 1, 0, 0))
        self.assertEqual(self.trajet(c, 3)[:2], [(1, 3), (1, 2)])
        coup = [ligne for ligne in c.journal if ligne[1] == "pv" and ligne[7] == 3][0]
        self.assertAlmostEqual(coup[0] / 1000, 7.6, delta=0.06)

    def test_enracine_tape_la_haie_la_plus_en_avant(self):
        """Filmé 8 fois : un Farmer enraciné par le Root Wizard T3, avec plusieurs haies autour de lui."""
        cartes = stockage.lire_json("cartes.json", {})
        for carte, moi, wizard, lobber, haie in (
                ("Funnel", (0, 1, 4), (2, 4), (2, 0), [0, 3]), ("Hoops", (0, 0, 4), (1, 4), (2, 0), [0, 5]),
                ("Overgrowth", (0, 2, 7), (3, 7), (2, 0), [3, 6]), ("Overgrowth", (0, 2, 5), (1, 5), (2, 0), [1, 6]),
                ("Funnel", (0, 3, 4), (2, 4), (0, 0), [4, 3]), ("Beaver Hideout", (0, 2, 4), (1, 4), (2, 0), [3, 3]),
                ("Beaver Hideout", (1, 2, 3), (1, 3), (2, 7), [3, 4]),
                ("Beaver Hideout", (1, 4, 3), (3, 2), (2, 7), [3, 4])):
            camp, x, y = moi
            c = self.jouer(self.unite("Farmer", camp, x, y), self.unite("Root Wizard", camp, *wizard, [3]),
                           self.unite("Lobber", 1 - camp, *lobber), carte=cartes[carte])
            touchees = [ligne[2:4] for ligne in c.journal if ligne[1] == "terrain"]
            self.assertEqual([t for t in touchees if cartes[carte][t[1]][t[0]] == "H"][0], haie, carte)

    def test_les_pv_ont_des_virgules(self):
        """Filmé : un coup de 3 sur 50 % de Defense retire 1,5 PV. La barre montre 25, 23, 22 puis 20."""
        def barre(camp, *unites):
            c = self.jouer(*unites)
            n = [u.camp for u in c.unites].index(camp)
            return [ligne[3] for ligne in c.journal if ligne[1:3] == ["pv", n]]
        vus = barre(0, self.unite("Bucketeer", 0, 2, 4, gear="magical_hourglass"), self.unite("Juggernut", 1, 2, 3))
        self.assertEqual(vus[:5], [25, 23, 22, 20, 18])
        # Le Bucketeer tombe à un demi-PV : il est encore en vie, il faut un coup de plus.
        vus = barre(1, self.unite("Batter", 0, 2, 4, gear="honey_band_aid"), self.unite("Bucketeer", 1, 2, 3))
        self.assertEqual(vus, [25, 23, 22, 19, 16, 13, 10, 7, 4, 1, 0])
        # Farmer T1 : 5,44 PV par soin, sans arrondi.
        vus = barre(0, self.unite("Farmer", 0, 2, 4, [1]), self.unite("Bucketeer", 1, 2, 3, [1]))
        self.assertEqual(vus[:15], [32, 30, 28, 33, 31, 29, 27, 25, 31, 29, 27, 25, 30, 28, 26])

    def test_spicy_pepper_coup_par_coup(self):
        """Filmé avec cinq unités : les PV de l'ennemi après chaque coup."""
        for nom, ennemi, tiers, film in (
                ("Farmer", "Juggernut", [], [32, 29, 27, 23, 21, 17]), ("Batter", "Juggernut", [], [31, 27, 22, 17, 12, 6]),
                ("Vagabond", "Farmer", [1], [25, 16, 12, 1]), ("Bucketeer", "Mossy Elk", [], [34, 32, 29, 27, 24, 21])):
            c = self.jouer(self.unite(nom, 0, 2, 4, gear="spicy_pepper"), self.unite(ennemi, 1, 2, 3, tiers))
            vus = [ligne[3] for ligne in c.journal if ligne[1:3] == ["pv", 1] and ligne[6] < 0]
            for ici, vu in zip(vus, film):
                self.assertAlmostEqual(ici, vu, delta=1, msg=nom)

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

    def test_chapeau_sous_le_frog_charm(self):
        """Dit par le joueur (match du 23/12/2026 à Gravel Patch) : le chapeau passe sous une unité qui saute."""
        for y in (4, 5, 6):
            c = self.jouer(self.unite("Woodcarver", 0, 2, y, gear="frog_charm"), self.unite("Garden Gnome", 1, 2, 0))
            self.assertEqual([k for k in self.coups(c, 0) if k[0] < 1700], [])
        # Celle qui est derrière, elle, le prend.
        c = self.jouer(self.unite("Woodcarver", 0, 2, 4, gear="frog_charm"), self.unite("Farmer", 0, 2, 7), self.unite("Garden Gnome", 1, 2, 0))
        self.assertEqual(self.coups(c, 1)[0][1], 12)

    def test_go_lents_sous_le_frog_charm(self):
        """Dit par le joueur (24/12/2026) : ni la roulade du Haymaker ni l'Acorn Bomb ne touchent une unité qui saute."""
        for y in (4, 5, 6):
            for tiers in ([], [1], [2], [3]):
                c = self.jouer(self.unite("Woodcarver", 0, 2, y, gear="frog_charm"), self.unite("Haymaker", 1, 2, 3, tiers))
                self.assertEqual([k for k in self.coups(c, 0) if k[0] < 1700], [], (y, tiers))
            c = self.jouer(self.unite("Woodcarver", 0, 2, y), self.unite("Haymaker", 1, 2, 3))
            self.assertEqual(self.coups(c, 0)[0][1], 5)                      # sans le Frog Charm, il est touché
        # La bombe tombe trois cases devant, là où la grenouille atterrit.
        for gear, touche in (("frog_charm", []), (None, [6])):
            c = self.jouer(self.unite("Woodcarver", 0, 2, 6, gear=gear), self.unite("Batter", 1, 2, 0 if gear else 3, gear="acorn_bomb"))
            self.assertEqual([d for t, d in self.coups(c, 0) if t < 1500], touche)
        # Enracinée, elle ne saute pas : la roulade la touche.
        c = self.jouer(self.unite("Woodcarver", 0, 2, 4, gear="frog_charm"), self.unite("Haymaker", 1, 2, 3), self.unite("Root Wizard", 1, 2, 0))
        self.assertIn(5, [d for t, d in self.coups(c, 0) if t < 1500])

    def test_haymaker_et_grenouille_sur_la_meme_case(self):
        """Filmé le 24/12/2026 : (ligne du Haymaker, ligne de la grenouille, où ils finissent, qui est touché le premier)."""
        for foin, grenouille, fin_foin, fin_grenouille, premier in (
                (1, 7, 5, 3, 1),         # même case d'arrivée : chacun rebondit devant lui, personne n'est poussé
                (2, 5, 6, 2, 0),         # il finit sur la case qu'elle quitte : elle est encore prise, il rebondit
                (2, 6, 5, 3, 1)):        # ils se croisent ; il va vers elle avant qu'elle puisse bouger
            c = self.jouer(self.unite("Woodcarver", 0, 1, grenouille, gear="frog_charm"), self.unite("Haymaker", 1, 1, foin))
            places = {}
            for k in c.journal:
                if k[1] in ("saut", "roule", "recule") and k[0] < 1500:
                    places[k[2]] = k[4]
            self.assertEqual(places, {0: fin_grenouille, 1: fin_foin}, (foin, grenouille))
            coups = [(t, n) for n in (0, 1) for t, d in self.coups(c, n)]
            self.assertGreater(min(coups)[0], 2000)                    # aucun dégât pendant la roulade
            self.assertEqual(min(coups)[1], premier, (foin, grenouille))

    def test_case_reservee_par_une_grenouille(self):
        """Une troisième unité cherche son chemin par la case où une grenouille et un Haymaker devaient tomber (arrêtait le programme)."""
        equipes = [{"nom": n, "camp": c, "x": x, "y": y, "tiers": t, "gear": g} for n, c, x, y, t, g in (
            ("Farmer", 0, 0, 6, [2, 3], "frog_charm"),
            ("Bucketeer", 0, 3, 6, [2, 3], "turtle_charm"),
            ("Dart Thrower", 0, 3, 5, [], "turtle_charm"),
            ("Assassin", 1, 0, 2, [], "strawman"),
            ("Haymaker", 1, 0, 0, [1, 2], "magical_hourglass"),
            ("Hunter", 1, 3, 0, [1], "honey_band_aid"),
            ("Root Wizard", 1, 4, 1, [1, 2, 3], "acorn_bomb"),
            ("Beekeeper", 1, 2, 3, [1, 2, 3], "honey_band_aid"))]
        combat.Combat(stockage.charger()["tricksters"], equipes, ["....E", "..E..", "....H", "HE...", "HE...", "....H", "..E..", "....E"], -1, 0).jouer()

    def test_haymaker_compte_chaque_ennemi_traverse(self):
        """Filmé le 24/12/2026 : deux ennemis traversés, le bonus de T1 ou T2 compte deux fois."""
        for tiers, degats, pv in (([1], 6, 34), ([2], 4, 50)):
            c = self.jouer(self.unite("Haymaker", 1, 1, 2, tiers), self.unite("Farmer", 0, 1, 4), self.unite("Woodcarver", 0, 1, 5))
            self.assertEqual([d for t, d in self.coups(c, 2)][:2], [5, degats])
            self.assertEqual(max(k[4] for k in c.journal if k[1] == "pv" and k[2] == 0), pv)

    def test_chapeau_contre_un_haymaker_qui_roule(self):
        """Filmé dans les deux sens : collés, le chapeau le rate ; avec 1 ou 3 cases d'écart, il le touche."""
        for ligne, touche in ((4, False), (5, True), (7, True)):
            c = self.jouer(self.unite("Garden Gnome", 0, 1, ligne), self.unite("Haymaker", 1, 1, 3))
            self.assertEqual([d for t, d in self.coups(c, 1) if t < 1500], [12] if touche else [], ligne)
            c = self.jouer(self.unite("Haymaker", 0, 3, 4), self.unite("Garden Gnome", 1, 3, 7 - ligne))
            self.assertEqual([d for t, d in self.coups(c, 0) if t < 1500], [12] if touche else [], ligne)

    def test_haymaker_etourdi_en_roulant(self):
        """Match du 23/12/2026 contre Kregg : étourdi par le chapeau, il s'arrête en 2b (filmé 5 fois).

        Il a atteint 1b, mais le Woodcarver qui en part en sautant la garde encore. Il ne touche donc pas le Scarecrow de b1."""
        equipes = [self.unite("Garden Gnome", 0, 1, 5, [2]), self.unite("Scarecrow", 0, 1, 4), self.unite("Haymaker", 1, 1, 1)]
        c = self.jouer(*equipes, self.unite("Woodcarver", 1, 1, 3, gear="frog_charm"))
        self.assertEqual([k[3:5] for k in c.journal if k[1] == "recule" and k[2] == 2], [[1, 2]])
        self.assertFalse([k for k in c.journal if k[1] == "recule" and k[2] == 1])          # le Scarecrow n'est pas poussé
        c = self.jouer(*equipes)                                                             # sans Woodcarver : 1b est libre
        self.assertEqual([k[3:5] for k in c.journal if k[1] == "recule" and k[2] == 2], [[1, 3]])
        equipes[0]["tiers"] = []                                                             # sans le T2, il finit sa roulade
        c = self.jouer(*equipes)
        self.assertTrue([k for k in c.journal if k[1] == "recule" and k[2] == 1])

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
            self.assertLess(premier, 3750, (a, b))      # au dernier film : 0,7 s plus tôt dans le jeu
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

    def test_dix_huit_placements_de_squelettes(self):
        """Filmés exprès le 23/12/2026 (Frog Witch T1 T3) : bords, coins et cases prises par une
        unité. Sorcière, Lobber, autre unité, trous vus dans le jeu."""
        n = lambda c: ("abcde".index(c[0]), int(c[1]) + 3) if c[0] in "abcde" else ("abcde".index(c[1]), 4 - int(c[0]))
        for sorciere, lobber, autre, trous in (
            ("a4", "2a", None, "a2 a3 b3 b4"), ("a4", "2c", None, "a2 a4 b1 b3"),
            ("a4", "1e", None, "a2 a4 b1 b3"), ("b4", "2b", None, "a4 b3 c3 c4"),
            ("b4", "2e", None, "a3 b2 b4 c3"), ("c4", "2a", None, "b3 c2 c4 d3"),
            ("c4", "2e", None, "b3 c2 c4 d3"), ("d4", "2a", None, "c3 d2 d4 e3"),
            ("e4", "2e", None, "d3 d4 e2 e3"), ("e4", "1a", None, "d1 d3 e2 e4"),
            ("a2", "2c", None, "1b a1 a3 b2"), ("a2", "2e", None, "a2 b1 b3 c2"),
            ("e2", "2c", None, "1d d2 e1 e3"), ("e2", "1a", None, "1d d2 e1 e3"),
            ("c4", "2c", ("Seedling", "b4", [2]), "b4 c3 d3 d4"),
            ("c4", "2c", ("Hexcaster", "c3", []), "b4 c2 d3 d4"),
            ("a4", "2c", ("Hexcaster", "b4", []), "a2 a4 b1 c2"),
            ("a3", "2d", ("Hexcaster", "a2", []), "a3 b4 c1 c3"),
        ):
            unites = [self.unite("Frog Witch", 0, *n(sorciere), [1, 3])]
            if autre:
                unites.append(self.unite(autre[0], 0, *n(autre[1]), autre[2]))
            c = self.jouer(*unites, self.unite("Lobber", 1, *n(lobber)))
            vus = [l[3] for l in c.journal if l[1:3] == ["zone", "trou"]][0]
            self.assertEqual({tuple(k) for k in vus}, {n(k) for k in trous.split()}, sorciere + " " + lobber)

    def test_un_squelette_contourne_des_son_premier_pas(self):
        """Filmé 3 fois le 23/12/2026 : le squelette de droite, bloqué par celui de d3 et par la
        sorcière, part tout de suite par la colonne e et finit à côté de l'ennemi."""
        for nom, trajet in (("Herbalist", [(4, 7), (4, 6), (4, 5), (4, 4), (4, 3), (3, 3)]),
                            ("Forest Spirit", [(4, 7), (4, 6), (4, 5), (4, 4)]),
                            ("Hexcaster", [(4, 7), (4, 6), (4, 5), (4, 4), (4, 3), (3, 3)])):
            c = self.jouer(self.unite("Frog Witch", 0, 2, 7, [1]), self.unite(nom, 1, 2, 3, [1, 2]))
            self.assertEqual(self.trajet(c, 3), trajet, nom)

    def test_marche_acceleree(self):
        """Filmé le 23/12/2026 : temps entre deux sauts, sans et avec un bonus de vitesse."""
        for nom, tiers, gear, temps in (("Vagabond", [], None, 750), ("Vagabond", [1], None, 700),
                                        ("Haymaker", [3], None, 500), ("Batter", [], "sun_dagger", 350)):
            c = self.jouer(self.unite("Lobber", 0, 2, 7), self.unite(nom, 1, 2, 0, tiers, gear))
            sauts = [l[0] for l in c.journal if l[1] == "saut" and l[2] == 1]
            self.assertAlmostEqual((sauts[2] - sauts[0]) / 2, temps, delta=50, msg=nom)

    def temps_du_mot(self, c, numero, mot="SPECIAL!"):
        return [l[0] for l in c.journal if l[1:4] == ["mot", numero, mot]]

    def test_sorciere_etourdie_les_trous_se_referment(self):
        """Filmé le 23/12/2026 : le Juggernut l'étourdit pendant que les trous s'ouvrent. Aucun
        squelette ne sort, et elle recommence dès qu'elle bouge de nouveau."""
        c = self.jouer(self.unite("Frog Witch", 0, 2, 7, [3]), self.unite("Juggernut", 1, 2, 3, [2]))
        trous = [l[0] for l in c.journal if l[1:3] == ["zone", "trou"]]
        self.assertEqual(trous[:3], [3400, 6300, 8700])
        self.assertEqual([l[0] for l in c.journal if l[1] == "invoque"][:4], [4000, 4000, 9300, 9300])

    def test_cible_choisie_au_moment_du_saut(self):
        """Filmé le 23/12/2026 : chaque unité seule contre deux, et le premier ennemi qu'elle touche."""
        u = self.unite
        for moi, a, b, touche in (
            (("Beekeeper", 1, 5), ("Hunter", 0, 3), ("Farmer", 1, 2), "Hunter"),
            (("Seedling", 2, 7), ("Bucketeer", 0, 1), ("Batter", 3, 1), "Batter"),
            (("Scarecrow", 4, 4), ("Beekeeper", 4, 1), ("Juggernut", 3, 2), "Juggernut"),
            (("Dart Thrower", 1, 6), ("Farmer", 3, 2), ("Hexcaster", 4, 3), "Farmer"),
            (("Hunter", 3, 7), ("Batter", 4, 0), ("Beekeeper", 0, 1), "Batter"),
            (("Hexcaster", 0, 6), ("Herbalist", 3, 3), ("Juggernut", 1, 1), "Herbalist"),
            (("Dart Thrower", 4, 6), ("Archer", 2, 2), ("Woodcarver", 1, 1), "Archer"),
            (("Archer", 0, 7), ("Beekeeper", 2, 0), ("Dart Thrower", 4, 2), "Dart Thrower"),
            (("Hexcaster", 2, 5), ("Slinger", 3, 0), ("Dart Thrower", 0, 1), "Dart Thrower"),
            (("Hunter", 4, 7), ("Slinger", 0, 2), ("Hexcaster", 2, 0), "Slinger"),
            (("Dart Thrower", 1, 7), ("Slinger", 1, 2), ("Archer", 0, 3), "Archer"),
            (("Dart Thrower", 2, 6), ("Batter", 3, 2), ("Hexcaster", 4, 3), "Hexcaster"),
            (("Hexcaster", 3, 6), ("Farmer", 4, 0), ("Archer", 2, 0), "Farmer"),
        ):
            c = self.jouer(u(moi[0], 0, *moi[1:]), u(a[0], 1, *a[1:]), u(b[0], 1, *b[1:]))
            coup = [l for l in c.journal if l[1] == "pv" and l[7] == 0 and l[6] < 0][0]
            self.assertEqual(c.unites[coup[2]].nom, touche, moi)

    def test_attendre_une_case_ou_faire_le_tour(self):
        """Filmé le 23/12/2026 (Training Field). Une unité au contact entre dans la case que son allié
        quitte à l'instant ; si l'allié y saute pour frapper, c'est un mur : elle fait le tour."""
        u = self.unite
        lobber = u("Lobber", 0, 2, 4)
        for equipes, numero, chemin in (
            ((lobber, u("Juggernut", 1, 0, 2), u("Vagabond", 1, 0, 3, [1]), u("Farmer", 1, 2, 3)), 1, [(0, 3)]),
            ((lobber, u("Batter", 1, 0, 2), u("Vagabond", 1, 0, 3), u("Farmer", 1, 2, 3)), 1, [(0, 3)]),
            ((lobber, u("Farmer", 1, 4, 2), u("Batter", 1, 4, 3), u("Scarecrow", 1, 2, 3)), 1, [(4, 3)]),
            ((lobber, u("Mossy Elk", 1, 0, 2), u("Batter", 1, 0, 3)), 1, [(1, 2)]),
            ((u("Hunter", 0, 2, 5), u("Bucketeer", 1, 1, 2), u("Farmer", 1, 1, 3), u("Batter", 1, 3, 3)),
             1, [(2, 2)]),
        ):
            c = self.jouer(*equipes)
            self.assertEqual(self.trajet(c, numero)[:len(chemin)], chemin, equipes[numero]["nom"])

    def test_suivre_un_allie_qui_part(self):
        """Filmé le 23/12/2026 (7 combats) : on entre aussitôt dans la case quittée si on n'est pas plus
        rapide que celui qui part. Sinon, on part 0,6 s après lui."""
        u = self.unite
        for suit, part, attente in (("Juggernut", "Vagabond", 50), ("Vagabond", "Batter", 50),
                                    ("Batter", "Vagabond", 600), ("Woodcarver", "Vagabond", 600)):
            c = self.jouer(u("Lobber", 0, 2, 4), u(suit, 1, 0, 2), u(part, 1, 0, 3), u("Farmer", 1, 2, 3))
            sauts = [[l for l in c.journal if l[1] == "saut" and l[2] == n][0] for n in (1, 2)]
            self.assertEqual([tuple(l[3:5]) for l in sauts], [(0, 3), (1, 3)], suit)
            self.assertEqual(sauts[0][0] - sauts[1][0], attente, suit)

    def test_tir_annule_quand_la_cible_est_projetee(self):
        """Filmé le 23/12/2026 (Classic) : le Mossy Elk projette le Bucketeer que le Slinger visait.
        Le Slinger annule son tir, avance en e2 et tire sur le Juggernut."""
        c = self.combat_filme("Classic", "Mossy Elk 24 23, Lobber 07 1, Slinger 46 13, "
                                         "Juggernut 13 3, Hexcaster 20 1, Bucketeer 33 2")
        self.assertEqual(self.trajet(c, 2), [(4, 5)])
        self.assertEqual(c.gagnant, 0)

    def test_bonus_du_slinger(self):
        """Filmé le 23/12/2026 : avec son T1, le bonus de vitesse compte dès le coup qui le donne."""
        c = self.jouer(self.unite("Slinger", 0, 2, 7, [1]), self.unite("Juggernut", 1, 2, 0, [1]))
        for (temps, _), film in zip(self.coups(c, 1), (3.35, 4.6, 5.7, 6.75, 7.85, 8.85, 9.75)):
            self.assertAlmostEqual(temps / 1000, film, delta=0.25)

    def test_personne_n_attend_une_unite_qui_rebondit(self):
        """Filmé le 23/12/2026 : le Scarecrow (Frog Charm) rebondit sur le Juggernut. Ses voisins ne
        l'attendent pas : le Dart Thrower avance et tue la Frog Witch avant ses squelettes. Le Juggernut,
        provoqué, le croit encore en b2 : il avance, puis fait le tour sans repasser par sa case."""
        u = self.unite
        c = self.jouer(u("Frog Witch", 0, 0, 6, [1], "shell_sprout"), u("Batter", 0, 2, 6, [1]),
                       u("Leafblower", 0, 3, 5, [3]), u("Scarecrow", 0, 1, 5, [1], "frog_charm"),
                       u("Haymaker", 1, 3, 0, [2]), u("Dart Thrower", 1, 0, 1, [], "sun_dagger"),
                       u("Juggernut", 1, 1, 2), u("Farmer", 1, 4, 3, [2], "shadow_veil"))
        self.assertEqual(self.trajet(c, 5), [(0, 2)])
        self.assertEqual(self.trajet(c, 6)[:3], [(1, 3), (2, 3), (2, 2)])
        self.assertFalse([l for l in c.journal if l[1] == "invoque"])
        self.assertEqual([v.nom for v in c.unites if v.vivant], ["Farmer"])

    def test_sorciere_tuee_les_trous_se_referment(self):
        """Filmé 5 fois le 23/12/2026 : tuée pendant que les trous s'ouvrent, aucun squelette ne sort."""
        c = self.jouer(self.unite("Frog Witch", 0, 0, 5, [1]), self.unite("Slinger", 0, 4, 7),
                       self.unite("Woodcarver", 1, 2, 2, [1]), self.unite("Dart Thrower", 1, 2, 1, [2]))
        trou = [l[0] for l in c.journal if l[1:3] == ["zone", "trou"]][0]
        mort = [l[0] for l in c.journal if l[1] == "mort" and l[2] == 0][0]
        self.assertTrue(trou < mort < trou + 600)
        self.assertFalse([l for l in c.journal if l[1] == "invoque"])

    def test_forest_spirit_accelere_apres_son_geste(self):
        """Filmé deux fois : l'accélération arrive 0,6 s après le début du SPECIAL!, le tir suivant
        1,8 s après le tir précédent."""
        c = self.jouer(self.unite("Frog Witch", 0, 2, 7, [1]), self.unite("Forest Spirit", 1, 2, 3, [1, 2]))
        special = self.temps_du_mot(c, 1)[0]
        effet = [l[0] for l in c.journal if l[1] == "effet" and l[2] == 1][0]
        self.assertEqual(effet - special, 600)
        tirs = [l[0] for l in c.journal if l[1] == "tir" and l[2] == 1]
        self.assertAlmostEqual((tirs[4] - tirs[3]) / 1000, 1.8, delta=0.1)

    def test_etourdie_avant_le_depart(self):
        """Filmé avec la bombe du Garden Gnome T2 : après l'étourdissement, la sorcière agit une fois
        à la fois (le simulateur la faisait jouer en double). Le Forest Spirit l'accélère, elle,
        et pas un squelette pourtant plus proche. Sun Dagger fait aussi sortir les squelettes plus tôt."""
        c = self.jouer(self.unite("Frog Witch", 0, 3, 7, [1, 3], "sun_dagger"),
                       self.unite("Forest Spirit", 0, 1, 4, [2]), self.unite("Slinger", 1, 3, 0, [1, 2]),
                       self.unite("Garden Gnome", 1, 3, 1, [2]))
        # Son 3e sort part à 10,2 s dans le film et 1,1 s plus tard ici : doute « cas-rates ».
        for temps, film in zip(self.temps_du_mot(c, 0), (4.0, 6.1)):
            self.assertAlmostEqual(temps / 1000, film, delta=0.35)
        self.assertEqual(len(self.temps_du_mot(c, 0)), 3)
        self.assertEqual([l[0] for l in c.journal if l[1] == "invoque"][0], 4250)
        self.assertEqual([l[2] for l in c.journal if l[1] == "effet" and l[3] == "vitesse" and l[5] == 0.5], [1, 0])

    def test_mana_et_sablier(self):
        """Filmé, barre de mana lue image par image : avec Magical Hourglass, les 14 mana de la Frog
        Witch T3 arrivent en 7 s au lieu de 4."""
        c = self.jouer(self.unite("Frog Witch", 0, 3, 6, [1, 3], "magical_hourglass"),
                       self.unite("Farmer", 1, 0, 3, [2]))
        for temps, film in zip(self.temps_du_mot(c, 0), (4.35, 8.35)):
            self.assertAlmostEqual(temps / 1000, film, delta=0.2)

    def test_malediction_t3_coupe_le_mana(self):
        """Filmé : maudit par l'Hexcaster T3, le Mossy Elk T2 ne gagne plus que le mana des coups.
        Son 2e SPECIAL! part vers 9,1 s et non à 7,2 s."""
        c = self.combat_filme("Classic", "Hexcaster 17 23, Batter 24 12, Root Wizard 37 1, "
                              "Leafblower 11 13, Mossy Elk 32 2, Lobber 40 3")
        elk = [u.id for u in c.unites if u.nom == "Mossy Elk"][0]
        self.assertAlmostEqual(self.temps_du_mot(c, elk)[1] / 1000, 9.15, delta=0.05)     # refilmé le 25/12/2026

    def test_mossy_elk_apres_son_special(self):
        """Filmé : après avoir repoussé le Scarecrow, il avance avant que celui-ci revienne. Son
        premier coup suivant part plus vite."""
        c = self.jouer(self.unite("Scarecrow", 0, 1, 7), self.unite("Mossy Elk", 1, 1, 3, [2]))
        self.assertEqual(self.trajet(c, 1)[:3], [(1, 4), (1, 5), (1, 6)])
        self.assertEqual(self.trajet(c, 0)[:1], [(1, 6)])
        pousse = [l[0] for l in c.journal if l[1] == "recule"][0]
        suivant = [t for t, _ in self.coups(c, 0) if t > pousse][0]
        self.assertAlmostEqual((suivant - pousse) / 1000, 0.65 + 0.7 + 0.9, delta=0.1)

    def test_cibles_des_feuilles(self):
        """Filmé : le Leafblower T2 touche des squelettes sortis juste après le début de son geste."""
        c = self.jouer(self.unite("Frog Witch", 0, 4, 5, [1]), self.unite("Mossy Elk", 0, 4, 6, [2]),
                       self.unite("Leafblower", 1, 1, 0, [1, 2]))
        touches = sorted(c.unites[l[2]].nom for l in c.journal
                         if l[1] == "pv" and l[6] == -10 and l[7] == 2 and l[0] < 11600)
        self.assertEqual(touches, ["Frog Witch", "Mossy Elk", "Skeleton", "Skeleton"])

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

    def pose(self, texte):
        """« Haymaker T1+sun_dagger@b2; Leafblower@2e » : les cases comme dans le jeu (a1 chez toi, 1a en face)."""
        equipes = []
        for bout in texte.split(";"):
            qui, case = bout.strip().split("@")
            qui, _, gear = qui.partition("+")
            mots = qui.split()
            tiers = [int(m[1]) for m in mots if m in ("T1", "T2", "T3")]
            camp = 0 if case[0].isalpha() else 1
            x, y = (case[0], int(case[1]) + 3) if camp == 0 else (case[1], 4 - int(case[0]))
            equipes.append(self.unite(" ".join(m for m in mots if m not in ("T1", "T2", "T3")), camp,
                                      "abcde".index(x), y, tiers, gear or None))
        return self.jouer(*sorted(equipes, key=lambda u: u["camp"]),
                          carte=stockage.lire_json("cartes.json", {})["Training Field"])

    def recus(self, c, numero):
        """Les secondes où cette unité perd des PV."""
        return [l[0] / 1000 for l in c.journal if l[1:3] == ["pv", numero] and l[6] < 0]

    def assertProches(self, ici, film, delta, titre=""):
        self.assertGreaterEqual(len(ici), len(film), titre)
        for a, b in zip(ici, film):
            self.assertAlmostEqual(a, b, delta=delta, msg=f"{titre} {ici[:len(film)]} {film}")

    def test_haymaker_filme_le_25_12(self):
        """Filmé le 25/12/2026. Son premier coup après une marche prend 0,1 s de plus. En T3, il ralentit
        dès le geste en cours quand il passe sous la moitié de ses PV (le 3e coup)."""
        for texte, numero, film in (
            ("Haymaker@c1; Juggernut@4a", 1, [2.78, 3.99, 5.25]),
            ("Haymaker@c2; Juggernut@4c", 1, [2.76, 4.0, 5.23]),
            ("Haymaker+sun_dagger@c1; Juggernut@4a", 1, [2.01, 2.6, 3.21, 3.81, 4.4, 5.01, 5.59]),
            ("Haymaker T3@c1; Bucketeer@3b; Garden Gnome@4c", 2, [1.78, 2.8, 4.0]),
            ("Haymaker T3@c1; Bucketeer@3b; Garden Gnome T2@4c", 2, [1.84, 2.81, 4.03, 5.26]),
            ("Haymaker T3@c1; Scarecrow@3b; Garden Gnome@4c", 2, [1.8, 2.79, 4.02]),
            ("Haymaker T3@b2; Juggernut@3b; Farmer@3c", 1, [1.79, 2.8, 3.8, 4.8, 5.82, 6.98]),
        ):
            self.assertProches(self.recus(self.pose(texte), numero), film, 0.1, texte)

    def test_explosion_du_seedling_filmee(self):
        """Filmé deux fois le 25/12/2026 : il explose 0,5 s après sa mort."""
        for tiers, film in (("", 5.61), (" T2", 7.96)):
            c = self.pose(f"Seedling{tiers}@c1; Hunter@c4; Juggernut@1c; Vagabond@1b")
            self.assertAlmostEqual(self.recus(c, 3)[0], film, delta=0.15)

    def test_douze_combats_tires_au_hasard(self):
        """Filmés le 25/12/2026, quatre contre quatre, tirés au sort : le gagnant du jeu à chaque fois."""
        for gagnant, texte in (
                (0, "Haymaker T1+sun_dagger@b2; Garden Gnome@d2; Seedling T2@a1; Mossy Elk T3@b4; "
                    "Vagabond+spicy_pepper@1e; Haymaker T3@3a; Mossy Elk T1@3b; Leafblower@2e"),
                (1, "Lobber T1+shadow_veil@a2; Forest Spirit@c1; Farmer@b3; Leafblower@d3; "
                    "Root Wizard+sun_dagger@4c; Archer T1 T2@3d; Garden Gnome@2d; Scarecrow@4a"),
                (1, "Seedling+acorn_bomb@e3; Slinger@c2; Archer T3@c1; Lobber@b1; "
                    "Assassin T1 T2+piranha@3e; Batter T2 T3@2a; Archer T2 T3@2e; Vagabond T2@2b"),
                (0, "Dart Thrower T1 T2+acorn_bomb@c1; Root Wizard T2 T3@c4; Mossy Elk@b2; Hunter T3@d2; "
                    "Leafblower+shell_sprout@1a; Slinger@4d; Haymaker@4b; Herbalist T2 T3@3e"),
                (0, "Frog Witch T1 T3+honey_band_aid@e3; Mossy Elk@e2; Beekeeper T1@d3; Dart Thrower T1 T2@b3; "
                    "Haymaker T1+honey_band_aid@4c; Vagabond T1@4e; Beekeeper T2@1e; Garden Gnome@4d"),
                (0, "Woodcarver T2+honey_band_aid@c2; Farmer T1 T2@a4; Juggernut@c3; Garden Gnome T1 T3@e4; "
                    "Leafblower T3+acorn_bomb@2e; Assassin@2c; Slinger@4e; Herbalist@2b"),
                (0, "Lobber T1 T3+magical_hourglass@d1; Frog Witch@e2; Herbalist T1 T3@c1; Mossy Elk T1@d3; "
                    "Juggernut+honey_band_aid@3a; Batter@2d; Bucketeer@1a; Lobber@2c"),
                (1, "Root Wizard+acorn_bomb@c2; Leafblower T3@a2; Farmer@d3; Hexcaster T2@c4; "
                    "Assassin+magical_hourglass@2c; Batter T2 T3@2e; Bucketeer@4c; Slinger T2 T3@4b"),
                (1, "Haymaker+frog_charm@d4; Bucketeer@b1; Scarecrow@d3; Garden Gnome@e2; "
                    "Forest Spirit+shell_sprout@2e; Frog Witch T1 T3@3d; Herbalist@3b; Dart Thrower T1 T2@2c"),
                (0, "Seedling+shadow_veil@e2; Vagabond@e3; Mossy Elk T2 T3@d1; Assassin@a3; "
                    "Vagabond T2 T3+acorn_bomb@4a; Scarecrow@1b; Farmer T2@3e; Batter@2e"),
                (1, "Seedling T2 T3+acorn_bomb@d2; Forest Spirit T3@a2; Leafblower@c3; Herbalist T2 T3@e2; "
                    "Hunter+magical_hourglass@4b; Forest Spirit T1@4c; Vagabond T1 T3@2b; Garden Gnome@1e"),
                (1, "Slinger+acorn_bomb@d2; Vagabond T3@a4; Beekeeper@a2; Root Wizard@c1; "
                    "Leafblower+magical_hourglass@2d; Slinger@1c; Beekeeper T1@2a; Bucketeer T3@3d"),
        ):
            self.assertEqual(self.pose(texte).camps_vivants(), [gagnant], texte)

    def test_onze_combats_prevus_avant_le_film(self):
        """Tirés au sort le 25/12/2026 et filmés après avoir noté la prévision du simulateur. Un douzième
        reste faux et inexpliqué : voir « slinger-hesite » dans donnees/doutes.json."""
        for gagnant, texte in (
                (0, "Forest Spirit T2@d4; Farmer T1@e4; Mossy Elk@c2; Scarecrow@d1; "
                    "Hexcaster+turtle_charm@1c; Leafblower@1d; Batter@3b; Forest Spirit@2e"),
                (0, "Frog Witch@c1; Forest Spirit@e1; Batter@e4; Farmer@d1; "
                    "Beekeeper@3a; Dart Thrower@1d; Assassin@4c; Bucketeer T2@1a"),
                (1, "Frog Witch+acorn_bomb@e4; Batter@e1; Scarecrow@d4; Garden Gnome T2@b1; "
                    "Leafblower T3+magical_hourglass@3b; Woodcarver T3@1a; Root Wizard T1@4c; Scarecrow@1d"),
                (0, "Hunter T3+spicy_pepper@c2; Woodcarver T2@c4; Assassin T2@e1; Scarecrow T3@d1; "
                    "Archer T2+frog_charm@4e; Farmer@3d; Haymaker@4b; Mossy Elk@1b"),
                (1, "Scarecrow T1+magical_hourglass@c2; Bucketeer@a1; Batter@e4; Mossy Elk@a3; "
                    "Batter T3+turtle_charm@1d; Root Wizard@2a; Assassin T2@4c; Garden Gnome@1c"),
                (0, "Bucketeer@b4; Herbalist T2@a2; Beekeeper@a1; Batter@d1; "
                    "Slinger+sun_dagger@3a; Seedling@3b; Assassin@3c; Forest Spirit@4b"),
                (0, "Garden Gnome@c1; Haymaker@c3; Assassin T2@e3; Leafblower@c4; "
                    "Herbalist+honey_band_aid@4b; Bucketeer T2@4d; Batter@2c; Root Wizard@2e"),
                (1, "Slinger T2+spicy_pepper@d1; Bucketeer@c4; Root Wizard@a4; Garden Gnome@c3; "
                    "Bucketeer+sun_dagger@1c; Mossy Elk@3b; Hexcaster T2@3d; Herbalist@2c"),
                (1, "Batter+magical_hourglass@b1; Assassin@c2; Herbalist@e4; Frog Witch@b3; "
                    "Haymaker@3b; Beekeeper@4a; Dart Thrower T2@4c; Leafblower@1b"),
                (1, "Dart Thrower T2@e1; Root Wizard@e3; Farmer@e4; Woodcarver T2@a4; "
                    "Garden Gnome T2+frog_charm@1e; Archer@4d; Hunter T3@2a; Woodcarver@1c"),
                (1, "Batter+strawman@a2; Leafblower T3@c2; Slinger@a4; Frog Witch T2@a1; "
                    "Slinger@4a; Herbalist T3@2d; Farmer T3@4c; Juggernut T2@1c"),
        ):
            self.assertEqual(self.pose(texte).camps_vivants(), [gagnant], texte)

    def test_onze_autres_combats_prevus_avant_le_film(self):
        """Pareil, plus tard le 25/12/2026 : 10 gagnants justes sur 11 avant de filmer, puis le 5e corrigé."""
        for gagnant, texte in (
                (1, "Hexcaster@e3; Assassin@a1; Batter T1@e2; Forest Spirit T2+honey_band_aid@c1; "
                    "Leafblower T2@3a; Beekeeper T2@3d; Root Wizard@4e; Bucketeer@1d"),
                (1, "Beekeeper T1@b2; Hexcaster+magical_hourglass@d2; Mossy Elk+spicy_pepper@d4; Batter@e1; "
                    "Woodcarver@1e; Slinger@2b; Mossy Elk@2a; Assassin T2+strawman@1d"),
                (1, "Scarecrow+shadow_veil@c1; Archer@e4; Root Wizard+shell_sprout@c2; Herbalist@b2; "
                    "Vagabond T3@4b; Seedling T3@1b; Beekeeper T1+honey_band_aid@3c; Bucketeer+turtle_charm@4c"),
                (0, "Hunter T1+strawman@b1; Juggernut T3@c3; Scarecrow T2@d3; Herbalist T1@c4; "
                    "Lobber T1@1c; Frog Witch@4c; Vagabond T2@1b; Haymaker T2@4e"),
                (1, "Slinger T1@c2; Vagabond T3@e2; Lobber+spicy_pepper@e3; Batter@e4; "
                    "Scarecrow T3@3a; Farmer@2d; Mossy Elk@4e; Seedling@4d"),
                (1, "Bucketeer@d1; Beekeeper T2@c3; Hunter@d3; Herbalist T2@c2; "
                    "Vagabond T2+magical_hourglass@2c; Forest Spirit T2+piranha@4b; Batter T1@4a; Woodcarver@3d"),
                (1, "Garden Gnome T3@d2; Lobber T3@c4; Haymaker T1@b4; Hexcaster T1@c1; "
                    "Mossy Elk T1@1c; Farmer T3@3c; Vagabond+shadow_veil@2b; Assassin T2@2d"),
                (1, "Mossy Elk T2@c3; Slinger T1@d3; Herbalist T2@e3; Assassin@b3; "
                    "Herbalist@2d; Mossy Elk T2@2c; Woodcarver@2e; Archer@2a"),
                (1, "Scarecrow@d4; Root Wizard T2+honey_band_aid@a3; Archer T3@e2; Hunter T2@c2; "
                    "Herbalist T1@4b; Haymaker T2@4e; Seedling T2+piranha@2e; Dart Thrower T2@3a"),
                (0, "Vagabond@c4; Archer T1+acorn_bomb@d1; Juggernut@a3; Mossy Elk+turtle_charm@c1; "
                    "Beekeeper+shadow_veil@4a; Forest Spirit T3@1b; Hexcaster@1d; Batter T2@4c"),
                (0, "Root Wizard T1@d3; Juggernut T1+turtle_charm@b2; Hunter T1@b3; Vagabond T3@b4; "
                    "Haymaker T3@3d; Herbalist@1a; Hunter@3c; Archer T3+spicy_pepper@2a"),
        ):
            self.assertEqual(self.pose(texte).camps_vivants(), [gagnant], texte)

    def test_douze_combats_prevus_avant_le_film(self):
        """Encore 12, le soir du 25/12/2026 : 10 justes avant de filmer. Le 6e et le 12e ont montré deux règles :
        à nombre de pas égal, le chemin libre d'abord ; un allié qui meurt à cet instant compte encore."""
        for gagnant, texte in (
                (1, "Garden Gnome T3+honey_band_aid@c4; Juggernut@d2; Scarecrow@b4; Archer T3@a1; "
                    "Slinger+piranha@3d; Herbalist T1 T2@1b; Leafblower T1@1a; Batter@4b"),
                (1, "Scarecrow T1 T2+acorn_bomb@a1; Dart Thrower@c1; Archer@d4; Forest Spirit T1 T2@e4; "
                    "Dart Thrower+piranha@3b; Mossy Elk T1 T2@4e; Haymaker T2 T3@1d; Seedling@2c"),
                (0, "Garden Gnome+shadow_veil@a4; Bucketeer T3@d4; Woodcarver@a2; Hexcaster T1 T3@c1; "
                    "Leafblower+shadow_veil@4c; Root Wizard@2b; Bucketeer@3d; Slinger@1c"),
                (0, "Haymaker T1 T3+shell_sprout@a3; Lobber T3@e2; Hexcaster T2 T3@e1; Beekeeper@c3; "
                    "Archer T1 T3+turtle_charm@1e; Lobber@2d; Farmer T1 T3@4a; Batter@4d"),
                (0, "Hexcaster T1+sun_dagger@e1; Frog Witch@d2; Scarecrow@b4; Bucketeer T1 T2@a1; "
                    "Seedling T1 T2+shadow_veil@4d; Hunter@1b; Assassin@4a; Beekeeper@4e"),
                (0, "Slinger+frog_charm@a4; Dart Thrower T2@c3; Frog Witch T1@d4; Assassin@b1; "
                    "Seedling T1 T2+spicy_pepper@4d; Mossy Elk T3@1e; Herbalist T3@4e; Juggernut T1@2a"),
                (1, "Dart Thrower T2+frog_charm@c3; Leafblower@d1; Slinger@c4; Beekeeper T2@b4; "
                    "Seedling T1 T2+piranha@2a; Garden Gnome T1 T3@1b; Farmer T3@4a; Vagabond T1@3c"),
                (0, "Batter T2 T3+shadow_veil@a2; Archer@c2; Seedling T2@d2; Juggernut T1 T2@b2; "
                    "Hunter+acorn_bomb@4e; Frog Witch@4c; Haymaker@4a; Garden Gnome@4d"),
                (0, "Dart Thrower T1 T2+shell_sprout@e4; Herbalist T2@e1; Slinger@d4; Archer@d3; "
                    "Juggernut T1+acorn_bomb@4c; Assassin@3a; Garden Gnome@1b; Mossy Elk T1@2c"),
                (1, "Forest Spirit T1+frog_charm@a2; Juggernut@c1; Haymaker@a3; Farmer@b4; "
                    "Dart Thrower+sun_dagger@2b; Frog Witch@3c; Haymaker T1@3d; Juggernut@4e"),
                (1, "Frog Witch+honey_band_aid@d1; Garden Gnome T3@e4; Dart Thrower@b2; Beekeeper T1 T2@e3; "
                    "Woodcarver+spicy_pepper@2e; Hunter T1 T3@3a; Juggernut@2d; Vagabond@3d"),
                (1, "Vagabond+honey_band_aid@b3; Slinger@e4; Root Wizard@b1; Scarecrow@d3; "
                    "Garden Gnome T2+magical_hourglass@3c; Beekeeper@4e; Assassin T1 T3@2c; Lobber T3@2b"),
        ):
            self.assertEqual(self.pose(texte).camps_vivants(), [gagnant], texte)

    def test_douze_sur_douze_avant_le_film(self):
        """La série suivante, le 25/12/2026 au soir : les 12 gagnants étaient justes avant de filmer."""
        for gagnant, texte in (
                (1, "Lobber+honey_band_aid@d2; Scarecrow T2 T3@a1; Frog Witch@b2; Batter T2 T3@c2; "
                    "Hunter+piranha@3d; Lobber T2 T3@1e; Garden Gnome T1 T3@2e; Beekeeper T2@1d"),
                (1, "Farmer+shell_sprout@d1; Beekeeper@e1; Root Wizard T1@a2; Herbalist@c4; "
                    "Batter+frog_charm@1b; Bucketeer T1@3d; Dart Thrower T1@3b; Leafblower T1 T3@4c"),
                (0, "Assassin T2 T3+acorn_bomb@c4; Juggernut@c3; Farmer@b1; Scarecrow@e1; "
                    "Leafblower T2+acorn_bomb@4e; Archer T1@1c; Seedling T2@1a; Bucketeer@1d"),
                (1, "Haymaker+piranha@a2; Herbalist T2@e1; Farmer T1 T2@c2; Assassin@c1; "
                    "Garden Gnome T2+shell_sprout@4a; Scarecrow T3@2d; Assassin T1 T2@2a; Woodcarver T3@3e"),
                (1, "Herbalist+shell_sprout@e2; Mossy Elk@a3; Seedling@a1; Archer@e1; "
                    "Hunter+strawman@3e; Seedling T2@3b; Forest Spirit@1a; Dart Thrower T1@3c"),
                (1, "Farmer+turtle_charm@e3; Archer T2@b2; Haymaker@c4; Hunter T1 T3@e1; "
                    "Woodcarver+shadow_veil@1d; Vagabond T1 T3@1b; Batter T1 T2@1e; Farmer@2c"),
                (1, "Frog Witch+shell_sprout@c3; Root Wizard T2 T3@d3; Archer@d2; Herbalist@d4; "
                    "Forest Spirit T2 T3+strawman@2b; Mossy Elk@3e; Hunter@4e; Lobber T1 T2@1d"),
                (0, "Dart Thrower T1 T2+sun_dagger@d4; Vagabond@c4; Batter T2 T3@a3; Bucketeer@b2; "
                    "Forest Spirit+magical_hourglass@4c; Scarecrow@3c; Seedling T3@3b; Juggernut T1@2d"),
                (0, "Juggernut T2+turtle_charm@e2; Frog Witch T2 T3@d4; Haymaker@a3; Forest Spirit@e3; "
                    "Slinger T1 T2+shadow_veil@2b; Juggernut T2@2d; Forest Spirit T2@4e; Haymaker T2 T3@3d"),
                (0, "Hunter+piranha@a1; Batter@e1; Archer T1 T3@d2; Juggernut T1 T3@b4; "
                    "Hunter+shadow_veil@4b; Farmer T1 T3@4c; Leafblower@2d; Woodcarver T1@3a"),
                (1, "Bucketeer+frog_charm@d3; Seedling T1@a4; Batter@d2; Scarecrow@e1; "
                    "Juggernut+strawman@3a; Vagabond@3c; Mossy Elk T1 T2@1b; Woodcarver@2a"),
                (0, "Frog Witch T2+magical_hourglass@c3; Forest Spirit T2 T3@d2; Root Wizard T1@b2; Mossy Elk T3@a1; "
                    "Haymaker+frog_charm@1a; Hexcaster T3@3a; Seedling@4d; Scarecrow T1@3c"),
        ):
            self.assertEqual(self.pose(texte).camps_vivants(), [gagnant], texte)

    def test_chemin_libre_puis_allie_mort(self):
        """Le 12e de ces combats, au dixième de seconde : le Vagabond passe par a2, et son premier coup fait 4 et non 8,
        car le Root Wizard à côté de lui meurt au même instant."""
        c = self.pose("Vagabond+honey_band_aid@b3; Slinger@e4; Root Wizard@b1; Scarecrow@d3; "
                      "Garden Gnome T2+magical_hourglass@3c; Beekeeper@4e; Assassin T1 T3@2c; Lobber T3@2b")
        self.assertEqual(self.sauts(c)[:4], ["b2", "a2", "a1", "1a"])
        self.assertEqual([round(-l[6]) for l in c.journal if l[1] == "pv" and l[2] == 7 and l[7] == 0], [4, 8])
        for simule, film in zip(self.blesse_par(c, 4, 0), (10.13, 11.46, 13.0)):
            self.assertAlmostEqual(simule, film, delta=0.15)

    def blesse_par(self, c, numero, de):
        """Les moments (en secondes) où l'unité « numero » est blessée par l'unité « de »."""
        return [l[0] / 1000 for l in c.journal if l[1] == "pv" and l[2] == numero and l[7] == de]

    def test_unite_projetee(self):
        """Filmé le 25/12/2026 : le Leafblower projeté à 5,9 s retouche le Mossy Elk dès 7,2 s, puis son SPECIAL!
        touche les quatre ennemis."""
        c = self.pose("Frog Witch T1@e2; Mossy Elk T2@e3; Leafblower T1 T2@4b")
        self.assertAlmostEqual(self.blesse_par(c, 1, 2)[0], 7.2, delta=0.1)
        self.assertAlmostEqual([t for t in self.blesse_par(c, 2, 1) if t > 6][0], 9.08, delta=0.2)
        self.assertAlmostEqual(self.blesse_par(c, 0, 2)[-1], 10.75, delta=0.3)

    def test_special_au_meme_instant_que_le_mana(self):
        """Filmé le 25/12/2026 : le coup reçu remplit son mana juste quand il choisit. Le SPECIAL! part aussitôt."""
        c = self.pose("Scarecrow@b4; Mossy Elk T2@1b")
        self.assertAlmostEqual([l[0] for l in c.journal if l[1] == "recule"][0], 4750, delta=60)

    def test_coup_sur_un_mort(self):
        """Filmé le 25/12/2026 : le Slinger tue le Farmer 0,05 s avant le coup du Batter. Ce coup compte quand même,
        et le Batter touche le Mossy Elk à 6,25 s puis à 7,3 s."""
        c = self.pose("Slinger T1@c2; Vagabond T3@e2; Lobber+spicy_pepper@e3; Batter@e4; "
                      "Scarecrow T3@3a; Farmer@2d; Mossy Elk@4e; Seedling@4d")
        for simule, film in zip(self.blesse_par(c, 6, 3), (6.25, 7.3, 8.35)):
            self.assertAlmostEqual(simule, film, delta=0.11)
        self.assertEqual(self.sauts(c, 1)[1:4], ["e1", "1e", "1d"])

    def sauts(self, c, numero=0):
        """Les cases où cette unité saute, écrites comme dans le jeu."""
        return ["abcde"[l[3]] + str(l[4] - 3) if l[4] > 3 else str(4 - l[4]) + "abcde"[l[3]]
                for l in c.journal if l[1:3] == ["saut", numero]]

    def test_garder_sa_cible_en_marchant(self):
        """Filmé le 25/12/2026 : en chemin, une unité de mêlée garde l'ennemi vers qui elle marche."""
        for texte, film in (
            ("Juggernut@b3; Bucketeer@4e; Herbalist@4a", ["b2", "b1", "1b"]),
            ("Scarecrow@b3; Batter@4e; Herbalist@4b", ["b2", "b1", "1b"]),
            ("Bucketeer@b4; Slinger@3d; Archer@3b", ["b3", "b2", "b1", "1b"]),
            ("Vagabond@a4; Mossy Elk@2d; Hunter@3a", ["a3", "a2", "a1", "1a"]),
            ("Farmer@a3; Archer@4a; Forest Spirit@4d", ["a2", "a1", "1a"]),
        ):
            self.assertEqual(self.sauts(self.pose(texte))[:len(film)], film, texte)

    def test_marche_du_haymaker_filmee(self):
        """Filmé 5 fois le 25/12/2026 : il saute à 1,25 s puis 1,95 s, dans les deux camps."""
        for texte, numero in (("Juggernut@c4; Haymaker@4c", 1), ("Haymaker T2@c4; Juggernut@4c", 0),
                              ("Bucketeer@b4; Haymaker@4d", 1), ("Haymaker T1@c4; Bucketeer@4a", 0)):
            departs = [l[0] for l in self.pose(texte).journal if l[1:3] == ["saut", numero]]
            self.assertEqual(departs[:2], [1250, 1950], texte)
        self.assertProches(self.recus(self.pose("Juggernut@c4; Haymaker@4c"), 0), [3.5, 4.72], 0.1)

    def test_garden_gnome_repart_apres_avoir_tue(self):
        """Filmé 3 fois le 25/12/2026 : il saute 0,9 s après le début du geste qui tue."""
        for texte in ("Garden Gnome@b1; Dart Thrower@1b; Mossy Elk@4e",
                      "Garden Gnome@c2; Leafblower@1c; Mossy Elk@4a"):
            c = self.pose(texte)
            self.assertEqual([l[0] for l in c.journal if l[1:3] == ["saut", 0]][0], 3550, texte)

    def test_deux_juggernuts_au_meme_instant(self):
        """Filmé le 25/12/2026 : ils frappent le sol ensemble, et tous les deux sont étourdis."""
        c = self.pose("Juggernut@c1; Beekeeper@b1; Juggernut@1c; Hexcaster@4e")
        self.assertEqual(sorted(l[2] for l in c.journal if l[1] == "effet" and l[3] == "etourdi")[:3], [0, 1, 2])

    def test_reveil_du_mossy_elk(self):
        """Filmé le 25/12/2026 : étourdi pendant son SPECIAL!, il le refait plus vite au réveil (8,9 s)."""
        c = self.pose("Mossy Elk@c1; Farmer@b2; Juggernut@1b; Hexcaster@4e")
        self.assertAlmostEqual([l[0] for l in c.journal if l[1] == "recule"][0], 8940, delta=60)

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

    def test_une_unite_finie_ne_sort_plus(self):
        """Filmé le 23/12/2026 : avec ses 2 améliorations, sa carte ne sort plus (0 fois sur 45)."""
        d = self.deck(["Farmer", "Lobber", "Woodcarver", "Haymaker", "Scarecrow", "Garden Gnome"], ["piranha", "strawman"])
        m = Match(self.stats, self.couts, self.cartes["Classic"], [d, d], random.Random(3).randrange)
        j = m.joueurs[0]
        j.unite("Farmer")["tiers"], j.unite("Lobber")["tiers"] = [1, 3], [2]
        vues = set()
        for _ in range(200):
            j.main = [None] * 3
            m.remplir(j)
            vues.update(j.main)
        self.assertEqual(vues, set(d["unites"]) - {"Farmer"})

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
                             "Dart Farmer Scarecrow  Haymaker Haymaker Gnome  Scarecrow  Gnome Gnome")      # les 2 dernières : après la fin, pas filmées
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
class TestDonneesKregg(unittest.TestCase):
    """Les fichiers des pages « Données », fabriqués par ia/statistiques.py."""

    DOSSIER = Path(__file__).parent / "static" / "ia" / "donnees"

    def lire(self, nom):
        return json.loads((self.DOSSIER / f"{nom}.json").read_text(encoding="utf-8"))

    def test_la_page_et_ses_fichiers(self):
        for adresse in ("/donnees", "/ia"):
            self.assertEqual(app.test_client().get(adresse).status_code, 200)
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

    def test_chaque_gear_sur_chaque_unite(self):
        """Les 264 combos ont tous été essayés, assez pour être sûrs à 1 point près (demande du joueur)."""
        essais, details = self.lire("essais-gears"), self.lire("essais-details")
        self.assertEqual([len(l) for l in essais["unites"]], [11] * 24)
        self.assertEqual([len(l) for l in details], [11] * 24)
        for x in (x for ligne in essais["unites"] for x in ligne):
            self.assertGreater(x["n"], 10_000)
            self.assertLess(x["marge"], 0.01)
            self.assertAlmostEqual(x["effet"], x["sauves"] - x["gaches"], delta=0.02)       # le reste : les égalités
            self.assertTrue(0 <= x["sans"] + x["effet"] <= 1)

    def test_les_matchs_commentes_se_rejouent(self):
        """Les combats montrés donnent le même gagnant et la même durée avec combat.py."""
        general, stats = self.lire("general"), {n: f for n, f in stockage.charger()["tricksters"].items()}
        cartes = list(stockage.lire_json("cartes.json", {}).values())
        for numero in [x[0] for x in general["parties"]]:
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

    def test_les_pourquoi(self):
        """Chaque explication vient de vrais combats : les parts se recoupent."""
        p, general = self.lire("pourquoi"), self.lire("general")
        self.assertEqual(len(p["unites"]), 24)
        for u in p["unites"]:
            for sujet, combien in {"allies": 24, "ennemis": 24, "gears": 12, "cases": 20, "cartes": 23, "tiers": 3}.items():
                self.assertEqual((len(u[sujet]["n"]), len(u[sujet]["ecarts"])), (combien, combien))
            self.assertEqual(sum(u["gears"]["n"]), u["n"])                     # sans Gear, ou avec un seul
            self.assertEqual(sum(u["cartes"]["n"]), u["n"])
            self.assertLess(sum(u["cases"]["n"]), u["n"])                      # une place n'est comptée que quand l'unité est posée
        self.assertEqual(len(general["cartes"]), 23)

    def test_la_relecture(self):
        """Relire ses places doit sauver plus de combats qu'il n'en gâche."""
        r = self.lire("general")["relecture"]
        self.assertGreater(r["victoires"], 0.55)
        self.assertGreater(r["sauves"], 2 * r["gaches"])

    def test_les_chiffres_des_vrais_joueurs(self):
        """La page dit de quand ils datent, et à quoi Kregg s'en sert."""
        o, general = stockage.lire_json("officiel.json", {}), self.lire("general")
        for chiffres in (o, o["avant"]):
            self.assertEqual(set(chiffres["unites"]), set(general["noms"]))
            self.assertEqual(set(chiffres["gears"]), set(general["gears"]))
            for cle in ("unites", "gears"):
                self.assertAlmostEqual(sum(u for u, _ in chiffres[cle].values()), 100, delta=1.5)
        texte = (Path(__file__).parent / "static" / "graphiques.js").read_text(encoding="utf-8")
        self.assertIn("D.officiel.dates", texte)
        self.assertIn("Kregg s'en sert pour imaginer un deck", texte)

    def test_les_decks_du_moment(self):
        """Cinq decks permis : six unités et deux Gears qui existent, et un départ à 7 d'énergie au plus."""
        general, fiches = self.lire("general"), stockage.charger()["tricksters"]
        liste = stockage.lire_json("officiel.json", {})["decks"]["liste"]
        self.assertEqual(len(liste), 5)
        for deck in liste:
            self.assertEqual(len(set(deck["unites"]) & set(general["noms"])), 6)
            self.assertEqual(len(set(deck["gears"]) & set(general["gears"])), 2)
            self.assertLessEqual(sum(fiches[nom]["cout"] for nom in deck["unites"][:2]), 7)

    def test_chaque_titre_de_colonne_s_explique(self):
        dossier = Path(__file__).parent
        for nom in ("unites", "simulateur"):
            titres = re.findall(r"<th\b.*?</th>", (dossier / "templates" / f"{nom}.html").read_text(encoding="utf-8"))
            self.assertTrue(titres)
            for titre in titres:
                self.assertIn("explique", titre, nom)

    def test_wiki(self):
        """Unités, Gears et cartes sont ensemble dans le Wiki, et le simulateur a l'analyse de Kregg."""
        client = app.test_client()
        for adresse, onglet in (("/unites", "Unités"), ("/trickster/Archer", "Unités"), ("/regles/gears", "Gears"), ("/cartes", "Cartes")):
            page = client.get(adresse).get_data(as_text=True)
            self.assertRegex(page, r'class="ici">Wiki</a>', adresse)
            self.assertRegex(page, rf'class="ici" aria-current="page">{onglet}</a>', adresse)
        page = client.get("/").get_data(as_text=True)
        self.assertIn('id="coups-kregg"', page)
        self.assertNotIn('aria-label="Wiki"', page)

    def test_il_s_appelle_kregg(self):
        dossier = Path(__file__).parent
        for fichier in [*dossier.glob("templates/*.html"), *dossier.glob("static/*.js"), self.DOSSIER / "general.json"]:
            self.assertIsNone(re.search(r"\b[lL]['’]IA\b|Lorelei", fichier.read_text(encoding="utf-8")), fichier.name)


class TestMoteurRust(unittest.TestCase):
    """Le moteur Rust doit donner exactement les mêmes combats que combat.py."""

    def test_memes_combats(self):
        sys.path.insert(0, str(Path(__file__).parent / "moteur"))
        import comparer
        # Les trois derniers plantaient le 23/12/2026 : une unité projetée qui frappe avant d'atterrir,
        # et un Haymaker T3 désarmé qui roulait et sautait en même temps.
        for graine in [*range(900_000, 900_300), 1_000_654, 1_003_192, 1_006_976]:
            self.assertIsNone(comparer.comparer(graine))


class TestPartieContreIA(unittest.TestCase):
    """ia/partie.py et ia/reflexion.py, comme la page « Jouer contre Kregg » les utilise."""
    DOSSIER_DONNEES = Path(__file__).parent / "static" / "ia" / "donnees"

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent / "ia"))
        import partie
        self.partie = partie
        donnees = stockage.charger()["tricksters"]
        self.depart = {"stats": {nom: {cle: f[cle] for cle in combat.INVOCATIONS["Skeleton"]} for nom, f in donnees.items()},
                       "couts": {nom: f["cout"] for nom, f in donnees.items()},
                       "noms_gears": {c["cle"]: c["nom"] for c in SECTIONS["gears"]["champs"]},
                       **self.tirer(random.Random(5))}

    def tirer(self, hasard):
        """Une carte et deux decks au hasard. Les deux premières unités doivent coûter 7 au plus."""
        couts, decks = {nom: f["cout"] for nom, f in stockage.charger()["tricksters"].items()}, []
        while len(decks) < 2:
            unites = hasard.sample(moteur.NOMS[:24], 6)
            if couts[unites[0]] + couts[unites[1]] <= 7:
                decks.append({"unites": unites, "gears": hasard.sample(moteur.GEARS[1:], 2)})
        return {"carte": hasard.choice(list(stockage.lire_json("cartes.json", {}).values())), "decks": decks}

    def kregg(self):
        """Celui du site : le même cerveau et les mêmes règles que dans la page."""
        regles = moteur.regles(self.depart["stats"], self.depart["couts"], self.depart["carte"], self.depart["decks"][0])
        regles += [self.depart["couts"][nom] for nom in moteur.NOMS[:24]]
        return moteur.Ia(regles, memoryview((Path(__file__).parent / "static" / "ia" / "cerveau.bin").read_bytes()).cast("f"))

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
    def test_depart(self):
        """Avec son deck habituel, Kregg ne commence ni avec le Haymaker ni avec le Garden Gnome (remarque du joueur, confirmée par les matchs réfléchis)."""
        noms = ["Haymaker", "Garden Gnome", "Scarecrow", "Farmer", "Archer", "Dart Thrower"]
        deck = {"unites": noms, "gears": ["honey_band_aid", "spicy_pepper"]}
        ia = self.kregg()
        ia.nouveau_match(self.tirer(random.Random(1))["carte"], [deck, deck])
        departs = {ia.choisir_depart(graine) for graine in range(200)}
        self.assertFalse({0, 1} & {place for paire in departs for place in paire}, departs)
        self.assertTrue(all(sum(self.depart["couts"][noms[i]] for i in paire) <= 7 for paire in departs))

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_matchs_entiers(self):
        partie, reflexion = self.partie, self.partie.reflexion
        ia = self.kregg()
        for graine in range(6):
            tirage = self.tirer(random.Random(graine))
            if graine < 2:                                            # les deux cartes qui ne sont pas symétriques
                tirage["carte"] = stockage.lire_json("cartes.json", {})[("Delta", "Beaver Hideout")[graine]]
            self.depart.update(tirage)
            ia.nouveau_match(tirage["carte"], tirage["decks"])
            # Vite, puis avec toute sa logique, puis à trois Kregg ensemble.
            ia.regler(*((), (4, 3, 1, 1, 0, 1), (4, 1, 1, 1, 0, 0, 6, 0, 0, 0, 0, 4, 3))[graine % 3])
            a, b = ia.choisir_depart(graine)
            self.assertLessEqual(sum(self.depart["couts"][tirage["decks"][1]["unites"][i]] for i in (a, b)), 7)
            etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": graine})))
            while not etat["fini"]:
                for place, nom in enumerate(etat["main"]):       # le joueur pose ce qu'il peut
                    if nom and self.depart["couts"][nom] <= etat["energie"] and not any(u["nom"] == nom for u in etat["unites"]):
                        etat = json.loads(partie.agir(json.dumps(["acheter", place, *etat["libres"][0]])))
                        break
                reponse = ia.reflechir(json.loads(partie.situation()), 4, 40, 1, graine)
                essai = partie.m.copie()
                for etape in reflexion.lire_etapes(reponse, tirage["decks"][1]):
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

    def en_cours(self, graine):
        """Un match arrivé à la manche 3 : Kregg joue pour les deux joueurs, puis le premier reçoit ses cartes."""
        partie, reflexion, ia = self.partie, self.partie.reflexion, self.kregg()
        self.depart.update(self.tirer(random.Random(graine)))
        ia.nouveau_match(self.depart["carte"], self.depart["decks"])
        etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": graine})))
        while not etat["fini"] and etat["manche"] < 3:
            for place, nom in enumerate(etat["main"]):
                if nom and self.depart["couts"][nom] <= etat["energie"] and not any(u["nom"] == nom for u in etat["unites"]):
                    partie.agir(json.dumps(["acheter", place, *etat["libres"][0]]))
                    break
            partie.jouer_ia(json.dumps(ia.reflechir(json.loads(partie.situation()), 4, 40, 1, graine)))
            partie.combattre()
            etat = json.loads(partie.etat())
        return ia, partie.m, reflexion.situation(partie.m, 0)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_analyse_en_continu(self):
        """Les idées de l'analyse respectent les règles du match, et ses chances sont des chances."""
        for graine in (3, 8):
            ia, m, situation = self.en_cours(graine)
            j, deck = m.joueurs[0], self.depart["decks"][0]
            # Une unité achetée dans la manche : il peut conseiller de la revendre. Et il n'a débloqué que les T1.
            achat = next(((place, nom) for place, nom in enumerate(j.main) if nom and not j.unite(nom) and self.depart["couts"][nom] <= j.energie), None)
            if achat:
                m.acheter(0, achat[0], *m.cases_libres(0)[0])
            situation = self.partie.reflexion.situation(m, 0)
            ia.nouveau_match(self.depart["carte"], [{**deck, "tiers": {nom: [1] for nom in deck["unites"]}}, self.depart["decks"][1]], camp=0)
            vendues = 0
            avant = {u["nom"]: u for u in j.unites}
            for mode in range(4):
                for l in ia.analyser(situation, mode, (200, 1500), 16, 32, graine):
                    self.assertTrue(all(0 <= c <= 10000 for c in l[4:6]))
                    i, idees = 7, l[6]
                    self.assertGreater(idees, 0)
                    for _ in range(idees):
                        self.assertTrue(0 <= l[i] <= 10000)
                        energie, relances, *main = l[i + 1:i + 6]
                        fin = i + 7 + 7 * l[i + 6]
                        unites = [l[k:k + 7] for k in range(i + 7, fin, 7)]
                        i = fin
                        self.assertEqual(relances, j.relances)
                        self.assertGreaterEqual(energie, 0)
                        restent = {deck["unites"][u[0]] for u in unites}
                        partis = [nom for nom in avant if nom not in restent]
                        vendues += len(partis)
                        self.assertTrue(all(achat and nom == achat[1] for nom in partis))
                        for nom, _, tiers, *_ in unites:
                            u = avant.get(deck["unites"][nom])
                            self.assertFalse({t for t in (2, 3) if tiers >> t & 1} - set(u["tiers"] if u else []))    # pas débloquées
                        cout = sum(self.depart["couts"][deck["unites"][nom]] * (1 + bin(tiers).count("1")) for nom, _, tiers, *_ in unites)
                        deja = sum(self.depart["couts"][u["nom"]] * (1 + len(u["tiers"])) for u in j.unites)
                        self.assertEqual(j.energie - energie, cout - deja)
                        cartes = [nom for nom in j.main if nom]
                        for nom, case, tiers, *_ in unites:
                            u, nom = avant.get(deck["unites"][nom]), deck["unites"][nom]
                            x, y = case % 5, 4 + case // 5
                            self.assertNotIn(self.depart["carte"][y][x], "HREJX")
                            for _ in range(bin(tiers).count("1") + 1 - (1 + len(u["tiers"]) if u else 0)):
                                cartes.remove(nom)               # chaque achat utilise une carte de la main
                            if u and u["manche"] != m.manche:
                                self.assertEqual((x, y), (u["x"], u["y"]))
                        self.assertEqual(len({u[1] for u in unites}), len(unites))
            self.assertEqual(bool(vendues), bool(achat))

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_ameliorations_manquantes(self):
        """Il estime la suite du match moins bonne quand il manque des améliorations, et pareille quand rien ne manque."""
        choix = {"sans réglage": None, "toutes": [1, 2, 3], "T1": [1], "aucune": []}
        chances = dict.fromkeys(choix, 0)
        for graine in (3, 8, 11):
            ia, _, situation = self.en_cours(graine)
            deck = self.depart["decks"][0]
            for nom, tiers in choix.items():
                debloquees = {} if tiers is None else {"tiers": {unite: tiers for unite in deck["unites"]}}
                ia.nouveau_match(self.depart["carte"], [{**deck, **debloquees}, self.depart["decks"][1]], camp=0)
                chances[nom] += next(ia.analyser(situation, 1, (200,), 16, 64, graine))[4]      # la position sans rien changer
        self.assertEqual(chances["sans réglage"], chances["toutes"])
        self.assertGreater(chances["toutes"], chances["T1"])
        self.assertGreater(chances["T1"], chances["aucune"])

    @unittest.skipUnless(shutil.which("node"), "Node n'est pas installé")
    def test_position_du_simulateur(self):
        """La page du simulateur (static/etat-match.js) décrit la même situation que ia/reflexion.py, et son lien la garde."""
        code = """const fs = require("fs"), vm = require("vm"), d = JSON.parse(fs.readFileSync(0, "utf8")), page = { nomCase: null, structuredClone };
            vm.createContext(page); vm.runInContext(fs.readFileSync(d.fichier, "utf8") + ";this.position = position", page);
            const p = page.position, m = p.lire(p.ecrire(p.verifier(d.match, d.K), d.K), d.K);
            console.log(JSON.stringify(p.preparer({ carte: d.carte, equipes: d.equipes, match: m }, d.K, (e) => d.couts[e.nom] * (1 + e.tiers.length), () => [0, 0, 0, 0, 0, 0])));"""
        for graine in (3, 8, 11):
            _, m, situation = self.en_cours(graine)
            moi, lui = m.joueurs
            equipes = [{**u, "camp": 0, "neuve": u["manche"] == m.manche, "gearNeuf": u.get("gear_manche") == m.manche} for u in moi.unites]
            demande = {"fichier": str(Path(__file__).parent / "static" / "etat-match.js"), "carte": self.depart["carte"], "couts": self.depart["couts"],
                       "K": {"noms": moteur.NOMS[:24], "cles_gears": moteur.GEARS[1:]}, "equipes": equipes + m.vue_adverse(0)["equipe"],
                       "match": {"decks": self.depart["decks"], "coeurs": [moi.coeurs, lui.coeurs], "main": moi.main}}
            r = json.loads(subprocess.run(["node", "-e", code], input=json.dumps(demande), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
            self.assertEqual(r.get("mode"), 1, r)
            # L'ordre des résultats passés n'est pas connu de la page : seulement combien chacun en a gagné.
            self.assertEqual(sorted(r["situation"][2:2 + m.manche - 1]), sorted(situation[2:2 + m.manche - 1]))
            self.assertEqual(r["situation"][:2] + r["situation"][7:], situation[:2] + situation[7:])

    def test_victoire_et_defaite_du_simulateur(self):
        """Les boutons Victoire et Défaite donnent les cœurs, l'énergie et les relances de match.py, et gardent la main."""
        code = """const fs = require("fs"), vm = require("vm"), d = JSON.parse(fs.readFileSync(0, "utf8")), page = { nomCase: null, structuredClone };
            vm.createContext(page); vm.runInContext(fs.readFileSync(d.fichier, "utf8") + ";this.position = position", page);
            const p = page.position, cout = (e) => d.couts[e.nom] * (1 + e.tiers.length), e = { equipes: d.equipes, match: { ...p.vide(), ...d.match } };
            const voir = () => [e.match.coeurs, [0, 1].map((c) => p.energie(e.match, c, e.equipes, cout)), p.relances(e.match), e.match.main, e.equipes.some((u) => u.neuve)];
            console.log(JSON.stringify([voir(), ...d.suite.map((gagne) => { p.finirManche(e, gagne); return voir(); })]));"""
        for suite in ([True, False, False], [False, True, False, True]):
            _, m, _ = self.en_cours(3)
            depart = [j.coeurs for j in m.joueurs]
            if min(depart) < 3:                              # il faut pouvoir jouer toute la suite
                suite = suite[:min(depart) - 1]
            moi, lui = m.joueurs
            equipes = [{**u, "neuve": True} for u in m.equipe(0) + m.equipe(1)]
            vu = lambda neuves: [[j.coeurs for j in m.joueurs], [j.energie for j in m.joueurs], moi.relances, neuves]
            attendus, mains = [vu(True)], [list(moi.main)]
            for gagne in suite:
                m.finir_manche(0 if gagne else 1)
                attendus.append(vu(False))
            demande = {"fichier": str(Path(__file__).parent / "static" / "etat-match.js"), "couts": self.depart["couts"], "equipes": equipes, "suite": suite,
                       "match": {"decks": self.depart["decks"], "coeurs": depart, "main": mains[0]}}
            r = json.loads(subprocess.run(["node", "-e", code], input=json.dumps(demande), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
            # Les relances déjà utilisées ne se devinent pas : on compare ce que chaque manche ajoute.
            self.assertEqual([[c, e, n] for c, e, _, _, n in r], [[c, e, n] for c, e, _, n in attendus])
            self.assertEqual([x[2] - r[0][2] for x in r], [x[2] - attendus[0][2] for x in attendus])
            self.assertTrue(all(x[3] == mains[0] for x in r))

    def test_unites_bloquees_apres_la_manche(self):
        """Après Victoire ou Défaite, aucune unité déjà là ne peut bouger. Au dernier cœur, le match est fini : plus de conseil."""
        code = """const fs = require("fs"), vm = require("vm"), d = JSON.parse(fs.readFileSync(0, "utf8")), page = { nomCase: null, structuredClone };
            vm.createContext(page); vm.runInContext(fs.readFileSync(d.fichier, "utf8") + ";this.position = position", page);
            const p = page.position, K = { noms: d.noms, cles_gears: d.gears }, r = [];
            for (const coeurs of [[3, 3], [2, 3], [1, 2], [1, 1]]) for (const gagne of [true, false]) {
              const e = { carte: d.carte, equipes: structuredClone(d.equipes), match: { ...p.vide(), decks: d.decks, coeurs: [...coeurs], energie: 30 } };
              p.finirManche(e, gagne);
              const s = p.preparer(e, K, () => 2, () => []), relu = p.lire(p.ecrire(e.match, K), K);
              r.push({ fini: e.match.coeurs.includes(0), attente: s.attente || "", mobiles: s.situation ? Array.from({ length: s.situation[13] }, (_, i) => s.situation[14 + i * 7 + 4]) : [], relu: relu.coeurs.join() === e.match.coeurs.join() });
            }
            console.log(JSON.stringify(r));"""
        decks = self.depart["decks"]
        equipes = [{"nom": nom, "camp": 0, "x": x, "y": 6, "tiers": [], "gear": None, "neuve": True} for x, nom in enumerate(decks[0]["unites"][:3])]
        demande = {"fichier": str(Path(__file__).parent / "static" / "etat-match.js"), "carte": ["....."] * 8, "equipes": equipes, "decks": decks,
                   "noms": sorted({*decks[0]["unites"], *decks[1]["unites"]}), "gears": sorted({*decks[0]["gears"], *decks[1]["gears"]})}
        r = json.loads(subprocess.run(["node", "-e", code], input=json.dumps(demande), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(sum(x["fini"] for x in r), 3)
        for x in r:
            self.assertTrue(x["relu"])
            self.assertEqual(x["mobiles"], [] if x["fini"] else [0, 0, 0])
            self.assertEqual(x["attente"].startswith("Match"), x["fini"])

    def test_meta_a_jour(self):
        """Les decks que Kregg imagine suivent les derniers graphiques officiels et les derniers combos (python ia/meta.py)."""
        sys.path.insert(0, str(Path(__file__).parent / "ia"))
        import meta
        self.assertEqual((Path(__file__).parent / "moteur" / "src" / "meta.rs").read_text(encoding="utf-8"), meta.texte())

    def test_stats_des_troupes(self):
        """Le bandeau du match : les PV au total, ce que les améliorations ont ajouté, et les bonus du Gear."""
        self.depart["decks"][0] = {"unites": ["Farmer", "Lobber", "Haymaker", "Scarecrow", "Archer", "Batter"], "gears": ["sun_dagger", "piranha"]}
        self.partie.nouvelle(json.dumps({**self.depart, "graine": 1}))
        j = self.partie.m.joueurs[0]
        j.unites[0].update(tiers=[1, 3], gear="sun_dagger")
        j.unites[1]["tiers"] = [1]
        etat = json.loads(self.partie.etat())
        farmer, lobber = etat["fiches"]
        self.assertEqual((farmer["pv"], farmer["gagnes"], farmer["degats"]), (48, 28, 2))
        self.assertAlmostEqual(farmer["attaque"], 1 / 2.2)                 # Sun Dagger : +120 % de vitesse
        self.assertEqual((lobber["pv"], lobber["gagnes"], lobber["portee"]), (14, 6, 99))
        self.assertEqual(len(etat["fiches_adverses"]), len(etat["adverses"]))

    @unittest.skipUnless(shutil.which("node"), "Node n'est pas installé")
    def test_coups_montres(self):
        """static/coups.js : refaire les coups de Kregg un par un donne bien l'équipe du combat, et chacun se dit en anglais."""
        code = """const { coups } = require(process.argv[1]), d = JSON.parse(require("fs").readFileSync(0, "utf8"));
            console.log(JSON.stringify(d.match.manches.map((m, n) => ({ fin: coups.etapes(d.page, d.match, n).at(-1).unites, dits: m.coups_kregg.map(coups.dire) }))));"""
        match = stockage.lire_json("exemple.json", {})
        page = {"cartes": stockage.lire_json("cartes.json", {}), "cles_gears": moteur.GEARS[1:], "gears": {champ["cle"]: {"nom": champ["nom"]} for champ in SECTIONS["gears"]["champs"]}}
        r = json.loads(subprocess.run(["node", "-e", code, str(Path(__file__).parent / "static" / "coups.js")], input=json.dumps({"page": page, "match": match}),
                                      capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        siennes = lambda unites: sorted([u["nom"], u["x"], u["y"], u["tiers"], u["gear"]] for u in unites if u["camp"] == 1)
        for vu, manche in zip(r, match["manches"]):
            self.assertEqual(siennes(vu["fin"]), siennes(manche["equipes"]))
        self.assertEqual(r[1]["dits"][:4], ["Reroll the cards", "Play Hunter on 4c", "Upgrade Farmer to T2", "Give Piranha to Hunter"])

    @unittest.skipUnless(shutil.which("node"), "Node n'est pas installé")
    def test_plusieurs_kreggs_dans_la_page(self):
        """static/ensemble.js, avec trois programmes comme dans la page : son plan suit les vraies règles, et une réponse devenue inutile s'arrête."""
        code = """const fs = require("fs"), vm = require("vm"), d = JSON.parse(fs.readFileSync(0, "utf8")), lire = (nom) => fs.readFileSync(d.static + nom, "utf8");
            function ouvrir(fichier) {
              const attentes = {}, page = vm.createContext({ performance, WebAssembly, fetch: async (a) => ({ ok: true, arrayBuffer: async () => Uint8Array.from(fs.readFileSync(a)).buffer }),
                postMessage: (r) => attentes[r.numero][r.erreur ? 1 : 0](r.erreur ? new Error(r.erreur) : r.resultat) });
              let numero = 0;
              vm.runInContext(lire(fichier), page);
              return (genre, contenu = {}) => new Promise((ok, non) => { attentes[++numero] = [ok, non]; page.onmessage({ data: { genre, numero, ...structuredClone(contenu) } }); });
            }
            const page = vm.createContext({ window: {}, performance, navigator: { hardwareConcurrency: 6 } });
            vm.runInContext(lire("ensemble.js"), page);
            (async () => {
              const k = page.window.kreggs(ouvrir);
              await k("charger", { cerveau: d.static + "ia/cerveau.bin", moteur: d.static + "ia/moteur.wasm", regles: d.regles });
              await k("prendre", { ...d.match, camp: 1 });
              const r = [];
              for (const situation of d.situations) r.push((await k("reflechir", { situation, reglages: d.reglages })).reponse);
              console.log(JSON.stringify({ combien: k.combien, inutile: await k("reflechir", { situation: d.situations[0], reglages: d.reglages, utile: () => false }), reponses: r }));
            })().catch((e) => { console.error(e); process.exit(1); });"""
        partie, reflexion = self.partie, self.partie.reflexion
        toi, lui = self.depart["decks"]
        numeros = lambda deck: [moteur.NOMS.index(nom) for nom in deck["unites"]] + [moteur.GEARS.index(g) for g in deck["gears"]]
        regles = moteur.regles(self.depart["stats"], self.depart["couts"], self.depart["carte"], toi) + [self.depart["couts"][nom] for nom in moteur.NOMS[:24]]
        positions = []
        for graine in range(4):
            partie.nouvelle(json.dumps({**self.depart, "graine": graine}))
            partie.m.joueurs[1].energie = 7                           # assez pour avoir le choix
            positions.append((partie.m.copie(), json.loads(partie.situation())))
        demande = {"static": str(Path(__file__).parent / "static") + "/", "regles": regles, "situations": [s for _, s in positions], "reglages": [6, 40] + REFLEXION["longue"][2:],
                   "match": {"carte": "".join("".join(ligne) for ligne in self.depart["carte"]), "toi": numeros(toi), "kregg": numeros(lui), "bloques": [0] * 6}}
        r = json.loads(subprocess.run(["node", "-e", code], input=json.dumps(demande), capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual((r["combien"], r["inutile"]), (3, None))
        for (m, _), reponse in zip(positions, r["reponses"]):
            etapes = reflexion.lire_etapes(reponse, lui)
            self.assertGreater(len(etapes[-1]["compares"]), 1)
            for etape in etapes:
                if m.joueurs[1].relances > etape["avant"]["relances"]:      # après une relance
                    m.joueurs[1].relances -= 1
                    m.joueurs[1].main = list(etape["avant"]["main"])
                self.verifier_plan(m, 1, etape)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_kregg_ne_connait_pas_ton_deck(self):
        """Changer tes unités et tes Gears encore cachés ne doit rien changer à ce qu'il joue."""
        partie, ia, reponses = self.partie, self.kregg(), []
        toi, lui = self.depart["decks"]
        caches = [nom for nom in moteur.NOMS[:24] if nom not in toi["unites"]][:4]
        autre = {"unites": toi["unites"][:2] + caches, "gears": [g for g in moteur.GEARS[1:] if g not in toi["gears"]][:2]}
        for deck in (toi, autre):
            ia.nouveau_match(self.depart["carte"], [deck, lui])
            partie.nouvelle(json.dumps({**self.depart, "decks": [deck, lui], "graine": 3}))
            partie.m.joueurs[1].main = [lui["unites"][2], lui["unites"][3], lui["unites"][0]]
            reponses.append(list(ia.reflechir(json.loads(partie.situation()), 8, 60, 2, 9)))
        self.assertEqual(*reponses)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_revoir_un_match(self):
        """Un match enregistré, repris avant chaque manche : mêmes équipes, énergie, cœurs et relances qu'en vrai."""
        partie, revue, ia = self.partie, self.partie.revue, self.kregg()
        for graine in range(4):
            tirage = self.tirer(random.Random(graine))
            self.depart.update(tirage)
            toi, lui = tirage["decks"]
            etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": graine})))
            note, vrais = {"toi": toi, "kregg": lui, "manches": []}, []
            while not etat["fini"]:
                m = partie.m
                vrais.append(([m.equipe(0), m.equipe(1)], [(j.coeurs, j.energie, j.relances, sorted(j.gears)) for j in m.joueurs], list(m.joueurs[0].main)))
                gestes, coups = [], ["Prêt"]
                if m.joueurs[0].relances and graine % 2:
                    gestes.append([[], 0, ["relancer"]])
                    m.relancer(0)
                    m.relancer(1)
                    coups.insert(0, "Relancer les cartes")
                for camp in (0, 1):
                    bots.bot_simple(m, camp)
                    # Le bot a pu relancer aussi : on compte ce qui manque.
                    faites = vrais[-1][1][camp][2] - m.joueurs[camp].relances
                    if camp == 0:
                        gestes = [[[], 0, ["relancer"]]] * faites
                    else:
                        coups = ["Relancer les cartes"] * faites + ["Prêt"]
                fait = json.loads(partie.combattre())
                note["manches"].append({"gestes": gestes, "coups_kregg": coups, "equipes": fait["equipes"], "premier": fait["premier"], "gagnant": fait["gagnant"]})
                etat = json.loads(partie.etat())
            for n, (equipes, joueurs, main) in enumerate(vrais):
                r = revue.avant_manche(note, n, self.depart["stats"], self.depart["couts"], self.depart["carte"], partie.hasard)
                self.assertEqual([r.equipe(0), r.equipe(1)], equipes)
                self.assertEqual([(j.coeurs, j.energie, j.relances, sorted(j.gears)) for j in r.joueurs], joueurs)
            # Kregg à ta place, à la dernière manche.
            question = {"match": note, "numero": n, "main": main, **{cle: self.depart[cle] for cle in ("stats", "couts", "carte", "noms_gears")}}
            situation = json.loads(partie.a_ta_place(json.dumps(question)))
            ia.nouveau_match(tirage["carte"], tirage["decks"], camp=0)
            c = json.loads(partie.conseil(json.dumps(list(ia.reflechir(situation, 4, 40, 1, graine)))))
            self.assertEqual(c["phrases"][-1], "Prêt")
            self.assertTrue(all(u["camp"] == 0 and u["y"] >= 4 for u in c["equipe"]))
            anciennes = {u["nom"]: (u["x"], u["y"]) for u in equipes[0]}
            if n:                                      # ce qui a déjà combattu ne bouge plus
                self.assertEqual({u["nom"]: (u["x"], u["y"]) for u in c["equipe"] if u["nom"] in anciennes}, anciennes)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_noter_une_manche(self):
        """Tes gestes enregistrés redonnent ton équipe, et la note compare trois plans jouables."""
        partie, ia = self.partie, self.kregg()
        etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": 5})))
        gestes = []

        def faire(*action):
            nonlocal etat
            gestes.append([etat["main"], etat["energie"], list(action)])
            etat = json.loads(partie.agir(json.dumps(action)))
        faire("deplacer", etat["unites"][0]["nom"], *etat["libres"][-1])
        faire("relancer")                               # la dernière relance : seule la fin donne les cartes
        fin = etat["main"]
        equipe = partie.m.equipe(0)
        manche = {"gestes": gestes, "fin": fin, "equipes": equipe + partie.m.equipe(1), "premier": 0, "gagnant": 1}
        toi, lui = self.depart["decks"]
        question = {"match": {"toi": toi, "kregg": lui, "manches": [manche]}, "numero": 0, **{cle: self.depart[cle] for cle in ("stats", "couts", "carte")}}
        nombres = json.loads(partie.a_noter(json.dumps(question)))
        self.assertEqual((partie.m.equipe(0), partie.m.joueurs[0].main), (equipe, fin))
        ia.nouveau_match(self.depart["carte"], self.depart["decks"], camp=0)
        joue, place, trouve = json.loads(partie.jugement(json.dumps(list(ia.juger(nombres, 8, 60, 40, 3)))))
        self.assertEqual((joue["equipe"], joue["gain"], joue["hasard"]), (equipe, 0, 0))
        self.assertEqual(sorted(u["nom"] for u in place["equipe"]), sorted(u["nom"] for u in equipe))      # mêmes achats
        for plan in (place, trouve):
            cases = [(u["x"], u["y"]) for u in plan["equipe"]]
            self.assertTrue(len(set(cases)) == len(cases) and all(y >= 4 for _, y in cases))

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_refaire_une_manche_perdue(self):
        """L'exercice redonne tes cartes, relances comprises, et la même équipe reçoit la même note."""
        partie, ia = self.partie, self.kregg()
        etat, gestes = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": 7}))), []

        def faire(*action):
            nonlocal etat
            gestes.append([etat["main"], etat["energie"], list(action)])
            etat = json.loads(partie.agir(json.dumps(action)))
        faire("relancer")
        faire("deplacer", etat["unites"][0]["nom"], *etat["libres"][-1])
        for place, carte in enumerate(etat["main"]):
            if carte not in [u["nom"] for u in etat["unites"]] and self.depart["couts"][carte] <= etat["energie"]:
                faire("acheter", place, *etat["libres"][0])
                break
        equipe = partie.m.equipe(0)
        manche = {"main": gestes[0][0], "gestes": gestes, "fin": etat["main"], "equipes": equipe + partie.m.equipe(1), "premier": 0, "gagnant": 1}
        toi, lui = self.depart["decks"]
        question = json.dumps({"match": {"toi": toi, "kregg": lui, "manches": [manche]}, "numero": 0, **{cle: self.depart[cle] for cle in ("stats", "couts", "carte", "noms_gears")}})
        etat = json.loads(partie.reprendre(question))
        for main, energie, action in gestes:
            self.assertEqual((etat["main"], etat["energie"]), (main, energie))
            etat = json.loads(partie.agir_exercice(json.dumps(action)))
        refait = json.loads(partie.plan_fini())
        json.loads(partie.agir_exercice(json.dumps(["relancer"])))          # une relance de plus : des cartes au hasard
        self.assertTrue(all(partie.m.joueurs[0].main))
        ancien = json.loads(partie.plan_de_ce_jour(question))
        self.assertEqual((refait["equipe"], ancien["equipe"]), (equipe, equipe))
        self.assertEqual(refait["nombres"], ancien["nombres"])
        # Sans aucun achat, le même joueur doit avoir moins de chances. Et deux plans pareils, exactement les mêmes.
        partie.reprendre(question)
        rien = json.loads(partie.plan_fini())["nombres"]
        ia.nouveau_match(self.depart["carte"], self.depart["decks"], camp=0)
        a, b, c = ia.comparer(ancien["situation"], [ancien["nombres"], refait["nombres"], rien], 200, 3)
        self.assertEqual((a[0], b[1], b[2]), (b[0], 0, 0))
        self.assertLess(c[1], 0)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_kregg_note_chaque_coup(self):
        """Un coup par vraie décision, sans les hésitations, et chaque autre idée respecte les règles."""
        partie, ia = self.partie, self.kregg()
        etat, gestes = json.loads(partie.nouvelle(json.dumps({**self.depart, "graine": 5}))), []

        def faire(*action):
            nonlocal etat
            gestes.append([etat["main"], etat["energie"], list(action)])
            etat = json.loads(partie.agir(json.dumps(action)))
        nom, gear = etat["unites"][0]["nom"], etat["gears"][0]
        faire("deplacer", nom, *etat["libres"][-1])
        faire("deplacer", nom, *etat["libres"][-1])
        faire("poser_gear", gear, nom)
        faire("reprendre_gear", nom)
        faire("poser_gear", gear, nom)
        faire("relancer")
        for place, carte in enumerate(etat["main"]):
            if carte not in [u["nom"] for u in etat["unites"]] and self.depart["couts"][carte] <= etat["energie"]:
                faire("acheter", place, *etat["libres"][0])
                break
        manche = {"gestes": gestes, "fin": etat["main"], "equipes": partie.m.equipe(0) + partie.m.equipe(1), "premier": 0, "gagnant": 1}
        toi, lui = self.depart["decks"]
        question = {"match": {"toi": toi, "kregg": lui, "manches": [manche]}, "numero": 0, "noms_gears": {}, **{cle: self.depart[cle] for cle in ("stats", "couts", "carte")}}
        nombres = json.loads(partie.a_noter_coup_par_coup(json.dumps(question)))
        ia.nouveau_match(self.depart["carte"], self.depart["decks"], camp=0)
        notes = json.loads(partie.notes_des_coups(json.dumps(list(ia.juger_coups(nombres, 8, 20, 2, 20, 3)))))
        genres = [n["genre"] for n in notes]
        self.assertEqual(genres, [0, 3, 4] + [1] * (len(genres) - 4) + [5])
        for n in notes:
            cases = [(u["x"], u["y"]) for u in n["mieux"]]
            gears = [u["gear"] for u in n["mieux"] if u["gear"]]
            prix = sum(self.depart["couts"][u["nom"]] * (1 + len(u["tiers"])) for u in n["mieux"])
            self.assertTrue(len(set(cases)) == len(cases) and all(y >= 4 for _, y in cases))
            self.assertTrue(len(set(gears)) == len(gears) and prix <= 7)
            if n["genre"] != 4 and not n["relance"]:
                self.assertTrue(n["mieux"] != n["avant"] or n["gain"] == 0)

    def test_departs(self):
        """Les paires de départ : jouables, et la moyenne des matchs reste à 50 %."""
        d = json.loads((self.DOSSIER_DONNEES / "departs.json").read_text(encoding="utf-8"))
        self.assertEqual(len(d["unites"]), 24)
        self.assertTrue(all(p["cout"] <= 7 for p in d["paires"]))
        for cle in ("match", "manche1"):
            self.assertAlmostEqual(sum(p[cle] * p["n"] for p in d["paires"]) / sum(p["n"] for p in d["paires"]), 0.5, delta=0.005)

    @unittest.skipUnless(moteur.pret, "moteur Rust pas fabriqué")
    def test_ameliorations_pas_debloquees(self):
        """Ni toi ni Kregg n'utilisez une amélioration pas débloquée, et Kregg profite de celles qu'il a."""
        partie, ia = self.partie, self.kregg()
        toi, lui = self.depart["decks"]
        toi = {**toi, "tiers": {nom: [2] for nom in toi["unites"]}}
        vus = set()
        for graine, permis in enumerate(([], [3], [1, 3], [1, 3], [2], [2])):
            deck = {**lui, "tiers": {nom: permis for nom in lui["unites"]}}
            etat = json.loads(partie.nouvelle(json.dumps({**self.depart, "decks": [toi, deck], "graine": graine})))
            ia.nouveau_match(self.depart["carte"], [toi, deck])
            while not etat["fini"]:
                self.assertTrue(all(set(t) <= {2} for t in etat["possibles"].values()))
                nombres = json.loads(partie.situation())
                partie.jouer_ia(json.dumps(list(ia.reflechir(nombres, 4, 40, 1, graine))))
                bots.bot_simple(partie.m, 0)
                for camp, bons in ((0, {2}), (1, set(permis))):
                    for u in partie.m.joueurs[camp].unites:
                        self.assertLessEqual(set(u["tiers"]), bons)
                        vus.update((camp, t) for t in u["tiers"])
                partie.combattre()
                etat = json.loads(partie.etat())
        self.assertGreater(len([v for v in vus if v[0] == 1]), 1)

    def test_la_page_et_le_modele_des_decks_parlent_des_memes_unites(self):
        general = json.loads((Path(__file__).parent / "static" / "ia" / "donnees" / "general.json").read_text(encoding="utf-8"))
        self.assertEqual((general["noms"], general["gears"]), (moteur.NOMS[:24], moteur.GEARS[1:]))
        self.assertEqual(general["cartes"], list(stockage.lire_json("cartes.json", {})))

    def test_personne_ne_voit_les_achats_en_cours(self):
        self.partie.nouvelle(json.dumps({**self.depart, "graine": 1}))
        avant = self.partie.etat()
        bots.bot_simple(self.partie.m, 1)
        self.assertEqual(avant, self.partie.etat())              # le joueur ne voit pas ceux de Kregg
        avant = self.partie.situation()
        bots.bot_simple(self.partie.m, 0)
        self.assertEqual(avant, self.partie.situation())         # et Kregg ne voit pas ceux du joueur

    def test_achat_interdit(self):
        self.partie.nouvelle(json.dumps({**self.depart, "graine": 1}))
        with self.assertRaises(ValueError):
            self.partie.agir(json.dumps(["acheter", 0, 0, 0]))   # chez l'adversaire


if __name__ == "__main__":
    unittest.main()
