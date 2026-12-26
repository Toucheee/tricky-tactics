"""La nuit de réflexion : Kregg apprend à mieux juger et à réfléchir avec plus de logique, au lieu d'entraîner son instinct.

    python nuit_reflexion.py 480          pendant 480 minutes (ou double-clic sur nuit-reflexion.bat)
    python nuit_reflexion.py 8h           jusqu'à 8 h

Des tours d'environ 50 minutes, tant qu'il reste du temps :
1. Un tournoi : plusieurs façons de réfléchir affrontent celle d'aujourd'hui. Les meilleures jouent plus.
   Un match sur quatre, un deck à essayer affronte un deck de la meta (decks_faibles.py). Les autres : meta ou hasard.
2. Son « juge » (ses chances après un combat) réapprend avec tous ces matchs, sur les cartes à l'endroit et retournées.
   Il remplace l'ancien pour la suite de la nuit seulement s'il se trompe moins et ne perd pas nettement contre lui.
À la fin : ce que coûtent les améliorations pas débloquées (manques.py), puis une finale contre le Kregg du site.

Rien n'est mis sur le site : le résultat est dans resultats/reflexion/journal.txt, à lire le lendemain.
De midi à minuit, ou si Valorant est ouvert : priorité basse et peu de fils. Après minuit : priorité haute. Arrêté ou en panne, il reprend où il en était.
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

import decks_faibles
import manques
import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur
import tous

DOSSIER = Path(__file__).parent / "resultats" / "reflexion"
SITE = Path(__file__).parent.parent / "static" / "ia" / "cerveau.bin"
ARENE = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
# équipes imaginées, plans essayés, mains imaginées avant de relancer, finalistes revérifiés, adversaires malins, prévoit
# plusieurs relances (0 ou 1), logique (0 ou 1), marge en plus (en centièmes). Voir Reglages dans moteur/src/recherche.rs.
ACTUELLE = "16,80,4,0,0,0"
# Le 24/12 à 5 h, essayer 160 plans au lieu de 80 gagne 62 % des matchs : on cherche autour.
# « 40,160,4,0,0,0 » est l'ancienne façon avec plus de calcul : elle dit si le progrès vient de la logique ou de la force brute.
FACONS = ["24,160,4,6,3,1,1", "24,160,4,6,3,1,0", "24,320,4,6,3,1,0", "40,160,4,6,3,1,0", "40,160,4,0,0,0"]
RAPIDE = "8,24,2,0,0,0"                      # il réfléchit peu, pour donner beaucoup de matchs au juge
BLOC = int(os.environ.get("BLOC") or 240)    # matchs par rencontre. Un petit bloc laisse le processeur attendre ses derniers matchs
MATCHS_JUGE = int(os.environ.get("MATCHS_JUGE") or 2400)     # le duel d'un nouveau juge contre l'ancien
FILS = int(os.environ.get("FILS") or 10)     # après minuit
FILS_SOIR = min(FILS, 4)                     # de midi à minuit
JEU = "VALORANT-Win64-Shipping.exe"
TOUR = 40 * 60                               # la durée d'un tournoi avant que le juge réapprenne
JUGE = os.environ.get("JUGE") != "0"         # JUGE=0 : le juge n'apprend plus, tout le temps va aux façons de réfléchir
FINALE = 60 * int(os.environ.get("FINALE") or 0)      # les minutes gardées au moins pour la finale
arret = float("inf")                         # l'heure où tout doit être fini
bloc_dure = 0.0                              # la durée du dernier bloc


def soir():
    """Vrai tant que le joueur se sert du PC : de midi à minuit, ou si Valorant est ouvert."""
    if time.localtime().tm_hour >= 12:
        return True
    liste = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {JEU}", "/NH"], capture_output=True, text=True, errors="replace").stdout
    return JEU.lower()[:20] in liste.lower()


def priorite():
    """La priorité des calculs à cette heure-ci, et le nombre de fils."""
    return (subprocess.IDLE_PRIORITY_CLASS, FILS_SOIR) if soir() else (subprocess.HIGH_PRIORITY_CLASS, FILS)


def reste(marge_de_securite=1.2):
    """Vrai s'il reste le temps de jouer un bloc avant l'arrêt."""
    return time.time() + marge_de_securite * bloc_dure + 20 < arret


def dire(texte):
    print(texte, flush=True)
    with open(DOSSIER / "journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m %H:%M:%S ") + texte + "\n")


def rencontre(a, b, matchs, graine, lecons=None, vivier=None, noter=True):
    """Des matchs entre deux joueurs. noter : compter les résultats des decks essayés. Rend ce qu'écrit l'arène, ou None en cas de panne."""
    global bloc_dure
    classe, fils = priorite()
    essayes, joues = DOSSIER / "decks-essayes.bin", DOSSIER / "decks-joues.bin"
    env = {**os.environ, "FILS": str(fils), "META": "1", **({"APRES": str(lecons)} if lecons else {})}
    if vivier:
        vivier.proposer(essayes, connus=not noter)
        env |= {"DECKS": str(essayes), "JOUES": str(joues)}
    debut = time.time()
    try:
        r = subprocess.run([str(ARENE), str(DOSSIER / "regles.bin"), str(matchs), str(graine), a, b], capture_output=True, text=True,
                           env=env, timeout=min(3600, max(5, arret - debut)), creationflags=classe)
        resultat = json.loads(r.stdout)
        if vivier and noter:
            vivier.noter(joues, essayes)
        bloc_dure = time.time() - debut
        return resultat
    except subprocess.TimeoutExpired:
        if time.time() < arret - 5:
            dire("un bloc a duré plus d'une heure : abandonné")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as erreur:
        dire(f"panne de l'arène : {erreur}")
        time.sleep(20)
    return None


def marge(gagnes, matchs):
    """L'incertitude d'un pourcentage : le vrai est presque toujours à moins de deux fois ça."""
    return math.sqrt(0.25 / matchs)


def tournoi(fin, resultats, garder, cerveau, vivier):
    """Chaque façon joue d'abord 2 blocs, puis on fait jouer celle qui peut encore être la meilleure."""
    while time.time() < fin and reste() and shutil.disk_usage(DOSSIER).free > 5e9:
        def espoir(f):
            r = resultats.get(f, {"matchs": 0})
            return 9 - r["matchs"] / 1000 if r["matchs"] < 2 * BLOC else r["points"] / r["matchs"] + 1.5 * marge(0, r["matchs"])
        facon = max(FACONS, key=espoir)
        numero = sum(r["blocs"] for r in resultats.values())
        lecons = DOSSIER / f"lecons-{numero:04d}.bin"
        r = rencontre(f"{cerveau}@{facon}", f"{cerveau}@{ACTUELLE}", BLOC, 10_000 + numero, lecons, vivier if numero % 2 else None)
        t = resultats.setdefault(facon, {"matchs": 0, "points": 0.0, "blocs": 0, "secondes": 0.0, "confiance": [0.0] * 4})
        t["blocs"] += 1
        if r:
            t["matchs"] += BLOC
            t["points"] += r["gagnes"] * BLOC
            t["secondes"] += r["secondes"]
            t["confiance"] = [x + y for x, y in zip(t["confiance"], r["confiance"])]
            t["gaches"] = [x + y for x, y in zip(t.get("gaches", [0] * 4), r["gaches"][0])]
            actuelle = resultats.setdefault(ACTUELLE, {"matchs": 0, "blocs": 0, "gaches": [0] * 4})
            actuelle["gaches"] = [x + y for x, y in zip(actuelle["gaches"], r["gaches"][1])]
        garder()
        if numero % 10 == 9:
            classement(resultats)


