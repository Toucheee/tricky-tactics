"""Entraîne Kregg « toutes unités » : 24 unités, 11 Gears, 23 cartes. À chaque match, tout est tiré au hasard.

    python tous.py nuit 480     s'entraîne 480 minutes, puis son juge ; se relance seule en cas de panne
    python tous.py 60           s'entraîne 60 minutes, en reprenant là où il en était
    python tous.py juge 5       entraîne le juge de la dernière version pendant 5 minutes
    python tous.py bilan        compare cerveau.bin au Kregg du site (fait tout seul à la fin d'une nuit)

Même méthode qu'apprendre.py (PPO), mais un autre réseau (moteur/src/tous.rs est son jumeau) : chaque
unité passe par le même lecteur. Ce qu'il apprend sur le Bucketeer sert donc dans tous les decks.
Chaque joueur a son propre deck, et personne ne connaît celui d'en face.

Les « conseils » (des manches où il réfléchit, qu'il apprend à imiter) sont coupés : le 23/12/2026, 5 minutes avec
eux l'ont affaibli (47 % contre la version de départ), et 5 minutes sans eux l'ont renforcé (51 %).
"""

import ctypes
import subprocess
import os
import json
import random
import shutil
import sys
import threading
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

DOSSIER = Path(os.environ.get("VERSIONS") or Path(__file__).parent / "resultats" / "tous")      # un autre dossier pour un Kregg d'un autre style
UNITES, GEARS = moteur.NOMS[:24], moteur.GEARS[1:]
PAR_UNITE = 24 + 24 * 3 + 11 + 20 + 7
COMMUN = 48
PLATEAU, TERRAINS = 40, 6       # les cases de la carte, et ce qu'il peut y avoir dessus
LECTEUR, CACHE = 96, 256        # la taille du réseau
MATCHS = 4096
PAQUET = 16384
PASSAGES = int(os.environ.get("PASSAGES") or 3)      # combien de fois il étudie chaque leçon
LECONS_PAR_VERSION = 50
ENTROPIE = tuple(float(x) for x in (os.environ.get("ENTROPIE") or "0.012,0.004").split(","))     # l'envie d'essayer, au début puis à la fin
VITESSE = (5e-4, 1e-4)
REPRISE = float(os.environ.get("REPRISE") or 3e-4)                  # la première vitesse, quand il continue un entraînement
FILS_MATCHS, FILS_CONSEILS = [int(x) for x in (os.environ.get("FILS_PARTAGES") or "6,0").split(",")]       # avec des conseils (6 et 5, par exemple), le processeur est partagé. 0 : coupés
# Un conseil : équipes adverses, plans essayés, mains imaginées, équipes pour relire ses places, puis sur 100
# manches, combien se jouent en réfléchissant (les autres en relisant les places). Ensuite, comme sur le site : finalistes, malins,
# prévoit, logique, polit (voir Reglages dans moteur/src/recherche.rs).
REGLAGES_CONSEILS = [int(x) for x in (os.environ.get("REGLAGES_CONSEILS") or "16,80,3,16,70,4,3,1,1,1").split(",")]
MEMOIRE_CONSEILS = 600_000      # les décisions conseillées qu'il garde en tête : les plus récentes
POIDS_CONSEILS = float(os.environ.get("POIDS_CONSEILS") or 0.5)            # leur importance à côté de ses propres matchs
# Le style (voir STYLE dans moteur/src/entrainement.rs) : gagner en gardant des PV, perdre de justesse, gagner vite. À côté : le match = 1.
STYLE = [float(x) for x in (os.environ.get("STYLE") or "0,0,0").split(",")]
STYLE_PASSAGER = os.environ.get("STYLE_PASSAGER") == "1"        # le style s'efface peu à peu : à la fin, seul le match compte
# Des adversaires d'un autre style (des cerveaux, séparés par « ; »), et la part des matchs contre eux.
RIVAUX, PART_RIVAUX = [f for f in (os.environ.get("RIVAUX") or "").split(";") if f], float(os.environ.get("PART_RIVAUX") or 0.3)
CURIOSITE = 0.002               # pour essayer chaque Gear sur chaque unité
RELECTURES = 6                  # combien de fois il étudie chaque conseil, en moyenne
FORMAT = np.dtype([("unites", "u1", (12, 8)), ("commun", "<f4", COMMUN), ("carte", "u1", PLATEAU), ("permises", "u1", 25),
                   ("action", "u1"), ("avantage", "<f4"), ("resultat", "<f4")])


