"""La nuit « plusieurs coups d'avance » : Kregg joue mieux s'il imagine un adversaire qui réfléchit, ou s'il joue aussi les manches suivantes ?

    double-clic sur nuit-avance.bat          jusqu'à 8 h du matin
    python nuit_avance.py 480                pendant 480 minutes

1. Un tournoi (3/5 du temps) : chaque façon de réfléchir affronte celle du site. Toutes jouent un peu, puis les meilleures jouent plus.
2. Une finale (le reste) : les deux meilleures, avec toute la réflexion du site.
3. L'examen : elles rejouent les manches de ses vrais matchs contre le joueur.

Rien n'est mis sur le site. À lire le lendemain : resultats/avance/journal.txt. Arrêté ou en panne, il reprend où il en était.
"""

import ctypes
import json
import os
import sys
import time
from pathlib import Path

import nuit_reflexion as nuit
import examen
import monde      # noqa: F401  il dit à Python où trouver moteur.py
import tous

DOSSIER = Path(__file__).parent / "resultats" / "avance"
# La fin des réglages, après « équipes, plans, mains, finalistes » : malins, prévoit, logique, marge, dernier regard, puis les nouveaux :
# adversaire qui réfléchit (essais), fois où il joue la suite, manches de plus (9 = jusqu'à la fin), plans essayés dans ces manches.
SITE = "3,1,1,0,1,0,0,0,0"
FACONS = {
    "l'adversaire réfléchit un peu": "1,1,1,0,1,8,0,0,0",
    "l'adversaire réfléchit": "1,1,1,0,1,16,0,0,0",
    "1 manche d'avance": "3,1,1,0,1,0,3,1,0",
    "2 manches d'avance": "3,1,1,0,1,0,3,2,0",
    "jusqu'à la fin du match": "3,1,1,0,1,0,3,9,0",
    "1 manche d'avance, réfléchie": "3,1,1,0,1,0,1,1,8",
    "l'adversaire réfléchit + 1 manche d'avance": "1,1,1,0,1,16,3,1,0",
    "l'adversaire réfléchit + fin du match": "1,1,1,0,1,16,3,9,0",
    "comme le site, avec plus de calcul": "",          # pour savoir si le progrès vient de l'idée ou du temps passé
}
LEGERE, FORTE, DOUBLE = "10,80,3,4,", "20,160,4,6,", "20,160,3,4,"
BLOC = int(os.environ.get("BLOC") or 180)
PART = float(os.environ.get("PART") or 0.6)          # la part du tournoi. PART=0 : seulement la finale et l'examen, pour les répéter
EXAMEN = float(os.environ.get("EXAMEN") or 20)       # les minutes gardées pour l'examen


def reglages(nom, debut):
    return (DOUBLE if debut == LEGERE else "40,320,5,6,") + SITE if not FACONS[nom] else debut + FACONS[nom]


def ligne(nom, r):
    n, annonce, vrai, combats = r["confiance"]
    return (f"   {r['points'] / r['matchs']:.1%} ± {2 * nuit.marge(0, r['matchs']):.1%} sur {r['matchs']} matchs | {nom} | se voit gagner {annonce / n:.0%}, gagne {vrai / n:.0%}"
            f" | {combats / n:.0f} combats par manche{nuit.gachis(r)}")


