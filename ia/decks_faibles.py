"""Essaie toutes les unités avec toutes les autres, pour trouver des synergies oubliées. Utilisé par nuit_reflexion.py.

De temps en temps, 60 decks affrontent des decks de la meta : quelques-uns des meilleurs connus rejouent ou se mélangent,
15 réunissent plusieurs des meilleures synergies trouvées, et les autres essaient ce qu'on a le moins vu.
Chaque deck a au moins une troupe faible. Le résultat est dans resultats/reflexion/decks-faibles.json.
"""

import json
import math
import random
from pathlib import Path

import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur

BASE = Path(__file__).resolve().parent.parent
NOMS, GEARS = moteur.NOMS[:24], moteur.GEARS[1:]
DECKS_PAR_BLOC, AU_MOINS = 60, 1
REJOUES, MELANGES, SYNERGIQUES = 12, 8, 15       # le reste des decks : ce qu'on a le moins vu
donnees = json.loads((BASE / "static/ia/donnees/decks.json").read_text(encoding="utf-8"))
usages = json.loads((BASE / "donnees/officiel.json").read_text(encoding="utf-8"))["unites"]
# Faible : gagne peu dans les matchs de Kregg, ou presque jamais jouée par les vrais joueurs. La moitié des unités.
note_unite = {n: donnees["unites"][n] / 0.25 + math.log(usages[NOMS[n]][0] + 0.7) for n in range(24)}
FAIBLES = set(sorted(range(24), key=note_unite.get)[:12])


def paires(deck):
    """Tout ce qui est essayé ensemble dans un deck : ses 15 duos d'unités, et ses 12 couples unité + Gear."""
    unites, gears = sorted(deck[:6]), deck[6:]
    return [(a, b) for i, a in enumerate(unites) for b in unites[i + 1:]] + [(a, 100 + g) for a in unites for g in gears]


def valide(deck, couts):
    """Le deck, ses deux unités les moins chères devant (7 d'énergie au début), ou None s'il n'est pas permis."""
    unites, gears = deck[:6], deck[6:]
    if len(set(unites)) < 6 or len(set(gears)) < 2 or len(FAIBLES & set(unites)) < AU_MOINS:
        return None
    unites = sorted(unites, key=lambda n: (couts[n], n))
    return (*unites, *sorted(gears)) if couts[unites[0]] + couts[unites[1]] <= 7 else None


def neuf(couts, vues):
    """Parmi 30 decks au hasard, celui qui essaie le plus de choses peu vues. vues : (duo ou couple) -> nombre de matchs."""
    essais = []
    while len(essais) < 30:
        deck = valide((*random.sample(range(24), 6), *random.sample(range(1, 12), 2)), couts)
        if deck:
            essais.append(deck)
    return max(essais, key=lambda d: sum(1 / (1 + vues.get(p, 0)) for p in paires(d)))


def melange(a, b, couts, vues):
    """Des cartes de deux bons decks, avec parfois une carte nouvelle."""
    for _ in range(50):
        unites = random.sample(sorted(set(a[:6]) | set(b[:6])), 6)
        gears = random.sample(sorted(set(a[6:]) | set(b[6:])), 2)
        if random.random() < 0.3:
            unites[random.randrange(6)] = random.randrange(24)
        if random.random() < 0.3:
            gears[random.randrange(2)] = random.randint(1, 11)
        deck = valide((*unites, *gears), couts)
        if deck:
            return deck
    return neuf(couts, vues)


def synergique(liste, couts, vues):
    """Un deck qui réunit plusieurs synergies. liste : des (duo ou couple), les meilleurs."""
    for _ in range(50):
        unites, gears = set(), set()
        for a, b in random.sample(liste, len(liste)):
            u, g = unites | {c for c in (a, b) if c < 100}, gears | {c - 100 for c in (a, b) if c > 100}
            if len(u) <= 6 and len(g) <= 2:
                unites, gears = u, g
        unites |= set(random.sample([n for n in range(24) if n not in unites], 6 - len(unites)))
        gears |= set(random.sample([g for g in range(1, 12) if g not in gears], 2 - len(gears)))
        deck = valide((*unites, *gears), couts)
        if deck:
            return deck
    return neuf(couts, vues)


def moyenne(r):
    """La part de matchs gagnés, ramenée vers 45 % quand il y en a peu : un coup de chance ne suffit pas."""
    return (r[1] + 0.45 * 10) / (r[0] + 10)