plier = nn.functional.softsign        # x / (1 + |x|), comme « plier » dans tous.rs


class Tronc(nn.Module):
    """Lit les deux équipes, puis résume le match."""

    def __init__(self, e, c):
        super().__init__()
        self.miennes = nn.ModuleList([nn.Linear(PAR_UNITE, e), nn.Linear(e, e)])
        self.siennes = nn.ModuleList([nn.Linear(PAR_UNITE, e), nn.Linear(e, e)])
        self.communes = nn.ModuleList([nn.Linear(2 * e + COMMUN + PLATEAU * TERRAINS, c), nn.Linear(c, c)])

    def forward(self, unites, commun, carte, manques=None):
        a = lire_unites(self.miennes[0], unites[:, :6])
        if manques is not None:
            a = a + lire_manques(manques, unites[:, :6])
        a = plier(self.miennes[1](plier(a)))
        b = plier(self.siennes[1](plier(lire_unites(self.siennes[0], unites[:, 6:]))))
        b = b * (unites[:, 6:, :1] < 24)            # les places vides ne comptent pas
        y = torch.cat([a.sum(1), b.sum(1), commun], 1)
        # La première couche commune, puis la carte : seules les cases occupées par un terrain comptent.
        premiere, n = self.communes[0], y.shape[1]
        cases = torch.arange(PLATEAU, device=carte.device) * TERRAINS + carte.int() - 1
        terrains = nn.functional.embedding_bag(torch.where(carte > 0, cases, PLATEAU * TERRAINS),
                                               nn.functional.pad(premiere.weight[:, n:].t(), (0, 0, 0, 1)),
                                               mode="sum", padding_idx=PLATEAU * TERRAINS)
        y = plier(nn.functional.linear(y, premiere.weight[:, :n], premiere.bias) + terrains)
        return a, plier(self.communes[1](y))


def lire_manques(poids, u):
    """Ce que changent les améliorations pas débloquées (bits 4 à 6) : une ligne de poids par unité et par amélioration."""
    nom, tiers = u[..., 0].int(), u[..., 1].int()
    lignes = torch.stack([torch.where((tiers >> t + 3 & 1) > 0, nom * 3 + t - 1, 72) for t in (1, 2, 3)], -1)
    return nn.functional.embedding_bag(lignes.flatten(0, 1), nn.functional.pad(poids, (0, 0, 0, 1)), mode="sum", padding_idx=72).unflatten(0, u.shape[:2])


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

    def forward(self, unites, commun, carte, manques=None):
        return self.sortie(self.tronc(unites, commun, carte, manques)[1])[:, 0]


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

    def choix(self, unites, commun, carte):
        cartes, y = self.tronc(unites, commun, carte)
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
    """Les règles d'un deck, puis les coûts des 24 unités et toutes les cartes : Rust tire tout au hasard."""
    return np.array(moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK)
                    + [monde.COUTS[nom] for nom in UNITES]
                    + [ord(lettre) for carte in monde.stockage.lire_json("cartes.json", {}).values() for ligne in carte for lettre in ligne],
                    np.float64)


def ptr(t):
    return t.ctypes.data_as(ctypes.c_void_p)


def charger(carte="cpu"):
    """La dernière version. Rend aussi son numéro et le nombre de matchs joués."""
    for fichier in sorted(DOSSIER.glob("version-*.pt"), reverse=True):
        try:
            f = torch.load(fichier, map_location=carte, weights_only=True)
            reseau = Reseau(f["lecteur"], f["cache"]).to(carte)
            reseau.load_state_dict(f["poids"])
            return reseau, int(fichier.stem[8:]), f["matchs"]
        except Exception as erreur:                # fichier abîmé, par exemple par une coupure de courant
            print(f"{fichier.name} illisible, je prends la version d'avant : {erreur}", flush=True)
    return Reseau().to(carte), 0, 0


def envoyer(lecons, carte):
    """Les leçons sur la carte graphique, encore repliées."""
    d = {cle: torch.from_numpy(np.ascontiguousarray(lecons[cle])).to(carte) for cle in FORMAT.names}
    d["permises"] = apprendre.bits(d["permises"], vue.ACTIONS)
    d["action"] = d["action"].long()
    return d


