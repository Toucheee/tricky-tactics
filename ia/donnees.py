"""La grande base de données de Kregg : ia/resultats/kregg.db (SQLite), et les statistiques du site.

    python donnees.py                 tout refaire avec la dernière version de tous.py
    python donnees.py --matchs 20000  avec moins de matchs (200 000 sinon)
    python donnees.py stats           seulement les pages du site, sans rejouer

Kregg joue contre lui-même : cartes, decks et Gears tirés au hasard. Le moteur Rust (carnet.rs) note
tout. Ici, on range, on vérifie, puis statistiques.py fabrique les fichiers du site.
"""

import ctypes
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

import monde
import moteur
import tous

DOSSIER = Path(__file__).parent / "resultats"
BASE, TABLEAUX = DOSSIER / "kregg.db", DOSSIER / "kregg.npz"
UNITES, GEARS = moteur.NOMS[:24], moteur.GEARS                       # GEARS[0] = aucun
CARTES = monde.stockage.lire_json("cartes.json", {})
GENRES = ["prêt", "relancer", "poser", "améliorer", "gear", "déplacer", "jeter"]
FILS = int(os.environ.get("FILS", 4))                                   # peu, car l'entraînement passe avant ; FILS=10 quand il est fini

COUP = [("genre", "u1"), ("unite", "u1"), ("quoi", "u1")]
FORMATS = {                                                          # les cinq tableaux de carnet.rs
    "parties": [("partie", "<u4"), ("carte", "u1"), ("gagnant", "u1"), ("manches", "u1"),
                ("camps", [("deck", "u1", 6), ("gears", "u1", 2), ("coeurs", "u1")], 2)],
    "manches": [("partie", "<u4"), ("manche", "u1"), ("premier", "u1"), ("gagnant", "i1"), ("gagnant_autre", "i1"),
                ("duree", "<u4"), ("camps", [("energie", "u1"), ("relances", "u1"), ("coeurs", "u1"), ("chance", "<f4"),
                                              ("essais", "u1"), ("reussis", "u1"), ("ailleurs_unite", "u1"), ("ailleurs_case", "u1")], 2)],
    "poses": [("partie", "<u4"), ("manche", "u1"), ("camp", "u1"), ("unite", "u1"), ("case", "u1"), ("tiers", "u1"),
              ("gear", "u1"), ("neuve", "u1"), ("offerte", "u1"), ("vivante", "u1"), ("eliminations", "u1"),
              ("inflige", "<u2"), ("recu", "<u2"), ("soigne", "<u2"), ("pv", "<u2"), ("pv_max", "<u2"), ("mort_a", "<u2")],
    "coups": [("partie", "<u4"), ("manche", "u1"), ("camp", "u1"), ("ordre", "u1"), *COUP, ("energie", "u1"),
              ("relances", "u1"), ("main", "u1", 3), ("permis", "u1"), ("chance", "<f4"), ("part", "<f4"),
              ("entropie", "<f4"), ("autres", COUP, 3), ("autres_parts", "<f4", 3)],
    "raisons": [("partie", "<u4"), ("manche", "u1"), ("camp", "u1"), ("ordre", "u1"), ("noms", "u1", 12),
                ("envie", "<f4", 16), ("espoir", "<f4", 16)],
}
FORMATS = {nom: np.dtype(f) for nom, f in FORMATS.items()}
moteur._lib.observer.restype = ctypes.c_void_p