def gachis(r):
    """Les unités posées qui n'ont servi à rien, et les matchs perdus après s'être vu gagner à 70 % ou plus."""
    posees, inutiles, surs, perdus = r.get("gaches", [0] * 4)
    return f" | unités gâchées {inutiles / posees:.1%} | matchs gâchés {perdus / max(1, surs):.0%}" if posees else ""


def matchs_rapides(minutes, cerveau, vivier):
    """Beaucoup de matchs vite réfléchis, seulement pour les leçons du juge. Une fois sur deux, avec les meilleurs decks essayés."""
    fin = time.time() + minutes * 60
    while time.time() < fin and reste(2):
        numero = len(list(DOSSIER.glob("rapides-*.bin")))
        rencontre(f"{cerveau}@{RAPIDE}", f"{cerveau}@{RAPIDE}", 2 * BLOC, 300_000 + numero, DOSSIER / f"rapides-{numero:04d}.bin",
                  vivier if numero % 2 else None, noter=False)


def classement(resultats):
    dire("façon de réfléchir (contre " + ACTUELLE + ")")
    if ACTUELLE in resultats:
        dire(f"   {ACTUELLE:18} celle d'aujourd'hui{gachis(resultats[ACTUELLE])}")
    for f, r in sorted(resultats.items(), key=lambda x: -x[1].get("points", 0) / max(1, x[1]["matchs"])):
        if r["matchs"]:
            n, annonce, vrai, combats = r["confiance"]
            dire(f"   {f:18} {r['points'] / r['matchs']:.1%} ± {2 * marge(0, r['matchs']):.1%} sur {r['matchs']} matchs | annonce {annonce / n:.0%}, gagne {vrai / n:.0%}"
                 f" | {combats / n:.0f} combats par manche{gachis(r)}")


