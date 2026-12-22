"""Vérifications automatiques. Pour les lancer : python tests.py

Elles utilisent un dossier temporaire : tes vraies données ne sont pas touchées.
"""

import re
import tempfile
import unittest
from pathlib import Path

import exporter
import stockage
from app import app, colorer_effet, image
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
        pages = ["/", "/regles-du-jeu", "/cartes", "/doutes"] + [f"/regles/{cle}" for cle in SECTIONS]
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
        self.assertIn('<span class="motcle">GO!</span>', html)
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


if __name__ == "__main__":
    unittest.main()
