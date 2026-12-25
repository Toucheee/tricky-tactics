"""L'instinct de Kregg apprend de sa propre réflexion, sans heure de fin. C'est l'idée des IA d'échecs.

    imiter.bat            tous les cœurs, jusqu'à ce qu'on l'arrête (Ctrl+C) ; reprend là où il s'était arrêté
    imiter.bat 8          sur 8 cœurs seulement

1. Le professeur : Kregg réfléchit un peu avant chaque combat. Chaque décision devient une leçon, sans arrêt.
2. Toutes les TOUR minutes, des élèves repartent de l'instinct actuel et apprennent toutes les leçons. « garde » : à quel point
   l'élève doit aussi rester fidèle à ses anciennes habitudes, pour ne pas oublier ce que les leçons ne montrent pas.
3. Chaque élève joue contre l'instinct actuel. S'il le bat nettement, il le remplace, et le professeur réfléchit avec lui : ses
   leçons deviennent meilleures à leur tour. Un match réfléchi contre le Kregg du site dit alors si le progrès est réel.
Rien n'est mis sur le site. Résultats : resultats/avance/journal.txt ; leçons et versions : resultats/imitation.
"""

import ctypes
import json
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ICI = Path(__file__).parent
DOSSIER, AVANCE = ICI / "resultats" / "imitation", ICI / "resultats" / "avance"
SITE = ICI.parent / "static" / "ia" / "cerveau.bin"
FILS = int(sys.argv[1]) if len(sys.argv) > 1 else os.cpu_count()

noyau = ctypes.WinDLL("kernel32", use_last_error=True)
verrou = noyau.CreateMutexW(None, False, os.environ.get("VERROU") or "tricky-tactics-entrainement")
if not verrou or ctypes.get_last_error() == 183:              # 183 : ce nom existe déjà
    print("Un entraînement tourne déjà.")
    sys.exit(2)                                               # 2 : imiter.bat ne le relance pas
DOSSIER.mkdir(parents=True, exist_ok=True)
for nom in ("moteur.dll", "arene.exe"):                       # des copies : on peut recompiler le moteur pendant l'entraînement
    shutil.copy(ICI.parent / "moteur" / "target" / "release" / nom, DOSSIER)
os.environ["MOTEUR"] = str((DOSSIER / "moteur.dll").resolve())

import numpy as np                                            # noqa: E402 (le moteur doit être choisi avant)
import torch                                                  # noqa: E402

import tous                                                   # noqa: E402 (en premier : il indique où trouver moteur.py)
import moteur                                                 # noqa: E402
from tous import ptr                                          # noqa: E402

TOUR = float(os.environ.get("TOUR") or 20)      # minutes de leçons entre deux classes d'élèves
# Équipes adverses, plans essayés, mains imaginées, équipes pour relire (inutilisé), part réfléchie, puis finalistes, malins,
# prévoit, logique, polit. Mesuré le 25/12/2026 : ce professeur bat l'instinct à 67 %, comme le même deux fois plus lent (68 %).
PROFESSEUR = [8, 40, 2, 16, 100, 0, 0, 0, 0, 0]
REFLEXION = "20,160,4,6,3,1,1,0,1"              # celle du site, pour le match réfléchi
ELEVES = (0.0, 0.3, 1.0)                        # la « garde » de chaque élève
PASSAGES, PAQUET, VITESSE = 5, 4096, 2e-4
MEMOIRE = 4_000_000                             # leçons gardées : les plus récentes
MIEUX = 0.515                                   # à battre sur MATCHS matchs pour remplacer l'instinct (marge : 0,9 %)
MATCHS, REFLECHIS = 12000, 480                  # matchs à l'instinct, matchs réfléchis
CLES = ("unites", "commun", "carte", "permises", "action")


def dire(texte):
    print(texte, flush=True)
    try:
        with open(AVANCE / "journal.txt", "a", encoding="utf-8") as f:
            f.write(time.strftime("%d/%m %H:%M:%S ") + texte + "\n")
    except OSError as erreur:
        print(f"journal occupé : {erreur}", flush=True)


