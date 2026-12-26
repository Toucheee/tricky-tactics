"""Kregg apprend des notes données à ses coups par les testeurs (et par toi).

    python ia/avis.py            tous les fichiers de ia/resultats/mes-matchs, sur 2 cœurs
    python ia/avis.py 6          sur 6 cœurs
    python ia/avis.py lire       lit seulement les notes et dit ce que l'instinct en pense, sans rien apprendre

Le site n'a pas de serveur : les notes n'arrivent que par les fichiers que les testeurs envoient. Range-les dans ce dossier.

1. Chaque note devient une valeur de 0 (poubelle) à 7 (brillant), avec ses décimales : voir « valeur » dans static/remarques.js.
2. On retrouve le plateau juste avant le coup. Au-dessus du milieu, l'élève apprend à jouer ce coup plus souvent ; en dessous, moins
   souvent. Plus la note est loin du milieu, plus elle compte. Une case ou une amélioration proposée à la place est apprise aussi.
3. En même temps, l'élève doit garder ses habitudes partout ailleurs : quelques centaines de notes ne doivent pas lui faire oublier le reste.
4. L'élève joue contre l'instinct du site. Rien n'est mis sur le site : le résultat est dans ia/resultats/avis.

Ses cartes en main ne sont pas dans le fichier. On ne compare donc que des choses qui n'en dépendent pas : les cases où poser la même
unité, les améliorations de la même unité, les unités qui peuvent porter le même Gear. Les relances et « Prêt » ne sont pas appris.
"""

import os
import random
import sys
from pathlib import Path

os.environ.setdefault("VERROU", "tricky-tactics-avis")            # peut tourner à côté d'un entraînement
LIRE = "lire" in sys.argv
sys.argv = sys.argv[:1] + ([a for a in sys.argv[1:] if a.isdigit()] or ["2"])

import numpy as np                                                # noqa: E402
import torch                                                      # noqa: E402

import imiter                                                     # noqa: E402 (en premier : il choisit le moteur)
import examen                                                     # noqa: E402
import monde                                                      # noqa: E402
import revue                                                      # noqa: E402
import tous                                                       # noqa: E402
import vue                                                        # noqa: E402

NIVEAUX = ["poubelle", "blunder", "imprecision", "ok", "correct", "meilleur", "excellent", "brillant"]      # comme dans remarques.js
MILIEU = 3.5
SORTIE = Path(__file__).parent / "resultats" / "avis"
ETAPES, VITESSE, GARDES = 600, 1e-4, (0.3, 1.0)                   # GARDES : à quel point chaque élève reste fidèle à ses habitudes
NOMS_GEARS = {cle: cle.replace("_", " ").title() for cle in tous.GEARS}          # « honey_band_aid » -> « Honey Band Aid »
CARTES = monde.stockage.lire_json("cartes.json", {})


def valeur(remarque):
    """La place sur l'échelle, de 0 à 7. None : pas de note, ou « scolaire » et « tricky », qui sont à part."""
    if remarque.get("note") not in NIVEAUX:
        return None
    return float(remarque.get("valeur", NIVEAUX.index(remarque["note"])))


def lire_coup(texte):
    """« Poser Archer en 4a » -> ("case", "Archer", 3). Les cases et les améliorations comme dans vue.py. None : rien à apprendre."""
    mots = texte.split(" ")
    if mots[0] in ("Poser", "Déplacer") and mots[-2] == "en":
        lettre, chiffre = sorted(mots[-1], reverse=True)          # « 4a » ou « a4 »
        return "case", " ".join(mots[1:-2]), (4 - "abcde".index(lettre)) + 5 * (int(chiffre) - 1)
    if mots[0] == "Améliorer":
        return "tier", " ".join(mots[1:-2]), int(mots[-1][1]) - 1
    if mots[0] == "Mettre":
        gear, nom = texte[7:].split(" sur ")
        return "gear", nom, gear
    return None


