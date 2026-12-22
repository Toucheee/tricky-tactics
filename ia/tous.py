"""Entraîne l'IA « toutes unités » : 24 unités, 11 Gears, des decks tirés au hasard à chaque match.

    python tous.py 60           s'entraîne 60 minutes, en reprenant là où elle en était
    python tous.py juge 5       entraîne le juge de la dernière version pendant 5 minutes

Même méthode qu'apprendre.py (PPO), mais un autre réseau (moteur/src/tous.rs est son jumeau) : chaque
unité passe par le même lecteur. Ce qu'elle apprend sur le Bucketeer sert donc dans tous les decks.
Chaque joueur a son propre deck, et personne ne connaît celui d'en face.
"""

import ctypes
import subprocess
import os
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from torch import nn

import apprendre
import monde
import moteur
import vue

DOSSIER = Path(__file__).parent / "resultats" / "tous"
UNITES, GEARS = moteur.NOMS[:24], moteur.GEARS[1:]
PAR_UNITE = 24 + 24 * 3 + 11 + 20 + 7
COMMUN = 48
LECTEUR, CACHE = 96, 192        # la taille du réseau
MATCHS = 4096
PAQUET = 16384
PASSAGES = 3
LECONS_PAR_VERSION = 50
ENTROPIE = (0.012, 0.004)
VITESSE = (5e-4, 1e-4)
FORMAT = np.dtype([("unites", "u1", (12, 8)), ("commun", "<f4", COMMUN), ("permises", "u1", 25),
                   ("action", "u1"), ("avantage", "<f4"), ("resultat", "<f4")])


plier = nn.functional.softsign        # x / (1 + |x|), comme « plier » dans tous.rs


class Tronc(nn.Module):
    """Lit les deux équipes, puis résume le match."""

    def __init__(self, e, c):
        super().__init__()
        self.miennes = nn.ModuleList([nn.Linear(PAR_UNITE, e), nn.Linear(e, e)])
        self.siennes = nn.ModuleList([nn.Linear(PAR_UNITE, e), nn.Linear(e, e)])
        self.communes = nn.ModuleList([nn.Linear(2 * e + COMMUN, c), nn.Linear(c, c)])

    def forward(self, unites, commun):
        a = plier(self.miennes[1](plier(lire_unites(self.miennes[0], unites[:, :6]))))
        b = plier(self.siennes[1](plier(lire_unites(self.siennes[0], unites[:, 6:]))))
        b = b * (unites[:, 6:, :1] < 24)            # les places vides ne comptent pas
        y = torch.cat([a.sum(1), b.sum(1), commun], 1)
        for couche in self.communes:
            y = plier(couche(y))
        return a, y


def lire_unites(couche, u):
    """La première couche d'un lecteur, sur les 8 petits nombres de chaque unité (même ordre que tous.rs).

    Presque toutes les entrées sont à zéro : on additionne seulement les lignes de poids utiles."""
    poids = couche.weight.t()
    nom, tiers, gear, case, main, neuve, offerte, achetable = u.int().unbind(-1)
    nom, rien = torch.where(nom < 24, nom, 0), PAR_UNITE           # « rien » : une ligne qui ne compte pas
    lignes = [nom] + [torch.where((tiers >> t & 1) > 0, 23 + nom * 3 + t, rien) for t in (1, 2, 3)]
    lignes += [torch.where(gear > 0, 95 + gear, rien), torch.where(case < 20, 107 + case, rien)]
    y = nn.functional.embedding_bag(torch.stack(lignes, -1).flatten(0, 1), nn.functional.pad(poids, (0, 0, 0, 1)),
                                    mode="sum", padding_idx=rien)
    en_main = (main > 0).float()
    reste = torch.stack([(case < 20).float(), en_main, main / 3, neuve.float(), offerte.float(),
                         achetable.float(), en_main * achetable], -1)
    return y.unflatten(0, u.shape[:2]) + nn.functional.linear(reste, couche.weight[:, 127:], couche.bias)


class Note(nn.Module):
    def __init__(self, e, c):
        super().__init__()
        self.tronc, self.sortie = Tronc(e, c), nn.Linear(c, 1)

    def forward(self, unites, commun):
        return self.sortie(self.tronc(unites, commun)[1])[:, 0]


