"""Une nuit pour chercher ce qui fait vraiment progresser Kregg, puis une longue finale contre le Kregg du site.

    nuit-instinct.bat 40 25 110 12h30      minutes par style, par essai, puis pour la suite des deux meilleurs ; fin à 12 h 30
    nuit-instinct.bat 0 0 0 12h30          seulement la finale, avec les cerveaux déjà entraînés

1. Deux autres Kregg partent d'une vieille version et prennent un style : le Fonceur veut gagner vite, le Prudent veut garder ses PV.
   Un match sur deux, ils jouent contre le Kregg du site : ils cherchent ses failles.
2. Les essais : le même Kregg, entraîné aussi longtemps avec des réglages différents. Tous affrontent le Fonceur et le Prudent.
   Note d'un essai : ses matchs gagnés à l'instinct contre le Kregg du site, le Fonceur et le Prudent.
3. Les deux meilleurs essais continuent.
4. La finale. Avec toute la réflexion, contre le Kregg du site : ces deux-là, la meilleure façon de réfléchir du tournoi
   (nuit_avance.py), et le Kregg du site avec deux fois plus de calcul, pour savoir d'où vient un progrès. Un bloc sur deux essaie
   toutes les unités et tous les Gears.
Rien n'est mis sur le site. Résultats : resultats/avance/journal.txt et la page Entraînement.
"""

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

import nuit_avance as avance
import nuit_reflexion as nuit
import patchs
import tous

FACON = "l'adversaire réfléchit + 1 manche + idées"
# Le nom, puis : gagner en gardant des PV, perdre de justesse, gagner vite (voir STYLE dans tous.py).
STYLES = {"fonceur": "0,0.2,0.6", "prudent": "0.6,0.4,0"}
DEPART = 60                       # la vieille version d'où ils partent
# Les réglages de chaque essai (voir le haut de tous.py).
ESSAIS = {
    "comme avant": {},
    "apprend plus vite": {"REPRISE": "0.001"},
    "essaie plus de choses": {"ENTROPIE": "0.03,0.006"},
    "gagner largement compte": {"STYLE": "0.3,0.3,0", "STYLE_PASSAGER": "1"},
    "apprend de sa réflexion": {"FILS_PARTAGES": "4,7"},
    "apprend surtout de sa réflexion": {"FILS_PARTAGES": "3,8", "POIDS_CONSEILS": "2", "REGLAGES_CONSEILS": "8,40,2,16,70,3,1,1,1,1"},
}
PAR_DEFAUT = {"STYLE": "0,0,0", "STYLE_PASSAGER": "0", "REPRISE": "0.0003", "ENTROPIE": "0.012,0.004", "FILS_PARTAGES": "6,0", "POIDS_CONSEILS": "0.5",
              "REGLAGES_CONSEILS": "16,80,3,16,70,4,3,1,1,1"}
DERNIERE = int(sorted(tous.DOSSIER.glob("version-*.pt"))[-1].stem[8:])       # tous les essais partent de là
VIEILLES = (40, 80, 120)          # il doit toujours savoir battre ses anciens styles


def assembler(nom, dossier):
    """Le dernier instinct de ce dossier, avec le juge du site. Rend ce cerveau et son numéro de version."""
    fichier = sorted(dossier.glob("version-*.bin"))[-1]
    instinct, site = np.fromfile(fichier, "<f4"), np.fromfile(nuit.SITE, "<f4")
    assert (instinct[:3] == site[:3]).all() and len(instinct) < len(site), "ce n'est pas le même réseau"
    cerveau = avance.DOSSIER / f"{nom}.bin"
    np.concatenate([instinct, site[len(instinct):]]).tofile(cerveau)
    return cerveau, int(fichier.stem[8:])


def vite(a, b, matchs=12000):
    """La part de matchs gagnés par a contre b, sans réfléchir."""
    r = subprocess.run([str(nuit.ARENE), str(avance.DOSSIER / "regles.bin"), str(matchs), "77", f"{a}~", f"{b}~"], capture_output=True, text=True, check=True,
                       env={**os.environ, "FILS": str(nuit.FILS)}, creationflags=subprocess.IDLE_PRIORITY_CLASS)
    return json.loads(r.stdout)["gagnes"]