def voir(m, deck, unites, en_main):
    """Ce que voit Kregg (camp 1), comme « voir » dans moteur/src/tous.rs. unites : les siennes, vues de son côté."""
    j, l = m.joueurs[1], np.zeros(1, tous.FORMAT)[0]
    cout = lambda nom: monde.COUTS[nom]                           # noqa: E731
    u = np.zeros((12, 8), "u1")
    u[:, 0], u[:, 3] = 255, 255
    energie = j.energie - sum(cout(v["nom"]) * (1 + len(v["tiers"])) for v in unites) + sum(cout(v["nom"]) * (1 + len(v["tiers"])) for v in j.unites)
    for i, nom in enumerate(deck["unites"]):
        v = next((v for v in unites if v["nom"] == nom), None)
        manque = sum(1 << t for t in (1, 2, 3) if t not in deck["tiers"][nom])
        u[i] = [tous.UNITES.index(nom), manque << 3, 0, 255, nom == en_main, 0, 0, cout(nom) <= energie]
        if v:
            u[i, 1] |= sum(1 << t for t in v["tiers"])
            u[i, 2] = tous.GEARS.index(v["gear"]) + 1 if v["gear"] else 0
            u[i, 3], u[i, 5], u[i, 6] = (v["y"] - 4) * 5 + v["x"], v["neuve"], v["offerte"]
    en_face = m.vue_adverse(1)
    for i, v in enumerate(en_face["equipe"]):
        # Vue par Kregg : la case en face, comptée depuis le devant, de sa gauche à lui.
        u[6 + i, :4] = [tous.UNITES.index(v["nom"]), sum(1 << t for t in v["tiers"]), tous.GEARS.index(v["gear"]) + 1 if v["gear"] else 0, (v["y"] - 4) * 5 + 4 - v["x"]]
    c = np.zeros(tous.COMMUN, "f4")
    c[min(m.manche, 5) - 1] = c[5 + max(0, j.coeurs - 1)] = c[8 + max(0, en_face["coeurs"] - 1)] = 1
    c[11], c[12], c[13] = energie / 10, j.relances / 6, en_face["energie"] / 10
    for n, g in enumerate(m.resultats[:5]):
        c[16 + n * 2 + (g != 1)] = 1
    pris = [v["gear"] for v in unites]
    for g, cle in enumerate(deck["gears"]):
        if cle not in pris:
            c[26 + g * 11 + tous.GEARS.index(cle)] = 1
    l["unites"], l["commun"] = u, c
    return l