class Conseils:
    """Prépare des conseils sans arrêt, à côté des matchs, et garde les plus récents sur la carte graphique."""

    def __init__(self, regles, poids, carte):
        # Pour réfléchir, il se sert du dernier juge connu (la fin de cerveau.bin, après les poids de l'instinct).
        fichier = DOSSIER / "cerveau.bin"
        dernier = np.fromfile(fichier, "<f4") if fichier.exists() else poids
        self.juge = dernier[len(poids):] if (dernier[:3] == poids[:3]).all() else poids[:0]
        self.regles, self.poids, self.carte = regles, poids, carte
        self.reglages = np.array(REGLAGES_CONSEILS, np.int32)
        self.lecons, self.neuves, self.garde = np.zeros(200_000, FORMAT), [], None
        self.total, self.credit, self.panne, self.verrou, self.stop = 0, 0.0, None, threading.Lock(), False
        self.fil = threading.Thread(target=self.preparer, daemon=True)
        self.fil.start()

    def preparer(self):
        while not self.stop:
            poids = np.concatenate([self.poids, self.juge])     # toujours la dernière version
            n = moteur._lib.generer_conseils(ptr(self.regles), len(self.regles), ptr(poids), len(poids), 60,
                                             ctypes.c_int64(random.getrandbits(60)), FILS_CONSEILS, ptr(self.reglages),
                                             ptr(self.lecons), len(self.lecons))
            if n <= 0:
                self.panne = "le moteur n'a donné aucun conseil"
                return
            with self.verrou:
                self.neuves.append(self.lecons[:n].copy())

    def recevoir(self):
        """Range les nouveaux conseils. Rend leur nombre."""
        if self.panne:
            raise RuntimeError(self.panne)
        with self.verrou:
            neuves, self.neuves = self.neuves, []
        if not neuves:
            return 0
        d = envoyer(np.concatenate(neuves), self.carte)
        d = {cle: d[cle] for cle in ("unites", "commun", "carte", "permises", "action")}
        self.garde = d if self.garde is None else {cle: torch.cat([self.garde[cle], d[cle]])[-MEMOIRE_CONSEILS:] for cle in d}
        n = len(d["action"])
        self.total += n
        self.credit += n * RELECTURES
        return n

    def tirer(self, combien):
        """Quelques conseils au hasard, ou rien s'il n'y en a pas encore assez de neufs."""
        if self.garde is None or self.credit < combien:
            return None
        self.credit -= combien
        i = torch.randint(len(self.garde["action"]), (combien,), device=self.carte)
        return {cle: t[i] for cle, t in self.garde.items()}


def suivre(reseau, c):
    """Son erreur sur des conseils : petite quand il aurait décidé pareil. Rend aussi la part de décisions identiques."""
    with torch.autocast(c["commun"].device.type, torch.bfloat16):
        s = reseau.choix(c["unites"], c["commun"], c["carte"])
    s = s.float().masked_fill(~c["permises"], -1e9)
    return nn.functional.cross_entropy(s, c["action"]), (s.argmax(1) == c["action"]).float().mean()


def curiosite(log, permises):
    """Petite quand, une fois un Gear choisi, aucune unité n'est exclue. Sans elle, il ne découvrirait jamais certaines paires."""
    debut = vue.GEAR
    s = log[:, debut:debut + 12].view(-1, 2, 6)
    ok = permises[:, debut:debut + 12].view(-1, 2, 6)
    combien = ok.sum(2)
    parts = torch.log_softmax(s.masked_fill(~ok, -1e9), 2)
    # L'écart avec un choix au hasard entre les unités possibles, qui grandit vite quand une part devient minuscule.
    ecart = -(parts.clamp(min=-20) * ok).sum(2) / combien.clamp(min=1)
    return (ecart * (combien > 1)).sum() / len(log)