def observer(cerveau, matchs, coups=0, raisons=0, graine=1, fils=FILS):
    """Fait jouer des matchs et rend les cinq tableaux, rangés dans l'ordre où tout s'est passé."""
    r, tailles = tous.regles(), (ctypes.c_int64 * 5)()
    bloc = moteur._lib.observer(tous.ptr(r), len(r), tous.ptr(cerveau), len(cerveau), matchs, coups, raisons,
                                ctypes.c_int64(graine), fils, tailles)
    if not bloc:
        raise RuntimeError("cerveau illisible")
    total, debut, t = sum(tailles), 0, {}
    octets = np.ctypeslib.as_array(ctypes.cast(bloc, ctypes.POINTER(ctypes.c_uint8)), (total,))
    for (nom, f), taille in zip(FORMATS.items(), tailles):
        assert taille % f.itemsize == 0, f"{nom} : colonnes différentes entre Rust et Python"
        t[nom] = np.frombuffer(octets[debut:debut + taille].tobytes(), f)
        t[nom] = t[nom][np.argsort(t[nom]["partie"], kind="stable")]
        debut += taille
    del octets
    moteur._lib.oublier(ctypes.c_void_p(bloc), ctypes.c_int64(total))
    return t


# --- La base : une table par chose, des noms lisibles, et des règles que SQLite refuse de voir violées ---