class Reseau(nn.Module):
    """Les poids sont rangés dans l'ordre que tous.rs attend : ne pas changer l'ordre des couches."""

    def __init__(self, e=LECTEUR, c=CACHE):
        super().__init__()
        self.e, self.c = e, c
        self.tronc, self.general = Tronc(e, c), nn.Linear(c, 2)
        self.carte = nn.ModuleList([nn.Linear(e + c, e), nn.Linear(e, 26)])
        self.note = Note(e, c)
        # Pour chaque décision : où se trouve sa note dans [prêt, relancer, 6 cartes x 26].
        ou = [0, 1] + [2 + i * 26 + c for i in range(6) for c in range(20)] + [2 + i * 26 + 20 + t for i in range(6) for t in range(3)]
        ou += [2 + i * 26 + 23 + g for g in range(2) for i in range(6)] + [2 + i * 26 + c for i in range(2) for c in range(20)]
        ou += [2 + i * 26 + 25 for i in range(6)]
        assert len(ou) == vue.ACTIONS
        self.register_buffer("ou", torch.tensor(ou), persistent=False)
        with torch.no_grad():                      # au départ, presque toutes les décisions se valent
            for couche in (self.general, self.carte[1], self.note.sortie):
                couche.weight.mul_(0.05)
                couche.bias.zero_()

    def choix(self, unites, commun):
        cartes, y = self.tronc(unites, commun)
        # Même calcul que carte[0]([cartes, y]), mais la part du match n'est calculée qu'une fois pour les 6 cartes.
        poids, biais = self.carte[0].weight, self.carte[0].bias
        x = nn.functional.linear(cartes, poids[:, :self.e]) + nn.functional.linear(y, poids[:, self.e:], biais).unsqueeze(1)
        notes = self.carte[1](plier(x)).flatten(1)
        return torch.cat([self.general(y), notes], 1)[:, self.ou]


def a_plat(reseau, juge=None):
    """Le fichier que lit tous.rs."""
    morceaux = [np.array([7777, reseau.e, reseau.c], "<f4")]
    for module in (reseau, juge):
        if module is not None:
            morceaux += [p.detach().cpu().numpy().astype("<f4").ravel() for p in module.parameters()]
    return np.concatenate(morceaux)


def regles():
    """Les règles d'un deck, puis les coûts des 24 unités : Rust tire alors des decks au hasard."""
    return np.array(moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK)
                    + [monde.COUTS[nom] for nom in UNITES], np.float64)


def ptr(t):
    return t.ctypes.data_as(ctypes.c_void_p)


def charger(carte="cpu"):
    """La dernière version. Rend aussi son numéro et le nombre de matchs joués."""
    fichiers = sorted(DOSSIER.glob("version-*.pt"))
    if not fichiers:
        return Reseau().to(carte), 0, 0
    f = torch.load(fichiers[-1], map_location=carte, weights_only=True)
    reseau = Reseau(f["lecteur"], f["cache"]).to(carte)
    reseau.load_state_dict(f["poids"])
    return reseau, int(fichiers[-1].stem[8:]), f["matchs"]


def envoyer(lecons, carte):
    """Les leçons sur la carte graphique, encore repliées."""
    d = {cle: torch.from_numpy(np.ascontiguousarray(lecons[cle])).to(carte) for cle in FORMAT.names}
    d["permises"] = apprendre.bits(d["permises"], vue.ACTIONS)
    d["action"] = d["action"].long()
    return d


