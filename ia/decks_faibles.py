"""Cherche de bons decks avec les troupes que Kregg laisse dans l'ombre. Utilisé par nuit_reflexion.py.

À chaque bloc de matchs, 60 decks affrontent des decks de la meta : les meilleurs connus rejouent, d'autres sont des
mélanges de deux bons decks, et les derniers sont neufs. Chaque deck a au moins 3 troupes faibles.
Le résultat est dans resultats/reflexion/decks-faibles.json.
"""

import json
import math
import random
from pathlib import Path

import monde      # noqa: F401  il dit à Python où trouver moteur.py
import moteur

BASE = Path(__file__).resolve().parent.parent
NOMS, GEARS = moteur.NOMS[:24], moteur.GEARS[1:]
DECKS_PAR_BLOC, AU_MOINS = 60, 3
donnees = json.loads((BASE / "static/ia/donnees/decks.json").read_text(encoding="utf-8"))
usages = json.loads((BASE / "donnees/officiel.json").read_text(encoding="utf-8"))["unites"]
# Faible : gagne peu dans les matchs de Kregg, ou presque jamais jouée par les vrais joueurs. La moitié des unités.
note_unite = {n: donnees["unites"][n] / 0.25 + math.log(usages[NOMS[n]][0] + 0.7) for n in range(24)}
FAIBLES = set(sorted(range(24), key=note_unite.get)[:12])


def combos(deck):
    """Ce que valent les duos et les porteurs de Gear d'un deck."""
    unites, gears = deck[:6], deck[6:]
    return (sum(donnees["duos"][a][b] for i, a in enumerate(unites) for b in unites[:i])
            + sum(max(donnees["porteurs"][a][g - 1] for a in unites) for g in gears))


def valide(deck, couts):
    """Le deck, ses deux unités les moins chères devant (7 d'énergie au début), ou None s'il n'est pas permis."""
    unites, gears = deck[:6], deck[6:]
    if len(set(unites)) < 6 or len(set(gears)) < 2 or len(FAIBLES & set(unites)) < AU_MOINS:
        return None
    unites = sorted(unites, key=lambda n: (couts[n], n))
    return (*unites, *sorted(gears)) if couts[unites[0]] + couts[unites[1]] <= 7 else None


def neuf(couts):
    """Le deck avec les meilleurs combos parmi 12 tirés au hasard."""
    essais = []
    while len(essais) < 12:
        faibles = random.sample(sorted(FAIBLES), random.choice((3, 4, 4, 5)))
        autres = random.sample([n for n in range(24) if n not in faibles], 6 - len(faibles))
        deck = valide((*faibles, *autres, *random.sample(range(1, 12), 2)), couts)
        if deck:
            essais.append(deck)
    return max(essais, key=combos)


def melange(a, b, couts):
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
    return neuf(couts)


def moyenne(r):
    """La part de matchs gagnés, ramenée vers 45 % quand il y en a peu : un coup de chance ne suffit pas."""
    return (r[1] + 0.45 * 10) / (r[0] + 10)


class Vivier:
    def __init__(self, fichier, couts):
        self.fichier, self.couts = Path(fichier), couts
        self.decks = {}                    # deck -> [matchs, points]
        if self.fichier.exists():
            self.decks = {tuple(d): r for d, r in json.loads(self.fichier.read_text(encoding="utf-8"))["decks"]}

    def proposer(self, fichier):
        """Écrit les decks du prochain bloc."""
        espoir = lambda d: moyenne(self.decks[d]) + 0.5 / math.sqrt(self.decks[d][0] + 10)
        connus = sorted(self.decks, key=espoir, reverse=True)
        choix = connus[:20]
        bons = sorted(self.decks, key=lambda d: moyenne(self.decks[d]), reverse=True)[:40]
        while len(set(choix)) < DECKS_PAR_BLOC:
            choix.append(melange(*random.sample(bons, 2), self.couts) if len(bons) >= 20 and random.random() < 0.6 else neuf(self.couts))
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
        dire(f"decks de troupes faibles : {len(self.decks)} decks, {matchs} matchs contre la meta, {sum(r[1] for r in self.decks.values()) / matchs:.0%} gagnés")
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
