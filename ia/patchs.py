"""Les patchs de Kregg, jour par jour, pour la page « Patchs » du site.

    python ia/patchs.py              refait static/ia/donnees/patchs.json
    python ia/patchs.py mesurer      fait d'abord rejouer les Kregg des jours passés contre celui du site (nuit_instinct.py le fait aussi)

Les textes et les duels de chaque jour sont écrits à la main dans ia/patchs.json : seulement des chiffres mesurés.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).parent
DOSSIER = ICI / "resultats" / "patchs"
SORTIE = ICI.parent / "static" / "ia" / "donnees"
SITE = "20,160,4,6,3,1,1,0,1"         # la façon de réfléchir du site (REFLEXION, « vite », dans app.py)
# Le Kregg du site à la fin de chaque étape : le jour, le commit de son cerveau, sa façon de réfléchir.
# (Le soir du 23, seules les améliorations pas débloquées ont changé : ces matchs-là ne le voient pas.)
JOURS = [("2026-12-23", "première nuit", "c1277ad", "32,160,5"),
         ("2026-12-24", "nouvelle réflexion", "cb9f133", SITE), ("2026-12-24", "nouveau juge", "628832f", SITE)]


def mesurer(rencontre, blocs=3, matchs=160):
    """Chaque Kregg passé contre celui du site, avec le simulateur d'aujourd'hui. rencontre(a, b, matchs, graine) rend la part gagnée."""
    DOSSIER.mkdir(parents=True, exist_ok=True)
    fichier, reference = DOSSIER / "mesures.json", JOURS[-1]
    notes = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    def cerveau(commit):
        f = DOSSIER / f"{commit}.bin"
        if not f.exists():
            f.write_bytes(subprocess.run(["git", "show", f"{commit}:static/ia/cerveau.bin"], cwd=ICI.parent, capture_output=True, check=True).stdout)
        return f
    for tour in range(blocs):
        for jour, nom, commit, facon in JOURS[:-1]:
            n = notes.setdefault(f"{jour} {nom}", {"jour": jour, "nom": nom, "matchs": 0, "points": 0.0})
            if n["matchs"] >= (tour + 1) * matchs:
                continue
            gagnes = rencontre(f"{cerveau(commit)}@{facon}", f"{cerveau(reference[2])}@{reference[3]}", matchs, 5_000_000 + tour)
            if gagnes is not None:
                n["matchs"] += matchs
                n["points"] += gagnes * matchs
                fichier.write_text(json.dumps(notes, indent=1, ensure_ascii=False), encoding="utf-8")
    return notes


def apprentissage():
    """Le niveau de son instinct selon les heures d'entraînement de la première nuit. Les heures viennent du journal."""
    journal = (ICI / "resultats" / "tous" / "journal.txt").read_text(encoding="utf-8")
    nuit = journal[journal.index("=== nuit de 480 minutes"):]
    minutes = {int(v): int(m) for v, m in re.findall(r"version (\d+) \| (\d+) min", nuit[:nuit.index("=== terminé")])}
    evolution = json.loads((SORTIE / "evolution.json").read_text(encoding="utf-8"))
    return [{"heures": round(minutes[p["version"]] / 60, 2), "niveau": p["niveau"], "matchs": p["matchs"], "version": p["version"]}
            for p in evolution if p["version"] in minutes]


def ecrire():
    fichier = DOSSIER / "mesures.json"
    mesures = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    connus = [f"{jour} {nom}" for jour, nom, _, _ in JOURS]
    donnees = {"jours": json.loads((ICI / "patchs.json").read_text(encoding="utf-8")), "apprentissage": apprentissage(),
               "anciens": [{"jour": n["jour"], "nom": n["nom"], "matchs": n["matchs"], "gagnes": round(n["points"] / n["matchs"], 4)} for cle, n in mesures.items() if n["matchs"] and cle in connus],
               "reference": {"jour": JOURS[-1][0], "nom": JOURS[-1][1]}}
    (SORTIE / "patchs.json").write_text(json.dumps(donnees, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["mesurer"]:
        avance, arene = ICI / "resultats" / "avance", os.environ.get("ARENE") or ICI.parent / "moteur" / "target" / "release" / "arene.exe"

        def rencontre(a, b, matchs, graine):
            r = subprocess.run([str(arene), str(avance / "regles.bin"), str(matchs), str(graine), a, b], capture_output=True, text=True, check=True, env={**os.environ, "META": "1"})
            return json.loads(r.stdout)["gagnes"]
        mesurer(rencontre)
    ecrire()
