"""Le moteur de combat : il rejoue une manche de Tricky Tactics.

Ce fichier sert à deux endroits :
- dans le navigateur, pour la page du simulateur (grâce à MicroPython) ;
- sur le PC, pour les tests et plus tard pour entraîner l'IA.
C'est pourquoi il n'utilise presque aucun module et ne lit aucun fichier.

Repères :
- le temps est en millisecondes, 0 = le chrono affiche 30 s ;
- x = colonne (0 à gauche), y = ligne (0 en haut) ;
- camp 0 = toi, en bas ; camp 1 = l'adversaire, en haut.

Les nombres marqués « estimé » ne sont pas encore mesurés en vidéo.
"""

import heapq
import json

COLONNES, LIGNES = 5, 8

# --- Temps mesurés en vidéo -------------------------------------------------
DEBUT = 1500          # les unités commencent à bouger 1,5 s après le début du chrono
CHRONO = 30000        # à 0 s, plus personne n'attaque
RETARD_GO = 1400      # mesuré sur 7 duels : un bonus GO! de 4 s s'arrête 5,4 s après le début du chrono
PERTE_FIN = 50        # après le chrono : 1 PV perdu toutes les 50 ms (20 par seconde)
ATTENTE = 50          # estimé : une unité bloquée réessaie à chaque pas du jeu (0,05 s)

# Temps entre la décision d'attaquer et le coup (ms), mesuré dans le Tactics Hub en se calant sur
# le chrono, puis arrondi au pas de 0,05 s du jeu. Pour un tir, c'est le départ du projectile.
ELAN = {"Farmer": 450, "Batter": 720, "Bucketeer": 600, "Hunter": 1100, "Lobber": 800,
        "Woodcarver": 800, "Haymaker": 750, "Archer": 800, "Dart Thrower": 800, "Slinger": 750,
        "Herbalist": 750, "Leafblower": 500, "Mossy Elk": 950, "Seedling": 600, "Vagabond": 800,
        "Juggernut": 750, "Beekeeper": 400, "Forest Spirit": 450, "Hexcaster": 600,
        "Frog Witch": 550, "Root Wizard": 850, "Scarecrow": 800, "Assassin": 850, "Garden Gnome": 550}
ELAN_ESTIME = 0.6     # estimé pour Skeleton et Strawman : 60 % du temps entre deux attaques
# Le jeu avance par pas de 0,05 s : une attaque dure le temps affiché, arrondi au pas du dessus,
# plus un pas (1,1 s affichée = 1,15 s). Mesuré sur 18 séries de coups.
PAS = 50

# Vitesse des projectiles, en cases par seconde.
# Mesurée en comparant le même tir à 1 case et à 5 ou 6 cases.
VOL = {"Hunter": 15, "Archer": 9, "Forest Spirit": 9, "Leafblower": 9, "Hexcaster": 8,
       "Herbalist": 7, "Frog Witch": 7}
VOL_ESTIME = 9        # estimé pour les autres tireurs
VOL_LOBBER = 1000     # mesuré : le tir en cloche dure 1 s, quelle que soit la distance

JAMAIS = 10 ** 9      # « jusqu'à la fin de la manche »

# --- Effets -----------------------------------------------------------------
POSITIFS = ("vitesse", "vitesse_attaque", "defense", "degats", "invisible", "inarretable")
NEGATIFS = ("etourdi", "enracine", "provoque", "desarme", "sans_soin", "lent", "maudit", "brulure")

BLOQUE_PASSAGE = "HREJX"   # haie, rocher, eau, barils
BLOQUE_VUE = "HR"
PV_TERRAIN = {"H": 10, "R": 25, "J": 8, "X": 8}
# Mesuré : dans le choix du chemin, chaque coup nécessaire pour casser un obstacle compte
# comme 2 cases de marche. Avec 2 coups, l'unité casse si le tour fait 5 cases de plus, pas 4.
CASES_PAR_COUP = 2

# Dans le calcul du chemin, une case occupée coûte un peu plus cher. L'unité tente d'abord le
# chemin direct. Si elle est bloquée : derrière une unité immobile elle fait un détour, derrière
# une unité qui est en train de sauter elle attend. Vu en vidéo (les coûts sont estimés).
GENE = 0.25
GENE_BLOQUEE = 1.5

# Vu en vidéo : au même instant, toutes les unités décident d'après les mêmes positions. Une
# unité qui saute compte donc encore sur sa case de départ pendant ce court moment.
VU_APRES = 50

# Les unités invoquées pendant le combat (la marche est estimée).
INVOCATIONS = {
    "Skeleton": {"vie": 10, "amelioration_vie": 0, "degats": 2, "intervalle_attaque": 1,
                 "portee": 1, "mana_depart": 0, "mana_max": 0, "intervalle_deplacement": 0.7},
    "Strawman": {"vie": 16, "amelioration_vie": 0, "degats": 2, "intervalle_attaque": 1,
                 "portee": 1, "mana_depart": 0, "mana_max": 0, "intervalle_deplacement": 0.7},
}


def arrondi(valeur):
    """Au nombre entier le plus proche, comme dans le jeu (0,75 donne 1)."""
    return int(valeur + 0.5)


def signe(valeur):
    return (valeur > 0) - (valeur < 0)


def ecart(a, b):
    """Écart en colonnes + écart en lignes."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def a_portee(a, b, portee):
    """Portée 1 : les 8 cases autour. Au-delà : écart en colonnes + écart en lignes."""
    if portee == 1:
        return max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1
    return 0 < ecart(a, b) <= portee


def losange(x, y, rayon):
    """Les cases à « rayon » pas ou moins de la case (x, y)."""
    return [(cx, cy) for cx in range(COLONNES) for cy in range(LIGNES)
            if abs(cx - x) + abs(cy - y) <= rayon]


def carre(x, y):
    """Le carré de 3 x 3 autour de la case (x, y)."""
    return [(cx, cy) for cx in range(COLONNES) for cy in range(LIGNES)
            if abs(cx - x) <= 1 and abs(cy - y) <= 1]


def loin_du_centre(case):
    """Plus c'est petit, plus la case est proche du centre du plateau."""
    return (2 * case[0] - COLONNES + 1) ** 2 + (2 * case[1] - LIGNES + 1) ** 2


def distance(a, b, portee):
    """À portée 1 : le nombre de pas pour arriver au contact. Sinon : colonnes + lignes."""
    if portee > 1:
        return ecart(a, b)
    return max(0, abs(a[0] - b[0]) - 1) + max(0, abs(a[1] - b[1]) - 1)


class Unite:
    """Une unité sur le plateau, avec tout ce qui change pendant le combat."""

    def __init__(self, numero, nom, camp, x, y, stats, ameliorations=(), gear=None):
        self.id = numero
        self.nom = nom
        self.camp = camp
        self.x, self.y = x, y
        self.tiers = tuple(ameliorations)
        self.gear = gear
        self.pv_max = stats["vie"] + stats["amelioration_vie"] * len(self.tiers)
        self.degats = stats["degats"]
        self.attaque = stats["intervalle_attaque"] * 1000
        self.marche = stats["intervalle_deplacement"] * 1000
        self.portee = stats["portee"]
        self.mana = stats["mana_depart"]
        self.mana_max = stats["mana_max"]

        # Améliorations qui changent une stat de base.
        if nom == "Batter" and 1 in self.tiers:
            self.degats += 1
        if nom in ("Archer", "Slinger") and 2 in self.tiers:
            self.portee += 3
        if nom == "Lobber" and 1 in self.tiers:
            self.portee = 99
        if nom == "Herbalist" and 1 in self.tiers:
            self.mana_max = 4

        self.pv = self.pv_max
        self.bouclier = 0
        self.effets = []          # liste de [nom, valeur, fin, source]
        self.cible = None
        self.depart = None      # case quittée et heure d'arrivée du dernier saut
        self.arrivee = 0
        self.reste_soin = 0      # décimales de soin pas encore comptées
        self.fin_marche = 0      # moment où elle aura fini de marcher
        self.vu = 0              # moment où les autres la voient sur sa nouvelle case
        self.vise = None        # cible du geste en cours et heure où le coup partira
        self.heure_coup = 0
        self.jeton = 0            # change quand un geste est interrompu
        self.vivant = True
        self.blesse = False       # WOUNDED! ne se déclenche qu'une fois
        self.attaques = 0
        self.patience = 0         # essais passés à attendre qu'une case se libère
        self.cumul = 0            # attaques cumulées (Batter, Slinger, Dart Thrower...)
        self.piranha = True       # la prochaine attaque a le bonus du Piranha
        self.coup_double = False  # Assassin T1
        self.epouvantails = 0
        self.zone = None          # le miel du Beekeeper
        self.inflige = self.recu = self.soigne = self.eliminations = 0

    def a(self, tier):
        return tier in self.tiers

    @property
    def pos(self):
        return (self.x, self.y)

    @property
    def devant(self):
        """Le sens « devant » : vers le haut pour toi, vers le bas pour l'adversaire."""
        return -1 if self.camp == 0 else 1

    @property
    def en_forme(self):
        return self.pv * 2 >= self.pv_max


