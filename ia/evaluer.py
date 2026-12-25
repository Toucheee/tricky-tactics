"""Mesure les versions du premier Kregg (une seule carte, un seul deck) et choisit la meilleure.

    python evaluer.py [matchs détaillés contre chaque adversaire] [numéro de version à garder]

1. Toutes les versions jouent les unes contre les autres (en Rust) : cela donne leur niveau, comme aux échecs.
2. La meilleure réfléchit avant chaque combat (voir reflexion.py).
3. Elle joue des matchs neufs, notés coup par coup dans la base. Ses notes vont dans static/ia/index.json.

Le Kregg qu'on affronte sur le site est l'autre, « toutes unités » : son cerveau est copié par donnees.py.
"""

import ctypes
import json
import math
import multiprocessing
import os
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

import monde    # en premier : il indique où se trouve le reste du projet
import bots
import journal
import moteur
import vue
from reseau import Cerveau

BOTS = {"hasard": bots.bot_hasard, "simple": bots.bot_simple, "calcul": bots.bot_calcul}
SITE = journal.DOSSIER.parent.parent / "static" / "ia"
RUST = journal.DOSSIER / "moteur"                     # les cerveaux au format de Rust
ARENE = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
NEUFS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
REFLEXION = (32, 160, 5)                              # comme la réflexion « vite » dans app.py
STYLES = (16, 14)                                     # les autres joueurs qu'il imagine en face, en plus de lui-même
DUEL = 400                                            # matchs entre deux versions, pour leur niveau
CLES = [f"{lettre}{genre}{i}" for lettre in "cv" for i in range(3) for genre in ("", "b")]
_ias, _cerveaux = {}, {}


# --- Le niveau de chaque version ----------------------------------------------------------

def exporter(numero):
    """Un cerveau au format de Rust, avec son juge s'il en a un (voir juger.py)."""
    morceaux = []
    with np.load(journal.DOSSIER / "versions" / f"version-{numero:04d}.npz") as f:
        morceaux += [f[cle].astype("<f4").ravel() for cle in CLES]
    juge = journal.DOSSIER / "versions" / f"juge-{numero:04d}.npz"
    if juge.exists():
        with np.load(juge) as f:
            morceaux += [f[cle].astype("<f4").ravel() for cle in CLES[6:]]
    (RUST / f"v{numero}.bin").write_bytes(np.concatenate(morceaux).tobytes())


def exporter_site(numero):
    """Le cerveau du site : le sien, son juge, puis l'instinct des autres styles (voir moteur/src/reseau.rs)."""
    exporter(numero)
    octets = (RUST / f"v{numero}.bin").read_bytes()
    for autre in STYLES:
        with np.load(journal.DOSSIER / "versions" / f"version-{autre:04d}.npz") as f:
            octets += b"".join(f[cle].astype("<f4").tobytes() for cle in CLES[:6])
    (RUST / "site.bin").write_bytes(octets)


def preparer():
    """Écrit les règles et tous les cerveaux au format de Rust. Rend les numéros des versions."""
    RUST.mkdir(exist_ok=True)
    regles = moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK)
    (RUST / "regles.bin").write_bytes(np.array(regles, "<f4").tobytes())
    numeros = []
    for fichier in sorted((journal.DOSSIER / "versions").glob("version-*.npz")):
        numero = int(fichier.stem[8:])
        exporter(numero)
        numeros.append(numero)
    return numeros


def duel(a, b, matchs, graine):
    """La part de matchs gagnés par a. a et b : « v12.bin~ » ou « v12.bin@16,200,6 » (voir moteur/src/main.rs)."""
    r = subprocess.run([str(ARENE), "regles.bin", str(matchs), str(graine), a, b], cwd=RUST, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["gagnes"]


def niveaux(numeros):
    """Un niveau par version, comme le classement Elo des échecs : 200 points de plus = environ 76 % de victoires."""
    gagnes = {}
    for i, a in enumerate(numeros):
        for b in numeros[:i]:
            gagnes[a, b] = min(0.995, max(0.005, duel(f"v{a}.bin~", f"v{b}.bin~", DUEL, 7)))
            gagnes[b, a] = 1 - gagnes[a, b]
    niveau = dict.fromkeys(numeros, 0.0)
    for _ in range(3000):                         # on ajuste jusqu'à ce que les niveaux expliquent les résultats
        for a in numeros:
            ecart = sum(gagnes[a, b] - 1 / (1 + 10 ** ((niveau[b] - niveau[a]) / 400)) for b in numeros if b != a)
            niveau[a] += 200 * ecart / len(numeros)
    base = niveau[numeros[0]]
    return {n: round(v - base) for n, v in niveau.items()}, gagnes


# --- Les matchs détaillés -----------------------------------------------------------------

def un_match(demande):
    """demande = (version de Kregg, adversaire, graine). Un adversaire : un bot, « instinct » ou un numéro de version."""
    version, adversaire, graine = demande
    if version not in _ias:
        poids = memoryview((RUST / "site.bin").read_bytes()).cast("f")
        _ias[version] = moteur.Ia(moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK), poids)
    if adversaire in BOTS:
        bot = BOTS[adversaire]
    else:
        numero = version if adversaire == "instinct" else int(adversaire)
        if numero not in _cerveaux:
            _cerveaux[numero] = Cerveau.ouvrir(journal.DOSSIER / "versions" / f"version-{numero:04d}.npz")
        bot = _cerveaux[numero].bot(np.random.default_rng(graine))
    return journal.jouer_en_detail(_ias[version], REFLEXION, adversaire, bot, random.Random(graine))


def victoires(resultats):
    return round(sum(r == 1 for r in resultats) / len(resultats), 3)


# --- Ce que Kregg aime faire ---------------------------------------------------------------

def ecrire(nom, contenu):
    texte = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
    (SITE / nom).write_text(texte, encoding="utf-8", newline="\n")


def main():
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x80)     # priorité haute
    base = journal.ouvrir()
    numeros = preparer()
    niveau, _ = niveaux(numeros)
    print("niveaux :", niveau, flush=True)
    meilleure = int(sys.argv[2]) if len(sys.argv) > 2 else max(numeros, key=niveau.get)
    exporter_site(meilleure)
    ancienne = "12"                               # la première version mise en ligne
    print("meilleure version :", meilleure, flush=True)
    demandes = [(meilleure, nom, 1_000_000 + 10_000 * meilleure + g) for nom in ("instinct", ancienne, "calcul", "simple", "hasard")
                for g in range(NEUFS)]
    with multiprocessing.Pool(10) as groupe:
        matchs = groupe.map(un_match, demandes, 1)

    for table, cle in (("manches", "match"), ("decisions", "match"), ("matchs", "id")):
        base.execute(f"delete from {table} where {cle} in (select id from matchs where genre = 'detail' and version = ?)", (meilleure,))
    for d in matchs:
        d["id"], d["version"] = journal.ranger(base, meilleure, "detail", d), meilleure
    base.commit()

    notes = {}
    for nom in dict.fromkeys(d["adversaire"] for d in matchs):
        r = [d["resultat"] for d in matchs if d["adversaire"] == nom]
        notes[nom] = {"victoires": victoires(r), "matchs": len(r)}
    print(notes, flush=True)

    SITE.mkdir(parents=True, exist_ok=True)
    ecrire("index.json", {"meilleure": meilleure, "ancienne": ancienne, "carte": monde.CARTE, "deck": monde.NOMS, "gears": monde.GEARS, "notes": notes})


if __name__ == "__main__":
    main()
