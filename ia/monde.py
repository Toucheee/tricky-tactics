"""Relie la vue de Lorelei (vue.py) aux données du projet et à numpy, pour l'entraînement sur le PC."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import combat      # noqa: E402
import stockage    # noqa: E402
from match import Match    # noqa: E402
from vue import *   # noqa: E402, F403  (les numéros des décisions, jouer, phrase...)
from vue import ACTIONS, CARTE, DECK, VUE, permises, voir    # noqa: E402

_donnees = stockage.charger()
STATS = {nom: {cle: f[cle] for cle in combat.INVOCATIONS["Skeleton"]}
         for nom, f in _donnees["tricksters"].items()}
COUTS = {nom: f["cout"] for nom, f in _donnees["tricksters"].items()}
PLATEAU = stockage.lire_json("cartes.json", {})[CARTE]


def nouveau_match(hasard):
    return Match(STATS, COUTS, PLATEAU, [DECK, DECK], hasard)


def masque(match, camp):
    return np.array(permises(match, camp), bool)


def observer(match, camp):
    return np.array(voir(match, camp), np.float32)