def retourner(unites, carte):
    """La même situation, sur la carte retournée de gauche à droite."""
    unites, case = unites.clone(), unites[..., 3]
    unites[..., 3] = torch.where(case < 20, case // 5 * 5 + 4 - case % 5, case)
    return unites, carte.view(-1, 8, 5).flip(2).reshape(-1, 40)


def nouveau_juge(minutes, depart_juge=SITE):
    """Reprend ce juge avec les matchs réfléchis de la nuit. Rend le nouveau cerveau, ou None s'il n'est pas meilleur."""
    fichiers = sorted(DOSSIER.glob("lecons-*.bin"))
    fichiers = [f for f in fichiers if f.stat().st_size and f.stat().st_size % tous.FORMAT.itemsize == 0]
    rapides = [f for f in sorted(DOSSIER.glob("rapides-*.bin")) if f.stat().st_size and f.stat().st_size % tous.FORMAT.itemsize == 0]
    temoins = fichiers[::10]                       # jamais appris : ils disent s'il progresse vraiment
    if len(fichiers) - len(temoins) < 2:
        dire("pas assez de matchs pour un nouveau juge")
        return None
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    lire = lambda l: {c: v for c, v in tous.envoyer(np.concatenate([np.fromfile(f, tous.FORMAT) for f in l]), carte).items()
                      if c in ("unites", "commun", "carte", "resultat")}
    cours, temoin = lire([f for f in fichiers if f not in temoins] + rapides), lire(temoins)
    poids = np.fromfile(depart_juge, "<f4")
    reseau = tous.Reseau(int(poids[1]), int(poids[2]))
    juge, tailles = tous.Note(reseau.e, reseau.c).to(carte), sum(p.numel() for p in reseau.parameters()) + 3
    ici = tailles
    with torch.no_grad():
        for p in juge.parameters():
            p.copy_(torch.from_numpy(poids[ici:ici + p.numel()].copy()).view_as(p))
            ici += p.numel()
    table = poids[ici:]              # ce que coûtent les améliorations manquantes (manques.py) : gardé, mais à réapprendre ensuite
    assert ici <= len(poids), "ce cerveau n'a pas de juge"

    def avis(d, i, envers):
        """envers : vrai pour les situations à retourner."""
        unites, cases = retourner(d["unites"][i], d["carte"][i])
        return juge(torch.where(envers[:, None, None], unites, d["unites"][i]), d["commun"][i], torch.where(envers[:, None], cases, d["carte"][i]))

    def erreur():
        with torch.no_grad():
            return sum(float((avis(temoin, i, i % 2 == 0) - temoin["resultat"][i]).square().sum()) for i in torch.arange(len(temoin["resultat"]), device=carte).split(8192)) / len(temoin["resultat"])

    def confiance():
        """Quand il se voit gagner à 70 % ou plus : ce qu'il annonce, et ce qui arrive vraiment."""
        with torch.no_grad():
            v = torch.cat([avis(temoin, i, i % 2 == 0) for i in torch.arange(len(temoin["resultat"]), device=carte).split(8192)]).clamp(-1, 1)
        sur = v >= 0.4
        return f"sûr de lui {int(sur.sum())} fois : annonce {float(v[sur].mean() + 1) * 50:.0f}%, gagne {float(temoin['resultat'][sur].mean() + 1) * 50:.0f}%" if sur.any() else ""

    depart = mieux = erreur()
    confiance_depart = confiance()
    garde, optimiseur, debut, sans_progres = None, torch.optim.Adam(juge.parameters(), lr=1e-4, weight_decay=1e-5), time.time(), 0
    while time.time() - debut < minutes * 60 and sans_progres < 8:
        if not reste(0):
            break
        for i in torch.randperm(len(cours["resultat"]), device=carte).split(1024):
            perte = (avis(cours, i, torch.rand(len(i), device=carte) < 0.5) - cours["resultat"][i]).square().mean()
            optimiseur.zero_grad(set_to_none=True)
            perte.backward()
            optimiseur.step()
        e = erreur()
        sans_progres += 1
        if e < mieux:
            mieux, sans_progres, garde = e, 0, [p.detach().cpu().numpy().astype("<f4").ravel() for p in juge.parameters()]
    avant = confiance_depart
    if garde is not None:
        with torch.no_grad():
            for p, g in zip(juge.parameters(), garde):
                p.copy_(torch.from_numpy(g).view_as(p))
    dire(f"juge : {avant} | après : {confiance()}")
    dire(f"juge : {len(cours['resultat'])} situations apprises | erreur {depart:.4f} -> {mieux:.4f} | sans rien savoir {float(temoin['resultat'].var()):.4f}")
    if garde is None:
        return None
    np.concatenate([poids[:tailles], *garde, table]).tofile(DOSSIER / "candidat.bin")
    return DOSSIER / "candidat.bin"


def finale(meilleure, neuf):
    """Des matchs jusqu'à l'heure d'arrêt : la meilleure façon seule, puis avec le nouveau juge."""
    duels = [(f"{SITE}@{meilleure}", f"{SITE}@{ACTUELLE}", "la meilleure façon contre l'actuelle")]
    if neuf:
        duels += [(f"{neuf}@{meilleure}", f"{SITE}@{meilleure}", "le nouveau juge contre l'ancien"),
                  (f"{neuf}@{meilleure}", f"{SITE}@{ACTUELLE}", "les deux ensemble contre le Kregg du site")]
    totaux, pertes, tour = [[0.0, 0] for _ in duels], [[0] * 4 for _ in duels], 0
    while reste():
        t = totaux[tour % len(duels)]
        r = rencontre(*duels[tour % len(duels)][:2], BLOC, 900_000 + tour)      # des matchs jamais joués dans le tournoi
        if r:
            t[0], t[1] = t[0] + r["gagnes"] * BLOC, t[1] + BLOC
            pertes[tour % len(duels)] = [x + y for x, y in zip(pertes[tour % len(duels)], r["gaches"][0])]
        tour += 1
        if tour > 10_000:
            break
    for (_, _, nom), (points, matchs), p in zip(duels, totaux, pertes):
        if matchs:
            dire(f"finale, {nom} : {points / matchs:.1%} ± {2 * marge(0, matchs):.1%} sur {matchs} matchs{gachis({'gaches': p})}")


def choisir(resultats):
    """La façon la plus sûre : le bas de sa marge est le plus haut, pour ne pas choisir un coup de chance."""
    sures = {f: r["points"] / r["matchs"] - marge(0, r["matchs"]) for f, r in resultats.items() if r["matchs"] and f in FACONS}
    return max(sures, key=sures.get, default=ACTUELLE)


def essayer_juge(cerveau, facon, numero):
    """Un nouveau juge, gardé pour la suite seulement s'il gagne nettement contre celui de départ. Rend le cerveau à utiliser."""
    neuf = nouveau_juge(8, cerveau)
    if not neuf or not reste(3):
        return cerveau
    points = matchs = 0
    for k in range(MATCHS_JUGE // BLOC):
        r = rencontre(f"{neuf}@{facon}", f"{cerveau}@{facon}", BLOC, 700_000 + 10 * numero + k)
        if r:
            points, matchs = points + r["gagnes"] * BLOC, matchs + BLOC
    if not matchs:
        return cerveau
    # Le bas de sa marge doit dépasser 50 %. Avant (47 % suffisait), il pouvait reculer un peu chaque nuit.
    garde = points / matchs - 2 * marge(0, matchs) > 0.5
    dire(f"nouveau juge contre le précédent : {points / matchs:.1%} ± {2 * marge(0, matchs):.1%} sur {matchs} matchs, {'gardé' if garde else 'refusé'}")
    if garde:
        os.replace(neuf, DOSSIER / "juge.bin")
        return DOSSIER / "juge.bin"
    return cerveau


def main(minutes):
    global arret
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
    arret = debut + duree
    dire(f"=== nuit de réflexion, {minutes:.0f} minutes")
    vivier = decks_faibles.Vivier(DOSSIER / "decks-faibles.json", {n: monde.COUTS[nom] for n, nom in enumerate(tous.UNITES)})
    cerveau = DOSSIER / "juge.bin" if (DOSSIER / "juge.bin").exists() else SITE
    fin_tours, numero = arret - min(max(0.25 * duree, FINALE), 130 * 60), 0          # le reste pour la finale
    while time.time() < fin_tours:
        tournoi(min(time.time() + min(TOUR, 0.2 * duree), fin_tours), resultats, garder, cerveau, vivier)
        if not JUGE:
            continue
        matchs_rapides(min(12, 0.04 * minutes), cerveau, vivier)
        noyau.SetPriorityClass(ctypes.c_void_p(-1), priorite()[0])
        numero += 1
        try:
            cerveau = essayer_juge(cerveau, choisir(resultats), numero)
        except Exception as erreur:                                 # le tournoi continue même sans nouveau juge
            dire(f"le juge n'a pas pu apprendre : {erreur}")
        classement(resultats)
        vivier.bilan(dire)
    neuf = None
    if cerveau != SITE:
        try:                                                        # la table des améliorations manquantes dépend du juge
            manques.FILS = max(1, priorite()[1] - 1)                 # un fil de libre pour la carte graphique
            manques.main(min(10, 0.02 * minutes), cerveau, DOSSIER / "cerveau.bin", dire)
            neuf = DOSSIER / "cerveau.bin"
        except Exception as erreur:
            dire(f"la table des améliorations manquantes n'a pas pu apprendre : {erreur}")
            neuf = cerveau
    meilleure = choisir(resultats)
    dire(f"meilleure façon : {meilleure}")
    finale(meilleure, neuf)
    vivier.bilan(dire)
    dire("=== terminé")


if __name__ == "__main__":
    choix = sys.argv[1] if len(sys.argv) > 1 else "480"
    if choix.endswith("h"):                                         # une heure d'arrêt : « 8h »
        ici = time.localtime()
        choix = (int(choix[:-1]) * 60 - ici.tm_hour * 60 - ici.tm_min - ici.tm_sec / 60) % 1440
    main(float(choix))