def jouer(resultats, cle, a, b, graine):
    r = nuit.rencontre(f"{nuit.SITE}@{a}", f"{nuit.SITE}@{b}", BLOC, graine, DOSSIER / f"lecons-{graine}.bin")      # gardés pour réapprendre à son juge plus tard
    if r:
        t = resultats.setdefault(cle, {"matchs": 0, "points": 0.0, "confiance": [0.0] * 4, "gaches": [0] * 4})
        t["matchs"] += BLOC
        t["points"] += r["gagnes"] * BLOC
        t["confiance"] = [x + y for x, y in zip(t["confiance"], r["confiance"])]
        t["gaches"] = [x + y for x, y in zip(t["gaches"], r["gaches"][0])]
        provisoire = DOSSIER / "tournoi.tmp"
        provisoire.write_text(json.dumps(resultats, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(provisoire, DOSSIER / "tournoi.json")


def classement(resultats, debut):
    l = [(nom, resultats[debut + nom]) for nom in FACONS if debut + nom in resultats]
    for nom, r in sorted(l, key=lambda x: -x[1]["points"] / x[1]["matchs"]):
        nuit.dire(ligne(nom, r))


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
    nuit.DOSSIER = DOSSIER
    nuit.FILS_SOIR = nuit.FILS                                    # il a dit : 85 % du processeur au plus, soir compris
    tous.regles().astype("<f4").tofile(DOSSIER / "regles.bin")
    fichier = DOSSIER / "tournoi.json"
    resultats = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    debut, nuit.arret = time.time(), time.time() + minutes * 60
    fin_examen = nuit.arret
    nuit.arret -= 60 * min(EXAMEN, 0.3 * minutes)                     # le temps de l'examen
    fin_tournoi = debut + PART * (nuit.arret - debut)
    nuit.dire(f"=== nuit « plusieurs coups d'avance », {minutes:.0f} minutes, {nuit.FILS} fils")
    tour = sum(r["matchs"] for r in resultats.values()) // BLOC
    while time.time() < fin_tournoi and nuit.reste():
        def espoir(nom):
            r = resultats.get(LEGERE + nom, {"matchs": 0})
            return 9 - r["matchs"] / 1000 if r["matchs"] < 2 * BLOC else r["points"] / r["matchs"] + 1.5 * nuit.marge(0, r["matchs"])
        nom = max(FACONS, key=espoir)
        jouer(resultats, LEGERE + nom, reglages(nom, LEGERE), LEGERE + SITE, 1_000_000 + tour)
        tour += 1
        if tour % 10 == 0:
            nuit.dire("tournoi, contre la façon du site (réflexion légère)")
            classement(resultats, LEGERE)
    nuit.dire("=== fin du tournoi, contre la façon du site (réflexion légère)")
    classement(resultats, LEGERE)
    # Les plus sûres : le bas de leur marge est le plus haut. Une panne laisse au moins une façon.
    sures = sorted([n for n in FACONS if LEGERE + n in resultats and FACONS[n]], reverse=True,
                   key=lambda n: resultats[LEGERE + n]["points"] / resultats[LEGERE + n]["matchs"] - nuit.marge(0, resultats[LEGERE + n]["matchs"]))[:2]
    nuit.dire("finale, avec toute la réflexion du site : " + " | ".join(sures))
    while sures and nuit.reste():
        nom = min(sures, key=lambda n: resultats.get(FORTE + n, {"matchs": 0})["matchs"])
        jouer(resultats, FORTE + nom, reglages(nom, FORTE), FORTE + SITE, 2_000_000 + tour)
        tour += 1
    nuit.dire("=== résultat de la finale, contre le Kregg du site")
    classement(resultats, FORTE)
    # Ses vrais matchs contre le joueur : combien de ces manches chaque façon gagne.
    dure = 0
    for nom in [None] + sures:
        avant = time.time()
        if avant + dure > fin_examen:
            nuit.dire(f"pas le temps pour l'examen : {nom}")
            break
        debut_r, fin_r = (FORTE + (FACONS[nom] if nom else SITE)).split(",")[:3], (FORTE + (FACONS[nom] if nom else SITE)).split(",")[3:]
        tirages = int(os.environ.get("TIRAGES") or 9)
        r = examen.examen(nuit.SITE, tuple(map(int, debut_r)), tirages, nuit.FILS, tuple(map(int, fin_r)))
        nuit.dire(f"examen sur {len(r)} manches contre le joueur : {sum([x[3] for x in r]) / max(1, len(r)):.1%} | {nom or 'le Kregg du site'} | {time.time() - avant:.0f} s")
        dure = time.time() - avant
    nuit.dire("=== terminé")


if __name__ == "__main__":
    choix = sys.argv[1] if len(sys.argv) > 1 else "8h"
    if choix.endswith("h"):                                         # une heure d'arrêt : « 8h »
        ici = time.localtime()
        choix = (int(choix[:-1]) * 60 - ici.tm_hour * 60 - ici.tm_min - ici.tm_sec / 60) % 1440
    main(float(choix))