def etudier(reseau, optimiseur, d, entropie):
    """Une leçon de PPO, comme dans apprendre.py."""
    avantage = (d["avantage"] - d["avantage"].mean()) / (d["avantage"].std() + 1e-8)
    nombre, carte = len(avantage), avantage.device

    def lire(i):
        with torch.autocast(carte.type, torch.bfloat16):          # nombres courts : deux fois plus vite
            s = reseau.choix(d["unites"][i], d["commun"][i])
        s = s.float().masked_fill(~d["permises"][i], -1e9)
        return torch.log_softmax(s, 1)

    with torch.no_grad():
        avant = torch.cat([lire(i).gather(1, d["action"][i, None])[:, 0]
                           for i in torch.arange(nombre, device=carte).split(PAQUET * 2)])
    suivi = []
    for _ in range(PASSAGES):
        ecarts = []
        for i in torch.randperm(nombre, device=carte).split(PAQUET):
            if len(i) < PAQUET // 4:
                continue
            log = lire(i)
            rapport = log.gather(1, d["action"][i, None])[:, 0] - avant[i]
            r = rapport.exp()
            gain = torch.min(r * avantage[i], r.clamp(0.8, 1.2) * avantage[i]).mean()
            melange = -(log.exp() * log.clamp(min=-50)).sum(1).mean()
            with torch.autocast(carte.type, torch.bfloat16):
                note = reseau.note(d["unites"][i], d["commun"][i])
            erreur = (note.float() - d["resultat"][i]).square().mean()
            optimiseur.zero_grad(set_to_none=True)
            (-gain - entropie * melange + 0.5 * erreur).backward()
            nn.utils.clip_grad_norm_(reseau.parameters(), 0.5)
            optimiseur.step()
            ecarts.append(((r - 1) - rapport).mean().detach())
            suivi.append(torch.stack([ecarts[-1], melange.detach(), erreur.detach()]))
        if torch.stack(ecarts[-5:]).mean() > 0.03:
            break
    return torch.stack(suivi).mean(0).tolist()


def entrainer(minutes, matchs_max=None):
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # sous la normale
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)      # pas de mise en veille pendant l'entraînement
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_float32_matmul_precision("high")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    reseau, version, matchs = charger(carte)
    optimiseur = torch.optim.Adam(reseau.parameters(), lr=VITESSE[0], eps=1e-5)
    anciennes = []
    for f in sorted(DOSSIER.glob("version-*.bin"))[-20:]:
        anciennes.append(np.fromfile(f, "<f4"))
    hasard = a_plat(Reseau())
    r = regles()

    def jouer(cerveau, lecons):
        """Une leçon de matchs : souvent contre elle-même, sinon contre une ancienne version."""
        choisies = [hasard] + random.sample(anciennes[-4:], min(2, len(anciennes))) + random.sample(anciennes, min(4, len(anciennes)))
        def tirer():
            x = random.random()
            return 1 if x > 0.98 else 0 if x < 0.6 or len(choisies) == 1 else random.randint(2, len(choisies))
        adversaires = np.array([tirer() for _ in range(MATCHS)], np.int32)
        poids, notes = np.concatenate([cerveau] + choisies), np.zeros(MATCHS, np.float32)
        n = moteur._lib.generer(ptr(r), len(r), ptr(poids), len(hasard), len(choisies) + 1, ptr(adversaires), MATCHS,
                                ctypes.c_int64(random.getrandbits(60)), apprendre.FILS, ptr(lecons), len(lecons), ptr(notes))
        if n <= 0:
            raise RuntimeError("le moteur n'a rien joué")
        return lecons[:n], [(notes[k].mean() + 1) / 2 if k.any() else np.nan for k in (adversaires > 1, adversaires == 1)]

    # Les matchs de la leçon suivante se jouent pendant qu'elle étudie la précédente.
    pages = [np.zeros(MATCHS * 200, FORMAT) for _ in range(2)]
    assistant = ThreadPoolExecutor(1)
    debut, lecon, contre = time.time(), 0, []
    print(f"depart : version {version}, {carte}", flush=True)
    suivante = assistant.submit(jouer, a_plat(reseau), pages[0])
    while (part := (time.time() - debut) / (minutes * 60)) < 1:
        for g in optimiseur.param_groups:
            g["lr"] = VITESSE[0] + (VITESSE[1] - VITESSE[0]) * part
        lecons, resultats = suivante.result()
        lecon += 1
        suivante = assistant.submit(jouer, a_plat(reseau), pages[lecon % 2])
        contre.append(resultats)
        matchs += MATCHS
        suivi = etudier(reseau, optimiseur, envoyer(lecons, carte), ENTROPIE[0] + (ENTROPIE[1] - ENTROPIE[0]) * part)
        if lecon == 10:
            print(f"{(time.time() - debut) / 10:.1f} s par leçon de {MATCHS} matchs, {len(lecons)} décisions", flush=True)
        if lecon % LECONS_PAR_VERSION == 0:
            version += 1
            enregistrer(reseau, version, matchs)
            anciennes.append(a_plat(reseau))
            c, contre = [np.nanmean(x) if np.isfinite(x).any() else np.nan for x in np.array(contre, float).T], []
            print(f"version {version} | {(time.time() - debut) / 60:.0f} min | {matchs} matchs | anciennes {c[0]:.0%} | hasard {c[1]:.0%}"
                  f" | changement {suivi[0]:.4f} | variete {suivi[1]:.2f} | erreur {suivi[2]:.3f}", flush=True)
            if version % 10 == 0:
                contre_specialiste(version)
    version += 1
    enregistrer(reseau, version, matchs)
    print(f"fini : version {version}, {matchs} matchs", flush=True)