class Combat:
    def __init__(self, stats, equipes, carte=None, cote=1, premier=0, journal=True):
        """
        stats    : {nom: fiche} (les « tricksters » de donnees/jeu.json)
        equipes  : [{"nom", "camp", "x", "y", "tiers": [1, 3], "gear": "piranha"}, ...]
        carte    : 8 textes de 5 lettres
        cote     : 1 = à égalité, chaque camp préfère SA droite (vu dans le Hub) ; -1 = sa gauche
        premier  : le camp qui joue en premier au même instant (estimé : toi)
        """
        self.stats = stats
        self.cote = cote
        self.premier = premier
        self.t = 0
        self.agenda = []
        self.ordre = 0
        self.journal = [] if journal else None
        self.temps_ecoule = False
        self.unites = []
        self.cases = {}       # (x, y) -> unité
        self.departs = {}     # (x, y) -> moment où quelqu'un a quitté cette case
        self.quittees = {}    # (x, y) -> moment où le saut de départ sera fini
        self.zones = []
        self.trous = {}       # (x, y) -> camp du squelette qui va en sortir
        carte = carte or ["." * COLONNES] * LIGNES
        self.terrain = {(x, y): carte[y][x] for y in range(LIGNES) for x in range(COLONNES)
                        if carte[y][x] != "."}
        self.pv_terrain = {c: PV_TERRAIN[l] for c, l in self.terrain.items() if l in PV_TERRAIN}
        self.vue_libre = not any(l in BLOQUE_VUE for l in self.terrain.values())
        for e in equipes:
            fiche = stats.get(e["nom"]) or INVOCATIONS[e["nom"]]
            self.poser(Unite(len(self.unites), e["nom"], e["camp"], e["x"], e["y"], fiche,
                             e.get("tiers") or (), e.get("gear")))
        self.depart = [self.fiche(u) for u in self.unites]

    # --- Outils ---------------------------------------------------------------

    def poser(self, u):
        self.unites.append(u)
        self.cases[u.pos] = u

    def fiche(self, u):
        return {"id": u.id, "nom": u.nom, "camp": u.camp, "x": u.x, "y": u.y, "pv": u.pv,
                "pv_max": u.pv_max, "mana": u.mana, "mana_max": u.mana_max,
                "tiers": list(u.tiers), "gear": u.gear, "degats": u.degats, "portee": u.portee}

    def noter(self, genre, *details):
        """Ajoute une ligne au journal : c'est lui que la page rejoue en images."""
        if self.journal is not None:
            self.journal.append([self.t, genre] + list(details))

    def prevoir(self, delai, fonction, *arguments):
        """Demande d'appeler « fonction » dans « delai » millisecondes."""
        self.ordre += 1
        heapq.heappush(self.agenda, (self.t + int(delai + 0.5), self.ordre, fonction, arguments))

    def allies(self, u):
        return [a for a in self.unites if a.vivant and a.camp == u.camp]

    def ennemis(self, u, invisibles=False):
        return [e for e in self.unites if e.vivant and e.camp != u.camp
                and (invisibles or not self.a_effet(e, "invisible"))]

    def par_distance(self, u, liste):
        """Du plus proche au plus loin. À égalité : le plus proche du centre du plateau (vu dans
        9 films), puis le plus proche en ligne droite, le plus en avant, le plus à sa droite."""
        def ordre(e):
            x, y = self.vue(e)
            return (distance(u.pos, (x, y), u.portee), loin_du_centre((x, y)),
                    (x - u.x) ** 2 + (y - u.y) ** 2, -u.devant * y, -self.droite(u) * x)
        return sorted(liste, key=ordre)

    def vue(self, e):
        """La case où les autres voient cette unité (celle de départ si elle vient de sauter)."""
        return e.depart if e.vu > self.t else e.pos

    def droite(self, u):
        """Le sens de « à droite » : les deux camps se font face, donc il s'inverse."""
        return self.cote if u.camp == 0 else -self.cote

    # --- Effets ---------------------------------------------------------------

    def a_effet(self, u, nom):
        for e in u.effets:
            if e[0] == nom and e[2] > self.t:
                return True
        return nom == "inarretable" and u.nom == "Haymaker" and u.a(3) and u.en_forme

    def somme(self, u, nom):
        # Pas de sum() : il n'arrondit pas pareil sur le PC et dans le navigateur.
        total = 0
        for e in u.effets:
            if e[0] == nom and e[2] > self.t:
                total += e[1]
        return total

    def fin_effet(self, u, nom):
        return max([e[2] for e in u.effets if e[0] == nom] + [0])

    def ajouter_effet(self, u, nom, valeur, duree, source=None, maximum=None):
        """Donne un bonus ou un malus. duree en ms, ou None jusqu'à la fin de la manche."""
        if not u.vivant or self.temps_ecoule:
            return False
        if nom in ("etourdi", "enracine", "provoque") and self.a_effet(u, "inarretable"):
            return False
        if nom in POSITIFS:
            # Hexcaster T3 : la malédiction bloque les nouveaux bonus.
            if any([e[0] == "maudit" and e[1] == 3 and e[2] > self.t for e in u.effets]):
                return False
            if duree and self.gear(u) == "magical_hourglass":
                duree *= 1.75
        u.effets = [e for e in u.effets if e[2] > self.t]
        if maximum and len([e for e in u.effets if e[0] == nom and e[3] == source]) >= maximum:
            return False
        if duree and self.t < DEBUT:
            duree += RETARD_GO
        fin = self.t + int(duree) if duree else JAMAIS
        u.effets.append([nom, valeur, fin, source])
        self.noter("effet", u.id, nom, fin, valeur)
        if nom in NEGATIFS and u.nom == "Woodcarver" and u.a(3):
            self.ajouter_effet(u, "vitesse", 0.22, None, "colere", 3)
        if nom == "inarretable":
            self.retirer(u, ("etourdi", "enracine", "provoque"))
        if nom == "etourdi":
            u.jeton += 1      # le geste en cours est annulé
            self.prevoir(fin - self.t, self.agir, u, u.jeton)
        return True

    def retirer(self, u, noms):
        etourdi = self.a_effet(u, "etourdi")
        for nom in noms:
            if any([e[0] == nom for e in u.effets]):
                self.noter("fin_effet", u.id, nom)
        u.effets = [e for e in u.effets if e[0] not in noms]
        if etourdi and "etourdi" in noms:
            u.jeton += 1
            self.prevoir(0, self.agir, u, u.jeton)

    def gear(self, u):
        """Le Gear de l'unité, ou None s'il est désarmé."""
        return None if u.gear is None or self.a_effet(u, "desarme") else u.gear

    def isole(self, u):
        return not any([a is not u and max(abs(a.x - u.x), abs(a.y - u.y)) <= 1
                        for a in self.allies(u)])

    def bonus_vitesse(self, u):
        """Ce qui accélère à la fois l'attaque et la marche."""
        bonus = self.somme(u, "vitesse") - self.somme(u, "lent")
        if u.nom == "Haymaker" and u.a(3) and u.en_forme:
            bonus += 0.33
        if u.nom == "Vagabond" and u.a(1) and self.isole(u):
            bonus += 0.25
        if self.gear(u) == "sun_dagger":
            bonus += 1.2
        for zone in self.zones:
            if zone["lenteur"] and zone["camp"] != u.camp and u.pos in zone["cases"]:
                bonus -= zone["lenteur"]
        return bonus

    def temps_attaque(self, u):
        """Temps de base ÷ (1 + bonus)."""
        bonus = self.bonus_vitesse(u) + self.somme(u, "vitesse_attaque")
        if u.nom == "Lobber" and u.a(2):
            bonus -= 0.2
        return u.attaque / max(0.1, 1 + bonus)

    # --- PV, soins, mana --------------------------------------------------------

    def noter_pv(self, u, difference, source=None):
        self.noter("pv", u.id, u.pv, u.pv_max, u.bouclier, difference,
                   source.id if source else -1)

    def blesser(self, u, montant, source=None, direct=False):
        """Retire des PV. direct = la défense ne compte pas (brûlure)."""
        if not u.vivant or self.temps_ecoule:
            return False
        if not direct:
            defense = self.somme(u, "defense")
            montant = arrondi(montant * max(0, 1 - defense))
            # Mossy Elk et Juggernut gagnent 1 mana par coup reçu.
            if u.nom in ("Mossy Elk", "Juggernut"):
                self.gagner_mana(u, 1)
        absorbe = min(u.bouclier, montant)
        u.bouclier -= absorbe
        perte = min(u.pv, montant - absorbe)
        u.pv -= perte
        u.recu += perte + absorbe
        if source:
            source.inflige += perte + absorbe
        self.noter_pv(u, -montant, source)
        if u.pv <= 0:
            self.mourir(u, source)
            return True
        if not u.en_forme and not u.blesse:
            u.blesse = True
            self.wounded(u)
        return False

    def soigner(self, u, montant, source=None):
        if not u.vivant or self.temps_ecoule or self.a_effet(u, "sans_soin"):
            return
        if self.gear(u) == "sun_dagger":
            montant *= 0.4
        # Vu en vidéo : 10 % de 42 PV donnent 4, 4 puis 5. Les décimales s'ajoutent d'un soin à l'autre.
        exact = montant + u.reste_soin
        montant = arrondi(exact)
        u.reste_soin = exact - montant if u.pv + montant < u.pv_max else 0
        gagne = min(montant, u.pv_max - u.pv)
        if montant <= 0:
            return
        u.pv += gagne
        if source:
            source.soigne += gagne
        self.noter_pv(u, montant, source)

    def plus_de_pv_max(self, u, montant):
        u.pv_max += montant
        u.pv += montant
        self.noter_pv(u, montant, u)

    def proteger(self, u, montant):
        if u.vivant:
            u.bouclier += montant
            self.noter_pv(u, 0)

    def gagner_mana(self, u, montant):
        if u.vivant and u.mana_max:
            u.mana = max(0, min(u.mana_max, u.mana + montant))
            self.noter("mana", u.id, u.mana, u.mana_max)

    def mana_progressif(self, u, total, duree):
        """Gagner « total » mana, point par point, en « duree » ms."""
        for i in range(total):
            self.prevoir(duree * (i + 1) / total, self.gagner_mana, u, 1)

    # --- Moments : GO!, WOUNDED!, CRUSH!, REVENGE! -----------------------------------

    def mot(self, u, mot):
        self.noter("mot", u.id, mot)

    def go(self, u):
        """Les capacités du début de combat."""
        if not u.vivant:
            return
        agit = True
        if u.nom == "Bucketeer":
            self.ajouter_effet(u, "defense", 0.75 if u.a(1) else 0.5, 6000 if u.a(2) else 4000)
        elif u.nom == "Archer" and u.a(3):
            self.ajouter_effet(u, "vitesse_attaque", 1.5, 4000)
        elif u.nom == "Garden Gnome":
            if u.a(3):
                self.ajouter_effet(u, "vitesse_attaque", 0.5, 4000)
                self.ajouter_effet(u, "degats", 1, 4000)
            self.chapeau(u)
        elif u.nom == "Haymaker":
            pass                  # voir « roulades » : tous les Haymakers partent ensemble
        elif u.nom == "Scarecrow":
            profondeur = 5 if u.a(2) else 3
            cases = [(u.x + dx, u.y + u.devant * n) for dx in (-1, 0, 1)
                     for n in range(1, profondeur + 1)]
            self.noter("zone", "taunt", self.sur_plateau(cases), 1200)
            for e in self.ennemis(u, True):
                if e.pos in cases:
                    self.ajouter_effet(e, "provoque", 1, 5000 if u.a(1) else 2000, u)
        elif u.nom == "Mossy Elk" and u.a(2):
            self.mana_progressif(u, 16, 6000)
        elif u.nom == "Frog Witch" and u.a(3):
            self.mana_progressif(u, 14, 4000)
        elif u.nom == "Hexcaster" and u.a(2):
            self.mana_progressif(u, u.mana_max - u.mana, 2000)
        elif u.nom == "Beekeeper":
            u.zone = self.creer_miel(u.camp, carre(u.x, u.y), 3 if u.a(1) else 2,
                                     0.35 if u.a(2) else 0, u)
        elif u.nom == "Root Wizard":
            self.racines(u)
        else:
            agit = False

        gear = self.gear(u)
        if gear == "acorn_bomb":
            x, y = u.x, u.y + 3 * u.devant
            cases = self.sur_plateau([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)])
            self.noter("zone", "bombe", cases, 700)
            self.prevoir(500, self.bombe, u, cases)
        elif gear == "frog_charm":
            self.prevoir(1000 if u.nom == "Haymaker" else 0, self.avancer_de_3, u)
        elif gear == "shell_sprout":
            self.proteger(u, 2)
            self.prevoir(1000, self.pousser_bouclier, u, 2)
        elif gear == "turtle_charm":
            self.ajouter_effet(u, "defense", 1, None, "tortue")
        elif not agit:
            return
        self.mot(u, "GO!")

    def wounded(self, u):
        """La première fois que l'unité passe sous la moitié de ses PV."""
        agit = True
        if u.nom == "Bucketeer" and u.a(3):
            proches = self.par_distance(u, [a for a in self.allies(u) if a is not u])
            if proches:
                self.ajouter_effet(proches[0], "defense", 0.75 if u.a(1) else 0.5,
                                   6000 if u.a(2) else 4000)
        elif u.nom == "Farmer" and u.a(2):
            self.ajouter_effet(u, "vitesse", 0.8, 5000)
        elif u.nom == "Woodcarver" and u.a(1):
            self.ajouter_effet(u, "degats", 2, None)
        elif u.nom == "Hunter" and u.a(3):
            self.ajouter_effet(u, "invisible", 1, 2000)
            self.ajouter_effet(u, "degats", 2, 2000)
        elif u.nom == "Vagabond" and u.a(2):
            self.proteger(u, 8)
            self.ajouter_effet(u, "inarretable", 1, 8000)
        else:
            agit = False
        if self.gear(u) == "shadow_veil":
            self.ajouter_effet(u, "invisible", 1, 2000)
            agit = True
        if agit:
            self.mot(u, "WOUNDED!")

    def crush(self, u, case):
        """L'unité vient d'éliminer un ennemi qui était sur « case »."""
        u.eliminations += 1
        agit = True
        if u.nom == "Batter" and u.a(3):
            self.ajouter_effet(u, "degats", 2, 5000)
        elif u.nom == "Dart Thrower" and u.a(2):
            self.ajouter_effet(u, "degats", 1, 8000)
        elif u.nom == "Woodcarver" and u.a(2):
            self.soigner(u, u.pv_max * 0.15, u)
        elif u.nom == "Hunter" and u.a(2):
            self.ajouter_effet(u, "vitesse_attaque", 0.5, 4000, "chasse", 3)
        elif u.nom == "Assassin" and u.a(2):
            self.ajouter_effet(u, "invisible", 1, 2000)
        else:
            agit = False
        gear = self.gear(u)
        if gear == "piranha":
            u.piranha = agit = True
        elif gear == "strawman" and u.epouvantails < 4 and case not in self.cases:
            u.epouvantails += 1
            self.invoquer("Strawman", u.camp, case)
            agit = True
        if agit:
            self.mot(u, "CRUSH!")

    def mourir(self, u, tueur=None):
        u.vivant = False
        u.jeton += 1
        if self.cases.get(u.pos) is u:
            del self.cases[u.pos]
        self.noter("mort", u.id, tueur.id if tueur else -1)
        # Vu en vidéo : celle qui préparait un coup contre lui l'annule et choisit tout de suite
        # quoi faire ensuite, sans attendre la fin de son attaque.
        for e in self.unites:
            if e.vivant and e.vise is u and self.t < e.heure_coup:
                e.vise = None
                if not self.a_effet(e, "etourdi"):
                    e.jeton += 1
                    self.prevoir(PAS, self.agir, e, e.jeton)
        for a in self.allies(u):
            if a.nom == "Dart Thrower" and a.a(3):
                self.ajouter_effet(a, "vitesse", 0.14, None, "allie", 6)
        if tueur and tueur.vivant and tueur.camp != u.camp:
            self.crush(tueur, u.pos)
        if u.nom == "Seedling":
            self.mot(u, "REVENGE!")
            # Vu en vidéo : l'explosion part 0,3 s après. Si c'était la dernière unité de son
            # camp, la manche est déjà finie et rien n'explose.
            self.prevoir(300, self.exploser, u)
        elif u.nom == "Scarecrow" and u.a(3) and tueur and tueur.vivant:
            self.mot(u, "REVENGE!")
            self.ajouter_effet(tueur, "etourdi", 1, 1000)
            self.blesser(tueur, 13, u)

    def exploser(self, u):
        """Seedling : un losange de 2 cases, ou 3 avec T2 (vus en vidéo)."""
        cases = losange(u.x, u.y, 3 if u.a(2) else 2)
        self.noter("zone", "explosion", cases, 700)
        for e in self.ennemis(u, True):
            if e.pos in cases:
                self.ajouter_effet(e, "etourdi", 1, 1500)
                if u.a(3):
                    self.ajouter_effet(e, "enracine", 1, 6000)
                self.blesser(e, 15 if u.a(1) else 10, u)

    # --- Détail des capacités GO! ------------------------------------------------

    def sur_plateau(self, cases):
        return [c for c in cases if 0 <= c[0] < COLONNES and 0 <= c[1] < LIGNES]

    def chapeau(self, u):
        """Garden Gnome : le chapeau file tout droit jusqu'au premier ennemi."""
        y = u.y + u.devant
        while 0 <= y < LIGNES:
            if self.terrain.get((u.x, y), ".") in BLOQUE_VUE:
                break
            e = self.cases.get((u.x, y))
            if e and e.camp != u.camp:
                duree = abs(y - u.y) * 1000 / 8
                self.noter("tir", u.id, u.x, u.y, e.x, e.y, int(duree), "chapeau")
                self.prevoir(duree, self.chapeau_touche, u, e)
                return
            y += u.devant
        self.noter("tir", u.id, u.x, u.y, u.x, y, int(abs(y - u.y) * 125), "chapeau")

    def chapeau_touche(self, u, e):
        if u.a(2):
            self.ajouter_effet(e, "etourdi", 1, 2500)
        self.blesser(e, 20 if u.a(1) else 12, u)

    def deplacer_vers(self, u, case, genre, duree):
        del self.cases[u.pos]
        u.depart = u.pos
        self.departs[u.pos] = self.t
        u.arrivee = self.t + int(duree)
        u.vu = self.t + VU_APRES if genre == "saut" else 0
        self.quittees[u.pos] = self.t + int(duree)
        u.x, u.y = case
        self.cases[case] = u
        self.noter(genre, u.id, u.x, u.y, int(duree))

    # Le Haymaker, mesuré dans le Hub : il roule 3 cases en 0,9 s et traverse tout, même un
    # rocher. Chaque ennemi traversé prend 5 dégâts au moment du passage. S'il y a quelqu'un
    # (ou un obstacle) sur la case d'arrivée, il prend sa place et le pousse d'une case.

    def roulades(self):
        """Fait rouler tous les Haymakers en même temps."""
        rouleurs = [u for u in self.dans_l_ordre() if u.nom == "Haymaker"]
        for u in rouleurs:
            for e in self.unites:
                devant = (e.y - u.y) * u.devant
                if not e.vivant or e.camp == u.camp or e.x != u.x or devant < 1:
                    continue
                if e in rouleurs:
                    devant = devant / 2       # ils se croisent à mi-chemin
                if devant <= 3:
                    self.prevoir(300 * devant - 50, self.renverser, u, e)
        for u in rouleurs:
            chemin = [(u.x, u.y)] + self.sur_plateau([(u.x, u.y + n * u.devant) for n in (1, 2, 3)])
            while self.terrain.get(chemin[-1], ".") == "E":
                chemin.pop()                  # estimé : il s'arrête avant l'eau
            del self.cases[u.pos]
            u.x, u.y = chemin[-1]
            duree = 300 * (len(chemin) - 1)
            self.noter("roule", u.id, u.x, u.y, duree)
            self.prevoir(duree, self.arriver, u, chemin)

    def renverser(self, u, e):
        if not u.vivant or not e.vivant:
            return
        self.blesser(e, 5, u)
        if u.a(1):
            self.ajouter_effet(u, "degats", 1, None)
        if u.a(2):
            self.plus_de_pv_max(u, 8)

    def arriver(self, u, chemin):
        """Fin de la roulade : prend la case, et pousse ce qui s'y trouve."""
        if not u.vivant:
            return
        while True:
            case = chemin.pop()
            occupant = self.cases.get(case)
            obstacle = self.terrain.get(case, ".") in BLOQUE_PASSAGE
            if not occupant and not obstacle:
                break
            libre = self.case_de_poussee(u, case)
            if libre and occupant:
                self.deplacer_vers(occupant, libre, "recule", 300)
                break
            if libre:
                self.terrain[libre] = self.terrain.pop(case)
                self.pv_terrain[libre] = self.pv_terrain.pop(case)
                self.noter("obstacle", case[0], case[1], libre[0], libre[1])
                break
            if not chemin:
                break                         # aucune place nulle part : cas presque impossible
        if case != u.pos:
            u.x, u.y = case
            self.noter("recule", u.id, u.x, u.y, 200)
        self.cases[case] = u

    def case_de_poussee(self, u, case):
        """La première case libre : devant, devant à droite, devant à gauche, à droite, à gauche."""
        d, x, y = self.droite(u), case[0], case[1]
        for c in self.sur_plateau([(x, y + u.devant), (x + d, y + u.devant), (x - d, y + u.devant),
                                   (x + d, y), (x - d, y)]):
            if c not in self.cases and self.terrain.get(c, ".") not in BLOQUE_PASSAGE:
                return c
        return None

    def avancer_de_3(self, u):
        """Frog Charm : saute 3 cases devant (ou moins si la case est prise)."""
        if not u.vivant:
            return
        for n in (3, 2, 1):
            c = (u.x, u.y + n * u.devant)
            if (0 <= c[1] < LIGNES and c not in self.cases
                    and self.terrain.get(c, ".") not in BLOQUE_PASSAGE):
                self.deplacer_vers(u, c, "saut", 500)
                return

    def bombe(self, u, cases):
        touches = [e for e in self.ennemis(u, True) if e.pos in cases]
        for e in touches:
            self.blesser(e, 6, u)
        self.abimer_zone(cases, 6, u)
        if touches:
            self.mana_progressif(u, 2 * len(touches), 3000)

    def pousser_bouclier(self, u, donnes):
        """Shell Sprout : +1 par seconde tant qu'il reste du bouclier (28 au maximum)."""
        if u.vivant and u.bouclier > 0 and donnes < 28 and self.gear(u) == "shell_sprout":
            self.proteger(u, 1)
            self.prevoir(1000, self.pousser_bouclier, u, donnes + 1)

    def racines(self, u):
        duree = 5000 if u.a(1) else 3000
        case = (u.x, u.y + 4 * u.devant)
        self.noter("zone", "racines", self.sur_plateau([case]), 1200)
        e = self.cases.get(case)
        if e and e.camp != u.camp:
            self.ajouter_effet(e, "enracine", 1, duree)
            if u.a(2):
                self.ajouter_effet(e, "desarme", 1, 10000)
            self.blesser(e, 6, u)
        if u.a(3):
            for x in (u.x - 1, u.x + 1):
                voisin = self.cases.get((x, u.y))
                if voisin and voisin.camp == u.camp:
                    self.ajouter_effet(voisin, "enracine", 1, 5000)
                    self.proteger(voisin, 10)

    # --- Miel ------------------------------------------------------------------

    def creer_miel(self, camp, cases, soin, lenteur, source=None):
        zone = {"camp": camp, "cases": cases, "soin": soin, "lenteur": lenteur,
                "fin": self.t + 6000 + (RETARD_GO if self.t < DEBUT else 0), "source": source}
        self.zones.append(zone)
        self.noter("miel", len(self.zones) - 1, [list(c) for c in cases], zone["fin"])
        self.prevoir(1000 + (RETARD_GO if self.t < DEBUT else 0), self.soin_miel, zone)
        return zone

    def soin_miel(self, zone):
        if self.t > zone["fin"]:
            return
        for u in list(self.unites):
            if u.vivant and u.pos in zone["cases"] and zone["camp"] in (None, u.camp):
                self.soigner(u, zone["soin"], zone["source"])
        self.prevoir(1000, self.soin_miel, zone)

    # --- Terrain ----------------------------------------------------------------

    def abimer(self, case, montant, source=None):
        """Attaque une haie, un rocher ou un baril."""
        if case not in self.pv_terrain:
            return
        self.pv_terrain[case] -= montant
        self.noter("terrain", case[0], case[1], max(0, self.pv_terrain[case]), montant)
        if self.pv_terrain[case] > 0:
            return
        del self.pv_terrain[case]
        lettre = self.terrain.pop(case)
        self.vue_libre = not any([l in BLOQUE_VUE for l in self.terrain.values()])
        if lettre in "JX":
            self.prevoir(1000, self.baril, case, lettre)

    def abimer_zone(self, cases, montant, source=None):
        for case in cases:
            self.abimer(case, montant, source)

    def baril(self, case, lettre):
        cases = carre(*case)
        if lettre == "J":
            self.creer_miel(None, cases, 2, 0)
            return
        self.noter("zone", "explosion", cases, 700)
        for u in list(self.unites):
            if u.vivant and u.pos in cases:
                self.ajouter_effet(u, "etourdi", 1, 2000)
                self.blesser(u, 10)
        self.abimer_zone(cases, 10)

    def voit(self, a, b):
        """Vrai si aucune haie ni aucun rocher n'est entre les cases a et b.
        Un tir qui frôle seulement le coin d'une haie passe (vu en vidéo avec le Slinger)."""
        if self.vue_libre:
            return True
        n = 8 * max(abs(a[0] - b[0]), abs(a[1] - b[1]))
        for i in range(1, n):
            x = a[0] + (b[0] - a[0]) * i / n
            y = a[1] + (b[1] - a[1]) * i / n
            cx, cy = arrondi(x), arrondi(y)
            if (cx, cy) != a and (cx, cy) != b and abs(x - cx) < 0.40 and abs(y - cy) < 0.40:
                if self.terrain.get((cx, cy), ".") in BLOQUE_VUE:
                    return False
        return True

    # --- Cible et déplacement ---------------------------------------------------------

    def peut_toucher(self, u, depuis, e):
        if self.touche_case(u, depuis, self.vue(e)):
            return True
        # Vu en vidéo : pendant qu'elle saute, une unité reste visable sur sa case de départ
        # par celle qui la visait déjà.
        return e is u.cible and e.arrivee > self.t and self.touche_case(u, depuis, e.depart)

    def touche_case(self, u, depuis, case):
        if not a_portee(depuis, case, u.portee):
            return False
        # Les flèches du Hunter traversent tout, le Lobber tire par-dessus.
        return u.portee == 1 or u.nom in ("Hunter", "Lobber") or self.voit(depuis, case)

    def choisir_cible(self, u):
        """L'ennemi à attaquer maintenant, ou None s'il faut avancer."""
        for e in u.effets:
            if e[0] == "provoque" and e[2] > self.t and e[3].vivant:
                return e[3] if self.peut_toucher(u, u.pos, e[3]) else None
        a_portee_maintenant = [e for e in self.ennemis(u) if self.peut_toucher(u, u.pos, e)]
        if not a_portee_maintenant:
            return None
        if u.nom == "Lobber":     # toujours le plus éloigné
            loin = max([ecart(u.pos, e.pos) for e in a_portee_maintenant])
            return self.par_distance(u, [e for e in a_portee_maintenant
                                         if ecart(u.pos, e.pos) == loin])[0]
        if u.cible in a_portee_maintenant:
            return u.cible        # une unité garde sa cible
        return self.par_distance(u, a_portee_maintenant)[0]

    def cout(self, case, degats):
        """Le prix d'une case dans le calcul du chemin : plus cher si un obstacle est à casser."""
        if case not in self.pv_terrain:
            return 1
        coups = (self.pv_terrain[case] + degats - 1) // degats      # arrondi au-dessus
        return 1 + CASES_PAR_COUP * coups

    def gene(self, u, case):
        """Ce que coûte en plus une case occupée, ou que quelqu'un vient juste de quitter."""
        autre = self.cases.get(case)
        if not autre:
            if self.quittees.get(case, 0) <= self.t:
                return 0
            immobile = self.t - self.departs[case] < PAS      # il part au même instant
        else:
            immobile = autre.fin_marche <= self.t
        return GENE_BLOQUEE if immobile and u.patience else GENE

    def distances(self, arrivees, u, degats):
        """Le coût du meilleur chemin jusqu'à l'arrivée la plus proche, pour chaque case.

        Une case occupée coûte un peu plus cher. L'eau, elle, barre toujours la route.
        """
        couts = {}
        file = [(0, c) for c in arrivees]
        heapq.heapify(file)
        while file:
            total, case = heapq.heappop(file)      # toujours la case la moins chère d'abord
            if case in couts:
                continue
            couts[case] = total
            if case == u.pos:
                break                              # inutile de chercher plus loin
            x, y = case
            total += self.cout(case, degats)
            total += self.gene(u, case)
            for c in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
                if (c not in couts and 0 <= c[0] < COLONNES and 0 <= c[1] < LIGNES
                        and self.terrain.get(c, ".") != "E"):
                    heapq.heappush(file, (total, c))
        return couts

    def prochain_pas(self, u):
        """La case voisine à rejoindre (ou l'obstacle à casser) pour s'approcher, ou None.

        La case renvoyée peut être occupée : l'unité attend alors qu'elle se libère.
        """
        buts = self.par_distance(u, self.ennemis(u))
        for e in u.effets:
            if e[0] == "provoque" and e[2] > self.t and e[3].vivant:
                buts = [e[3]]
        degats = max(1, arrondi(self.puissance(u)))
        for but in buts:
            bx, by = self.vue(but)
            # On marche vers le contact, même avec une longue portée : l'unité s'arrête
            # en route dès qu'elle peut tirer. C'est ce qui colle le mieux aux vidéos.
            arrivees = [c for c in carre(bx, by)
                        if c != (bx, by) and self.terrain.get(c, ".") != "E"]
            couts = self.distances(arrivees, u, degats)
            if u.pos not in couts:
                continue                      # derrière l'eau : on essaie l'ennemi suivant
            dx, dy = bx - u.x, by - u.y
            # Règle vue en vidéo : on avance d'abord en ligne droite, puis en escalier.
            cote_dabord = abs(dx) >= abs(dy) - 1
            choix = []
            for sx, sy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                c = (u.x + sx, u.y + sy)
                if c not in couts:
                    continue
                total = couts[c] + self.cout(c, degats) + self.gene(u, c)
                # Personne ne peut entrer dans une case tant que le saut d'avant n'est pas fini.
                if total == couts[u.pos] and self.quittees.get(c, 0) <= self.t:
                    bon_axe = (sx != 0) == cote_dabord
                    bon_sens = sx == signe(dx) if sx else sy == signe(dy)
                    # À coût égal, elle contourne plutôt que de casser (vu dans le Hub).
                    choix.append((c in self.pv_terrain, not bon_axe, not bon_sens,
                                  sx != self.droite(u), c))
            return min(choix)[-1] if choix else None
        return None

    # --- Le tour d'une unité ------------------------------------------------------------

    def agir(self, u, jeton):
        """Appelé chaque fois que l'unité a fini son geste précédent."""
        if not u.vivant or jeton != u.jeton or self.temps_ecoule:
            return
        if self.a_effet(u, "etourdi"):
            self.prevoir(self.fin_effet(u, "etourdi") - self.t, self.agir, u, jeton)
            return
        if u.mana_max and u.mana >= u.mana_max:
            duree = self.special(u)
            if duree:
                self.prevoir(duree, self.agir, u, jeton)
                return
        cible = self.choisir_cible(u)
        if cible:
            u.cible = cible
            self.commencer_attaque(u, cible)
            return
        u.cible = None
        case = None if self.a_effet(u, "enracine") else self.prochain_pas(u)
        if case in self.pv_terrain and case in self.terrain:
            self.commencer_attaque(u, None, case)     # un obstacle barre la route
        elif case is None or case in self.cases:
            u.patience += 1
            self.prevoir(ATTENTE, self.agir, u, jeton)
        else:
            u.patience = 0
            duree = u.marche / max(0.1, 1 + self.bonus_vitesse(u))
            self.deplacer_vers(u, case, "saut", min(350, duree * 0.6))
            u.fin_marche = self.t + duree
            self.prevoir(duree, self.agir, u, jeton)
            return

    def commencer_attaque(self, u, cible, case=None):
        duree = self.temps_attaque(u)
        elan = ELAN.get(u.nom, u.attaque * ELAN_ESTIME) * duree / u.attaque
        duree = (int((duree - 0.01) / PAS) + 2) * PAS
        x, y = case or cible.pos
        self.noter("attaque", u.id, x, y, int(elan), int(duree))
        u.vise = cible
        u.heure_coup = self.t + int(elan)
        self.prevoir(elan, self.frapper, u, cible, case, u.jeton)
        self.prevoir(duree, self.agir, u, u.jeton)

    def puissance(self, u):
        """Les dégâts d'une attaque normale, avant les bonus liés à la cible."""
        degats = u.degats + self.somme(u, "degats")
        if u.nom == "Vagabond" and self.isole(u):
            degats *= 2
        if self.gear(u) == "spicy_pepper":
            degats *= 1 + (u.pv_max - u.pv) / u.pv_max      # estimé
        return degats

    def bonus_contre(self, u, e, degats):
        """Les bonus qui dépendent de l'ennemi visé."""
        if u.nom == "Archer" and max(abs(u.x - e.x), abs(u.y - e.y)) > 1:
            degats += 3 if u.a(1) else 2
        if u.nom == "Slinger" and u.a(3) and (e.bouclier or self.somme(e, "defense") > 0):
            degats *= 3
        if u.nom == "Lobber" and u.a(3) and self.a_effet(e, "etourdi"):
            degats *= 3
        if u.nom == "Vagabond" and u.a(3) and e.gear:
            degats += 2
        return degats

    def frapper(self, u, cible, case, jeton):
        """Le coup part. Pour un tir, il touche un peu plus tard."""
        if not u.vivant or jeton != u.jeton or self.temps_ecoule:
            return
        if cible and not cible.vivant:
            return
        u.attaques += 1
        degats = self.puissance(u)
        if self.gear(u) == "piranha" and u.piranha:
            degats += 5
            u.piranha = False
        if u.nom == "Dart Thrower" and u.attaques % (2 if u.a(1) else 3) == 0:
            degats *= 3
        if u.coup_double:
            degats *= 3
            u.coup_double = False

        if case:
            self.abimer(case, arrondi(degats), u)
        elif u.nom == "Hunter":
            self.fleche(u, cible, degats)
        elif u.nom == "Woodcarver":
            for e in self.ennemis(u, True):
                if max(abs(e.x - u.x), abs(e.y - u.y)) == 1:
                    self.blesser(e, degats, u)
            # Vu dans le match filmé : son attaque abîme aussi les haies et les rochers autour.
            self.abimer_zone(carre(u.x, u.y), arrondi(degats), u)
        elif u.nom == "Lobber":
            for n in range(2 if u.a(2) else 1):
                self.noter("tir", u.id, u.x, u.y, cible.x, cible.y, VOL_LOBBER + n * 120, "cloche")
                self.prevoir(VOL_LOBBER + n * 120, self.toucher, u, cible, degats)
        elif u.portee > 1:
            distance = ((u.x - cible.x) ** 2 + (u.y - cible.y) ** 2) ** 0.5
            duree = distance * 1000 / VOL.get(u.nom, VOL_ESTIME)
            self.noter("tir", u.id, u.x, u.y, cible.x, cible.y, int(duree), "tir")
            self.prevoir(duree, self.toucher, u, cible, degats)
        else:
            self.toucher(u, cible, degats)
        self.apres_attaque(u, cible)

    def toucher(self, u, e, degats):
        if e.vivant:
            if u.nom == "Assassin" and u.a(3) and e.mana_max:
                vole = min(2, e.mana)
                self.gagner_mana(e, -vole)
                self.gagner_mana(u, vole)
            self.blesser(e, self.bonus_contre(u, e, degats), u)

    def fleche(self, u, cible, degats):
        """Hunter : la flèche continue jusqu'au bord et touche tout sur sa ligne."""
        dx, dy = cible.x - u.x, cible.y - u.y
        longueur = (dx * dx + dy * dy) ** 0.5
        dx, dy = dx / longueur, dy / longueur
        touches = []
        for e in self.ennemis(u, True):
            avance = (e.x - u.x) * dx + (e.y - u.y) * dy
            de_cote = abs((e.x - u.x) * dy - (e.y - u.y) * dx)
            if avance > 0 and de_cote <= 0.5:
                touches.append((avance, e.id))
        touches.sort()
        for rang, (avance, numero) in enumerate(touches):
            bonus = 2 * rang if u.a(1) else 0
            self.prevoir(avance * 1000 / VOL["Hunter"], self.toucher, u, self.unites[numero],
                         degats + bonus)
        self.noter("tir", u.id, u.x, u.y, u.x + dx * 9, u.y + dy * 9, int(9000 / VOL["Hunter"]), "fleche")

    def apres_attaque(self, u, cible):
        """Ce que rapporte chaque attaque : mana, bonus cumulés, soins."""
        self.gagner_mana(u, 1)
        if u.nom == "Batter":
            self.ajouter_effet(u, "vitesse", 0.14, None, "cumul", None if u.a(2) else 12)
        elif u.nom == "Slinger":
            self.ajouter_effet(u, "vitesse", 0.10 if u.a(1) else 0.07, None, "cumul")
        elif u.nom == "Farmer" and u.attaques % 4 == 0:
            if u.a(3):
                self.plus_de_pv_max(u, 2)
            self.soigner(u, u.pv_max * (0.16 if u.a(1) else 0.10), u)
        elif u.nom == "Beekeeper" and u.a(3) and u.zone and u.zone["fin"] > self.t:
            u.zone["fin"] += 1000
            self.noter("miel", self.zones.index(u.zone), [list(c) for c in u.zone["cases"]],
                       u.zone["fin"])
        gear = self.gear(u)
        if gear == "honey_band_aid":
            self.soigner(u, u.pv_max * 0.03, u)
        elif gear == "turtle_charm":
            for e in u.effets:
                if e[3] == "tortue":
                    e[1] = max(0, e[1] - 0.35)
                    self.noter("effet", u.id, "defense", e[2] if e[1] else self.t, e[1])

    # --- SPECIAL! ---------------------------------------------------------------------

    def special(self, u):
        """Lance le SPECIAL!. Renvoie sa durée, ou None s'il ne peut pas partir."""
        duree = self.temps_attaque(u)       # vu avec l'Herbalist : il prend le temps d'une attaque
        ennemis = self.par_distance(u, self.ennemis(u))
        if u.nom == "Herbalist":
            blesse = min(self.allies(u), key=lambda a: (a.pv / a.pv_max, ecart(u.pos, a.pos)))
            # Vu en vidéo : le même élan qu'une attaque, puis la potion vole.
            self.prevoir(ELAN[u.nom] * duree / u.attaque, self.lancer_potion, u, blesse, u.jeton)
        elif u.nom == "Leafblower":
            visees = [e for e in ennemis if a_portee(u.pos, e.pos, u.portee)][:4 if u.a(2) else 2]
            if not visees:
                return None
            for e in visees:
                self.noter("tir", u.id, u.x, u.y, e.x, e.y, 400, "feuille")
                self.prevoir(400, self.feuille, u, e)
        elif u.nom == "Mossy Elk":
            cible = self.choisir_cible(u)
            if not cible:
                return None
            self.prevoir(u.attaque * ELAN_ESTIME, self.coup_de_bois, u, cible, u.jeton)
        elif u.nom == "Forest Spirit":
            autres = self.par_distance(u, [a for a in self.allies(u) if a is not u])
            for a in [u] + autres[:2 if u.a(1) else 1]:
                self.ajouter_effet(a, "vitesse", 0.5 if u.a(2) else 0.35, 4000)
                if u.a(3) and a is not u:
                    self.gagner_mana(a, 1)
        elif u.nom == "Juggernut":
            if not ennemis or ecart(u.pos, ennemis[0].pos) > (3 if u.a(1) else 2):
                return None                  # estimé : il garde son SPECIAL! si personne n'est à côté
            self.noter("charge", u.id, 1000)
            self.prevoir(1000, self.secousse, u, u.jeton)
            duree = 1300
        elif u.nom == "Assassin":
            if not self.teleporter(u, ennemis):
                return None
            duree = 300
        elif u.nom == "Frog Witch":
            if not self.squelettes(u):
                return None
            duree = 1000                     # mesuré entre deux tirs
        elif u.nom == "Hexcaster":
            visees = [e for e in ennemis if not self.a_effet(e, "maudit")]
            if not visees:
                return None
            self.noter("tir", u.id, u.x, u.y, visees[0].x, visees[0].y, 400, "malediction")
            self.prevoir(400, self.maudire, u, visees[0])
        else:
            return None
        self.mot(u, "SPECIAL!")
        u.mana = 0
        self.noter("mana", u.id, 0, u.mana_max)
        if u.nom == "Forest Spirit" and u.a(3):
            self.gagner_mana(u, 1)
        return duree

    def lancer_potion(self, u, blesse, jeton):
        if not u.vivant or jeton != u.jeton:
            return
        duree = int(ecart(u.pos, blesse.pos) * 1000 / VOL[u.nom])
        self.noter("tir", u.id, u.x, u.y, blesse.x, blesse.y, duree, "soin")
        self.prevoir(duree, self.potion, u, blesse)

    def potion(self, u, blesse):
        cibles = [blesse]
        if u.a(2):
            cibles = [a for a in self.allies(u) if ecart(a.pos, blesse.pos) <= 1]
        for a in cibles:
            if u.a(3):
                self.retirer(a, NEGATIFS)
            self.soigner(a, a.pv_max * 0.10, u)
            for n in (1, 2):
                self.prevoir(1000 * n, self.soigner, a, a.pv_max * 0.10, u)

    def feuille(self, u, e):
        if u.a(3):
            self.ajouter_effet(e, "sans_soin", 1, 5000)
        self.blesser(e, 10 if u.a(1) else 7, u)

    def coup_de_bois(self, u, e, jeton):
        if not u.vivant or jeton != u.jeton or not e.vivant:
            return
        if u.a(3):
            self.soigner(u, u.pv_max * 0.10, u)
        self.pousser(u, e, 4 if u.a(1) else 2)
        self.blesser(e, self.puissance(u) * (3 if u.a(1) else 2), u)

    def pousser(self, u, e, cases):
        """Recule l'ennemi, jusqu'au bord ou au premier obstacle."""
        if self.a_effet(e, "inarretable"):
            return
        dx, dy = e.x - u.x, e.y - u.y
        sx, sy = (0, signe(dy)) if abs(dy) >= abs(dx) else (signe(dx), 0)
        arrivee = e.pos
        for _ in range(cases):
            c = (arrivee[0] + sx, arrivee[1] + sy)
            if (not (0 <= c[0] < COLONNES and 0 <= c[1] < LIGNES) or c in self.cases
                    or self.terrain.get(c, ".") in BLOQUE_PASSAGE):
                break
            arrivee = c
        if arrivee != e.pos:
            self.deplacer_vers(e, arrivee, "recule", 300)

    def secousse(self, u, jeton):
        if not u.vivant or jeton != u.jeton:
            return
        cases = losange(u.x, u.y, 3 if u.a(1) else 2)     # vu en vidéo : un losange
        self.noter("zone", "secousse", cases, 900)
        for e in self.ennemis(u, True):
            if e.pos in cases:
                if u.a(3):
                    self.proteger(u, 4)
                self.ajouter_effet(e, "etourdi", 1, 2000)
                self.blesser(e, 10 if u.a(2) else 4, u)
        self.abimer_zone(cases, 10 if u.a(2) else 4, u)

    def cases_libres_autour(self, x, y):
        return [c for c in carre(x, y) if c not in self.cases
                and self.terrain.get(c, ".") not in BLOQUE_PASSAGE]

    def teleporter(self, u, ennemis):
        for e in reversed(ennemis):
            libres = self.cases_libres_autour(e.x, e.y)
            if libres:
                # Estimé : la case la plus éloignée de son point de départ (dans le dos).
                case = max(libres, key=lambda c: (ecart(c, u.pos), self.droite(u) * c[0]))
                self.deplacer_vers(u, case, "teleporte", 200)
                u.cible = e
                self.ajouter_effet(u, "invisible", 1, 500)
                u.coup_double = u.a(1)
                return True
        return False

    def squelettes(self, u):
        """Vu en vidéo : des trous s'ouvrent, et les squelettes en sortent 0,6 s plus tard."""
        en_jeu = len([a for a in self.allies(u) if a.nom == "Skeleton"])
        en_jeu += len([c for c in self.trous.values() if c == u.camp])
        nombre = min(4 if u.a(1) else 2, 12 - en_jeu)
        # À gauche et à droite. Avec T1, devant et derrière aussi : une croix.
        places = [(u.x - 1, u.y), (u.x + 1, u.y)]
        if u.a(1):
            places += [(u.x, u.y + u.devant), (u.x, u.y - u.devant)]
        places = places[:max(0, nombre)]
        choisies = [c for c in places if self.case_libre(c)]
        for case in choisies:
            self.trous[case] = u.camp
        for case in places:
            if case not in choisies:
                case = self.case_de_secours(u, case)
                if case:
                    choisies.append(case)
                    self.trous[case] = u.camp
        if not choisies:
            return False
        self.noter("zone", "trou", choisies, 600)
        self.prevoir(600, self.sortir, u, choisies)
        return True

    def case_libre(self, case):
        return (0 <= case[0] < 5 and 0 <= case[1] < 8 and case not in self.cases
                and case not in self.trous and self.terrain.get(case, ".") not in BLOQUE_PASSAGE)

    def case_de_secours(self, u, prise):
        """Où sort un squelette dont la case est prise. Règle déduite de 10 cas filmés (9 justes)."""
        ennemis = self.par_distance(u, self.ennemis(u))
        but = u.cible if u.cible and u.cible.vivant else ennemis[0] if ennemis else u

        def vers_cible(c):
            return ((c[0] - but.x) ** 2 + (c[1] - but.y) ** 2, ecart(c, u.pos),
                    -self.droite(u) * c[0], c[1])
        x, y = prise
        if 0 <= x < 5 and 0 <= y < 8:
            # Case occupée : juste derrière elle, sinon à côté d'elle.
            derriere = (2 * x - u.x, 2 * y - u.y)
            if self.case_libre(derriere):
                return derriere
            autour = [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
        else:
            # Hors du plateau : autour de la case devant elle, du côté de la cible.
            autour = carre(u.x, u.y + u.devant)
        libres = [c for c in autour if self.case_libre(c)]
        if libres:
            return min(libres, key=vers_cible)
        libres = [(a, b) for b in range(8) for a in range(5) if self.case_libre((a, b))]
        return min(libres, key=lambda c: (ecart(c, u.pos),) + vers_cible(c)) if libres else None

    def sortir(self, u, choisies):
        for case in choisies:
            del self.trous[case]
        for case in choisies:
            if not self.case_libre(case):       # quelqu'un est venu dessus entre-temps
                case = self.case_de_secours(u, case)
            if case:
                self.invoquer("Skeleton", u.camp, case, 14 if u.a(2) else 10, 200)

    def invoquer(self, nom, camp, case, pv=None, attente=500):
        u = Unite(len(self.unites), nom, camp, case[0], case[1], INVOCATIONS[nom])
        if pv:
            u.pv = u.pv_max = pv
        self.poser(u)
        self.noter("invoque", self.fiche(u))
        self.prevoir(attente, self.agir, u, 0)

    def maudire(self, u, e):
        if u.a(3):
            self.retirer(e, POSITIFS)
        duree = 6000 if u.a(1) else 10000
        if self.ajouter_effet(e, "maudit", 3 if u.a(3) else 1, duree):
            self.prevoir(duree, self.fin_malediction, e, u, self.t + duree)

    def fin_malediction(self, e, u, fin):
        # L'Herbalist T3 a pu retirer la malédiction entre-temps.
        if e.vivant and not self.temps_ecoule and any([f[0] == "maudit" and f[2] == fin for f in e.effets]):
            u.inflige += e.pv
            e.recu += e.pv
            e.pv = 0
            self.noter_pv(e, 0, u)
            self.mourir(e)

    # --- Le déroulement -----------------------------------------------------------------

    def brulures(self):
        """Sun Dagger : 2 dégâts par seconde pendant tout le combat."""
        for u in list(self.unites):
            if self.gear(u) == "sun_dagger":
                self.blesser(u, 2, None, True)
        self.prevoir(1000, self.brulures)

    def annonce(self):
        """Pendant « GO! » : les ronces, puis les capacités GO!."""
        for case in [c for c, lettre in self.terrain.items() if lettre == "P"]:
            u = self.cases.get(case)
            if u:
                self.ajouter_effet(u, "enracine", 1, 5000)
            del self.terrain[case]
            self.noter("terrain", case[0], case[1], 0, 0)
        for u in self.dans_l_ordre():
            self.go(u)
        self.roulades()

    def dans_l_ordre(self):
        """Au même instant : l'unité la plus proche du centre d'abord (vu en vidéo).

        Encore à égalité : le camp « premier », puis l'ordre de pose (estimé).
        """
        return sorted([u for u in self.unites if u.vivant],
                      key=lambda u: (loin_du_centre(u.pos), u.camp != self.premier, u.id))

    def commencer(self):
        for u in self.dans_l_ordre():
            self.agir(u, u.jeton)

    def fin_du_temps(self):
        """Le chrono est à 0 : tout le monde perd ses PV à la même vitesse."""
        self.temps_ecoule = True
        self.noter("fin_du_temps")
        self.prevoir(PERTE_FIN, self.perdre_un_pv)

    def perdre_un_pv(self):
        for u in list(self.unites):
            if u.vivant:
                u.pv -= 1
                if u.pv % 5 == 0:
                    self.noter_pv(u, 0)
                if u.pv <= 0:
                    self.mourir(u)
        self.prevoir(PERTE_FIN, self.perdre_un_pv)

    def camps_vivants(self):
        return sorted(set([u.camp for u in self.unites if u.vivant]))

    def jouer(self):
        """Joue tout le combat et renvoie le camp gagnant (None = égalité)."""
        self.prevoir(100, self.annonce)
        self.prevoir(1000, self.brulures)
        self.prevoir(DEBUT, self.commencer)
        self.prevoir(CHRONO, self.fin_du_temps)
        while self.agenda:
            self.t, _, fonction, arguments = heapq.heappop(self.agenda)
            fonction(*arguments)
            # On finit l'instant en cours : deux unités peuvent tomber en même temps.
            if len(self.camps_vivants()) < 2 and self.agenda[0][0] > self.t:
                break
        vivants = self.camps_vivants()
        return vivants[0] if len(vivants) == 1 else None

    def bilan(self):
        return [{"id": u.id, "nom": u.nom, "camp": u.camp, "pv": max(0, u.pv), "pv_max": u.pv_max,
                 "inflige": u.inflige, "recu": u.recu, "soigne": u.soigne,
                 "eliminations": u.eliminations} for u in self.unites]


# --- Fonctions appelées par la page (tout passe en texte JSON) --------------------------

STATS = {}

# À égalité parfaite, ton équipe joue en premier (estimé). En vrai match, on ne sait pas
# qui a cet avantage : on essaie les deux cas. (côté préféré, camp qui joue en premier)
VARIANTES = ((1, 0), (1, 1))


def charger_stats(texte):
    STATS.update(json.loads(texte))


def simuler(texte):
    """Un combat complet, avec son journal et le gagnant dans les 2 cas possibles."""
    demande = json.loads(texte)
    combat = Combat(STATS, demande["equipes"], demande.get("carte"))
    gagnants = [combat.jouer()]
    for cote, premier in VARIANTES[1:]:
        gagnants.append(Combat(STATS, demande["equipes"], demande.get("carte"),
                               cote, premier, False).jouer())
    return json.dumps({"gagnant": gagnants[0], "gagnants": gagnants, "duree": combat.t,
                       "unites": combat.depart, "journal": combat.journal,
                       "bilan": combat.bilan()})


def noter_equipe(texte):
    """Une note rapide pour comparer des placements : + = bon pour toi.

    Une victoire vaut 1, plus la part de PV restants (de 0 à 1). Une défaite, l'inverse.
    """
    demande = json.loads(texte)
    total = 0
    for cote, premier in VARIANTES:
        combat = Combat(STATS, demande["equipes"], demande.get("carte"), cote, premier, False)
        gagnant = combat.jouer()
        if gagnant is not None:
            sens = 1 if gagnant == 0 else -1
            restes = [u for u in combat.unites if u.camp == gagnant]
            total += sens * (1 + sum([max(0, u.pv) for u in restes])
                             / max(1, sum([u.pv_max for u in restes])))
    return total / 2
