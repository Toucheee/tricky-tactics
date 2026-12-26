"""Kregg apprend à voir plusieurs coups d'avance. Tourne sans fin, par cycles d'environ 2 heures.

    double-clic sur nuit-avance.bat          jusqu'à ce que tu fermes la fenêtre
    python nuit_avance.py 480                pendant 480 minutes
    python nuit_avance.py 8h                 jusqu'à 8 h

Chaque cycle :
1. Un tournoi. Chaque façon de réfléchir affronte celle du site : imaginer un adversaire qui réfléchit, jouer 1 ou 2 manches
   d'avance ou jusqu'à la fin du match, garder ses cartes et bloquer le Garden Gnome. Les meilleures jouent plus.
   Un bloc sur deux essaie aussi toutes les unités, tous les Gears et leurs couples, au moins un peu chacun (decks_faibles.py).
2. Pendant ce temps, son juge (ses pourcentages) réapprend avec tous ces matchs. Gardé s'il se trompe moins et gagne nettement.
3. Une finale : les deux meilleures façons, avec toute la réflexion du site, contre le Kregg du site.
4. L'examen : la meilleure rejoue les manches de ses vrais matchs contre le joueur.

Rien n'est mis sur le site. Résultats : resultats/avance/journal.txt. Arrêté ou en panne, il reprend où il en était.
"""

import ctypes
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import decks_faibles
import examen
import monde
import nuit_reflexion as nuit
import tous

DOSSIER = Path(os.environ.get("DOSSIER") or Path(__file__).parent / "resultats" / "avance")      # un autre dossier pour les essais
# La fin des réglages, après « équipes, plans, mains, finalistes » : malins, prévoit, logique, marge, dernier regard, puis les nouveaux :
# adversaire qui réfléchit (essais), fois où il joue la suite, manches de plus (9 = jusqu'à la fin), plans essayés dans ces manches,
# idées du joueur (garder un Gear, une unité ou de l'énergie ; bloquer le Garden Gnome). Voir Reglages dans moteur/src/recherche.rs.
SITE = "3,1,1,0,1,0,0,0,0,0"
FACONS = {
    "1 manche d'avance": "3,1,1,0,1,0,10,1,0,0",
    "2 manches d'avance": "3,1,1,0,1,0,10,2,0,0",
    "jusqu'à la fin du match": "3,1,1,0,1,0,10,9,0,0",
    "idées du joueur": "3,1,1,0,1,0,0,0,0,1",
    "2 manches d'avance + idées": "3,1,1,0,1,0,10,2,0,1",
    "jusqu'à la fin + idées": "3,1,1,0,1,0,10,9,0,1",
    "1 manche réfléchie + idées": "3,1,1,0,1,0,1,1,8,1",
    "2 manches réfléchies + idées": "3,1,1,0,1,0,1,2,8,1",
    "l'adversaire réfléchit": "1,1,1,0,1,16,0,0,0,0",
    "l'adversaire réfléchit + 1 manche + idées": "1,1,1,0,1,16,10,1,0,1",
    "l'adversaire réfléchit + fin + idées": "1,1,1,0,1,16,10,9,0,1",
    "comme le site, avec plus de calcul": "",            # pour savoir si le progrès vient de l'idée ou du temps passé
}
LEGERE, FORTE = "10,80,3,4,", "20,160,4,6,"
BLOC = int(os.environ.get("BLOC") or 160)
TOURNOI = 60 * float(os.environ.get("TOURNOI_MINUTES") or 75)        # les durées d'un cycle, en minutes
FINALE = 60 * float(os.environ.get("FINALE_MINUTES") or 35)
JUGE = float(os.environ.get("JUGE_MINUTES") or 12)
TIRAGES = int(os.environ.get("TIRAGES") or 9)


def reglages(nom, debut):
    if FACONS[nom]:
        return debut + FACONS[nom]
    return ("20,160,3,4," if debut == LEGERE else "40,320,5,6,") + SITE