def lecons():
    """Une leçon par note : (ce qu'il voyait, décisions comparées, décision jouée, valeur, décisions proposées, décisions à éviter)."""
    l, ignorees = [], 0
    for note in examen.mes_matchs():
        lettres = CARTES.get(note["carte"])
        for n, manche in enumerate(note["manches"]):
            notes = {r["coup"]: r for r in manche.get("remarques", []) if r.get("coup") is not None and valeur(r) is not None}
            if not notes or not lettres:
                continue
            m = revue.avant_manche(note, n, monde.STATS, monde.COUTS, lettres, random.Random(n).randrange)
            deck = revue.deck(note["kregg"])
            unites = [{**u, "neuve": False, "offerte": n == 0} for u in m.joueurs[1].unites]
            terrain = [ligne[::-1] for ligne in lettres[3::-1]]                     # sa moitié, vue par lui : le devant d'abord
            for i, texte in enumerate(manche["coups_kregg"]):
                coup, r = lire_coup(texte), notes.get(i)
                u = coup and next((v for v in unites if v["nom"] == coup[1]), None)
                if r and coup and (coup[0] == "case" or u):
                    place, prises = deck["unites"].index(coup[1]), {(v["x"], v["y"]) for v in unites if v is not u}
                    vu = voir(m, deck, unites, None if coup[0] == "gear" or u and coup[0] == "case" else coup[1])
                    vu["carte"] = [("HREJXP".find(x) + 1) for ligne in lettres[::-1] for x in ligne[::-1]]
                    s = r.get("suggestion") or {}
                    if coup[0] == "case":
                        debut = (vue.DEPLACER if u and u["offerte"] else vue.ACHETER) + place * 20
                        choix = [debut + c for c in range(20) if terrain[c // 5][c % 5] in ".P" and (c % 5, c // 5 + 4) not in prises]
                        joue = debut + coup[2]
                        mieux = [debut + lire_coup(f"Poser X en {c['case']}")[2] for c in s.get("cases") or ([s] if s.get("case") else [])]
                        eviter = []
                    elif coup[0] == "tier":
                        debut = vue.AMELIORER + place * 3
                        choix = [debut + t - 1 for t in deck["tiers"][coup[1]] if t not in u["tiers"]]
                        joue, mieux, eviter = debut + coup[2], [debut + t - 1 for t in s.get("prendre") or []], [debut + t - 1 for t in s.get("eviter") or []]
                    else:
                        cle = next(g for g in deck["gears"] if NOMS_GEARS[g] == coup[2])
                        debut = vue.GEAR + 6 * deck["gears"].index(cle)
                        choix = [debut + deck["unites"].index(v["nom"]) for v in unites if not v["gear"]]
                        joue, mieux, eviter = debut + place, [], []
                    if joue in choix and len(choix) > 1:
                        l.append((vu, choix, joue, valeur(r), [x for x in mieux if x in choix], [x for x in eviter if x in choix]))
                    else:
                        ignorees += 1
                elif r:
                    ignorees += 1
                # Puis le coup est joué.
                if coup and coup[0] == "case":
                    x, y = coup[2] % 5, coup[2] // 5 + 4
                    if u:
                        u["x"], u["y"] = x, y
                    else:
                        unites.append({"nom": coup[1], "x": x, "y": y, "tiers": [], "gear": None, "neuve": True, "offerte": False})
                elif u and coup[0] == "tier":
                    u["tiers"] = sorted({*u["tiers"], coup[2] + 1})
                elif u:
                    u["gear"] = next((g for g in deck["gears"] if NOMS_GEARS[g] == coup[2]), None)
                elif texte.startswith("Reprendre "):
                    for v in unites:
                        if v["gear"] and NOMS_GEARS[v["gear"]] == texte[10:]:
                            v["gear"] = None
    return l, ignorees


def envoyer(l):
    """Les leçons sur la carte graphique."""
    def masque(listes):
        t = torch.zeros(len(l), vue.ACTIONS, dtype=torch.bool)
        for i, actions in enumerate(listes):
            t[i, actions] = True
        return t.cuda()
    tout = np.stack([x[0] for x in l])
    d = {c: torch.from_numpy(np.ascontiguousarray(tout[c])).cuda() for c in ("unites", "commun", "carte")}
    return {**d, "permises": masque([x[1] for x in l]), "joue": torch.tensor([x[2] for x in l]).cuda(), "valeur": torch.tensor([x[3] for x in l]).cuda(),
            "mieux": masque([x[4] for x in l]), "eviter": masque([x[5] for x in l])}


def perte_des_avis(reseau, d, i):
    """Petite quand l'élève joue souvent les coups bien notés, et rarement les autres."""
    p = imiter.lire(reseau, d, i).exp()
    joue, force = p.gather(1, d["joue"][i, None])[:, 0].clamp(1e-4, 1 - 1e-4), (d["valeur"][i] - MILIEU) / MILIEU
    perte = torch.where(force > 0, -force * joue.log(), force * (1 - joue).log())
    for cle, bien in (("mieux", True), ("eviter", False)):
        part, dit = (p * d[cle][i]).sum(1).clamp(1e-4, 1 - 1e-4), d[cle][i].any(1)
        perte = perte + dit * -(part if bien else 1 - part).log()
    return perte.mean()


def accord(reseau, d):
    """La part moyenne qu'il donne aux coups bien notés, puis aux coups mal notés."""
    with torch.no_grad():
        p = imiter.lire(reseau, d, torch.arange(len(d["joue"])).cuda()).exp().gather(1, d["joue"][:, None])[:, 0]
    bien = d["valeur"] > MILIEU
    return float(p[bien].mean()), float(p[~bien].mean())


def apprendre_avis(depart, d, habitudes, garde):
    """Un élève part de « depart » et apprend les notes, sans perdre ses habitudes."""
    eleve = tous.Reseau(depart.e, depart.c).to("cuda")
    eleve.load_state_dict(depart.state_dict())
    optimiseur, nombre = torch.optim.Adam(eleve.parameters(), lr=VITESSE, eps=1e-5), len(d["joue"])
    for _ in range(ETAPES):
        i, k = torch.randint(nombre, (min(nombre, 256),), device="cuda"), torch.randint(len(habitudes["action"]), (4096,), device="cuda")
        with torch.no_grad():
            avant = imiter.lire(depart, habitudes, k)
        fidele = (avant.exp() * (avant - imiter.lire(eleve, habitudes, k)).clamp(-50, 50)).sum(1).mean()
        optimiseur.zero_grad(set_to_none=True)
        (perte_des_avis(eleve, d, i) + garde * fidele).backward()
        torch.nn.utils.clip_grad_norm_(eleve.parameters(), 0.5)
        optimiseur.step()
    return eleve


def morceau(l, dedans):
    return envoyer([x for i, x in enumerate(l) if (i % 5 != 0) == dedans])


def main():
    l, ignorees = lecons()
    print(f"{len(l)} notes à apprendre, {ignorees} qui ne s'apprennent pas (relances, prêt, un seul choix possible)", flush=True)
    if len(l) < 20:
        print("Il en faut plus pour apprendre quelque chose.")
        return
    reseau, version, _ = tous.charger("cuda")
    part = [x for x in l if x[3] > MILIEU]
    hasard = np.mean([1 / len(x[1]) for x in part])
    bien, mal = accord(reseau, envoyer(l))
    print(f"instinct v{version} : {bien:.0%} pour les coups bien notés, {mal:.0%} pour les coups mal notés (au hasard : {hasard:.0%})", flush=True)
    if LIRE:
        return
    SORTIE.mkdir(parents=True, exist_ok=True)
    regles = tous.regles()
    regles.astype("<f4").tofile(imiter.DOSSIER / "regles.bin")
    site = np.fromfile(imiter.SITE, "<f4")
    juge = site[len(tous.a_plat(reseau)):]
    habitudes = tous.envoyer(imiter.ses_habitudes(regles, tous.a_plat(reseau)), "cuda")
    actuel = imiter.ecrire(reseau, SORTIE / "actuel.bin", juge)
    for garde in GARDES:
        # D'abord avec une note sur cinq cachée : l'élève devine-t-il des notes qu'il n'a jamais vues ?
        essai = accord(apprendre_avis(reseau, morceau(l, True), habitudes, garde), morceau(l, False))
        avant = accord(reseau, morceau(l, False))
        eleve = apprendre_avis(reseau, envoyer(l), habitudes, garde)
        f = imiter.ecrire(eleve, SORTIE / f"eleve-{garde}.bin", juge)
        appris = accord(eleve, envoyer(l))
        note = imiter.rencontre(f"{f}~", f"{actuel}~", 4000)
        print(f"garde {garde} | notes apprises : bien {bien:.0%} -> {appris[0]:.0%}, mal {mal:.0%} -> {appris[1]:.0%} | notes cachées : bien {avant[0]:.0%} -> {essai[0]:.0%}, mal {avant[1]:.0%} -> {essai[1]:.0%} | {note:.1%} ± 1.6 contre l'instinct actuel", flush=True)


if __name__ == "__main__":
    main()