TABLES = """
create table versions (id integer primary key, matchs_entrainement integer not null, source text not null, faite_le text not null);
create table cartes (id integer primary key, nom text not null unique, plateau text not null check (length(plateau) = 40));
create table unites (id integer primary key, nom text not null unique, cout integer not null, role text not null, portee text not null);
create table tags (unite integer not null references unites, tag text not null, amelioration text not null, primary key (unite, tag)) without rowid;
create table gears (id integer primary key, nom text not null unique);
create table genres (id integer primary key, nom text not null unique);
create table parties (id integer primary key, version integer not null references versions, carte integer not null references cartes,
    gagnant integer check (gagnant in (0, 1)), manches integer not null check (manches between 1 and 5));
create table decks (partie integer not null references parties, camp integer not null check (camp in (0, 1)),
    place integer not null check (place between 1 and 6), unite integer not null references unites,
    primary key (partie, camp, place), unique (partie, camp, unite)) without rowid;
create table equipements (partie integer not null references parties, camp integer not null check (camp in (0, 1)),
    gear integer not null references gears, primary key (partie, camp, gear)) without rowid;
create table manches (partie integer not null references parties, manche integer not null check (manche between 1 and 5),
    premier integer not null check (premier in (0, 1)), gagnant integer check (gagnant in (0, 1)),
    gagnant_si_autre_premier integer, duree_ms integer not null check (duree_ms > 0), primary key (partie, manche)) without rowid;
create table joueurs (partie integer not null, manche integer not null, camp integer not null check (camp in (0, 1)),
    coeurs integer not null check (coeurs between 1 and 3), energie_gardee integer not null check (energie_gardee >= 0),
    relances_gardees integer not null check (relances_gardees >= 0), chances real not null check (chances between 0 and 1),
    placements_essayes integer, placements_gagnants integer, mieux_unite integer references unites, mieux_case text,
    primary key (partie, manche, camp), foreign key (partie, manche) references manches) without rowid;
create table poses (partie integer not null, manche integer not null, camp integer not null, unite integer not null references unites,
    case_ text not null, t1 integer not null, t2 integer not null, t3 integer not null, gear integer references gears,
    neuve integer not null, offerte integer not null, vivante integer not null, eliminations integer not null, inflige integer not null,
    recu integer not null, soigne integer not null, pv_fin integer not null, pv_max integer not null check (pv_max > 0),
    mort_ms integer, check (t1 + t2 + t3 <= 2), check (pv_fin <= pv_max), check (vivante = (mort_ms is null)),
    primary key (partie, manche, camp, unite), foreign key (partie, manche, camp) references joueurs) without rowid;
create table coups (id integer primary key, partie integer not null, manche integer not null, camp integer not null, ordre integer not null,
    genre integer not null references genres, unite integer references unites, quoi text, energie integer not null, relances integer not null,
    carte1 integer references unites, carte2 integer references unites, carte3 integer references unites, choix_permis integer not null,
    chances real not null check (chances between 0 and 1), envie real not null check (envie between 0 and 1), hesitation_bits real not null,
    unique (partie, manche, camp, ordre), foreign key (partie, manche, camp) references joueurs);
create table ecartes (coup integer not null references coups, rang integer not null check (rang between 1 and 3), genre integer not null references genres,
    unite integer references unites, quoi text, envie real not null, primary key (coup, rang)) without rowid;
create table raisons (coup integer not null references coups, element text not null, unite integer references unites,
    effet_envie real not null, effet_chances real not null, primary key (coup, element)) without rowid;
create table description (nom text primary key, contenu text not null) without rowid;
"""
INDEX = """
create index poses_unite on poses (unite, case_); create index decks_unite on decks (unite);
create index coups_genre on coups (genre, unite); create index parties_carte on parties (carte);
create view v_poses as select p.partie, p.manche, p.camp, c.nom carte, u.nom unite, u.role, p.case_, p.t1, p.t2, p.t3, g.nom gear, p.neuve,
    p.vivante, p.eliminations, p.inflige, p.recu, p.soigne, p.pv_fin, p.pv_max, p.mort_ms, m.gagnant = p.camp combat_gagne, a.gagnant = p.camp match_gagne
    from poses p join parties a on a.id = p.partie join manches m using (partie, manche) join cartes c on c.id = a.carte
    join unites u on u.id = p.unite left join gears g on g.id = p.gear;
create view v_coups as select k.id, k.partie, k.manche, k.camp, k.ordre, g.nom genre, u.nom unite, k.quoi, k.energie, k.relances,
    a.nom carte1, b.nom carte2, d.nom carte3, k.choix_permis, k.chances, k.envie, k.hesitation_bits
    from coups k join genres g on g.id = k.genre left join unites u on u.id = k.unite left join unites a on a.id = k.carte1
    left join unites b on b.id = k.carte2 left join unites d on d.id = k.carte3;
create view v_raisons as select r.coup, r.element, u.nom unite, r.effet_envie, r.effet_chances from raisons r left join unites u on u.id = r.unite;
create view v_unites as select u.nom unite, u.role, u.cout, count(*) decks, avg(p.gagnant = d.camp) victoires
    from decks d join unites u on u.id = d.unite join parties p on p.id = d.partie where p.gagnant is not null group by u.id;
"""
DESCRIPTION = {
    "parties": "Un match de Kregg contre lui-même. gagnant : 0 ou 1 (le camp), vide = égalité.",
    "decks": "Les 6 unités de chaque camp, tirées au hasard. Les places 1 et 2 sont les unités de départ.",
    "equipements": "Les 2 Gears de chaque camp, tirés au hasard.",
    "manches": "Un combat. premier : le camp qui agit en premier. gagnant_si_autre_premier : le même combat, si l'autre avait agi en premier.",
    "joueurs": "Chaque camp juste avant le combat. chances : ce qu'il pense de ses chances de gagner le match. placements_essayes et placements_gagnants : en déplaçant une seule unité neuve, combien d'autres places gagnaient ce combat.",
    "poses": "Chaque unité de chaque combat. Les cases sont notées du côté de son joueur : a1 = devant à gauche, e4 = au fond à droite. inflige compte aussi les squelettes de la Frog Witch et l'épouvantail du Gear Strawman.",
    "coups": "Chaque décision. envie : la part qu'il donnait à ce choix. hesitation_bits : 0 = sûr de lui, 1 = comme entre 2 choix égaux, 3 = entre 8.",
    "ecartes": "Les trois autres choix qui la tentaient le plus.",
    "raisons": "On cache un élément et on regarde ce qui change : effet_envie (son envie de jouer ce coup) et effet_chances (ses chances estimées). Positif = cet élément la pousse, ou la rassure.",
}
ELEMENTS = [f"mon unité {i}" for i in range(1, 7)] + [f"unité adverse {i}" for i in range(1, 7)] + ["la carte", "le score", "mon énergie", "mes autres cartes"]


