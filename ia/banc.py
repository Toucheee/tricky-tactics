"""Le banc d'essai : un Kregg affronte quatre adversaires qui ne changent jamais, en réfléchissant.

    python ia/banc.py figer                                       range les quatre adversaires dans resultats/banc (une seule fois)
    python ia/banc.py "nom" cerveau.bin@20,160,4,6,3,1,1,0,1      2000 matchs, 500 contre chacun
    python ia/banc.py "nom" cerveau.bin@réglages 4000             un autre nombre de matchs, choisi avant de lancer
    python ia/banc.py bilan                                       le tableau de tous les essais

Les matchs vont par deux : mêmes decks, même carte, camps échangés. La marge est calculée sur ces paires.
Tous les essais jouent avec les mêmes decks et les mêmes cartes. FILS=2 pour laisser le PC tranquille.
"""

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
DOSSIER = ICI / "resultats" / "banc"
ARENE = Path(os.environ.get("ARENE") or ICI.parent / "moteur" / "target" / "release" / "arene.exe")
JOURNAL = DOSSIER / "essais.jsonl"
SITE = "20,160,4,6,3,1,1,0,1"              # la façon de réfléchir du 24/12
# Chaque adversaire : d'où vient son cerveau (un commit du site ou un fichier), et comment il réfléchit.
ADVERSAIRES = {"24 décembre": ("628832f", SITE), "première nuit": ("c1277ad", "32,160,5"),
               "fonceur": (ICI / "resultats" / "avance" / "fonceur.bin", SITE), "prudent": (ICI / "resultats" / "avance" / "prudent.bin", SITE)}


def fichier(nom):
    return DOSSIER / f"{nom}.bin"


def figer():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, (origine, _) in ADVERSAIRES.items():
        if fichier(nom).exists():
            continue
        if isinstance(origine, Path):
            octets = origine.read_bytes()
        else:
            octets = subprocess.run(["git", "show", f"{origine}:static/ia/cerveau.bin"], cwd=ICI.parent, capture_output=True, check=True).stdout
        fichier(nom).write_bytes(octets)
        print(f"{nom} : figé")
    if not (DOSSIER / "regles.bin").exists():
        import tous                       # demande numpy et torch
        tous.regles().astype("<f4").tofile(DOSSIER / "regles.bin")


def elo(part):
    """L'écart de niveau qui donne cette part de matchs gagnés."""
    part = min(max(part, 0.001), 0.999)
    return 400 * math.log10(part / (1 - part))


def ligne(e):
    contre = " | ".join(f"{nom} {p:.0%}" for nom, (n, p, m) in e["contre"].items())
    bas, haut = elo(e["gagnes"] - e["marge"]), elo(e["gagnes"] + e["marge"])
    return f"{e['nom']:32} {e['gagnes']:.1%} ± {e['marge']:.1%} | Elo {elo(e['gagnes']):+.0f} ({bas:+.0f} à {haut:+.0f}) | {e['matchs']} matchs | {contre}"


def essayer(nom, joueur, matchs):
    contre, chacun = {}, matchs // len(ADVERSAIRES) // 2 * 2
    for k, (adversaire, (_, facon)) in enumerate(ADVERSAIRES.items()):
        debut = time.time()
        r = subprocess.run([str(ARENE), str(DOSSIER / "regles.bin"), str(chacun), str(9000 + k), joueur, f"{fichier(adversaire)}@{facon}"],
                           capture_output=True, text=True, check=True, env={"FILS": "10", **os.environ, "META": "1"})
        contre[adversaire] = json.loads(r.stdout)["paires"]
        n, part, marge = contre[adversaire]
        print(f"   {adversaire} : {part:.1%} ± {marge:.1%} sur {n} paires, {time.time() - debut:.0f} s", flush=True)
    # Chaque adversaire compte autant que les autres.
    e = {"date": time.strftime("%Y-%m-%d %H:%M"), "nom": nom, "joueur": joueur, "matchs": 2 * sum(n for n, _, _ in contre.values()), "contre": contre,
         "gagnes": sum(p for _, p, _ in contre.values()) / len(contre), "marge": math.sqrt(sum(m * m for _, _, m in contre.values())) / len(contre)}
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(ligne(e))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["figer"]:
        figer()
    elif sys.argv[1:] == ["bilan"]:
        essais = [json.loads(l) for l in JOURNAL.read_text(encoding="utf-8").splitlines()] if JOURNAL.exists() else []
        for e in sorted(essais, key=lambda e: -e["gagnes"]):
            print(ligne(e))
    elif len(sys.argv) >= 3:
        essayer(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2000)
    else:
        print(__doc__)