def contre_specialiste(version):
    """Sa part de victoires, sans réfléchir, contre l'IA du site, sur le seul deck que celle-ci connaît."""
    dossier = DOSSIER.parent / "moteur"                       # préparé par evaluer.py
    site = Path(__file__).parent.parent / "static" / "ia" / "index.json"
    autre = f"v{json.loads(site.read_text(encoding='utf-8'))['meilleure']}"
    arene = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
    if (dossier / f"{autre}.bin").exists() and arene.exists():
        r = subprocess.run([str(arene), "regles.bin", "1000", "7", f"../tous/version-{version:04d}.bin~", f"{autre}.bin~"],
                           cwd=dossier, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"    contre {autre}, sur son deck : {json.loads(r.stdout)['gagnes']:.0%}", flush=True)


def enregistrer(reseau, version, matchs):
    a_plat(reseau).tofile(DOSSIER / f"version-{version:04d}.bin")
    torch.save({"poids": reseau.state_dict(), "lecteur": reseau.e, "cache": reseau.c, "matchs": matchs},
               DOSSIER / f"version-{version:04d}.pt")


def entrainer_juge(minutes):
    """Ses chances juste après un combat (voir juger.py). Écrit cerveau.bin : la version et son juge."""
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)      # pas de mise en veille pendant l'entraînement
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    reseau, version, _ = charger(carte)
    poids, r = a_plat(reseau), regles()
    juge, matchs = reseau.note, 8192
    optimiseur = torch.optim.Adam(juge.parameters(), lr=1e-3)
    lecons = np.zeros(matchs * 12, FORMAT)

    def nouvelles(graine):
        n = moteur._lib.generer_apres(ptr(r), len(r), ptr(poids), len(poids), matchs, ctypes.c_int64(graine),
                                      apprendre.FILS, ptr(lecons), len(lecons))
        return envoyer(lecons[:n].copy(), carte)

    temoin = nouvelles(1)
    def erreur():
        with torch.no_grad():
            return float((juge(temoin["unites"], temoin["commun"]) - temoin["resultat"]).square().mean())
    print(f"version {version} | erreur au départ {erreur():.4f} | sans rien savoir {float(temoin['resultat'].var()):.4f}", flush=True)
    debut = time.time()
    while (part := (time.time() - debut) / (minutes * 60)) < 1:
        for g in optimiseur.param_groups:
            g["lr"] = 1e-3 * (1 - part) + 2e-5
        d = nouvelles(random.getrandbits(60))
        for _ in range(2):
            for i in torch.randperm(len(d["resultat"]), device=carte).split(4096):
                perte = (juge(d["unites"][i], d["commun"][i]) - d["resultat"][i]).square().mean()
                optimiseur.zero_grad(set_to_none=True)
                perte.backward()
                optimiseur.step()
    origine, _, _ = charger("cpu")
    a_plat(origine, juge).tofile(DOSSIER / "cerveau.bin")
    print(f"juge de la version {version} | erreur {erreur():.4f}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["juge"]:
        entrainer_juge(float(sys.argv[2]))
    else:
        entrainer(float(sys.argv[1]) if len(sys.argv) > 1 else 60)