def etudier(reseau, optimiseur, d, entropie, conseils=None):
    """Une leçon de PPO, comme dans apprendre.py. Les conseils s'y ajoutent."""
    # Les conseils sont étalés sur toute la leçon, par paquets d'au moins 256.
    par_paquet = max(256, int(conseils.credit / max(1, PASSAGES * (len(d["action"]) // PAQUET)))) if conseils else 0
    avantage = (d["avantage"] - d["avantage"].mean()) / (d["avantage"].std() + 1e-8)
    nombre, carte = len(avantage), avantage.device

    def lire(i):
        with torch.autocast(carte.type, torch.bfloat16):          # nombres courts : deux fois plus vite
            s = reseau.choix(d["unites"][i], d["commun"][i], d["carte"][i])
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
                note = reseau.note(d["unites"][i], d["commun"][i], d["carte"][i])
            erreur = (note.float() - d["resultat"][i]).square().mean()
            perte, pareil = -gain - entropie * melange + 0.5 * erreur + CURIOSITE * curiosite(log, d["permises"][i]), torch.tensor(float("nan"), device=carte)
            c = conseils.tirer(par_paquet) if conseils else None
            if c:
                ecart, pareil = suivre(reseau, c)
                perte = perte + POIDS_CONSEILS * ecart
            optimiseur.zero_grad(set_to_none=True)
            perte.backward()
            nn.utils.clip_grad_norm_(reseau.parameters(), 0.5)
            optimiseur.step()
            ecarts.append(((r - 1) - rapport).mean().detach())
            suivi.append(torch.stack([ecarts[-1], melange.detach(), erreur.detach(), pareil.detach()]))
        if torch.stack(ecarts[-5:]).mean() > 0.03:
            break
    return torch.stack(suivi).nanmean(0).tolist()


def entrainer(minutes, deja=0.0):
    """deja : les minutes déjà faites avant une panne (voir nuit)."""
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # sous la normale
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)      # pas de mise en veille pendant l'entraînement
    carte = "cuda" if torch.cuda.is_available() else "cpu"
    torch.set_float32_matmul_precision("high")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    reseau, version, matchs = charger(carte)
    rapide, lente = REPRISE if version else VITESSE[0], VITESSE[1]
    optimiseur = torch.optim.Adam(reseau.parameters(), lr=rapide, eps=1e-5)
    hasard = a_plat(Reseau())
    # Les 20 dernières, et une sur dix parmi les plus vieilles : elles jouent autrement, et il ne doit pas oublier comment les battre.
    toutes = sorted(Path(os.environ.get("ANCIENNES") or DOSSIER).glob("version-*.bin"))
    anciennes = [np.fromfile(f, "<f4") for f in toutes[:-20][9::10] + toutes[-20:]]
    anciennes = [poids for poids in anciennes if len(poids) == len(hasard)]
    r = regles()
    rivaux = [np.fromfile(f, "<f4")[:len(hasard)] for f in RIVAUX]
    moteur._lib.regler_style.argtypes = [ctypes.c_float] * 3

    def jouer(cerveau, lecons):
        """Une leçon de matchs : souvent contre lui-même, sinon contre une ancienne version."""
        choisies = [hasard] + random.sample(anciennes[-4:], min(2, len(anciennes))) + random.sample(anciennes, min(4, len(anciennes)))
        def tirer():
            if rivaux and random.random() < PART_RIVAUX:
                return len(choisies) + random.randint(1, len(rivaux))
            x = random.random()
            return 1 if x > 0.98 else 0 if x < 0.6 or len(choisies) == 1 else random.randint(2, len(choisies))
        adversaires = np.array([tirer() for _ in range(MATCHS)], np.int32)
        poids, notes = np.concatenate([cerveau] + choisies + rivaux), np.zeros(MATCHS, np.float32)
        n = moteur._lib.generer(ptr(r), len(r), ptr(poids), len(hasard), len(choisies) + len(rivaux) + 1, ptr(adversaires), MATCHS,
                                ctypes.c_int64(random.getrandbits(60)), FILS_MATCHS if conseils else apprendre.FILS, ptr(lecons), len(lecons), ptr(notes))
        if n <= 0:
            raise RuntimeError("le moteur n'a rien joué")
        return lecons[:n], [(notes[k].mean() + 1) / 2 if k.any() else np.nan for k in ((adversaires > 1) & (adversaires <= len(choisies)), adversaires == 1, adversaires > len(choisies))]

    # Les matchs de la leçon suivante se jouent pendant qu'il étudie la précédente.
    pages = [np.zeros(MATCHS * 200, FORMAT) for _ in range(2)]
    assistant = ThreadPoolExecutor(1)
    debut, lecon, contre, recus = time.time() - deja * 60, 0, [], 0
    conseils = Conseils(r, a_plat(reseau), carte) if FILS_CONSEILS else None
    print(f"depart : version {version}, {carte}", flush=True)
    suivante = assistant.submit(jouer, a_plat(reseau), pages[0])
    while (part := (time.time() - debut) / (minutes * 60)) < 1:
        for g in optimiseur.param_groups:
            g["lr"] = rapide + (lente - rapide) * part
        moteur._lib.regler_style(*[x * (max(0, 1 - 1.4 * part) if STYLE_PASSAGER else 1) for x in STYLE])
        lecons, resultats = suivante.result()
        lecon += 1
        suivante = assistant.submit(jouer, a_plat(reseau), pages[lecon % 2])
        contre.append(resultats)
        matchs += MATCHS
        if conseils:
            conseils.poids = a_plat(reseau)
            recus += conseils.recevoir()
        suivi = etudier(reseau, optimiseur, envoyer(lecons, carte), ENTROPIE[0] + (ENTROPIE[1] - ENTROPIE[0]) * part, conseils)
        if lecon == 10:
            print(f"{(time.time() - debut - deja * 60) / 10:.1f} s par leçon de {MATCHS} matchs, {len(lecons)} décisions", flush=True)
        if lecon % LECONS_PAR_VERSION == 0:
            version += 1
            enregistrer(reseau, version, matchs)
            anciennes.append(a_plat(reseau))
            c, contre = [np.nanmean(x) if np.isfinite(x).any() else np.nan for x in np.array(contre, float).T], []
            print(f"version {version} | {(time.time() - debut) / 60:.0f} min | {matchs} matchs | anciennes {c[0]:.0%} | hasard {c[1]:.0%}"
                  + (f" | autres styles {c[2]:.0%}" if rivaux else "") + f" | changement {suivi[0]:.4f} | variete {suivi[1]:.2f} | erreur {suivi[2]:.3f}"
                  + (f" | conseils {recus}, suivis {suivi[3]:.0%}" if conseils else ""), flush=True)
            recus = 0
            if version % 10 == 0:
                contre_specialiste(version)
    if conseils:
        conseils.stop = True
        conseils.fil.join()
    version += 1
    enregistrer(reseau, version, matchs)
    print(f"fini : version {version}, {matchs} matchs", flush=True)


def contre_specialiste(version):
    """Sa part de victoires, sans réfléchir, contre la Kregg du site, sur le seul deck que celle-ci connaît."""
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
    """D'abord dans un fichier provisoire : une coupure ne peut pas laisser une version à moitié écrite."""
    poids, provisoire = a_plat(reseau), DOSSIER / "provisoire"
    if not np.isfinite(poids).all():
        raise RuntimeError("poids abîmés : cette version n'est pas enregistrée")
    poids.tofile(provisoire)
    os.replace(provisoire, DOSSIER / f"version-{version:04d}.bin")
    torch.save({"poids": reseau.state_dict(), "lecteur": reseau.e, "cache": reseau.c, "matchs": matchs}, provisoire)
    os.replace(provisoire, DOSSIER / f"version-{version:04d}.pt")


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
                                      apprendre.FILS, ptr(lecons), len(lecons), 0)
        return envoyer(lecons[:n].copy(), carte)

    temoin = nouvelles(1)
    def erreur():
        with torch.no_grad():
            return float((juge(temoin["unites"], temoin["commun"], temoin["carte"]) - temoin["resultat"]).square().mean())
    print(f"version {version} | erreur au départ {erreur():.4f} | sans rien savoir {float(temoin['resultat'].var()):.4f}", flush=True)
    debut = time.time()
    while (part := (time.time() - debut) / (minutes * 60)) < 1:
        for g in optimiseur.param_groups:
            g["lr"] = 1e-3 * (1 - part) + 2e-5
        d = nouvelles(random.getrandbits(60))
        for _ in range(2):
            for i in torch.randperm(len(d["resultat"]), device=carte).split(4096):
                perte = (juge(d["unites"][i], d["commun"][i], d["carte"][i]) - d["resultat"][i]).square().mean()
                optimiseur.zero_grad(set_to_none=True)
                perte.backward()
                optimiseur.step()
    origine, _, _ = charger("cpu")
    a_plat(origine, juge).tofile(DOSSIER / "provisoire")
    os.replace(DOSSIER / "provisoire", DOSSIER / "cerveau.bin")
    print(f"juge de la version {version} | erreur {erreur():.4f}")


def bilan():
    """Le cerveau de la nuit contre celui du site : à l'instinct, en réfléchissant, puis l'examen avec tes matchs."""
    import examen
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    site = Path(__file__).parent.parent / "static" / "ia" / "cerveau.bin"
    arene, r = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe"), DOSSIER / "regles.bin"
    regles().astype("<f4").tofile(r)
    for nom, matchs, facon in (("à l'instinct", 12000, "~"), ("en réfléchissant", 600, "@16,80,2")):
        s = subprocess.run([str(arene), str(r), str(matchs), "77", f"{DOSSIER / 'cerveau.bin'}{facon}", f"{site}{facon}"],
                           capture_output=True, text=True, check=True)
        print(f"contre le Kregg du site, {nom} : {json.loads(s.stdout)['gagnes']:.1%} sur {matchs} matchs", flush=True)
    if examen.mes_matchs():
        for nom, fichier in (("site", site), ("nuit", DOSSIER / "cerveau.bin")):
            notes = examen.examen(fichier, examen.REFLEXION, 40, 8)
            print(f"examen, Kregg de {'la nuit' if nom == 'nuit' else 'la page Jouer'} : {np.mean([x[3] for x in notes]):.0%} des combats contre tes vraies équipes", flush=True)


SILENCE = 15 * 60          # sans aucune nouvelle pendant ce temps (en secondes), le programme est bloqué


def lancer(arguments, dire):
    """Lance tous.py à part et recopie ce qu'il écrit. Rend son code de fin : 0 = tout va bien."""
    p = subprocess.Popen([sys.executable, "-u", __file__, *arguments], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    nouvelles = [time.time()]

    def ecouter():
        for ligne in p.stdout:
            nouvelles[0] = time.time()
            try:
                dire(ligne.rstrip())
            except OSError as erreur:              # journal occupé un instant : il faut continuer d'écouter, sinon le programme se bloque
                print(f"ligne pas notée ({erreur}) : {ligne.rstrip()}", flush=True)
    oreille = threading.Thread(target=ecouter, daemon=True)
    oreille.start()
    try:
        while p.poll() is None:
            time.sleep(1)
            if time.time() - nouvelles[0] > SILENCE:
                dire("plus de nouvelles : je l'arrête")
                p.kill()
    finally:
        if p.poll() is None:
            p.kill()
    oreille.join(10)
    return p.returncode


def nuit(minutes, deja=0.0):
    """Surveille l'entraînement : s'il tombe en panne, il repart de la dernière version enregistrée.
    deja : pour continuer en douceur. « nuit 120 60 » fait seulement la deuxième heure d'un entraînement de deux heures."""
    noyau = ctypes.WinDLL("kernel32", use_last_error=True)
    verrou = noyau.CreateMutexW(None, False, "tricky-tactics-entrainement")
    if not verrou or ctypes.get_last_error() == 183:              # 183 : ce nom existe déjà
        sys.exit("Un entraînement tourne déjà.")
    if not noyau.SetThreadExecutionState(0x80000001):
        print("Attention : impossible d'empêcher la mise en veille.")
    # Sans ça, un simple clic dans la fenêtre met tout en pause (mode « édition rapide » de Windows).
    entree, mode = noyau.GetStdHandle(-10), ctypes.c_uint32()
    if noyau.GetConsoleMode(ctypes.c_void_p(entree), ctypes.byref(mode)):
        noyau.SetConsoleMode(ctypes.c_void_p(entree), (mode.value | 0x80) & ~0x40)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    debut, pannes = time.time() - deja * 60, 0
    with open(DOSSIER / "journal.txt", "a", encoding="utf-8") as journal:
        def dire(texte):
            print(texte, flush=True)
            journal.write(time.strftime("%d/%m %H:%M:%S ") + texte + "\n")
            journal.flush()
        dire(f"=== nuit de {minutes - deja:.0f} minutes")
        while (deja := (time.time() - debut) / 60) < minutes - 0.5:
            if shutil.disk_usage(DOSSIER).free < 2e9:
                dire("moins de 2 Go libres sur le disque : j'arrête")
                break
            if lancer([str(minutes), str(deja)], dire) == 0:
                break
            pannes += 1
            dire(f"panne numéro {pannes}")
            if pannes == 30:
                break
            time.sleep(20)
        code = lancer(["juge", str(min(5, minutes / 20))], dire)
        if code == 0:
            lancer(["bilan"], dire)
        dire(f"=== terminé, {pannes} panne(s), juge {'fait' if code == 0 else 'pas fait'}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["juge"]:
        entrainer_juge(float(sys.argv[2]))
    elif sys.argv[1:2] == ["bilan"]:
        bilan()
    elif sys.argv[1:2] == ["nuit"]:
        nuit(*[float(x) for x in sys.argv[2:4]])
    else:
        entrainer(*[float(x) for x in sys.argv[1:3]] or [60])
