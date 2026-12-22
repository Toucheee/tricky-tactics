"""La base de données des matchs de Lorelei (SQLite) : ia/resultats/matchs.db

Tables :
  versions   chaque version de Lorelei et ses résultats contre les bots
  lecons     l'entraînement leçon par leçon (4096 matchs) : ses victoires contre ses anciennes versions
  matchs     les matchs notés : adversaire, résultat, équipes à la fin
  manches    les matchs détaillés : les deux équipes de chaque combat, et qui gagne
  decisions  les matchs détaillés : ce qu'elle voit, les achats qu'elle compare, ce qu'elle choisit
"""

import json
import sqlite3
from pathlib import Path

import monde
import reflexion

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
create table if not exists lecons (id integer primary key, heure real, matchs integer,
    contre_anciennes real, contre_hasard real);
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


def jouer_en_detail(ia, reglages, nom_adversaire, adversaire, hasard):
    """Joue un match et note tout ce que Lorelei voit et compare. ia : moteur.Ia. Rend un dictionnaire."""
    m = monde.nouveau_match(hasard.randrange)
    camp = 0                                      # en bas, comme dans le simulateur du site
    manches, decisions = [], []
    while not m.fini():
        depart = m.copie()                        # l'adversaire ne doit rien voir de cette manche
        etapes = reflexion.lire_etapes(ia.reflechir(reflexion.situation(m, camp), *reglages, hasard.getrandbits(30)))
        for e in etapes:
            compares = [[reflexion.achats(e["avant"], j), round(c, 3)] for j, c in e["compares"]]
            if e["relance"]:
                compares.insert(0, ["Relancer les cartes", round(e["chances"], 3)])
            for coup in reflexion.phrases(e, monde.COUTS):
                poses = [u["gear"] for u in coup["unites"]]
                decisions.append({
                    "manche": m.manche, "energie": coup["energie"], "relances": e["avant"]["relances"], "main": coup["main"],
                    "gears": [g for g in monde.GEARS if g not in poses],
                    "equipe": [[u["nom"], u["x"], u["y"], list(u["tiers"]), u["gear"]] for u in coup["unites"]],
                    "chances": round(e["chances"], 3), "choix": coup["choix"], "hesitations": compares})
        adversaire(depart, 1 - camp)
        reflexion.appliquer(m, camp, etapes)
        m.joueurs[1 - camp] = depart.joueurs[1 - camp]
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
         texte(c["equipe"]), c["chances"], c["choix"], None, texte(c["hesitations"]), None)
        for i, c in enumerate(d["decisions"])])
    return numero