class Vivier:
    def __init__(self, fichier, couts):
        self.fichier, self.couts = Path(fichier), couts
        self.decks = {}                    # deck -> [matchs, points]
        if self.fichier.exists():
            self.decks = {tuple(d): r for d, r in json.loads(self.fichier.read_text(encoding="utf-8"))["decks"]}

    def par_paire(self):
        """Pour chaque duo et chaque couple unité + Gear : [matchs, points]."""
        total = {}
        for d, r in self.decks.items():
            for p in paires(d):
                t = total.setdefault(p, [0, 0.0])
                t[0], t[1] = t[0] + r[0], t[1] + r[1]
        return total

    def synergies(self):
        """Ce que chaque duo gagne de plus que ses deux cartes séparément, le plus sûr d'abord : [(note, surplus, part gagnée, matchs, noms, duo)]."""
        seules, tous, points = {}, 0, 0.0
        for d, r in self.decks.items():
            tous, points = tous + r[0], points + r[1]
            for c in (*d[:6], *(100 + g for g in d[6:])):
                s = seules.setdefault(c, [0, 0.0])
                s[0], s[1] = s[0] + r[0], s[1] + r[1]
        nom = lambda c: GEARS[c - 101] if c > 99 else NOMS[c] + ("*" if c in FAIBLES else "")
        part = lambda r: r[1] / r[0]
        liste = []
        for (a, b), r in self.par_paire().items():
            surplus = part(r) - part(seules[a]) - part(seules[b]) + points / tous
            # Ramené vers 0 quand il y a peu de matchs, pour ne pas croire un coup de chance.
            liste.append((surplus * r[0] / (r[0] + 100), surplus, part(r), r[0], f"{nom(a)} + {nom(b)}", (a, b)))
        return sorted(liste, reverse=True)

    def proposer(self, fichier, connus=False):
        """Écrit les decks du prochain bloc. connus : seulement les meilleurs, pour les leçons du juge."""
        espoir = lambda d: moyenne(self.decks[d]) + 0.5 / math.sqrt(self.decks[d][0] + 10)
        choix = sorted(self.decks, key=espoir, reverse=True)[:REJOUES]
        bons = sorted(self.decks, key=lambda d: moyenne(self.decks[d]), reverse=True)[:40]
        vues = {p: r[0] for p, r in self.par_paire().items()}
        synergies = [s[5] for s in self.synergies()[:15] if s[0] > 0] if self.decks else []
        if connus and bons:
            choix = bons
        while len(set(choix)) < DECKS_PAR_BLOC and not (connus and bons):
            if len(bons) >= 20 and len(choix) < REJOUES + MELANGES:
                choix.append(melange(*random.sample(bons, 2), self.couts, vues))
            elif synergies and len(choix) < REJOUES + MELANGES + SYNERGIQUES:
                choix.append(synergique(synergies, self.couts, vues))
            else:
                choix.append(neuf(self.couts, vues))
            for p in paires(choix[-1]):
                vues[p] = vues.get(p, 0) + 2
        Path(fichier).write_bytes(bytes(v for d in dict.fromkeys(choix) for v in d))

    def noter(self, joues, essayes):
        """joues : les decks de chaque match, et le résultat du premier (0, 1 ou 2)."""
        octets, propose = Path(joues).read_bytes(), Path(essayes).read_bytes()
        proposes = {tuple(propose[i:i + 8]) for i in range(0, len(propose), 8)}
        for i in range(0, len(octets) - 16, 17):
            deck = tuple(octets[i:i + 8])
            if deck in proposes:
                r = self.decks.setdefault(deck, [0, 0.0])
                r[0], r[1] = r[0] + 1, r[1] + octets[i + 16] / 2
        provisoire = self.fichier.with_suffix(".tmp")
        provisoire.write_text(json.dumps({"decks": [[d, r] for d, r in self.decks.items()]}), encoding="utf-8")
        provisoire.replace(self.fichier)

    def bilan(self, dire):
        matchs = sum(r[0] for r in self.decks.values())
        if not matchs:
            return
        dire(f"decks essayés : {len(self.decks)} decks, {matchs} matchs contre la meta, {sum(r[1] for r in self.decks.values()) / matchs:.0%} gagnés")
        vues = self.par_paire()
        dire(f"   {len(vues)} duos et couples essayés sur {276 + 264}, le moins vu : {min(r[0] for r in vues.values())} matchs")
        for _, surplus, part, n, noms, _ in self.synergies()[:10]:
            dire(f"   synergie {noms} : {surplus * 100:+.0f} points, {part:.0%} sur {n} matchs")
        for d in sorted(self.decks, key=lambda d: moyenne(self.decks[d]), reverse=True)[:8]:
            n, p = self.decks[d]
            dire(f"   {p / n:.0%} sur {n} matchs | {', '.join(NOMS[u] + ('*' if u in FAIBLES else '') for u in d[:6])} | {', '.join(GEARS[g - 1] for g in d[6:])}")
        par_unite = []
        for u in FAIBLES:
            l = [r for d, r in self.decks.items() if u in d[:6]]
            n = sum(r[0] for r in l)
            if n:
                par_unite.append((sum(r[1] for r in l) / n, n, NOMS[u]))
        dire("   par troupe faible (*) : " + ", ".join(f"{nom} {p:.0%}" for p, n, nom in sorted(par_unite, reverse=True)))
