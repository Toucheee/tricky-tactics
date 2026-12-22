"""Mesure les versions de l'IA, note des matchs en détail et prépare la page « IA » du site.

    python evaluer.py

1. Chaque nouvelle version joue 200 matchs contre « hasard » et 200 contre « simple ».
2. Les 5 dernières jouent aussi 100 matchs contre « calcul » (plus lent), et l'une contre l'autre.
3. La meilleure rejoue des matchs neufs, notés décision par décision dans la base.
4. Une sélection de ces matchs est écrite dans static/ia/ pour le site.
"""

import ctypes
import json
import multiprocessing
import random
import sys
from collections import Counter

import numpy as np

import monde    # en premier : il indique où se trouve le reste du projet
import bots
import combat
import journal
from match import tourner
from reseau import Cerveau

BOTS = {"hasard": bots.bot_hasard, "simple": bots.bot_simple, "calcul": bots.bot_calcul}
SITE = journal.DOSSIER.parent.parent / "static" / "ia"
NEUFS = int(sys.argv[1]) if len(sys.argv) > 1 else 400            # matchs détaillés de la meilleure version contre chaque bot
_cerveaux = {}


def cerveau(fichier):
    if fichier not in _cerveaux:
        _cerveaux[fichier] = Cerveau.ouvrir(journal.DOSSIER / "versions" / fichier)
    return _cerveaux[fichier]


def un_match(demande):
    """Un match détaillé. demande = (fichier de l'IA, adversaire, graine, tout garder ?)"""
    fichier, adversaire, graine, garder = demande
    bot = BOTS.get(adversaire) or cerveau(adversaire).bot(np.random.default_rng(graine))
    nom = adversaire if adversaire in BOTS else str(int(adversaire[8:12]))
    d = journal.jouer_en_detail(cerveau(fichier), nom, bot, random.Random(graine))
    return d if garder else d["resultat"]


def victoires(resultats):
    return round(sum(r == 1 for r in resultats) / len(resultats), 3)


def mesurer(groupe, base):
    """Remplit les colonnes vides de la table versions."""
    for numero, fichier in base.execute("select numero, fichier from versions where contre_simple is null").fetchall():
        for nom in ("hasard", "simple"):
            r = groupe.map(un_match, [(fichier, nom, 10_000 + g, False) for g in range(200)], 4)
            base.execute(f"update versions set contre_{nom} = ?, mesures = 200 where numero = ?", (victoires(r), numero))
            base.commit()      # tout de suite : l'entraînement écrit peut-être dans la même base
    # Presque toutes gagnent contre ces deux bots : on départage les 5 dernières autrement.
    candidates = base.execute("select numero, fichier, contre_calcul from versions order by numero desc limit 5").fetchall()
    for numero, fichier, deja in candidates:
        if deja is None:
            r = groupe.map(un_match, [(fichier, "calcul", 20_000 + g, False) for g in range(100)], 1)
            base.execute("update versions set contre_calcul = ? where numero = ?", (victoires(r), numero))
            base.commit()
    notes = []
    for numero, fichier, _ in candidates:
        calcul = base.execute("select contre_calcul from versions where numero = ?", (numero,)).fetchone()[0]
        r = groupe.map(un_match, [(fichier, autre, 30_000 + g, False) for _, autre, _ in candidates
                                  if autre != fichier for g in range(100)], 4)
        entre_elles = victoires(r) if r else 0
        notes.append((calcul + entre_elles, numero, fichier))
        print(f"version {numero} : {calcul:.0%} contre calcul, {entre_elles:.0%} contre les autres versions", flush=True)
    return max(notes)[1:]


# --- Ce que l'IA aime faire ---------------------------------------------------------------

def habitudes(matchs):
    """Des chiffres sur sa façon de jouer, calculés sur les équipes de fin et les décisions."""
    unites = {}
    for nom in monde.NOMS:
        avec = [(d, u) for d in matchs for u in d["manches"][-1]["equipe"] if u[0] == nom]
        achat = [c["manche"] for d in matchs for c in d["decisions"] if c["choix"].startswith(f"Poser {nom} (")]
        cases = Counter((u[1], u[2]) for _, u in avec)
        unites[nom] = {
            "presence": round(len(avec) / len(matchs), 3),
            "victoires": victoires([d["resultat"] for d, _ in avec]) if avec else None,
            "achat": round(sum(achat) / len(achat), 1) if achat else None,
            "tiers": [round(sum(t in u[3] for _, u in avec) / max(1, len(avec)), 3) for t in (1, 2, 3)],
            "gear": round(sum(u[4] is not None for _, u in avec) / max(1, len(avec)), 3),
            "cases": [round(cases[c] / max(1, len(avec)), 3) for c in monde.CASES]}
    manches = []
    for n in range(1, 6):
        jouees = [d["manches"][n - 1] for d in matchs if len(d["manches"]) >= n]
        if jouees:
            manches.append({"manche": n, "gagnees": round(sum(m["gagnant"] == 1 for m in jouees) / len(jouees), 3),
                            "energie": round(sum(m["energie"] for m in jouees) / len(jouees), 1),
                            "unites": round(sum(len(m["equipe"]) for m in jouees) / len(jouees), 1), "nombre": len(jouees)})
    relances = sum(c["choix"] == monde.phrase(monde.RELANCER) for d in matchs for c in d["decisions"])
    return {"unites": unites, "manches": manches, "matchs": len(matchs), "relances": round(relances / len(matchs), 1)}


# --- La sélection pour le site ------------------------------------------------------------

