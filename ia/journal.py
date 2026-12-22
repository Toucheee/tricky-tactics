"""La base de données des matchs de l'IA (SQLite) : ia/resultats/matchs.db

Tables :
  versions   chaque version de l'IA et ses résultats contre les bots
  matchs     tous les matchs : adversaire, résultat, équipes à la fin
  manches    les matchs détaillés : les deux équipes de chaque combat, et qui gagne
  decisions  les matchs détaillés : ce qu'elle voit, ce qu'elle hésite à faire, ce qu'elle choisit
"""

import json
import sqlite3
from pathlib import Path

import numpy as np

import monde

DOSSIER = Path(__file__).parent / "resultats"
TABLES = """
create table if not exists versions (numero integer primary key, date text, decisions integer, matchs integer,
    minutes real, contre_hasard real, contre_simple real, contre_calcul real, mesures integer, fichier text);
create table if not exists matchs (id integer primary key, version integer, adversaire text, genre text,
    resultat integer, manches integer, coeurs integer, coeurs_adverses integer, equipe text, equipe_adverse text);
create table if not exists manches (match integer, manche integer, gagnant integer, equipe text,
    equipe_adverse text, energie integer, energie_adverse integer, premier integer, primary key (match, manche));
create table if not exists decisions (match integer, ordre integer, manche integer, energie integer,
    relances integer, main text, gears text, equipe text, chances real, choix text, confiance real,
    hesitations text, cases text, primary key (match, ordre));
create index if not exists matchs_version on matchs (version, genre, adversaire);
"""


def ouvrir():
    DOSSIER.mkdir(exist_ok=True)
    base = sqlite3.connect(DOSSIER / "matchs.db", timeout=60)
    base.executescript(TABLES)
    return base


def equipe(match, camp):
    """Une équipe comme sur le plateau, vue du côté du joueur : [nom, x, y, améliorations, Gear]."""
    return [[u["nom"], u["x"], u["y"], list(u["tiers"]), u["gear"]] for u in match.joueurs[camp].unites]


def jouer_en_detail(cerveau, nom_adversaire, adversaire, hasard):
    """Joue un match et note tout ce que l'IA voit et pense. Rend un dictionnaire."""
    m = monde.nouveau_match(hasard.randrange)
    camp = 0                                      # en bas, comme dans le simulateur du site
    manches, decisions = [], []
    while not m.fini():
        while True:
            j = m.joueurs[camp]
            vue, masque = monde.observer(m, camp), monde.masque(m, camp)
            p = cerveau.probabilites(vue, masque)
            a = int(p.argmax())
            ordre = [int(i) for i in np.argsort(-p)[:5] if p[i] >= 0.005]
            # Si elle pose ou déplace une unité : à quel point chaque case lui plaît pour cette unité.
            debut = None
            for premiere, fin in ((monde.ACHETER, monde.AMELIORER), (monde.DEPLACER, monde.JETER)):
                if premiere <= a < fin:
                    debut = a - (a - premiere) % 20
            cases = p[debut:debut + 20] / p[debut:debut + 20].sum() if debut is not None else []
            decisions.append({
                "manche": m.manche, "energie": j.energie, "relances": j.relances, "main": list(j.main),
                "gears": list(j.gears), "equipe": equipe(m, camp), "chances": round(cerveau.chances(vue), 3),
                "choix": monde.phrase(m, camp, a), "confiance": round(float(p[a]), 3),
                "hesitations": [[monde.phrase(m, camp, i), round(float(p[i]), 3)] for i in ordre],
                "cases": [round(float(c), 3) for c in cases]})
            if monde.jouer(m, camp, a):
                break
        adversaire(m, 1 - camp)
        equipes = equipe(m, camp), equipe(m, 1 - camp)
        energies = m.joueurs[camp].energie, m.joueurs[1 - camp].energie
        m.combattre()
        g = m.resultats[-1]
        manches.append({"gagnant": 0 if g is None else (1 if g == camp else -1), "equipe": equipes[0],
                        "equipe_adverse": equipes[1], "energie": energies[0], "energie_adverse": energies[1],
                        "premier": m.premier})
    g = m.gagnant()
    return {"adversaire": nom_adversaire, "resultat": 0 if g is None else (1 if g == camp else -1),
            "coeurs": m.joueurs[camp].coeurs, "coeurs_adverses": m.joueurs[1 - camp].coeurs,
            "manches": manches, "decisions": decisions}


def ranger(base, version, genre, d):
    """Écrit un match détaillé dans la base. Rend son numéro."""
    def texte(v):
        return json.dumps(v, ensure_ascii=False)
    fin = d["manches"][-1]
    numero = base.execute("insert into matchs values (null,?,?,?,?,?,?,?,?,?)",
                          (version, d["adversaire"], genre, d["resultat"], len(d["manches"]), d["coeurs"],
                           d["coeurs_adverses"], texte(fin["equipe"]), texte(fin["equipe_adverse"]))).lastrowid
    base.executemany("insert into manches values (?,?,?,?,?,?,?,?)", [
        (numero, i + 1, m["gagnant"], texte(m["equipe"]), texte(m["equipe_adverse"]), m["energie"],
         m["energie_adverse"], m["premier"]) for i, m in enumerate(d["manches"])])
    base.executemany("insert into decisions values (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        (numero, i + 1, c["manche"], c["energie"], c["relances"], texte(c["main"]), texte(c["gears"]),
         texte(c["equipe"]), c["chances"], c["choix"], c["confiance"], texte(c["hesitations"]), texte(c["cases"]))
        for i, c in enumerate(d["decisions"])])
    return numero
