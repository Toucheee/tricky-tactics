"""Ce que Kregg s'attend à trouver dans un deck qu'il ne connaît pas. Écrit moteur/src/meta.rs.

    python ia/meta.py          puis refabriquer le moteur (voir README)

Deux sources :
- donnees/officiel.json : les unités et les Gears que les vrais joueurs utilisent le plus (graphiques de l'équipe du jeu) ;
- static/ia/donnees/decks.json : les duos et les couples unité + Gear qui gagnent le plus dans les matchs de Kregg (modele.py).
À relancer quand l'un des deux change.
"""

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
import moteur      # noqa: E402

# Même une carte presque jamais jouée reste possible : on compte un peu plus que son vrai usage (en %).
AU_MOINS_UNITE, AU_MOINS_GEAR = 0.7, 1.5


def lire(fichier):
    return json.loads((BASE / fichier).read_text(encoding="utf-8"))


def nombres(liste):
    return "[" + ", ".join(f"{v:.3f}" for v in liste) + "]"


def texte():
    officiel, decks = lire("donnees/officiel.json"), lire("static/ia/donnees/decks.json")
    unites = [officiel["unites"][nom][0] + AU_MOINS_UNITE for nom in moteur.NOMS[:24]]
    gears = [officiel["gears"][nom][0] + AU_MOINS_GEAR for nom in moteur.GEARS[1:]]
    tableau = lambda lignes: "[\n" + "".join(f"    {nombres(l)},\n" for l in lignes) + "]"
    return (f"""//! Fabriqué par ia/meta.py : ne pas modifier à la main. Usages du {officiel['dates']}.

/// À quel point les vrais joueurs utilisent chaque unité, puis chaque Gear.
pub const UNITES: [f32; 24] = {nombres(unites)};
pub const GEARS: [f32; 11] = {nombres(gears)};
/// Ce que vaut chaque duo d'unités, puis chaque Gear avec chaque unité, en plus de ce qu'ils valent seuls.
pub const DUOS: [[f32; 24]; 24] = {tableau(decks['duos'])};
pub const PORTEURS: [[f32; 11]; 24] = {tableau(decks['porteurs'])};
""")


if __name__ == "__main__":
    (BASE / "moteur" / "src" / "meta.rs").write_text(texte(), encoding="utf-8", newline="\n")
    print("moteur/src/meta.rs est à jour")