class Professeur:
    """Prépare des leçons sans arrêt et les range par paquets dans DOSSIER, pour pouvoir reprendre."""

    def __init__(self, regles, poids):
        self.regles, self.poids, self.neuves, self.verrou, self.panne = regles, poids, [], threading.Lock(), None
        anciennes, total = [], 0
        for f in sorted(DOSSIER.glob("lecons-*.npy"), reverse=True):
            if total < MEMOIRE:
                anciennes.insert(0, np.load(f))
                total += len(anciennes[0])
            else:
                f.unlink()                      # trop vieille : un professeur plus fort l'a remplacée
        self.lecons = anciennes
        threading.Thread(target=self.travailler, daemon=True).start()

    def travailler(self):
        page, reglages = np.zeros(200_000, tous.FORMAT), np.array(PROFESSEUR, np.int32)
        try:
            while True:
                poids = self.poids
                n = moteur._lib.generer_conseils(ptr(self.regles), len(self.regles), ptr(poids), len(poids), 300, ctypes.c_int64(random.getrandbits(60)),
                                                 FILS, ptr(reglages), ptr(page), len(page))
                if n <= 0:
                    raise RuntimeError("le moteur n'a donné aucune leçon")
                with self.verrou:
                    self.neuves.append(page[:n].copy())
        except Exception as erreur:
            self.panne = erreur

    def ramasser(self):
        """Toutes les leçons gardées, dont les nouvelles, qui sont aussi écrites sur le disque."""
        if self.panne:
            raise self.panne
        with self.verrou:
            neuves, self.neuves = self.neuves, []
        if neuves:
            self.lecons.append(np.concatenate(neuves))
            np.save(DOSSIER / f"lecons-{int(time.time())}.npy", self.lecons[-1])
        while sum(map(len, self.lecons[1:])) > MEMOIRE:
            self.lecons.pop(0)
        return self.lecons


def ses_habitudes(regles, plat, matchs=6000):
    """Des situations de ses propres matchs, pour vérifier qu'un élève n'oublie rien."""
    page = np.zeros(matchs * 80, tous.FORMAT)
    n = moteur._lib.generer(ptr(regles), len(regles), ptr(plat), len(plat), 1, ptr(np.zeros(matchs, np.int32)), matchs, ctypes.c_int64(random.getrandbits(60)),
                            FILS, ptr(page), len(page), ptr(np.zeros(matchs, np.float32)))
    return page[:n]


def lire(reseau, d, i):
    with torch.autocast("cuda", torch.bfloat16):
        s = reseau.choix(d["unites"][i], d["commun"][i], d["carte"][i])
    return s.float().masked_fill(~d["permises"][i], -1e9).log_softmax(1)


def enseigner(depart, lecons, habitudes, garde):
    """Un élève part de « depart » et apprend toutes les leçons. Rend son réseau et la part de leçons qu'il suit à la fin."""
    ancien, _, _ = tous.charger("cuda")
    ancien.load_state_dict(depart)
    eleve = tous.Reseau(ancien.e, ancien.c).to("cuda")
    eleve.load_state_dict(depart)
    optimiseur = torch.optim.Adam(eleve.parameters(), lr=VITESSE, eps=1e-5)
    nombre, fait, suivies = len(lecons["action"]), 0, []
    for passage in range(PASSAGES):
        for i in torch.randperm(nombre, device="cuda").split(PAQUET):
            for g in optimiseur.param_groups:                    # de plus en plus doucement
                g["lr"] = VITESSE * max(0.05, 1 - fait / (PASSAGES * nombre))
            log = lire(eleve, lecons, i)
            perte = -log.gather(1, lecons["action"][i, None]).mean()
            if garde:
                k = torch.randint(len(habitudes["action"]), (PAQUET,), device="cuda")
                with torch.no_grad():
                    avant = lire(ancien, habitudes, k)
                perte = perte + garde * (avant.exp() * (avant - lire(eleve, habitudes, k)).clamp(-50, 50)).sum(1).mean()
            optimiseur.zero_grad(set_to_none=True)
            perte.backward()
            torch.nn.utils.clip_grad_norm_(eleve.parameters(), 0.5)
            optimiseur.step()
            fait += len(i)
            if passage == PASSAGES - 1:
                suivies.append((log.argmax(1) == lecons["action"][i]).float().mean())
    return eleve, float(torch.stack(suivies).mean())


