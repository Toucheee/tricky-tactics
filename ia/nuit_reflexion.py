"""La nuit de réflexion : Kregg cherche comment mieux réfléchir, au lieu d'entraîner son instinct.

    python nuit_reflexion.py 480          pendant 480 minutes (ou double-clic sur nuit-reflexion.bat)

1. Un tournoi : plusieurs façons de réfléchir affrontent celle d'aujourd'hui. Les meilleures jouent plus.
   Un match sur deux se joue avec des decks de la meta (voir meta.py), les autres avec des decks au hasard.
2. Son « juge » (ses chances après un combat) réapprend avec tous ces matchs réfléchis, sur les cartes à l'endroit et retournées,
   puis ce que coûtent les améliorations pas débloquées (manques.py).
3. La finale : la meilleure façon et le nouveau juge contre le Kregg du site.

Rien n'est mis sur le site : le résultat est dans resultats/reflexion/journal.txt, à lire le lendemain.
Arrêté ou en panne, il reprend où il en était : tournoi.json garde tous les résultats.
"""

import ctypes
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

import manques
import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur
import tous

DOSSIER = Path(__file__).parent / "resultats" / "reflexion"
SITE = Path(__file__).parent.parent / "static" / "ia" / "cerveau.bin"
ARENE = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
# équipes imaginées, plans essayés, mains imaginées avant de relancer, finalistes revérifiés, adversaires malins,
# prévoit plusieurs relances (0 ou 1). Voir Reglages dans moteur/src/recherche.rs.
ACTUELLE = "16,80,4,0,0,0"
FACONS = ["16,80,4,6,0,0", "16,80,4,0,0,1", "16,80,4,0,4,0", "16,80,4,6,0,1", "16,80,8,6,0,1", "16,40,8,6,0,1",
          "8,40,12,6,0,1", "32,80,4,6,0,1", "16,80,12,6,0,1", "16,80,6,6,3,1", "24,60,8,12,0,1"]
BLOC = int(os.environ.get("BLOC") or 240)    # matchs par rencontre. Un petit bloc laisse le processeur attendre ses derniers matchs
FILS = int(os.environ.get("FILS") or 10)


def dire(texte):
    print(texte, flush=True)
    with open(DOSSIER / "journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m %H:%M:%S ") + texte + "\n")


def rencontre(a, b, matchs, graine, lecons=None):
    """Des matchs entre deux joueurs. Rend ce qu'écrit l'arène, ou None en cas de panne."""
    env = {**os.environ, "FILS": str(FILS), "META": "1", **({"APRES": str(lecons)} if lecons else {})}
    try:
        r = subprocess.run([str(ARENE), str(DOSSIER / "regles.bin"), str(matchs), str(graine), a, b], capture_output=True, text=True,
                           env=env, timeout=3600, creationflags=subprocess.IDLE_PRIORITY_CLASS)
        return json.loads(r.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError) as erreur:
        dire(f"panne de l'arène : {erreur}")
        time.sleep(20)
        return None


def marge(gagnes, matchs):
    """L'incertitude d'un pourcentage : le vrai est presque toujours à moins de deux fois ça."""
    return math.sqrt(0.25 / matchs)


def tournoi(fin, resultats, garder):
    """Chaque façon joue d'abord 2 blocs, puis on fait jouer celle qui peut encore être la meilleure."""
    while time.time() < fin and shutil.disk_usage(DOSSIER).free > 5e9:
        def espoir(f):
            r = resultats.get(f, {"matchs": 0})
            return 9 - r["matchs"] / 1000 if r["matchs"] < 2 * BLOC else r["points"] / r["matchs"] + 1.5 * marge(0, r["matchs"])
        facon = max(FACONS, key=espoir)
        numero = sum(r["blocs"] for r in resultats.values())
        lecons = DOSSIER / f"lecons-{numero:04d}.bin"
        r = rencontre(f"{SITE}@{facon}", f"{SITE}@{ACTUELLE}", BLOC, 10_000 + numero, lecons)
        t = resultats.setdefault(facon, {"matchs": 0, "points": 0.0, "blocs": 0, "secondes": 0.0, "confiance": [0.0] * 4})
        t["blocs"] += 1
        if r:
            t["matchs"] += BLOC
            t["points"] += r["gagnes"] * BLOC
            t["secondes"] += r["secondes"]
            t["confiance"] = [x + y for x, y in zip(t["confiance"], r["confiance"])]
        garder()
        if numero % 10 == 9:
            classement(resultats)