def dossier_de(genre, nom, version):
    """Le dossier de ses versions. La première fois, la version de départ y est copiée, avec le juge du site pour réfléchir."""
    dossier = tous.DOSSIER.parent / genre / nom
    dossier.mkdir(parents=True, exist_ok=True)
    if not list(dossier.glob("version-*.pt")):
        for fin in ("bin", "pt"):
            shutil.copy(tous.DOSSIER / f"version-{version:04d}.{fin}", dossier)
        shutil.copy(nuit.SITE, dossier / "cerveau.bin")
    return dossier


def apprendre(minutes, dossier, rivaux, part, reglages):
    """Un instinct s'entraîne. En panne, il repart de sa dernière version."""
    os.environ |= PAR_DEFAUT | reglages | {"VERSIONS": str(dossier), "RIVAUX": ";".join(map(str, rivaux)), "PART_RIVAUX": str(part)}
    debut = time.time()
    for _ in range(5):
        deja = (time.time() - debut) / 60
        if deja > minutes - 0.5 or tous.lancer([str(minutes), str(deja)], nuit.dire) == 0:
            return
        nuit.dire("panne : il repart de sa dernière version")
        time.sleep(10)


def styles(minutes):
    """Le Fonceur et le Prudent apprennent (minutes chacun, 0 = garder ceux d'avant). Rend leurs cerveaux."""
    autres = {}
    for nom, style in STYLES.items():
        if minutes:
            nuit.dire(f"--- le {nom} apprend, {minutes:.0f} minutes")
            apprendre(minutes, dossier_de("styles", nom, DEPART), [nuit.SITE], 0.5, {"STYLE": style})
        if (tous.DOSSIER.parent / "styles" / nom).exists():
            autres[nom], v = assembler(nom, dossier_de("styles", nom, DEPART))
            nuit.dire(f"le {nom} (version {v}), à l'instinct, contre le Kregg du site : {vite(autres[nom], nuit.SITE):.1%} sur 12000 matchs")
    return autres


def noter(noms, autres):
    """La note de chaque essai, du meilleur au moins bon : [(nom, cerveau, note)]."""
    notes = []
    for nom in noms:
        cerveau, v = assembler("essai " + nom, dossier_de("essais", nom, DERNIERE))
        face = {"site": vite(cerveau, nuit.SITE)} | {a: vite(cerveau, f) for a, f in autres.items()}
        note = sum(face.values()) / len(face)
        notes.append((nom, cerveau, note))
        nuit.dire(f"   {note:.1%} | {nom} (version {v}) | " + ", ".join(f"{a} {x:.1%}" for a, x in face.items()))
    return sorted(notes, key=lambda x: -x[2])