def rencontre(a, b, matchs, graine=None, meta="0"):
    """La part de matchs gagnés par a contre b."""
    r = subprocess.run([str(DOSSIER / "arene.exe"), str(DOSSIER / "regles.bin"), str(matchs), str(graine or random.getrandbits(30)), a, b],
                       capture_output=True, text=True, check=True, env={**os.environ, "FILS": str(FILS), "META": meta})
    return json.loads(r.stdout)["gagnes"]


def ecrire(reseau, fichier, juge):
    np.concatenate([tous.a_plat(reseau), juge]).tofile(fichier)
    return fichier


def main():
    noyau.SetThreadExecutionState(0x80000001)                    # pas de mise en veille
    torch.set_float32_matmul_precision("high")
    regles, site = tous.regles(), np.fromfile(SITE, "<f4")
    regles.astype("<f4").tofile(DOSSIER / "regles.bin")
    versions = sorted(DOSSIER.glob("version-*.pt"))
    reseau, base, matchs = tous.charger("cuda")
    numero = 0
    if versions:
        numero = int(versions[-1].stem[8:])
        reseau.load_state_dict(torch.load(versions[-1], map_location="cuda", weights_only=True)["poids"])
    juge = site[len(tous.a_plat(reseau)):]
    actuel = ecrire(reseau, DOSSIER / "actuel.bin", juge)
    prof = Professeur(regles, np.fromfile(actuel, "<f4"))
    dire(f"=== il apprend de sa réflexion, sans heure de fin, {FILS} cœurs | départ : {f'version {numero}' if numero else f'la v{base}'}, {sum(map(len, prof.lecons))} leçons déjà prêtes")
    while True:
        fin = time.time() + TOUR * 60
        while (time.time() < fin or not (prof.lecons or prof.neuves)) and not prof.panne:
            time.sleep(2)
        paquets = prof.ramasser()
        d = tous.envoyer(np.concatenate(paquets), "cuda")
        lecons = {c: d[c] for c in CLES}
        del d
        habitudes = tous.envoyer(ses_habitudes(regles, tous.a_plat(reseau)), "cuda")
        depart, debut, notes = {c: v.clone() for c, v in reseau.state_dict().items()}, time.time(), []
        for garde in ELEVES:
            eleve, suivies = enseigner(depart, lecons, habitudes, garde)
            f = ecrire(eleve, DOSSIER / f"eleve-{garde}.bin", juge)
            note = rencontre(f"{f}~", f"{actuel}~", MATCHS)
            notes.append((note, garde, eleve))
            dire(f"   {note:.1%} contre l'instinct actuel | garde {garde} | {len(lecons['action'])} leçons, suivies à {suivies:.0%}")
        del lecons, habitudes
        torch.cuda.empty_cache()
        note, garde, eleve = max(notes, key=lambda x: x[0])
        dire(f"classe finie en {(time.time() - debut) / 60:.0f} min, meilleur élève : {note:.1%}")
        # Le meilleur de trois a pu avoir de la chance : il rejoue avant de prendre la place.
        if note < MIEUX or (note := rencontre(f"{DOSSIER / f'eleve-{garde}.bin'}~", f"{actuel}~", MATCHS)) < MIEUX:
            continue
        numero, reseau = numero + 1, eleve
        torch.save({"lecteur": reseau.e, "cache": reseau.c, "matchs": matchs, "poids": reseau.state_dict()}, DOSSIER / f"version-{numero:04d}.pt")
        tous.a_plat(reseau).tofile(DOSSIER / f"version-{numero:04d}.bin")
        ecrire(reseau, actuel, juge)
        prof.poids = np.fromfile(actuel, "<f4")
        dire(f"version {numero} : il remplace l'instinct ({note:.1%} en rejouant) | contre le Kregg du site, à l'instinct : {rencontre(f'{actuel}~', f'{SITE}~', MATCHS):.1%}")
        p = rencontre(f"{actuel}@{REFLEXION}", f"{SITE}@{REFLEXION}", REFLECHIS, meta="1")
        dire(f"version {numero}, en réfléchissant, contre le Kregg du site : {p:.1%} ± {196 * (p * (1 - p) / REFLECHIS) ** 0.5:.1f} sur {REFLECHIS} matchs")


if __name__ == "__main__":
    main()