def classement(resultats):
    dire("façon de réfléchir (contre " + ACTUELLE + ")")
    for f, r in sorted(resultats.items(), key=lambda x: -x[1]["points"] / max(1, x[1]["matchs"])):
        if r["matchs"]:
            n, annonce, vrai, combats = r["confiance"]
            dire(f"   {f:16} {r['points'] / r['matchs']:.1%} ± {2 * marge(0, r['matchs']):.1%} sur {r['matchs']} matchs | annonce {annonce / n:.0%}, gagne {vrai / n:.0%}"
                 f" | {combats / n:.0f} combats par manche")


def retourner(unites, carte):
    """La même situation, sur la carte retournée de gauche à droite."""
    unites, case = unites.clone(), unites[..., 3]
    unites[..., 3] = torch.where(case < 20, case // 5 * 5 + 4 - case % 5, case)
    return unites, carte.view(-1, 8, 5).flip(2).reshape(-1, 40)


def nouveau_juge(minutes):
    """Reprend le juge du site avec les matchs réfléchis de la nuit. Rend le nouveau cerveau, ou None s'il n'est pas meilleur."""
    fichiers = sorted(DOSSIER.glob("lecons-*.bin"))
    fichiers = [f for f in fichiers if f.stat().st_size and f.stat().st_size % tous.FORMAT.itemsize == 0]
    temoins = fichiers[::10]                       # jamais appris : ils disent s'il progresse vraiment
    if len(fichiers) - len(temoins) < 2:
        dire("pas assez de matchs pour un nouveau juge")
        return None
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    lire = lambda l: {c: v for c, v in tous.envoyer(np.concatenate([np.fromfile(f, tous.FORMAT) for f in l]), carte).items()
                      if c in ("unites", "commun", "carte", "resultat")}
    cours, temoin = lire([f for f in fichiers if f not in temoins]), lire(temoins)
    poids = np.fromfile(SITE, "<f4")
    reseau = tous.Reseau(int(poids[1]), int(poids[2]))
    juge, tailles = tous.Note(reseau.e, reseau.c).to(carte), sum(p.numel() for p in reseau.parameters()) + 3
    ici = tailles
    with torch.no_grad():
        for p in juge.parameters():
            p.copy_(torch.from_numpy(poids[ici:ici + p.numel()].copy()).view_as(p))
            ici += p.numel()
    table = poids[ici:]              # ce que coûtent les améliorations manquantes (manques.py) : gardé, mais à réapprendre ensuite
    assert ici <= len(poids), "le cerveau du site n'a pas de juge"

    def avis(d, i, envers):
        """envers : vrai pour les situations à retourner."""
        unites, cases = retourner(d["unites"][i], d["carte"][i])
        return juge(torch.where(envers[:, None, None], unites, d["unites"][i]), d["commun"][i], torch.where(envers[:, None], cases, d["carte"][i]))

    def erreur():
        with torch.no_grad():
            return sum(float((avis(temoin, i, i % 2 == 0) - temoin["resultat"][i]).square().sum()) for i in torch.arange(len(temoin["resultat"]), device=carte).split(8192)) / len(temoin["resultat"])
    depart = mieux = erreur()
    garde, optimiseur, debut, sans_progres = None, torch.optim.Adam(juge.parameters(), lr=1e-4, weight_decay=1e-5), time.time(), 0
    while time.time() - debut < minutes * 60 and sans_progres < 8:
        for i in torch.randperm(len(cours["resultat"]), device=carte).split(1024):
            perte = (avis(cours, i, torch.rand(len(i), device=carte) < 0.5) - cours["resultat"][i]).square().mean()
            optimiseur.zero_grad(set_to_none=True)
            perte.backward()
            optimiseur.step()
        e = erreur()
        sans_progres += 1
        if e < mieux:
            mieux, sans_progres, garde = e, 0, [p.detach().cpu().numpy().astype("<f4").ravel() for p in juge.parameters()]
    dire(f"juge : {len(cours['resultat'])} situations apprises | erreur {depart:.4f} -> {mieux:.4f} | sans rien savoir {float(temoin['resultat'].var()):.4f}")
    if garde is None:
        return None
    np.concatenate([poids[:tailles], *garde, table]).tofile(DOSSIER / "cerveau.bin")
    return DOSSIER / "cerveau.bin"


def finale(fin, meilleure, neuf):
    """Des matchs jusqu'à l'heure d'arrêt : la meilleure façon seule, puis avec le nouveau juge."""
    duels = [(f"{SITE}@{meilleure}", f"{SITE}@{ACTUELLE}", "la meilleure façon contre l'actuelle")]
    if neuf:
        duels += [(f"{neuf}@{meilleure}", f"{SITE}@{meilleure}", "le nouveau juge contre l'ancien"),
                  (f"{neuf}@{meilleure}", f"{SITE}@{ACTUELLE}", "les deux ensemble contre le Kregg du site")]
    totaux, tour = [[0.0, 0] for _ in duels], 0
    while time.time() < fin or tour < len(duels):
        t = totaux[tour % len(duels)]
        r = rencontre(*duels[tour % len(duels)][:2], BLOC, 900_000 + tour)      # des matchs jamais joués dans le tournoi
        if r:
            t[0], t[1] = t[0] + r["gagnes"] * BLOC, t[1] + BLOC
        tour += 1
        if tour > 10_000:
            break
    for (_, _, nom), (points, matchs) in zip(duels, totaux):
        if matchs:
            dire(f"finale, {nom} : {points / matchs:.1%} ± {2 * marge(0, matchs):.1%} sur {matchs} matchs")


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
    tous.regles().astype("<f4").tofile(DOSSIER / "regles.bin")
    fichier, debut, duree = DOSSIER / "tournoi.json", time.time(), minutes * 60
    resultats = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}

    def garder():
        provisoire = fichier.with_suffix(".tmp")
        provisoire.write_text(json.dumps(resultats, indent=1), encoding="utf-8")
        os.replace(provisoire, fichier)
    dire(f"=== nuit de réflexion, {minutes:.0f} minutes")
    tournoi(debut + 0.65 * duree, resultats, garder)
    classement(resultats)
    # La meilleure : le bas de sa marge doit être le plus haut, pour ne pas choisir un coup de chance.
    sures = {f: r["points"] / r["matchs"] - marge(0, r["matchs"]) for f, r in resultats.items() if r["matchs"]}
    neuf = None
    try:
        neuf = nouveau_juge(min(20, 0.08 * minutes))
        if neuf:                                                  # la table des améliorations manquantes dépend du juge
            manques.FILS = max(1, FILS - 1)                       # un fil de libre pour la carte graphique
            manques.main(min(10, 0.02 * minutes), neuf, neuf, dire)
    except Exception as erreur:                                   # la finale doit se jouer même sans nouveau juge
        dire(f"le juge n'a pas pu apprendre : {erreur}")
    if sures:
        meilleure = max(sures, key=sures.get)
        dire(f"meilleure façon : {meilleure}")
        finale(debut + duree - 60, meilleure, neuf)
    dire("=== terminé")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 480)