def ligne(nom, r):
    n, annonce, vrai, combats = r["confiance"]
    return (f"   {r['points'] / r['matchs']:.1%} ± {2 * nuit.marge(0, r['matchs']):.1%} sur {r['matchs']} matchs | {nom} | se voit gagner {annonce / n:.0%}, gagne {vrai / n:.0%}"
            f" | {combats / n:.0f} combats par manche{nuit.gachis(r)}")


class Cahier:
    """Tous les résultats, écrits après chaque bloc."""
    def __init__(self):
        self.fichier = DOSSIER / "tournoi.json"
        self.notes = json.loads(self.fichier.read_text(encoding="utf-8")) if self.fichier.exists() else {"blocs": 0, "cycles": 0, "examens": {}, "duels": {}}
        self.vivier = decks_faibles.Vivier(DOSSIER / "decks.json", {n: monde.COUTS[nom] for n, nom in enumerate(tous.UNITES)})

    def garder(self):
        provisoire = self.fichier.with_suffix(".tmp")
        provisoire.write_text(json.dumps(self.notes, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(provisoire, self.fichier)

    def jouer(self, cle, a, b):
        """Un bloc de matchs de a contre b, ajouté aux résultats de « cle »."""
        numero = self.notes["blocs"]
        self.notes["blocs"] += 1
        r = nuit.rencontre(a, b, BLOC, 1_000_000 + numero, DOSSIER / f"lecons-{numero:05d}.bin", self.vivier if numero % 2 else None)
        if r:
            t = self.notes["duels"].setdefault(cle, {"matchs": 0, "points": 0.0, "confiance": [0.0] * 4, "gaches": [0] * 4})
            t["matchs"] += BLOC
            t["points"] += r["gagnes"] * BLOC
            t["confiance"] = [x + y for x, y in zip(t["confiance"], r["confiance"])]
            t["gaches"] = [x + y for x, y in zip(t["gaches"], r["gaches"][0])]
        self.garder()

    def classement(self, debut):
        l = [(nom, self.notes["duels"][debut + nom]) for nom in FACONS if debut + nom in self.notes["duels"]]
        for nom, r in sorted(l, key=lambda x: -x[1]["points"] / x[1]["matchs"]):
            nuit.dire(ligne(nom, r))

    def meilleures(self, combien):
        """Les plus sûres : le bas de leur marge est le plus haut, pour ne pas choisir un coup de chance."""
        d = {n: self.notes["duels"][LEGERE + n] for n in FACONS if LEGERE + n in self.notes["duels"] and FACONS[n]}
        return sorted(d, key=lambda n: nuit.marge(0, d[n]["matchs"]) - d[n]["points"] / d[n]["matchs"])[:combien]


def cycle(cahier, cerveau, fond):
    fin = time.time() + TOURNOI
    appris = fond.submit(nuit.nouveau_juge, JUGE, cerveau) if len(list(DOSSIER.glob("lecons-*.bin"))) >= int(os.environ.get("AU_MOINS") or 20) else None
    duels = cahier.notes["duels"]

    def espoir(nom):
        r = duels.get(LEGERE + nom, {"matchs": 0})
        return 9 - r["matchs"] / 1000 if r["matchs"] < 2 * BLOC else r["points"] / r["matchs"] + 1.5 * nuit.marge(0, r["matchs"])
    while time.time() < fin and nuit.reste():
        nom = max(FACONS, key=espoir)
        cahier.jouer(LEGERE + nom, f"{cerveau}@{reglages(nom, LEGERE)}", f"{cerveau}@{LEGERE + SITE}")
    nuit.dire("tournoi, contre la façon du site (réflexion légère)")
    cahier.classement(LEGERE)

    # Le nouveau juge : il doit aussi gagner nettement contre le précédent.
    if appris and nuit.reste():
        try:
            neuf = appris.result()
            if neuf:
                cle = f"juge {cahier.notes['cycles']}"
                for _ in range(max(1, nuit.MATCHS_JUGE // BLOC)):
                    cahier.jouer(cle, f"{neuf}@{LEGERE + SITE}", f"{cerveau}@{LEGERE + SITE}")
                r = duels.get(cle)
                garde = bool(r) and r["points"] / r["matchs"] - 2 * nuit.marge(0, r["matchs"]) > 0.5
                nuit.dire(f"nouveau juge contre le précédent, {'gardé' if garde else 'refusé'} :")
                if r:
                    nuit.dire(ligne(cle, r))
                if garde:
                    os.replace(neuf, DOSSIER / "juge.bin")
                    cerveau = DOSSIER / "juge.bin"
        except Exception as erreur:                                 # le reste continue même sans nouveau juge
            nuit.dire(f"le juge n'a pas pu apprendre : {erreur}")

    fin = time.time() + FINALE
    choix = cahier.meilleures(2)
    while choix and time.time() < fin and nuit.reste():
        nom = min(choix, key=lambda n: duels.get(FORTE + n, {"matchs": 0})["matchs"])
        cahier.jouer(FORTE + nom, f"{cerveau}@{reglages(nom, FORTE)}", f"{nuit.SITE}@{FORTE + SITE}")
    nuit.dire("finale, avec toute la réflexion, contre le Kregg du site")
    cahier.classement(FORTE)

    for nom in ["le Kregg du site"] + choix[:1]:
        if nom in cahier.notes["examens"] or not nuit.reste():
            continue
        debut = time.time()
        r = [int(x) for x in (FORTE + (FACONS.get(nom) or SITE)).split(",")]
        notes = examen.examen(nuit.SITE, tuple(r[:3]), TIRAGES, nuit.FILS, tuple(r[3:]))
        cahier.notes["examens"][nom] = sum(x[3] for x in notes) / max(1, len(notes))
        nuit.dire(f"examen sur {len(notes)} manches contre le joueur : {cahier.notes['examens'][nom]:.1%} | {nom} | {time.time() - debut:.0f} s")
    cahier.vivier.bilan(nuit.dire)
    cahier.notes["cycles"] += 1
    cahier.garder()
    nuit.dire(f"=== cycle {cahier.notes['cycles']} terminé")
    return cerveau


def main(minutes):
    noyau = ctypes.WinDLL("kernel32", use_last_error=True)
    verrou = noyau.CreateMutexW(None, False, "tricky-tactics-entrainement")
    if not verrou or ctypes.get_last_error() == 183:              # 183 : ce nom existe déjà
        sys.exit("Un entraînement tourne déjà.")
    noyau.SetThreadExecutionState(0x80000001)                     # pas de mise en veille
    entree, mode = noyau.GetStdHandle(-10), ctypes.c_uint32()     # un clic dans la fenêtre ne la met pas en pause
    if noyau.GetConsoleMode(ctypes.c_void_p(entree), ctypes.byref(mode)):
        noyau.SetConsoleMode(ctypes.c_void_p(entree), (mode.value | 0x80) & ~0x40)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    nuit.DOSSIER, nuit.BLOC = DOSSIER, BLOC
    # Toujours en priorité basse : le PC reste utilisable pendant le calcul.
    nuit.priorite = lambda: (subprocess.IDLE_PRIORITY_CLASS, nuit.FILS)
    noyau.SetPriorityClass(ctypes.c_void_p(-1), subprocess.IDLE_PRIORITY_CLASS)
    tous.regles().astype("<f4").tofile(DOSSIER / "regles.bin")
    nuit.arret = time.time() + minutes * 60
    nuit.dire(f"=== plusieurs coups d'avance, {'sans heure de fin' if minutes == float('inf') else f'{minutes:.0f} minutes'}, {nuit.FILS} fils")
    cahier = Cahier()
    cerveau = DOSSIER / "juge.bin" if (DOSSIER / "juge.bin").exists() else nuit.SITE
    with ThreadPoolExecutor(1) as fond:
        while nuit.reste():
            cerveau = cycle(cahier, cerveau, fond)
    nuit.dire("=== arrêté à l'heure demandée")


if __name__ == "__main__":
    choix = sys.argv[1] if len(sys.argv) > 1 else "inf"
    if choix.endswith("h"):                                         # une heure d'arrêt : « 8h »
        ici = time.localtime()
        choix = (int(choix[:-1]) * 60 - ici.tm_hour * 60 - ici.tm_min - ici.tm_sec / 60) % 1440
    main(float(choix))
