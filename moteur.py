"""Le moteur rapide : appelle la version Rust de combat.py (dossier moteur/).

Pour le fabriquer après un changement : double-clic sur moteur/fabriquer.bat
Si la version Rust n'est pas là, « pret » vaut False et on garde combat.py, plus lent.
"""

import ctypes
import os
import sys
from pathlib import Path

import combat

_nom = {"win32": "moteur.dll", "darwin": "libmoteur.dylib"}.get(sys.platform, "libmoteur.so")
# MOTEUR permet d'en essayer une autre version pendant que la première sert à l'entraînement.
FICHIER = Path(os.environ.get("MOTEUR") or Path(__file__).resolve().parent / "moteur" / "target" / "release" / _nom)
_lib = ctypes.CDLL(str(FICHIER)) if FICHIER.exists() else None
pret = _lib is not None

# Mêmes listes, dans le même ordre, que moteur/src/combat.rs.
NOMS = ["Farmer", "Batter", "Bucketeer", "Hunter", "Lobber", "Woodcarver", "Haymaker", "Archer",
        "Dart Thrower", "Slinger", "Herbalist", "Leafblower", "Mossy Elk", "Seedling", "Vagabond",
        "Juggernut", "Beekeeper", "Forest Spirit", "Hexcaster", "Frog Witch", "Root Wizard",
        "Scarecrow", "Assassin", "Garden Gnome", "Skeleton", "Strawman"]
GEARS = [None, "acorn_bomb", "frog_charm", "honey_band_aid", "magical_hourglass", "piranha",
         "shadow_veil", "shell_sprout", "spicy_pepper", "strawman", "sun_dagger", "turtle_charm"]
CHIFFRES = ["vie", "amelioration_vie", "degats", "intervalle_attaque", "portee", "mana_depart",
            "mana_max", "intervalle_deplacement"]
_NUMEROS = {nom: i for i, nom in enumerate(NOMS)}
_NUMEROS_GEARS = {nom: i for i, nom in enumerate(GEARS)}
_fiches = {}                 # les tableaux de chiffres déjà préparés


def fiches(stats):
    """Les chiffres de toutes les unités, à la suite, pour Rust."""
    if id(stats) not in _fiches:
        tous = {**combat.INVOCATIONS, **stats}
        nombres = [float(tous[nom][c] or 0) if nom in tous else 0.0 for nom in NOMS for c in CHIFFRES]
        # On garde « stats » aussi : son numéro ne pourra pas resservir pour un autre dictionnaire.
        _fiches[id(stats)] = (stats, (ctypes.c_double * len(nombres))(*nombres))
    return _fiches[id(stats)][1]


def combattre(stats, equipes, carte=None, cote=1, premier=0):
    """Un combat. Rend le même résultat que combat.Combat(...).jouer(), avec le bilan."""
    nombres = []
    for u in equipes:
        nombres += [_NUMEROS[u["nom"]], u["camp"], u["x"], u["y"],
                    sum(1 << t for t in u.get("tiers") or ()), _NUMEROS_GEARS[u.get("gear")]]
    plateau = "".join(carte or ["....."] * 8).encode()
    bilan = (ctypes.c_int32 * 1000)()
    gagnant = _lib.combattre(fiches(stats), (ctypes.c_int32 * len(nombres))(*nombres), len(equipes),
                             plateau, cote, premier, bilan, 1000)
    unites = [dict(zip(("camp", "pv", "pv_max", "inflige", "recu", "soigne", "eliminations"),
                       bilan[4 + i * 7:11 + i * 7])) for i in range(min(bilan[3], 142))]
    return {"gagnant": None if gagnant < 0 else gagnant, "duree": bilan[1], "evenements": bilan[2],
            "unites": unites}


def regles(stats, couts, carte, deck):
    """Tout ce qui ne change pas pendant un match, en une liste de nombres pour Rust."""
    return (list(fiches(stats)) + [ord(lettre) for ligne in carte for lettre in ligne]
            + [_NUMEROS[nom] for nom in deck["unites"]] + [couts[nom] for nom in deck["unites"]]
            + [_NUMEROS_GEARS[nom] for nom in deck["gears"]])


def rejouer(nombres_regles, ordres, taille):
    """Pour les tests : ce que Rust voit pendant un match dont on donne les décisions et les cartes."""
    sortie = (ctypes.c_float * taille)()
    n = _lib.rejouer((ctypes.c_double * len(nombres_regles))(*nombres_regles), len(nombres_regles),
                     (ctypes.c_int32 * len(ordres))(*ordres), len(ordres), sortie, taille)
    return sortie[:n]