def choisir(matchs):
    """Des matchs variés contre chaque adversaire : défaites, matchs serrés et victoires nettes."""
    choix = []
    for nom in dict.fromkeys(d["adversaire"] for d in matchs):
        les_siens = [d for d in matchs if d["adversaire"] == nom]
        defaites = [d for d in les_siens if d["resultat"] != 1]
        serres = [d for d in les_siens if d["resultat"] == 1 and len(d["manches"]) == 5]
        nets = [d for d in les_siens if d["resultat"] == 1 and len(d["manches"]) == 3]
        choix += defaites[:3] + serres[:3] + nets[:2]
    return choix


def solidite(d):
    """Pour chaque combat : le gagnant change-t-il si l'autre camp joue en premier ?"""
    for m in d["manches"]:
        equipes = []
        for camp, cle in enumerate(("equipe", "equipe_adverse")):
            for nom, x, y, tiers, gear in m[cle]:
                x, y = tourner(x, y) if camp else (x, y)
                equipes.append({"nom": nom, "camp": camp, "x": x, "y": y, "tiers": tiers, "gear": gear})
        c = combat.Combat(monde.STATS, equipes, monde.PLATEAU, 1, 0, False)
        m["simulateur"] = {None: 0, 0: 1, 1: -1}[c.jouer()]     # le gagnant montré par le simulateur du site
    return d


def ecrire(nom, contenu):
    texte = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
    (SITE / nom).write_text(texte, encoding="utf-8", newline="\n")


def ecrire_cerveau(fichier):
    """Les poids pour le navigateur : des nombres de 32 bits à la suite (lus par static/moteur-match.js)."""
    with np.load(journal.DOSSIER / "versions" / fichier) as f:
        ordre = [f[f"{lettre}{genre}{i}"].astype("<f4").ravel() for lettre in "cv" for i in range(3) for genre in ("", "b")]
    (SITE / "cerveau.bin").write_bytes(np.concatenate(ordre).tobytes())


def main():
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x80)     # priorité haute
    base = journal.ouvrir()
    with multiprocessing.Pool(11) as groupe:
        numero, fichier = mesurer(groupe, base)
        print("meilleure version :", numero, flush=True)
        # Des graines jamais utilisées pour choisir la version : sinon la note serait trop flatteuse.
        depart = 1_000_000 + 10_000 * numero
        versions = [f for (f,) in base.execute("select fichier from versions order by numero")]
        rivale = versions[len(versions) // 2]
        demandes = [(fichier, nom, depart + g, True) for nom, n in
                    (("calcul", NEUFS // 2), ("simple", NEUFS), ("hasard", NEUFS), (rivale, NEUFS // 2)) for g in range(n)]
        matchs = groupe.map(un_match, demandes, 2)
        # Quelques matchs de la toute première version, pour comparer.
        debuts = groupe.map(un_match, [(versions[0], "calcul", depart + g, True) for g in range(NEUFS // 4)], 2)

    base.execute("delete from manches where match in (select id from matchs where genre = 'detail' and version = ?)", (numero,))
    base.execute("delete from decisions where match in (select id from matchs where genre = 'detail' and version = ?)", (numero,))
    base.execute("delete from matchs where genre = 'detail' and version = ?", (numero,))
    for d in matchs:
        d["id"], d["version"] = journal.ranger(base, numero, "detail", d), numero
    for d in debuts:
        d["id"], d["version"] = journal.ranger(base, 1, "detail", d), 1
    base.commit()

    notes = {}
    for nom in dict.fromkeys(d["adversaire"] for d in matchs):
        r = [d["resultat"] for d in matchs if d["adversaire"] == nom]
        notes[nom] = {"victoires": victoires(r), "matchs": len(r)}
    notes["debut"] = {"victoires": victoires([d["resultat"] for d in debuts]), "matchs": len(debuts)}
    print(notes, flush=True)

    SITE.mkdir(parents=True, exist_ok=True)
    for ancien in SITE.glob("*.json"):            # fichiers fabriqués par ce programme
        ancien.unlink()
    ecrire_cerveau(fichier)
    choisis = choisir(matchs) + choisir(debuts)[:4]
    liste = []
    for d in choisis:
        ecrire(f"match-{d['id']}.json", solidite(d))
        liste.append({"id": d["id"], "version": d["version"], "adversaire": d["adversaire"], "resultat": d["resultat"],
                      "gagnees": sum(m["gagnant"] == 1 for m in d["manches"]),
                      "perdues": sum(m["gagnant"] == -1 for m in d["manches"]), "manches": len(d["manches"])})
    progres = [dict(zip(("version", "matchs", "minutes", "hasard", "simple", "calcul"), v)) for v in base.execute(
        "select numero, matchs, minutes, contre_hasard, contre_simple, contre_calcul from versions order by numero")]
    total, details = base.execute("select count(*), sum(genre = 'detail') from matchs").fetchone()
    decisions = base.execute("select count(*) from decisions").fetchone()[0]
    # La courbe : les matchs d'entraînement, par paquets de 4000.
    courbe = [dict(zip(("x", "hasard", "simple", "elle"), v)) for v in base.execute(
        "select (id / 4000 + 1) * 4000, round(avg(case adversaire when 'hasard' then resultat = 1 end), 3),"
        " round(avg(case adversaire when 'simple' then resultat = 1 end), 3),"
        " round(avg(case when adversaire not in ('hasard', 'simple') then resultat = 1 end), 3)"
        " from matchs where genre = 'entrainement' group by 1 having count(*) > 1000")]
    ecrire("index.json", {"courbe": courbe, "meilleure": numero, "carte": monde.CARTE, "deck": monde.NOMS, "gears": monde.GEARS,
                          "notes": notes, "progres": progres, "habitudes": habitudes(matchs), "matchs": liste,
                          "base": {"matchs": total, "details": details, "decisions": decisions}})
    print(len(liste), "matchs pour le site,", total, "dans la base")


if __name__ == "__main__":
    main()