def main(par_style, par_essai, suite, fin):
    noyau = ctypes.WinDLL("kernel32", use_last_error=True)
    verrou = noyau.CreateMutexW(None, False, os.environ.get("VERROU") or "tricky-tactics-entrainement")
    if not verrou or ctypes.get_last_error() == 183:              # 183 : ce nom existe déjà
        sys.exit("Un entraînement tourne déjà.")
    noyau.SetThreadExecutionState(0x80000001)                     # pas de mise en veille
    avance.DOSSIER.mkdir(parents=True, exist_ok=True)
    tous.SILENCE = 40 * 60                                        # ses leçons sont plus lentes quand il apprend de sa réflexion
    nuit.DOSSIER, nuit.BLOC, nuit.arret = avance.DOSSIER, avance.BLOC, fin
    nuit.priorite = lambda: (subprocess.IDLE_PRIORITY_CLASS, nuit.FILS)
    tous.regles().astype("<f4").tofile(avance.DOSSIER / "regles.bin")
    nuit.dire(f"=== nuit de l'instinct jusqu'à {time.strftime('%H:%M', time.localtime(fin))}, {nuit.FILS} fils")
    autres = styles(par_style)
    os.environ["ANCIENNES"] = str(tous.DOSSIER)                    # ses anciennes versions restent ses adversaires
    face = {"site": 0.5} | {a: vite(nuit.SITE, f) for a, f in autres.items()}
    nuit.dire(f"note du Kregg du site : {sum(face.values()) / len(face):.1%} | " + ", ".join(f"{a} {x:.1%}" for a, x in face.items()))
    for nom, reglages in ESSAIS.items():
        if par_essai:
            nuit.dire(f"--- essai : {nom}, {par_essai:.0f} minutes")
            apprendre(par_essai, dossier_de("essais", nom, DERNIERE), autres.values(), 0.3, reglages)
    nuit.dire("les essais, à l'instinct, contre le Kregg du site et les deux styles")
    meilleurs = [nom for nom, _, _ in noter(ESSAIS, autres)[:2]]
    if suite:
        for nom in meilleurs:
            nuit.dire(f"--- il continue : {nom}, {suite / 2:.0f} minutes")
            apprendre(suite / 2, dossier_de("essais", nom, DERNIERE), autres.values(), 0.3, ESSAIS[nom])
        nuit.dire("après la suite")
    finalistes = noter(meilleurs, autres)
    for nom, cerveau, _ in finalistes:
        for v in VIEILLES:
            vieille = tous.DOSSIER / f"version-{v:04d}.bin"
            if vieille.exists():
                nuit.dire(f"   contre la version {v} : {nom} {vite(cerveau, vieille):.1%}, le Kregg du site {vite(nuit.SITE, vieille):.1%}")

    # Les Kregg des jours passés rejouent contre celui du site, pour la page « Patchs ».
    def rencontre(a, b, matchs, graine):
        r = nuit.rencontre(a, b, matchs, graine) if nuit.reste() else None
        return r and r["gagnes"]
    for nom, n in patchs.mesurer(rencontre).items():
        if n["matchs"]:
            nuit.dire(f"   Kregg du {nom} contre celui du site : {n['points'] / n['matchs']:.1%} sur {n['matchs']} matchs")

    cahier, facon = avance.Cahier(), avance.FORTE + avance.FACONS[FACON]
    jour = time.strftime("%d/%m")
    joueurs = {f"essai « {nom} » du {jour}": f"{cerveau}@{avance.FORTE + avance.SITE}" for nom, cerveau, _ in finalistes}
    joueurs |= {FACON: f"{nuit.SITE}@{facon}",
                "comme le site, avec plus de calcul": f"{nuit.SITE}@{avance.reglages('comme le site, avec plus de calcul', avance.FORTE)}"}
    duels = cahier.notes["duels"]

    def classement():
        nuit.dire("finale, avec toute la réflexion, contre le Kregg du site")
        for n in sorted((n for n in joueurs if avance.FORTE + n in duels), key=lambda n: -duels[avance.FORTE + n]["points"] / duels[avance.FORTE + n]["matchs"]):
            nuit.dire(avance.ligne(n, duels[avance.FORTE + n]))

    bilan = time.time() + 3600
    while nuit.reste():
        lus = {nom: duels.get(avance.FORTE + nom, {"matchs": 0, "points": 0}) for nom in joueurs}
        # Celui qui n'a plus de chance d'être meilleur que le site s'arrête là.
        vivants = [n for n, r in lus.items() if r["matchs"] < 3 * avance.BLOC or r["points"] / r["matchs"] + 2 * nuit.marge(0, r["matchs"]) > 0.5]
        if not vivants:
            break
        nom = min(vivants, key=lambda n: lus[n]["matchs"])
        cahier.jouer(avance.FORTE + nom, joueurs[nom], f"{nuit.SITE}@{avance.FORTE + avance.SITE}")
        if time.time() > bilan:
            bilan = time.time() + 3600
            classement()
    classement()
    cahier.vivier.bilan(nuit.dire)
    nuit.dire("=== nuit de l'instinct terminée")


if __name__ == "__main__":
    ici, (h, m) = time.localtime(), sys.argv[-1].split("h")
    reste = (int(h) * 60 + int(m or 0) - ici.tm_hour * 60 - ici.tm_min - ici.tm_sec / 60) % 1440
    main(*[float(x) for x in sys.argv[1:-1]], time.time() + reste * 60)