class Ia:
    """Kregg qui réfléchit (moteur/src/recherche.rs). poids : le cerveau, à plat (voir ia/evaluer.py)."""

    def __init__(self, nombres_regles, poids):
        # On garde les tableaux dans self : Rust les a déjà copiés, mais ainsi rien ne peut disparaître.
        self.regles = (ctypes.c_double * len(nombres_regles))(*nombres_regles)
        self.poids = (ctypes.c_float * len(poids)).from_buffer_copy(poids)
        _lib.preparer.restype = _lib.commencer.restype = ctypes.c_void_p
        self.ici = _lib.preparer(self.regles, len(self.regles), self.poids, len(self.poids))
        if not self.ici:
            raise ValueError("cerveau d'une autre version")
        self.sortie = (ctypes.c_int32 * 20000)()

    def nouveau_match(self, carte, decks, camp=1):
        """Une autre carte et d'autres decks. camp : celui de Kregg. Les règles doivent finir par les coûts des 24 unités."""
        nombres = [ord(lettre) for ligne in carte for lettre in ligne] + [camp]
        for deck in decks:
            nombres += [_NUMEROS[nom] for nom in deck["unites"]] + [_NUMEROS_GEARS[g] for g in deck["gears"]]
        _lib.nouveau_match(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(nombres))(*nombres))
        # Les améliorations qu'il n'a pas débloquées. Sans « tiers » dans son deck, il les a toutes.
        lui = decks[camp]
        bloques = [sum([1 << t for t in (1, 2, 3) if t not in lui.get("tiers", {}).get(nom, (1, 2, 3))]) for nom in lui["unites"]]
        _lib.bloquer(ctypes.c_void_p(self.ici), (ctypes.c_int32 * 6)(*bloques))

    def choisir_depart(self, graine):
        """Les places, dans son deck, des deux unités avec lesquelles il préfère commencer (None : aucune paire possible)."""
        n = _lib.choisir_depart(ctypes.c_void_p(self.ici), graine)
        return None if n < 0 else divmod(n, 6)

    def juger(self, nombres, adversaires, essais, juges, graine):
        """Note une manche déjà jouée : voir « juger_manche » dans moteur/src/lib.rs."""
        n = _lib.juger_manche(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(nombres))(*nombres), len(nombres),
                              adversaires, essais, juges, graine, self.sortie, len(self.sortie))
        return self.sortie[:n]

    def comparer(self, situation, joueurs, juges, graine):
        """Plusieurs façons de jouer la même manche : [(chances de gagner le match, écart avec la première, incertitude, combats gagnés)]."""
        nombres = list(situation) + [len(joueurs)] + [n for j in joueurs for n in j]
        n = _lib.comparer_plans(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(nombres))(*nombres), len(nombres),
                                juges, graine, self.sortie, len(self.sortie))
        l = self.sortie[:n]
        return [(l[i] / 1000, l[i + 1] / 1e4, l[i + 2] / 1e4, l[i + 3] / 1000) for i in range(0, n, 4)]

    def juger_coups(self, nombres, adversaires, essais, mains, juges, graine):
        """Note chaque coup d'une manche déjà jouée : voir « juger_coups » dans moteur/src/lib.rs."""
        n = _lib.juger_coups(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(nombres))(*nombres), len(nombres),
                             adversaires, essais, mains, juges, graine, self.sortie, len(self.sortie))
        return self.sortie[:n]

    def analyser(self, situation, mode, combats, adversaires, juges, graine):
        """L'analyse en continu du simulateur, sur une seule copie (voir moteur/src/analyse.rs). Rend ses idées en nombres,
        une fois par nombre de combats demandé."""
        ici = ctypes.c_void_p(self.ici)
        analyse = ctypes.c_void_p(_lib.commencer(ici, (ctypes.c_int32 * len(situation))(*situation), len(situation), mode, 0, 1, graine, graine))
        try:
            for n in combats:
                n = _lib.avancer(ici, analyse, n, adversaires, juges, self.sortie, len(self.sortie))
                yield self.sortie[:n]
        finally:
            _lib.arreter(analyse)

    def regler(self, finalistes=0, malins=0, prevoit=0, logique=0, marge=0, polit=0, fort=0, loin=0, manches=0, pense=0, idees=0, large=0, ensemble=0):
        """Les réglages facultatifs de « reflechir » : voir Reglages dans moteur/src/recherche.rs."""
        _lib.regler(ctypes.c_void_p(self.ici), finalistes, malins, prevoit, logique, marge, polit, fort, loin, manches, pense, idees, large, ensemble)

    def imaginer(self, situation, adversaires, graine):
        """Les équipes que Kregg imagine en face : pour chacune, ses unités (unité, case vue de son côté, arrivée cette manche)."""
        n = _lib.imaginer(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(situation))(*situation), len(situation),
                          adversaires, graine, self.sortie, len(self.sortie))
        l, equipes, i = self.sortie[:n], [], 0
        while i < n:
            fin = i + 6 + 7 * l[i + 5]
            equipes.append([(l[k], l[k + 1], bool(l[k + 4])) for k in range(i + 6, fin, 7)])
            i = fin
        return equipes

    def reflechir(self, situation, adversaires, essais, mains, graine):
        n = _lib.reflechir(ctypes.c_void_p(self.ici), (ctypes.c_int32 * len(situation))(*situation), len(situation),
                           adversaires, essais, mains, graine, self.sortie, len(self.sortie))
        return self.sortie[:n]