def case(n):
    return "abcde"[n % 5] + str(n // 5 + 1)


CASES = [case(n) for n in range(20)] + [None] * 236


def rien(t):
    """Une colonne d'entiers où 255 veut dire « rien »."""
    return [None if v == 255 else v for v in t.tolist()]


def quoi(genres, valeurs):
    """Ce que vise une décision, en clair : une case, une amélioration ou un Gear."""
    return [CASES[v] if g in (2, 5) else f"T{v}" if g == 3 else GEARS[v] if g == 4 else None for g, v in zip(genres.tolist(), valeurs.tolist())]


def remplir_base(t, version, entrainement):
    """Écrit tout dans une base neuve, puis la met à la place de l'ancienne."""
    import etiquettes
    provisoire = BASE.with_suffix(".neuve")
    provisoire.unlink(missing_ok=True)
    base = sqlite3.connect(provisoire)
    base.executescript("pragma journal_mode = off; pragma synchronous = off; pragma foreign_keys = off; pragma cache_size = -200000;" + TABLES)

    def mettre(table, *colonnes):
        base.executemany(f"insert into {table} values ({','.join('?' * len(colonnes))})", zip(*colonnes))
    n = len(t["parties"])
    base.execute("insert into versions values (?,?,?,?)", (version, entrainement, "toutes unités, à l'instinct", time.strftime("%Y-%m-%d %H:%M")))
    base.executemany("insert into cartes values (?,?,?)", [(i, nom, "".join(p)) for i, (nom, p) in enumerate(CARTES.items())])
    fiches = [etiquettes.fiche(nom) for nom in UNITES]
    base.executemany("insert into unites values (?,?,?,?,?)", [(i, nom, f["cout"], f["role"], f["portee"]) for i, (nom, f) in enumerate(zip(UNITES, fiches))])
    base.executemany("insert into tags values (?,?,?)", [(i, tag, ou) for i, f in enumerate(fiches) for tag, ou in f["capacites"].items()])
    base.executemany("insert into gears values (?,?)", list(enumerate(GEARS))[1:])
    base.executemany("insert into genres values (?,?)", list(enumerate(GENRES)))
    base.executemany("insert into description values (?,?)", DESCRIPTION.items())
    p = t["parties"]
    gagnant = [None if g == 0 else g - 1 for g in p["gagnant"].tolist()]
    mettre("parties", p["partie"].tolist(), [version] * n, p["carte"].tolist(), gagnant, p["manches"].tolist())
    for camp in (0, 1):
        c = p["camps"][:, camp]
        for i in range(6):
            mettre("decks", p["partie"].tolist(), [camp] * n, [i + 1] * n, c["deck"][:, i].tolist())
        for i in range(2):
            mettre("equipements", p["partie"].tolist(), [camp] * n, c["gears"][:, i].tolist())
    m = t["manches"]
    signe = lambda g: [None if v < 0 else v for v in g.tolist()]    # noqa: E731
    mettre("manches", m["partie"].tolist(), m["manche"].tolist(), m["premier"].tolist(), signe(m["gagnant"]), signe(m["gagnant_autre"]), m["duree"].tolist())
    for camp in (0, 1):
        c = m["camps"][:, camp]
        essais = [v or None for v in c["essais"].tolist()]
        mettre("joueurs", m["partie"].tolist(), m["manche"].tolist(), [camp] * len(m), c["coeurs"].tolist(), c["energie"].tolist(), c["relances"].tolist(),
               c["chance"].astype(float).round(4).tolist(), essais, [r if e else None for r, e in zip(c["reussis"].tolist(), essais)],
               rien(c["ailleurs_unite"]), [CASES[v] for v in c["ailleurs_case"].tolist()])
    for debut in range(0, len(t["poses"]), 1_000_000):
        q = t["poses"][debut:debut + 1_000_000]
        mettre("poses", q["partie"].tolist(), q["manche"].tolist(), q["camp"].tolist(), q["unite"].tolist(), [CASES[v] for v in q["case"].tolist()],
               (q["tiers"] & 1).tolist(), (q["tiers"] >> 1 & 1).tolist(), (q["tiers"] >> 2 & 1).tolist(), [v or None for v in q["gear"].tolist()],
               q["neuve"].tolist(), q["offerte"].tolist(), q["vivante"].tolist(), q["eliminations"].tolist(), q["inflige"].tolist(), q["recu"].tolist(),
               q["soigne"].tolist(), q["pv"].tolist(), q["pv_max"].tolist(), [None if v else d for v, d in zip(q["vivante"].tolist(), q["mort_a"].tolist())])
    k = t["coups"]
    numeros = np.arange(1, len(k) + 1)
    for debut in range(0, len(k), 500_000):
        q, ids = k[debut:debut + 500_000], numeros[debut:debut + 500_000].tolist()
        mettre("coups", ids, q["partie"].tolist(), q["manche"].tolist(), q["camp"].tolist(), q["ordre"].tolist(), q["genre"].tolist(), rien(q["unite"]),
               quoi(q["genre"], q["quoi"]), q["energie"].tolist(), q["relances"].tolist(), *[rien(q["main"][:, i]) for i in range(3)], q["permis"].tolist(),
               q["chance"].astype(float).round(4).tolist(), q["part"].astype(float).clip(0, 1).round(5).tolist(), q["entropie"].astype(float).round(3).tolist())
        for i in range(3):
            a = q["autres"][:, i]
            lignes = zip(ids, [i + 1] * len(ids), a["genre"].tolist(), rien(a["unite"]), quoi(a["genre"], a["quoi"]), q["autres_parts"][:, i].astype(float).round(5).tolist())
            base.executemany("insert into ecartes values (?,?,?,?,?,?)", [ligne for ligne in lignes if ligne[2] != 255])
    # Les raisons portent sur les premiers matchs : leurs lignes sont donc les premiers coups, dans le même ordre.
    q = t["raisons"]
    memes = k[:len(q)]
    assert all((q[c] == memes[c]).all() for c in ("partie", "manche", "camp", "ordre")), "raisons et coups décalés"
    for e, nom in enumerate(ELEMENTS):
        utiles = np.isfinite(q["envie"][:, e])
        unites = rien(q["noms"][utiles, e]) if e < 12 else [None] * int(utiles.sum())
        mettre("raisons", numeros[:len(q)][utiles].tolist(), [nom] * int(utiles.sum()), unites, q["envie"][utiles, e].astype(float).round(5).tolist(),
               q["espoir"][utiles, e].astype(float).round(5).tolist())
    base.executescript(INDEX)
    base.commit()
    problemes, controles = verifier(base, t)
    base.execute("analyze")
    base.commit()
    base.close()
    if problemes:
        raise RuntimeError("base refusée : " + " ; ".join(problemes))
    os.replace(provisoire, BASE)
    print(f"base : {BASE.stat().st_size / 1e6:.0f} Mo", flush=True)
    return {"controles": controles, **decrire_base()}


def decrire_base():
    """Ce que montre la page « La base » : chaque table, ses colonnes et son nombre de lignes."""
    base = sqlite3.connect(f"file:{BASE.as_posix()}?mode=ro", uri=True)
    textes, tables = dict(base.execute("select * from description")), []
    for (nom,) in base.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite%' order by rowid").fetchall():
        tables.append({"nom": nom, "lignes": base.execute(f"select count(*) from {nom}").fetchone()[0],
                       "colonnes": [c[1] for c in base.execute(f"pragma table_info({nom})")], "aide": textes.get(nom)})
    faite_le = base.execute("select faite_le from versions").fetchone()[0]
    base.close()
    return {"tables": tables, "taille_mo": round(BASE.stat().st_size / 1e6), "faite_le": time.strftime("le %d/%m/%Y à %H h %M", time.strptime(faite_le, "%Y-%m-%d %H:%M"))}


def verifier(base, t, combats=1500):
    """Des contrôles indépendants. Rend les problèmes (aucun = tout est juste) et les contrôles réussis."""
    import combat
    problemes, reussis = [], []

    def controler(nom, bon, detail=""):
        print(f"  {'ok ' if bon else 'NON'} {nom} {detail}", flush=True)
        (reussis if bon else problemes).append((nom[0].upper() + nom[1:] + " " + detail).strip())

    def compter(requete):
        return base.execute(requete).fetchone()[0]
    controler("fichier sain", compter("pragma quick_check") == "ok")
    controler("aucun lien cassé", not base.execute("pragma foreign_key_check").fetchmany(3))
    controler("rien ne manque", all(compter(f"select count(*) from {n}") == len(t[n]) for n in ("parties", "manches", "poses", "coups")))
    controler("nombre de manches", compter("select count(*) from parties p where manches <> (select count(*) from manches m where m.partie = p.id)") == 0)
    controler("gagnant du match = plus de manches gagnées", compter("""select count(*) from parties p join (select partie, sum(gagnant = 0) a, sum(gagnant = 1) b
        from manches group by partie) s on s.partie = p.id where p.gagnant is not (case when a > b then 0 when b > a then 1 end)""") == 0)
    controler("unités posées tirées du deck", compter("select count(*) from poses p left join decks d using (partie, camp, unite) where d.partie is null") == 0)
    controler("Gears posés tirés du deck", compter("select count(*) from poses p left join equipements e using (partie, camp, gear) where p.gear is not null and e.partie is null") == 0)
    controler("une unité par case", compter("select count(*) from (select 1 from poses group by partie, manche, camp, case_ having count(*) > 1)") == 0)
    # Personne n'a dépensé plus que ce qu'il a reçu : 7 par manche, et 1 de plus par manche non gagnée.
    controler("comptes d'énergie", compter("""with recu as (select partie, manche, camp, 7 * manche + (select count(*) from manches n where n.partie = j.partie
            and n.manche < j.manche and n.gagnant is not j.camp) total, energie_gardee from joueurs j),
        paye as (select partie, manche, camp, sum(cout * (1 + t1 + t2 + t3)) cout from poses join unites u on u.id = unite group by partie, manche, camp)
        select count(*) from recu join paye using (partie, manche, camp) where total - energie_gardee <> cout""") == 0)
    p = t["parties"]["gagnant"]
    part, n = (p == 1).sum() / max(1, (p > 0).sum()), (p > 0).sum()
    controler("les deux camps à égalité", abs(part - 0.5) < 4 * 0.5 / n ** 0.5, f"({part * 100:.2f} % pour le camp 0)".replace(".", ","))
    # Des combats rejoués avec combat.py, la référence, à partir de ce qui est écrit dans la base.
    faux, vus = 0, base.execute("select partie, manche, premier, gagnant, duree_ms from manches where partie % 7 = 3 order by partie * 7919 % 100003 limit ?", (combats,)).fetchall()
    for partie, manche, premier, gagnant, duree in vus:
        plateau = compter(f"select plateau from cartes where id = (select carte from parties where id = {partie})")
        lignes = base.execute("""select u.nom, camp, case_, t1, t2, t3, g.nom from poses join unites u on u.id = unite
            left join gears g on g.id = gear where partie = ? and manche = ?""", (partie, manche)).fetchall()
        ordre = {(int(q["camp"]), UNITES[q["unite"]]): i for i, q in enumerate(poses_de(t, partie, manche))}
        lignes.sort(key=lambda x: ordre[x[1], x[0]])
        equipes = []
        for nom, camp, ou, t1, t2, t3, gear in lignes:
            x, y = "abcde".index(ou[0]), int(ou[1]) + 3
            equipes.append({"nom": nom, "camp": camp, "x": 4 - x if camp else x, "y": 7 - y if camp else y, "tiers": [i for i, a in enumerate((t1, t2, t3), 1) if a], "gear": gear})
        c = combat.Combat(monde.STATS, equipes, [plateau[i:i + 5] for i in range(0, 40, 5)], premier=premier, journal=False)
        faux += (c.jouer(), c.t) != (gagnant, duree)
    controler("combats rejoués avec la référence Python", faux == 0, f"({len(vus) - faux} sur {len(vus)} identiques)")
    return problemes, reussis


_places = {}


def poses_de(t, partie, manche):
    """Les unités d'un combat, dans l'ordre où elles ont été posées."""
    if _places.get("de") is not t["poses"]:
        _places.update(de=t["poses"], debuts=np.searchsorted(t["poses"]["partie"], np.arange(len(t["parties"]) + 1)))
    q = t["poses"][_places["debuts"][partie]:_places["debuts"][partie + 1]]
    return q[q["manche"] == manche]


# --- L'évolution : la même mesure, sur des versions réparties tout au long de l'entraînement ---

EVOLUTION = DOSSIER / "evolution.json"                                # ce qui est déjà mesuré n'est pas refait


def matchs_joues(version):
    """Le nombre de matchs d'entraînement d'une version."""
    import torch
    return int(torch.load(tous.DOSSIER / f"version-{version:04d}.pt", map_location="cpu", weights_only=True)["matchs"])


def duel(a, b, matchs=1000):
    """La part de victoires de la version a contre la version b, avec des decks et des cartes au hasard."""
    arene = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
    tous.regles().astype("<f4").tofile(DOSSIER / "regles-toutes.bin")
    r = subprocess.run([str(arene), str(DOSSIER / "regles-toutes.bin"), str(matchs), "7", *[str(tous.DOSSIER / f"version-{v:04d}.bin") + "~" for v in (a, b)]],
                       capture_output=True, text=True, check=True, env={**os.environ, "FILS": str(FILS)})
    return json.loads(r.stdout)["gagnes"]


def relecture(version, matchs=1000, imaginees=16):
    """Combien de défaites Kregg pouvait éviter honnêtement, sans voir l'équipe d'en face.

    D'un côté il joue d'instinct. De l'autre, avant chaque combat, il imagine 16 équipes adverses possibles et
    relit les places de ses unités neuves (moteur/src/relecture.rs). Ses achats restent les mêmes."""
    arene = Path(os.environ.get("ARENE") or moteur.FICHIER.parent / "arene.exe")
    tous.regles().astype("<f4").tofile(DOSSIER / "regles-toutes.bin")
    cerveau = str(tous.DOSSIER / f"version-{version:04d}.bin")
    r = subprocess.run([str(arene), str(DOSSIER / "regles-toutes.bin"), str(matchs), "21", f"{cerveau}%{imaginees}", cerveau],
                       capture_output=True, text=True, check=True, env={**os.environ, "FILS": str(FILS)})
    vu = json.loads(r.stdout)
    perdus, sauves, gagnes, gaches = vu["relus"]
    return {"matchs": matchs, "imaginees": imaginees, "victoires": vu["gagnes"], "perdus": perdus, "sauves": sauves, "gagnes": gagnes, "gaches": gaches}


def niveaux(numeros, duels):
    """Un niveau par version, comme aux échecs : 200 points de plus = environ 76 % de victoires. La première vaut 0."""
    niveau = dict.fromkeys(numeros, 0.0)
    for _ in range(20000):                                            # on ajuste jusqu'à expliquer tous les résultats
        ecarts = dict.fromkeys(numeros, 0.0)
        for (a, b), part in duels.items():
            e = min(0.995, max(0.005, part)) - 1 / (1 + 10 ** ((niveau[b] - niveau[a]) / 400))
            ecarts[a] += e
            ecarts[b] -= e
        for n in numeros:
            niveau[n] += 40 * ecarts[n]
    return {n: round(v - niveau[numeros[0]]) for n, v in niveau.items()}


def evolution(points=24, matchs=3000):
    import statistiques
    cache = json.loads(EVOLUTION.read_text(encoding="utf-8")) if EVOLUTION.exists() else {"versions": {}, "duels": {}}
    toutes = sorted(int(f.stem[8:]) for f in tous.DOSSIER.glob("version-*.bin") if f.with_suffix(".pt").exists())
    # Plus de points au début : c'est là qu'il change le plus vite.
    numeros = sorted({toutes[round((len(toutes) - 1) * (i / (points - 1)) ** 1.5)] for i in range(points)})
    for n in numeros:
        if str(n) not in cache["versions"]:
            t = observer(np.fromfile(tous.DOSSIER / f"version-{n:04d}.bin", "<f4"), matchs, 300, 0, graine=5)
            cache["versions"][str(n)] = {"version": n, "matchs": matchs_joues(n), "sur": matchs, **statistiques.resume_version(t)}
    duels = {}
    for i, a in enumerate(numeros):
        for b in {numeros[i - k] for k in (1, 2, 4, 8) if i >= k}:     # contre ses voisines, et d'autres plus anciennes
            cle = f"{a}-{b}"
            if cle not in cache["duels"]:
                cache["duels"][cle] = duel(a, b)
            duels[a, b] = cache["duels"][cle]
        EVOLUTION.write_text(json.dumps(cache), encoding="utf-8")
    niveau = niveaux(numeros, duels)
    print("niveaux :", niveau, flush=True)
    return [{**cache["versions"][str(n)], "niveau": niveau[n]} for n in numeros]


def principal(arguments):
    import statistiques
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)   # l'entraînement passe avant
    debut, infos = time.time(), DOSSIER / "kregg.json"

    def dire(texte):
        print(f"[{time.time() - debut:4.0f} s] {texte}", flush=True)
    if "stats" not in arguments:
        matchs = int(arguments[arguments.index("--matchs") + 1]) if "--matchs" in arguments else 200_000
        version = max(int(f.stem[8:]) for f in tous.DOSSIER.glob("version-*.bin"))
        dire(f"version {version} : {matchs} matchs")
        t = observer(np.fromfile(tous.DOSSIER / f"version-{version:04d}.bin", "<f4"), matchs, matchs // 10, matchs // 50, graine=11)
        dire("matchs joués")
        lu = {"version": version, "entrainement": matchs_joues(version)}
        lu.update(remplir_base(t, version, lu["entrainement"]))
        np.savez(TABLEAUX, **t)
        infos.write_text(json.dumps(lu, ensure_ascii=False), encoding="utf-8")
        dire("base remplie et vérifiée")
    else:
        z = np.load(TABLEAUX)
        t, lu = {nom: z[nom] for nom in z.files}, json.loads(infos.read_text(encoding="utf-8"))
    if lu.get("relecture", {}).get("version") != lu["version"]:
        lu["relecture"] = {"version": lu["version"], **relecture(lu["version"])}
        infos.write_text(json.dumps(lu, ensure_ascii=False), encoding="utf-8")
        dire("places relues")
    suite = evolution()
    dire("évolution mesurée")
    statistiques.fabriquer(t, lu, suite)
    # Le Kregg qu'on affronte sur le site est celui de la base, avec son juge s'il a été entraîné pour cette version.
    avec_juge, seul = tous.DOSSIER / "cerveau.bin", tous.DOSSIER / f"version-{lu['version']:04d}.bin"
    ce_cerveau = avec_juge if avec_juge.exists() and avec_juge.read_bytes().startswith(seul.read_bytes()) else seul
    shutil.copy(ce_cerveau, Path(__file__).parent.parent / "static" / "ia" / "cerveau.bin")
    dire("fichiers du site écrits")


if __name__ == "__main__":
    principal(sys.argv[1:])
