"""Le moteur de combat : il rejoue une manche de Tricky Tactics.

Ce fichier sert à deux endroits :
- dans le navigateur, pour la page du simulateur (grâce à MicroPython) ;
- sur le PC, pour les tests et plus tard pour entraîner Kregg.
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
PERTE_FIN = 50        # après le chrono : 1 PV perdu toutes les 50 ms (20 par seconde)
ATTENTE = 50          # estimé : une unité bloquée réessaie à chaque pas du jeu (0,05 s)

# Temps entre la décision d'attaquer et le coup (ms), mesuré dans le Tactics Hub en se calant sur
# le chrono, puis arrondi au pas de 0,05 s du jeu. Pour un tir, c'est le départ du projectile.
ELAN = {"Farmer": 450, "Batter": 750, "Bucketeer": 600, "Hunter": 1100, "Lobber": 800,
        "Woodcarver": 750, "Haymaker": 750, "Archer": 800, "Dart Thrower": 700, "Slinger": 700,
        "Herbalist": 750, "Leafblower": 500, "Mossy Elk": 900, "Seedling": 550, "Vagabond": 750,
        "Juggernut": 700, "Beekeeper": 400, "Forest Spirit": 450, "Hexcaster": 600,
        "Frog Witch": 550, "Root Wizard": 800, "Scarecrow": 750, "Assassin": 750, "Garden Gnome": 500,
        "Skeleton": 400}      # mesuré 3 fois : 1,1 à 1,2 s entre les trous et le premier coup
ELAN_ESTIME = 0.6     # estimé pour Strawman : 60 % du temps entre deux attaques
# Le jeu avance par pas de 0,05 s : une attaque dure le temps affiché, arrondi au pas du dessus,
# plus un pas (1,1 s affichée = 1,15 s). Mesuré sur 18 séries de coups.
PAS = 50

# Vitesse des projectiles, en cases par seconde.
# Mesurée en comparant le même tir à 1 case et à 5 ou 6 cases.
VOL = {"Hunter": 15, "Archer": 9, "Forest Spirit": 9, "Leafblower": 9, "Hexcaster": 8,
       "Herbalist": 7, "Frog Witch": 7,
       "Lobber": 5,   # mesuré à 1, 2, 4 et 5 cases : de 0,2 à 1 s
       # Mesurés le 24/12/2026 avec deux tireurs sur la même cible, l'un collé, l'autre plus loin (12 films).
       "Dart Thrower": 10, "Slinger": 8.2, "Root Wizard": 6, "Garden Gnome": 5.5}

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
# Une unité immobile est presque un mur : filmé, un Beekeeper coincé derrière ses alliés a fait
# quatre pas de détour puis a attaqué une haie, au lieu d'attendre qu'une place se libère.
GENE = 0.25
# Filmé le 25/12/2026 : un Vagabond fait trois pas plutôt que d'aller buter derrière un allié qui se bat.
GENE_IMMOBILE = 0.8125     # environ 0,8 : ce nombre tombe juste en binaire, donc Python et Rust font les mêmes calculs
GENE_BLOQUEE = 30
# Pendant un détour, revenir sur la case qu'on vient de quitter coûte plus cher : filmé, un
# Vagabond et un Beekeeper continuent leur tour même si un passage s'ouvre derrière eux.
RETOUR = 4          # estimé : il faut plus de 3 pour retrouver les deux films

# Vu en vidéo : au même instant, toutes les unités décident d'après les mêmes positions. Une
# unité qui saute compte donc encore sur sa case de départ pendant la première moitié de son saut
# (un pas dure 350 ms ; filmé le 25/12/2026, une durée plus courte donnait un mauvais gagnant).
VU_APRES = 175

# Mesuré le 25/12/2026 sur 20 départs : après une attaque, une unité repart aussitôt. Seul le Hunter
# attend encore 0,15 s (6 mesures sur 6).
REPRISE = {"Hunter": 150}
# Filmé 4 fois : quand le Garden Gnome tue sa cible, il repart 0,9 s après le début de son geste (au lieu
# de 1,15 s). Si elle vit encore, il attaque à son rythme normal.
GNOME_LIBRE = 850
# SPECIAL! du Mossy Elk, mesuré sur 8 films : le coup part après 0,6 s, et il repart 0,2 s après. S'il
# frappe aussitôt, sans marcher, ce coup-là prend 0,1 s de moins.
ELAN_ELK, SUITE_ELK, COURT_ELK = 600, 200, 100
# Filmé 4 fois : juste après un étourdissement, ce SPECIAL! part plus vite.
REVEIL = 250

# Mesuré sur 8 films le 25/12/2026 : une unité projetée par le Mossy Elk ou le Haymaker ne fait plus rien
# pendant 0,65 s. Pendant ce temps, personne ne la vise et sa case de départ reste prise.
POUSSEE = 650

# Gears, filmés : l'effet part un peu après « GO! », et les durées du saut du Frog Charm.
RETARD_GEAR = 200
SAUT_GRENOUILLE = 1400
REBOND = 700
MECHE = 500             # entre la mort du Seedling et son explosion
REBOND_FOIN = 1050      # le Haymaker qui finit sa roulade sur de l'eau ou un obstacle
# Filmé 4 fois le 25/12/2026 : après sa roulade, le Haymaker agit 0,25 s avant tout le monde.
AVANCE_FOIN = 250
# Filmé 10 fois : quand il vient de marcher, son premier coup prend 0,1 s de plus.
MARCHE_FOIN = 100

# Les unités invoquées pendant le combat (la marche est estimée).
INVOCATIONS = {
    "Skeleton": {"vie": 10, "amelioration_vie": 0, "degats": 2, "intervalle_attaque": 1,
                 "portee": 1, "mana_depart": 0, "mana_max": 0, "intervalle_deplacement": 0.7},
    "Strawman": {"vie": 16, "amelioration_vie": 0, "degats": 2, "intervalle_attaque": 1,
                 "portee": 1, "mana_depart": 0, "mana_max": 0, "intervalle_deplacement": 0.7},
}


def millieme(valeur):
    """Les PV ont des virgules. On les garde au millième, pour que 0 soit exactement 0."""
    return int(valeur * 1000 + 0.5) / 1000


def affiche(valeur):
    """Le nombre de PV que montre la barre : filmé, 24,5 se voit comme 25 et 27,4 comme 27."""
    return int(valeur + 0.5)


def arrondi(valeur):
    """Au nombre entier le plus proche, comme dans le jeu (0,75 donne 1).
    Pile au milieu, c'est en dessous : filmé, 1,5 donne 1 et 4,5 donne 4."""
    entier = int(valeur)
    return entier + 1 if valeur - entier > 0.500001 else entier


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


def distance(a, b):
    """Le nombre de pas pour arriver au contact."""
    return max(0, abs(a[0] - b[0]) - 1) + max(0, abs(a[1] - b[1]) - 1)


class Geste:
    """L'attaque en cours : ce qui restait d'élan et de durée (ms, à vitesse normale) à l'instant « depuis »."""

    def __init__(self, jeton, vitesse, depuis, elan, total, cible, case):
        self.jeton, self.vitesse, self.depuis = jeton, vitesse, depuis
        self.elan, self.total = elan, total
        self.cible, self.case = cible, case


def pas_pour(reste, vitesse):
    """Le temps qu'il faut (ms, en pas de 0,05 s) pour remplir « reste » à cette vitesse."""
    pas = reste / (PAS * vitesse) - 0.000001
    entiers = int(pas)
    return (entiers + (pas > entiers)) * PAS      # arrondi au pas du dessus


def au_coup(reste, vitesse):
    """Pareil pour l'élan, arrondi au pas le plus proche."""
    return int(reste / (PAS * vitesse) + 0.5) * PAS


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
        self.retour = None      # case où elle évite de revenir (oubliée dès qu'elle se bat)
        self.arrivee = 0
        self.brule = gear == "sun_dagger"    # Sun Dagger : elle brûle et reçoit moins de soins
        self.feu = 0            # change quand un Herbalist T3 éteint la brûlure
        self.roulade = None      # le Haymaker qui roule : son début, sa ligne de départ, combien de cases
        self.fin_poussee = 0     # jusqu'à quand elle vole, poussée par un Mossy Elk
        self.cible_2 = None      # la deuxième cible du Lobber T2
        self.a_frappe = False    # son dernier geste était une attaque
        self.bonus_mana = 0      # change quand son « gain de mana en quelques secondes » est effacé
        self.etourdi_a = -1      # l'instant où elle a été étourdie
        self.reveil = False      # elle sort juste d'un étourdissement
        self.vient_de_marcher = False
        self.elan_court = False  # Mossy Elk : il vient de faire son SPECIAL!
        self.fin_marche = 0      # moment où elle aura fini de marcher
        self.vu = 0              # moment où les autres la voient sur sa nouvelle case
        self.vise = None        # cible du geste en cours et heure où le coup partira
        self.heure_coup = 0
        self.geste = None       # l'attaque en cours (voir Geste)
        self.jeton = 0            # change quand un geste est interrompu
        self.vivant = True
        self.suivi = None       # l'ennemi vers qui elle marche
        self.mort_a = None      # l'instant de sa mort
        self.blesse = False       # WOUNDED! ne se déclenche qu'une fois
        self.attaques = 0
        self.patience = 0         # essais passés à attendre qu'une case se libère
        self.cumul = 0            # attaques cumulées (Batter, Slinger, Dart Thrower...)
        self.piranha = True       # la prochaine attaque a le bonus du Piranha
        self.coup_double = False  # Assassin T1
        self.disparu = -1         # Assassin : l'instant de sa dernière téléportation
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
        self.pas = {}         # (x, y) -> durée du pas de celui qui l'a quittée en sautant (ms)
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
        # Le jeu avance par pas de 0,05 s : tout tombe sur un de ces pas (arrondi en dessous).
        quand = int(self.t + delai + 0.5) // PAS * PAS
        if delai > 0:
            quand = max(quand, self.t + PAS)
        self.ordre += 1
        # Filmé : au même instant, tous les coups passent d'abord, puis chacun choisit quoi faire. Un Mossy Elk
        # dont le mana se remplit à cet instant lance donc tout de suite son SPECIAL!.
        heapq.heappush(self.agenda, (quand, fonction == self.agir, self.ordre, fonction, arguments))

    def allies(self, u):
        return [a for a in self.unites if a.vivant and a.camp == u.camp]

    def ennemis(self, u, invisibles=False):
        """Les ennemis que l'unité peut viser. invisibles=True : absolument tous."""
        return [e for e in self.unites if e.vivant and e.camp != u.camp
                and (invisibles or (e.fin_poussee <= self.t and not self.a_effet(e, "invisible")))]

    def par_distance(self, u, liste, marche=False):
        """Du plus proche au plus loin : en nombre de pas pour la mêlée (obstacles compris, jusqu'à
        une case d'où elle peut frapper, quand elle choisit vers qui marcher), à vol d'oiseau pour les
        tireurs (filmé avec l'Archer et l'Hexcaster). À égalité : le plus proche en ligne droite, le plus en
        avant, puis le plus à sa droite (vu avec des tireurs et des squelettes).

        Pour choisir vers qui marcher, une unité de mêlée regarde d'abord lequel est le plus
        proche du centre du plateau (vu dans 9 films). Mais à nombre de pas égal, celui dont le chemin est
        libre passe avant celui qui est derrière d'autres unités (filmé le 25/12/2026 avec un Vagabond)."""
        centre = marche and u.portee == 1
        chemins = self.longueurs(u) if centre else {}
        libres = self.longueurs(u, GENE + GENE_IMMOBILE) if centre else {}

        def ordre(e):
            x, y = self.vue(e)
            vol_d_oiseau = (x - u.x) ** 2 + (y - u.y) ** 2
            pas = distance(u.pos, (x, y))
            if centre:
                places = [c for c in chemins if c != (x, y) and self.touche_case(u, c, (x, y))]
                detour = min([libres[c] for c in places] + [100])
                pas = min([chemins[c] for c in places] + [pas + 100])   # + 100 : inaccessible, derrière l'eau
                # Filmé 5 fois sur 5 le 25/12/2026 : tant qu'elle peut l'atteindre, elle garde l'ennemi vers
                # qui elle marchait, même si un autre est devenu plus proche.
                pas = (pas >= 100, e is not u.suivi, pas)
            return (pas if u.portee == 1 else vol_d_oiseau,
                    # Filmé : à égalité, un tireur garde l'ennemi vers qui il marchait.
                    (detour, loin_du_centre((x, y))) if centre else (u.portee > 1 and e is not u.suivi,),
                    vol_d_oiseau, -u.devant * y, -self.droite(u) * x)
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
            if self.maudit_t3(u):
                return False
            if duree and self.gear(u) == "magical_hourglass":
                duree *= 1.75
        u.effets = [e for e in u.effets if e[2] > self.t]
        if maximum and len([e for e in u.effets if e[0] == nom and e[3] == source]) >= maximum:
            return False
        if duree and self.t < DEBUT:
            duree += DEBUT - self.t     # mesuré : le temps d'un effet ne s'écoule qu'une fois le combat parti
        fin = self.t + int(duree) if duree else JAMAIS
        u.effets.append([nom, valeur, fin, source])
        self.noter("effet", u.id, nom, fin, valeur)
        # Filmé : le bonus que le Batter gagne en frappant accélère déjà la fin de ce geste, comme celui
        # du Slinger T1. Sans son T1, le bonus du Slinger ne compte qu'au coup d'après.
        aussitot = u.nom == "Batter" or (u.nom == "Slinger" and u.a(1))
        if nom in ("vitesse", "vitesse_attaque", "lent") and (source != "cumul" or aussitot):
            self.changer_rythme(u)
            if duree:
                self.prevoir(int(duree), self.changer_rythme, u)
        if nom in NEGATIFS and u.nom == "Woodcarver" and u.a(3):
            self.ajouter_effet(u, "vitesse", 0.22, None, "colere", 3)
        if nom == "desarme":      # filmé : la Defense de Turtle Charm part avec le Gear (revient-elle après ? estimé : non)
            u.effets = [e for e in u.effets if e[3] != "tortue"]
        if nom == "inarretable":
            self.retirer(u, ("etourdi", "enracine", "provoque"))
        if nom == "invisible":
            self.perdre_de_vue(u)
        if nom == "etourdi":
            if u.roulade:
                self.arreter_roulade(u)
            u.jeton += 1      # le geste en cours est annulé
            u.etourdi_a = self.t
            u.reveil = True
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
        """Personne de son équipe autour de lui. Filmé : un allié projeté compte encore sur sa case de
        départ tant qu'il n'est pas retombé. À l'instant même où il retombe ou meurt, il compte encore aussi."""
        cases = [a.depart if a.vu == self.t else self.vue(a) for a in self.unites
                 if a.camp == u.camp and a is not u and (a.vivant or a.mort_a == self.t)]
        return not any([a_portee(u.pos, c, 1) for c in cases])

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
            if (zone["lenteur"] and zone["fin"] > self.t and zone["camp"] != u.camp
                    and u.pos in zone["cases"]):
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
        # Une unité à un demi-PV est encore en vie (filmé) : sa barre montre 1.
        self.noter("pv", u.id, max(affiche(u.pv), 1 if u.pv > 0 else 0), u.pv_max, affiche(u.bouclier), int(difference),
                   source.id if source else -1)

    def blesser(self, u, montant, source=None, direct=False):
        """Retire des PV. direct = la défense ne compte pas (brûlure)."""
        if not u.vivant or self.temps_ecoule:
            return False
        if not direct:
            defense = self.somme(u, "defense")
            # Vu en vidéo : tant que la Defense n'est pas totale, un coup fait au moins 1 dégât.
            # Filmé : un coup de 3 sur 50 % de Defense retire 1,5 PV. Le jeu affiche « 1 ».
            montant = max(1, millieme(montant * (1 - defense))) if montant and defense < 1 else 0
            # Mossy Elk et Juggernut gagnent 1 mana par coup reçu.
            if u.nom in ("Mossy Elk", "Juggernut"):
                self.gagner_mana(u, 1)
        absorbe = min(u.bouclier, montant)
        u.bouclier = millieme(u.bouclier - absorbe)
        perte = min(u.pv, montant - absorbe)
        u.pv = millieme(u.pv - perte)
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
        if u.nom == "Haymaker" and u.a(3):
            # Filmé 4 fois : sous la moitié de ses PV, il ralentit dès le geste en cours.
            self.changer_rythme(u)
        return False

    def soigner(self, u, montant, source=None, au_dessus=False):
        if not u.vivant or self.temps_ecoule or self.a_effet(u, "sans_soin"):
            return
        if u.brule and self.gear(u) == "sun_dagger":
            montant *= 0.4
        # Filmé avec le Farmer T1 : 16 % de 34 PV rendent 5,44 PV, sans arrondi.
        # Mais un soin rend au moins 1 PV (filmé : 3 % de 15 PV donnent 1 à chaque attaque).
        if montant <= 0:
            return
        montant = max(1, millieme(montant))
        gagne = min(montant, u.pv_max - u.pv)
        u.pv = millieme(u.pv + gagne)
        if source:
            source.soigne += gagne
        # Filmé : le soin de l'Herbalist, chaque seconde, est affiché au-dessus (« +8 » pour 7,4).
        self.noter_pv(u, int(montant - 0.001) + 1 if au_dessus else montant, source)
        if u.nom == "Haymaker" and u.a(3):
            self.changer_rythme(u)            # remonté au-dessus de la moitié, il accélère de nouveau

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
        """Gagner « total » mana, point par point, en « duree » ms. Filmé avec l'Hexcaster T2 et
        la Frog Witch T3 : le compte ne démarre qu'avec le combat, pas dès « GO! »."""
        if self.maudit_t3(u):
            return
        if self.gear(u) == "magical_hourglass":
            duree *= 1.75       # filmé avec la Frog Witch T3 : le bonus dure plus, le total ne change pas
        attente = max(0, DEBUT - self.t)
        for i in range(total):
            self.prevoir(attente + duree * (i + 1) / total, self.point_de_mana, u, u.bonus_mana)

    def point_de_mana(self, u, numero):
        if numero == u.bonus_mana:      # sinon la malédiction de l'Hexcaster T3 a effacé ce bonus
            self.gagner_mana(u, 1)

    def maudit_t3(self, u):
        return any([e[0] == "maudit" and e[1] == 3 and e[2] > self.t for e in u.effets])

    # --- Moments : GO!, WOUNDED!, CRUSH!, REVENGE! -----------------------------------

    def mot(self, u, mot):
        self.noter("mot", u.id, mot)

    def go(self, u):
        """Les capacités du début de combat.

        Trois GO! mettent du temps à partir : le chapeau du Garden Gnome, la roulade du Haymaker et
        le miel du Beekeeper. Le saut du Frog Charm les annule (filmé). Les autres sont immédiats.
        """
        if not u.vivant:
            return
        saute = self.gear(u) == "frog_charm"
        agit = True
        if u.nom == "Bucketeer":
            self.ajouter_effet(u, "defense", 0.75 if u.a(1) else 0.5, 6000 if u.a(2) else 4000)
        elif u.nom == "Archer" and u.a(3):
            self.ajouter_effet(u, "vitesse_attaque", 1.5, 4000)
        elif u.nom == "Garden Gnome":
            if u.a(3):
                self.ajouter_effet(u, "vitesse_attaque", 0.5, 4000)
                self.ajouter_effet(u, "degats", 1, 4000)
            if not saute:
                self.prevoir(550, self.chapeau, u)     # filmé
        elif u.nom == "Haymaker":
            pass                  # voir « roulades » : tous les Haymakers partent ensemble
        elif u.nom == "Beekeeper" and saute:
            pass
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
            pass                  # voir « annonce » : juste après les autres effets immédiats
        else:
            agit = False

        gear = self.gear(u)
        if gear == "acorn_bomb":
            x, y = u.x, u.y + 3 * u.devant
            cases = self.sur_plateau([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)])
            self.noter("zone", "bombe", cases, 700)
            self.prevoir(1250, self.bombe, u, cases)        # filmé : elle explose juste avant le combat
        elif gear == "frog_charm":
            self.prevoir(RETARD_GEAR, self.avancer_de_3, u)
        elif gear == "shell_sprout":
            self.proteger(u, 2)
            self.prevoir(RETARD_GEAR + 1000, self.pousser_bouclier, u, 2)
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
            self.invoquer("Strawman", u.camp, case, None, PAS)     # filmé : il part aussitôt
            agit = True
        if agit:
            self.mot(u, "CRUSH!")

    def perdre_de_vue(self, u, portee=1):
        """u vient de mourir ou de devenir invisible (Shadow Veil filmé).

        Vu en vidéo : celle qui préparait un coup contre lui l'annule et choisit tout de suite
        quoi faire ensuite, sans attendre la fin de son attaque.
        portee=2 : seulement pour les tireurs.
        """
        for e in self.unites:
            if e.vivant and e.vise is u and self.t < e.heure_coup and e.portee >= portee:
                # Filmé : un coup de contact qui allait partir au pas suivant part quand même, dans le vide.
                if not u.vivant and e.portee == 1 and e.heure_coup <= self.t + PAS:
                    continue
                # Un autre ennemi est à portée : elle garde son élan et change juste de cible.
                e.vise = None
                e.a_frappe = False
                if not self.a_effet(e, "etourdi"):
                    e.jeton += 1
                    self.prevoir(PAS, self.agir, e, e.jeton)

    def mourir(self, u, tueur=None):
        u.vivant = False
        u.mort_a = self.t
        u.jeton += 1
        if self.cases.get(u.pos) is u:
            del self.cases[u.pos]
        if u.fin_poussee > self.t:
            # Filmé le 25/12/2026 : tuée par le coup qui la projette, elle ne garde plus sa case de départ.
            # Le Mossy Elk avance tout droit.
            self.quittees[u.depart] = self.t
        self.noter("mort", u.id, tueur.id if tueur else -1)
        self.perdre_de_vue(u)
        for a in self.allies(u):
            if a.nom == "Dart Thrower" and a.a(3):
                self.ajouter_effet(a, "vitesse", 0.14, None, "allie", 6)
        if tueur and tueur.vivant and tueur.camp != u.camp:
            self.crush(tueur, u.pos)
        if u.nom == "Seedling":
            self.mot(u, "REVENGE!")
            # Vu en vidéo : l'explosion part 0,3 s après. Si c'était la dernière unité de son
            # camp, la manche est déjà finie et rien n'explose.
            self.prevoir(MECHE, self.exploser, u)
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

    def en_l_air(self, e):
        """Elle saute avec son Frog Charm. Les GO! qui mettent du temps à partir (chapeau, roulade, Acorn Bomb) ne la
        touchent pas : elle part en même temps qu'eux (dit par le joueur)."""
        return self.gear(e) == "frog_charm" and e.fin_poussee > self.t

    def chapeau(self, u):
        """Garden Gnome : le chapeau file tout droit jusqu'au premier ennemi.

        Filmé à Lineup : si une haie est devant, c'est elle qui prend les dégâts.
        Une unité qui saute avec le Frog Charm est en l'air : il passe dessous (dit par le joueur)."""
        if not u.vivant:
            return
        rouleur, dans = self.haymaker_en_face(u)
        y = u.y + u.devant
        while 0 <= y < LIGNES:
            if rouleur and dans <= abs(y - u.y) * 125:
                break                                  # il le croise avant cette case
            if self.terrain.get((u.x, y), ".") in BLOQUE_VUE:
                self.prevoir(abs(y - u.y) * 125, self.abimer, (u.x, y), 20 if u.a(1) else 12, u)
                rouleur = None
                break
            e = self.cases.get((u.x, y))
            if e and e.camp != u.camp and not self.en_l_air(e):
                duree = abs(y - u.y) * 1000 / 8
                self.noter("tir", u.id, u.x, u.y, e.x, e.y, int(duree), "chapeau")
                self.prevoir(duree, self.chapeau_touche, u, e)
                return
            y += u.devant
        self.noter("tir", u.id, u.x, u.y, u.x, y, int(abs(y - u.y) * 125), "chapeau")
        if rouleur:
            self.prevoir(dans, self.chapeau_touche, u, rouleur)

    def haymaker_en_face(self, u):
        """Le Haymaker qui roule vers ce Garden Gnome, et dans combien de ms le chapeau le croise.

        Filmé : s'il était collé au Gnome, il est déjà passé derrière quand le chapeau part, et le
        chapeau le rate. Avec une case d'écart ou plus, il est touché en pleine roulade.
        """
        choix = (None, 0)
        for e in self.unites:
            if not e.vivant or e.camp == u.camp or e.x != u.x or not e.roulade:
                continue
            depart, ligne, cases = e.roulade
            reste = cases - (self.t - depart) / 300          # cases qu'il lui reste à rouler
            loin = (ligne + e.devant * (cases - reste) - u.y) * u.devant
            if loin <= 0:
                continue
            dans = loin / (1 / 125 + 1 / 300)
            if dans > reste * 300:
                dans = (loin - reste) * 125
            if not choix[0] or dans < choix[1]:
                choix = (e, dans)
        return choix

    def chapeau_touche(self, u, e):
        if u.a(2):
            self.ajouter_effet(e, "etourdi", 1, 2500)
        self.blesser(e, 20 if u.a(1) else 12, u)

    def deplacer_vers(self, u, case, genre, duree):
        del self.cases[u.pos]
        u.depart = u.retour = u.pos
        self.departs[u.pos] = self.t
        u.arrivee = self.t + int(duree)
        u.vu = self.t + min(VU_APRES, int(duree) // 2) if genre == "saut" else 0
        self.quittees[u.pos] = self.t + int(duree)
        self.pas[u.pos] = 0
        u.x, u.y = case
        self.cases[case] = u
        self.noter(genre, u.id, u.x, u.y, int(duree))

    # Le Haymaker, mesuré dans le Hub : il roule 3 cases en 0,9 s et traverse tout, même un
    # rocher ou de l'eau. Chaque ennemi traversé prend 5 dégâts au moment du passage. S'il y a
    # quelqu'un sur la case d'arrivée, il prend sa place et le pousse d'une case. Si c'est de
    # l'eau ou un obstacle, c'est lui qui rebondit sur la case d'après (filmé 9 fois).
    # Enraciné, par des ronces ou par un Root Wizard, il ne roule pas (filmé). Avec un Frog Charm,
    # il saute avec les autres au lieu de rouler (filmé).

    def roulades(self):
        """Fait rouler tous les Haymakers en même temps."""
        rouleurs = [u for u in self.dans_l_ordre()
                    if u.nom == "Haymaker" and not self.a_effet(u, "enracine")
                    and self.gear(u) != "frog_charm"]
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
            del self.cases[u.pos]
            u.roulade = (self.t, u.y, len(chemin) - 1)
            u.x, u.y = chemin[-1]
            duree = 300 * (len(chemin) - 1)
            self.noter("roule", u.id, u.x, u.y, duree)
            self.prevoir(duree, self.arriver, u, chemin)

    def arreter_roulade(self, u):
        """Étourdi en pleine roulade (chapeau du Garden Gnome T2), il s'arrête net (filmé 5 fois).

        Il reste sur la dernière case atteinte. Si elle est prise, même par une unité qui est en
        train de la quitter en sautant, c'est la case d'avant."""
        debut, ligne, cases = u.roulade
        u.roulade = None
        depart = (u.x, ligne)
        arret = depart if depart not in self.cases else self.case_de_poussee(u, depart) or depart
        for n in range(min(cases, int((self.t - debut) // 300)), 0, -1):
            c = (u.x, ligne + n * u.devant)
            if (c not in self.cases and self.terrain.get(c, ".") not in BLOQUE_PASSAGE
                    and self.quittees.get(c, 0) <= self.t):
                arret = c
                break
        u.x, u.y = arret
        self.cases[arret] = u
        self.noter("recule", u.id, u.x, u.y, 100)

    def renverser(self, u, e):
        if not u.vivant or not e.vivant or not u.roulade:      # sans roulade : il a été arrêté avant
            return
        if self.en_l_air(e):
            return
        self.blesser(e, 5, u)
        if u.a(1):
            self.ajouter_effet(u, "degats", 1, None)
        if u.a(2):
            self.plus_de_pv_max(u, 8)

    def arriver(self, u, chemin):
        """Fin de la roulade : prend la case, et pousse ce qui s'y trouve."""
        if not u.roulade:
            return                # arrêté en route
        u.roulade = None
        if not u.vivant:
            return
        while True:
            case = chemin.pop()
            occupant = self.cases.get(case)
            obstacle = self.terrain.get(case, ".") in BLOQUE_PASSAGE
            # Une grenouille en l'air garde la case qu'elle quitte, et celle où ils devaient tomber tous les deux (filmé).
            tenue = self.quittees.get(case, 0) > self.t
            obstacle = obstacle or tenue
            if not occupant and not obstacle:
                break
            libre = self.case_de_poussee(u, case)
            if libre and occupant:
                self.deplacer_vers(occupant, libre, "recule", 600)
                retour = self.t + POUSSEE
                if retour > DEBUT:
                    occupant.fin_poussee = retour
                    occupant.jeton += 1
                    self.prevoir(POUSSEE, self.agir, occupant, occupant.jeton)
                break
            if libre:                         # il rebondit : personne ne peut le viser en l'air
                u.x, u.y = case
                self.cases[case] = u
                self.deplacer_vers(u, libre, "saut", REBOND_FOIN)
                u.fin_poussee = self.t + REBOND_FOIN
                u.jeton += 1
                if tenue:
                    u.retour = None         # filmé : il peut revenir tout de suite sur cette case
                # Contre une grenouille, on le voit retomber un pas avant qu'il agisse (filmé).
                self.prevoir(REBOND_FOIN + (ATTENTE if tenue else 0), self.agir, u, u.jeton)
                return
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
        """Frog Charm, filmé : saute 3 cases devant et reste SAUT_GRENOUILLE ms en l'air.

        Pendant ce temps, personne ne peut la viser. Si la case est prise, ou si c'est de l'eau ou
        un obstacle, elle rebondit sur une case voisine, comme le Haymaker (filmé à Lineup).
        Enracinée par un Root Wizard, même allié, elle ne saute pas et le Gear est perdu (filmé).
        """
        if not u.vivant or self.a_effet(u, "enracine") or self.gear(u) != "frog_charm":
            return                # dernier cas : Haymaker T3 désarmé, il roule au lieu de sauter (estimé)
        for n in (3, 2, 1):
            c = (u.x, u.y + n * u.devant)
            if not 0 <= c[1] < LIGNES:
                continue
            duree = SAUT_GRENOUILLE
            # Un Haymaker roule vers la même case : chacun rebondit une case devant lui, sans se pousser (filmé 2 fois).
            visee = c if any(e.vivant and e.roulade and e.pos == c for e in self.unites) else None
            if visee or c in self.cases or self.terrain.get(c, ".") in BLOQUE_PASSAGE:
                c = self.case_de_poussee(u, c) if n == 3 else None
                duree += REBOND
            if c:
                self.deplacer_vers(u, c, "saut", duree)
                if visee:
                    self.quittees[visee] = self.t + duree - ATTENTE
                    self.departs[visee], self.pas[visee] = self.t, 0     # personne ne peut y entrer d'ici là
                # Les autres la voient retomber un pas avant qu'elle agisse : ils partent les premiers (filmé 4 fois).
                u.fin_poussee = self.t + duree - ATTENTE
                if duree > SAUT_GRENOUILLE:
                    u.vu = u.fin_poussee  # filmé : tant qu'elle rebondit, les autres la croient à son départ
                u.jeton += 1
                self.prevoir(duree, self.agir, u, u.jeton)
                return

    def bombe(self, u, cases):
        touches = [e for e in self.ennemis(u, True) if e.pos in cases and not self.en_l_air(e)]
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
        # Filmé : le miel lancé pendant « GO! » se pose 0,3 s avant le début du combat.
        attente = max(0, DEBUT - 300 - self.t)
        zone = {"camp": camp, "cases": cases, "soin": soin, "lenteur": lenteur,
                "fin": self.t + 6000 + attente, "source": source}
        self.zones.append(zone)
        self.noter("miel", len(self.zones) - 1, [list(c) for c in cases], zone["fin"])
        self.prevoir(1000 + attente, self.soin_miel, zone)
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

        On suit la ligne case par case, le long du côté le plus long. Quand elle passe pile entre
        deux cases, il faut que les deux soient libres (vu dans deux films, dans les deux sens)."""
        if self.vue_libre:
            return True
        dx, dy = b[0] - a[0], b[1] - a[1]
        long, court = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
        for i in range(1, long):
            dessous = (2 * i * court + long - 1) // (2 * long)     # arrondi, pile au milieu : en dessous
            dessus = (2 * i * court + long) // (2 * long)          # pile au milieu : au-dessus
            for j in (dessous, dessus):
                if abs(dx) >= abs(dy):
                    case = (a[0] + signe(dx) * i, a[1] + signe(dy) * j)
                else:
                    case = (a[0] + signe(dx) * j, a[1] + signe(dy) * i)
                if self.terrain.get(case, ".") in BLOQUE_VUE:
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
        # Le Lobber tire par-dessus. Les flèches du Hunter traversent tout, mais il doit quand
        # même voir sa cible pour tirer (filmé : il fait un pas de côté pour éviter une haie).
        return u.portee == 1 or u.nom == "Lobber" or self.voit(depuis, case)

    def plus_loin(self, u, ennemis):
        """Le Lobber vise l'ennemi le plus éloigné : en nombre de cases, puis (filmé) en ligne droite.
        Encore à égalité : l'ordre habituel."""
        rang = self.par_distance(u, ennemis)
        return sorted(rang, key=lambda e: (-ecart(u.pos, e.pos),
                                           -(u.x - e.x) ** 2 - (u.y - e.y) ** 2, rang.index(e)))

    def provocateur(self, u):
        """Le Scarecrow que l'unité doit attaquer, ou None. S'il y en a plusieurs : le dernier posé,
        même s'il est plus loin (filmé 5 fois)."""
        attirent = [e[3] for e in u.effets if e[0] == "provoque" and e[2] > self.t and e[3].vivant]
        return max(attirent, key=lambda e: e.id) if attirent else None

    def choisir_cible(self, u):
        """L'ennemi à attaquer maintenant, ou None s'il faut avancer."""
        attire = self.provocateur(u)
        if attire:
            return attire if self.peut_toucher(u, u.pos, attire) else None
        a_portee_maintenant = [e for e in self.ennemis(u) if self.peut_toucher(u, u.pos, e)]
        if not a_portee_maintenant:
            return None
        if u.cible in a_portee_maintenant:
            return u.cible        # une unité garde sa cible
        if u.nom == "Lobber":
            return self.plus_loin(u, a_portee_maintenant)[0]
        rang = self.par_distance(u, a_portee_maintenant)
        if u.portee == 1:
            # Filmé avec le Farmer : au contact, il frappe d'abord l'ennemi le plus en avant.
            return min(rang, key=lambda e: (-u.devant * self.vue(e)[1], rang.index(e)))
        return rang[0]

    def cout(self, case, degats):
        """Le prix d'une case dans le calcul du chemin : plus cher si un obstacle est à casser."""
        if case not in self.pv_terrain:
            return 1
        coups = (self.pv_terrain[case] + degats - 1) // degats      # arrondi au-dessus
        return 1 + CASES_PAR_COUP * coups

    def gene(self, u, case):
        """Ce que coûte en plus une case occupée, ou que quelqu'un vient juste de quitter."""
        # Elle évite de revenir sur ses pas si elle a été bloquée, ou si elle est provoquée (filmé).
        if (u.patience or self.provocateur(u)) and case == u.retour and case not in self.cases:
            return RETOUR
        autre = self.cases.get(case)
        if autre and autre.fin_poussee > self.t:
            return 0              # filmé : elle ne compte pas tant qu'elle est en l'air
        if not autre:
            # Filmé avec le Root Wizard : un tireur ignore une case qu'on vient de quitter.
            if u.portee > 1 or self.libre(u, case):
                return 0
            depuis = self.t - self.departs[case]
            if 0 <= depuis < PAS:
                return 0          # filmé (6 combats) : quittée à cet instant, elle attend qu'elle se libère
            immobile = depuis < 0                             # la case d'une unité projetée
            if immobile and ecart(u.pos, case) <= 1:
                return GENE_BLOQUEE
        else:
            immobile = autre.fin_marche <= self.t
            if (not immobile and autre.camp == u.camp and autre.cible and autre.cible.vivant):
                # Filmé (6 combats) : un allié saute vers la place d'où il va frapper. Il n'en bougera
                # plus : elle fait le tour.
                return GENE_BLOQUEE
        if immobile:
            return GENE_BLOQUEE if u.patience else GENE + GENE_IMMOBILE
        return GENE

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

    def longueurs(self, u, detour=0):
        """Le nombre de pas de l'unité jusqu'à chaque case, en comptant les obstacles.

        Filmé avec l'Assassin : il va vers l'ennemi le plus proche par le chemin, pas vers celui
        qui est derrière une haie. Les autres unités ne comptent pas, sauf si « detour » dit ce que coûte
        une case occupée.
        """
        degats = max(1, arrondi(self.puissance(u)))
        pas = {}
        file = [(0, u.pos)]
        while file:
            total, case = heapq.heappop(file)
            if case in pas:
                continue
            pas[case] = total
            x, y = case
            for c in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
                if (0 <= c[0] < COLONNES and 0 <= c[1] < LIGNES and c not in pas
                        and self.terrain.get(c, ".") != "E"):
                    prise = detour if c in self.cases else 0
                    heapq.heappush(file, (total + self.cout(c, degats) + prise, c))
        return pas

    def prochain_pas(self, u):
        """La case voisine à rejoindre (ou l'obstacle à casser) pour s'approcher, ou None.

        La case renvoyée peut être occupée : l'unité attend alors qu'elle se libère.
        """
        buts = self.par_distance(u, self.ennemis(u), True)
        u.suivi = buts[0] if buts else None
        attire = self.provocateur(u)
        if attire:
            buts = [attire]
        degats = max(1, arrondi(self.puissance(u)))
        # Filmé avec un squelette : si toutes les places autour du premier ennemi sont prises,
        # elle va vers le suivant. Si aucun n'est accessible, elle attend devant le premier.
        for but, bouche in [(b, False) for b in buts] + [(b, True) for b in buts]:
            bx, by = self.vue(but)
            # Une unité marche jusqu'à la case la moins loin d'où elle peut toucher sa cible.
            arrivees = [(x, y) for x in range(COLONNES) for y in range(LIGNES)
                        if (x, y) != (bx, by) and self.terrain.get((x, y), ".") != "E"
                        and self.touche_case(u, (x, y), (bx, by))]
            couts = self.distances(arrivees, u, degats)
            if u.pos not in couts or (couts[u.pos] >= GENE_BLOQUEE and u.patience and not bouche):
                continue                      # derrière l'eau, ou bouché : on essaie l'ennemi suivant
            case = self.meilleure_voisine(u, u.pos, couts, degats, bx, by)
            if case and case not in self.pv_terrain:
                # Filmé avec un squelette : si l'obstacle à casser juste après est déjà à portée,
                # en diagonale, elle le frappe sans bouger.
                suite = self.meilleure_voisine(u, case, couts, degats, bx, by)
                if suite in self.pv_terrain and a_portee(u.pos, suite, 1):
                    return suite
            return case
        return None

    def duree_du_pas(self, u):
        bonus = self.bonus_vitesse(u)
        if u.nom == "Vagabond" and u.a(1) and self.isole(u):
            bonus -= 0.18         # mesuré (7 sauts) : 0,7 s par case, son T1 accélère surtout ses coups
        return u.marche / max(0.1, 1 + bonus)

    def libre(self, u, case):
        """Peut-on entrer dans cette case que quelqu'un vient de quitter ?

        Filmé (10 combats) : aussitôt, si on n'est pas plus rapide que celui qui part (le Juggernut
        derrière un Vagabond). Plus rapide, on attend presque la fin de son pas (le Batter derrière lui).
        """
        if self.quittees.get(case, 0) <= self.t:
            return True
        return 0 < self.pas[case] <= self.duree_du_pas(u) and self.departs[case] < self.t

    def meilleure_voisine(self, u, depuis, couts, degats, bx, by):
        """Sur le chemin le moins cher vers (bx, by), la case qui vient après « depuis »."""
        x, y = depuis
        choix = []
        for sx, sy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            c = (x + sx, y + sy)
            if c not in couts:
                continue
            total = couts[c] + self.cout(c, degats) + self.gene(u, c)
            if total == couts[depuis] and self.libre(u, c):
                bon_sens = sx == signe(bx - x) if sx else sy == signe(by - y)
                # À coût égal, elle contourne plutôt que de casser, puis elle prend la case
                # la plus proche du centre du plateau (vu dans 13 trajets filmés au Hub).
                choix.append((c in self.pv_terrain, loin_du_centre(c), not bon_sens,
                              sx != self.droite(u), c))
        return min(choix)[-1] if choix else None

    # --- Le tour d'une unité ------------------------------------------------------------

    def agir(self, u, jeton):
        """Appelé chaque fois que l'unité a fini son geste précédent."""
        if not u.vivant or jeton != u.jeton or self.temps_ecoule:
            return
        if self.a_effet(u, "etourdi"):
            self.prevoir(self.fin_effet(u, "etourdi") - self.t, self.agir, u, jeton)
            return
        reveil, u.reveil = u.reveil, False
        if u.mana_max and u.mana >= u.mana_max:
            duree = self.special(u, reveil)
            if duree:
                u.a_frappe = u.nom != "Mossy Elk"       # filmé : lui repart sans pause
                u.elan_court = not u.a_frappe
                self.prevoir(duree, self.agir, u, jeton)
                return
        cible = self.choisir_cible(u)
        if cible:
            u.cible = cible
            self.commencer_attaque(u, cible)
            return
        u.cible = None
        vols = [e.fin_poussee - self.t for e in self.unites if e.vivant and e.camp != u.camp
                and e.fin_poussee > self.t >= e.vu and self.touche_case(u, u.pos, e.pos)]
        if vols:
            # Filmé avec Frog Charm : un ennemi va se poser à portée, elle l'attend sur place
            # (sauf s'il est en train de rebondir).
            self.prevoir(min(vols), self.agir, u, jeton)
            return
        if self.a_effet(u, "enracine"):
            case = self.obstacle_voisin(u)
        else:
            case = self.prochain_pas(u)
        if case in self.pv_terrain and case in self.terrain:
            self.commencer_attaque(u, None, case)     # un obstacle barre la route
        elif u.a_frappe and u.nom in REPRISE:
            u.a_frappe = False            # la petite pause avant de se remettre à marcher
            self.prevoir(REPRISE[u.nom], self.agir, u, jeton)
        elif case is None or case in self.cases:
            u.patience += 1
            # Filmé : si la case est réservée par une unité encore en l'air, elle attend qu'elle se pose.
            autre = self.cases.get(case)
            vol = autre.fin_poussee - self.t if autre else 0
            self.prevoir(max(ATTENTE, vol), self.agir, u, jeton)
        else:
            duree = self.duree_du_pas(u)
            depart = u.pos
            self.deplacer_vers(u, case, "saut", min(350, duree * 0.6))
            u.vient_de_marcher = True
            self.pas[depart] = duree
            self.quittees[depart] = self.t + int(duree * 0.8)     # mesuré : 0,6 s derrière un Vagabond
            # Filmé (18 combats) : elle choisit déjà sa cible au moment où elle saute, avec les ennemis
            # là où ils sont à cet instant, et la garde. Personne à portée : elle choisira à l'arrivée.
            u.cible = self.choisir_cible(u)
            u.fin_marche = self.t + duree
            self.prevoir(duree, self.agir, u, jeton)
            return

    def obstacle_voisin(self, u):
        """Filmé : une unité enracinée, sans ennemi à portée, tape l'obstacle cassable à côté d'elle.
        Filmé 8 fois : le plus en avant d'abord. S'il y en a deux, celui de droite devant elle, celui de
        gauche derrière elle. (Pile en face avant la diagonale : estimé.)"""
        cases = [c for c in carre(u.x, u.y) if c in self.pv_terrain and c in self.terrain]
        if not cases:
            return None

        def ordre(c):
            avance, droite = u.devant * (c[1] - u.y), -u.devant * (c[0] - u.x)
            return -avance, abs(droite), -droite if avance > 0 else droite
        return min(cases, key=ordre)

    def deuxieme_cible(self, u, cible):
        """Lobber T2 : choisie dès le début du geste, comme la première (filmé)."""
        autres = [e for e in self.ennemis(u) if e is not cible and self.peut_toucher(u, u.pos, e)]
        if u.cible_2 not in autres:
            u.cible_2 = self.plus_loin(u, autres)[0] if autres else None
        return u.cible_2

    def commencer_attaque(self, u, cible, case=None):
        # Filmé avec le Batter (14 coups de suite, de plus en plus vite) : à chaque pas de 0,05 s,
        # le geste avance de 0,05 s x la vitesse du moment. Le coup part quand l'élan est rempli,
        # et le geste finit un pas après que toute sa durée est remplie.
        vitesse = u.attaque / self.temps_attaque(u)
        elan = ELAN.get(u.nom, u.attaque * ELAN_ESTIME)
        total = u.attaque
        if u.elan_court:
            if not u.vient_de_marcher:
                elan, total = elan - COURT_ELK, total - COURT_ELK
            u.elan_court = False
        if u.nom == "Haymaker" and u.vient_de_marcher:
            elan, total = elan + MARCHE_FOIN, total + MARCHE_FOIN
        u.vient_de_marcher = False
        x, y = case or cible.pos
        avant_coup, duree = au_coup(elan, vitesse), pas_pour(total, vitesse) + PAS
        self.noter("attaque", u.id, x, y, avant_coup, duree)
        u.a_frappe = True
        u.vise = cible
        if cible:
            u.patience = 0        # devant un obstacle, elle se souvient qu'elle était bloquée
            u.retour = None       # filmé : après un combat, elle peut revenir sur ses pas
        if u.nom == "Lobber" and u.a(2) and cible:
            self.deuxieme_cible(u, cible)
        u.heure_coup = self.t + avant_coup
        u.geste = Geste(u.jeton, vitesse, self.t, elan, total, cible, case)
        self.prevoir(avant_coup, self.frapper, u, cible, case, u.jeton)
        self.prevoir(duree, self.agir, u, u.jeton)
        self.prevoir_depart(u)

    def prevoir_depart(self, u):
        """Garden Gnome : l'instant où il peut repartir si sa cible est morte."""
        g = u.geste
        reste = GNOME_LIBRE - (u.attaque - g.total)
        if u.nom == "Garden Gnome" and g.cible and reste > 0:
            self.prevoir(pas_pour(reste, g.vitesse) + PAS, self.repartir, u, g.cible, u.jeton)

    def repartir(self, u, cible, jeton):
        if u.vivant and jeton == u.jeton and not cible.vivant:
            u.jeton += 1
            self.agir(u, u.jeton)

    def changer_rythme(self, u):
        """Filmé deux fois : un bonus ou un malus de vitesse change aussi l'attaque déjà commencée."""
        g = u.geste
        if not u.vivant or not g or g.jeton != u.jeton:
            return
        vitesse = u.attaque / self.temps_attaque(u)
        fait = (self.t - g.depuis) * g.vitesse
        if vitesse == g.vitesse or fait >= g.total:
            return
        u.jeton += 1
        u.geste = Geste(u.jeton, vitesse, self.t, g.elan - fait, g.total - fait, g.cible, g.case)
        if u.heure_coup > self.t:
            avant_coup = max(PAS, au_coup(g.elan - fait, vitesse))
            u.heure_coup = self.t + avant_coup
            self.prevoir(avant_coup, self.frapper, u, g.cible, g.case, u.jeton)
        self.prevoir(pas_pour(g.total - fait, vitesse) + PAS, self.agir, u, u.jeton)
        self.prevoir_depart(u)

    def puissance(self, u):
        """Les dégâts d'une attaque normale, avant les bonus liés à la cible."""
        degats = u.degats + self.somme(u, "degats")
        if u.nom == "Vagabond" and self.isole(u):
            degats *= 2
        if self.gear(u) == "spicy_pepper":
            # Mesuré coup par coup dans 5 films (27 valeurs justes sur 27). Le bonus s'ajoute à part :
            # le Vagabond isolé ne le double pas.
            degats += u.degats * (0.08 + 1.06 * (u.pv_max - u.pv) / u.pv_max)
        return degats

    def bonus_contre(self, u, e, degats):
        """Les bonus qui dépendent de l'ennemi visé."""
        if u.nom == "Archer" and max(abs(u.x - e.x), abs(u.y - e.y)) > 1:
            degats += 3 if u.a(1) else 2
        # x3, mais sans tripler les +5 du Piranha : filmé avec le Slinger, 3 x 3 + 5 = 14.
        if u.nom == "Slinger" and u.a(3) and (e.bouclier or self.somme(e, "defense") > 0):
            degats += 2 * self.puissance(u)
        if u.nom == "Lobber" and u.a(3) and self.a_effet(e, "etourdi"):
            degats *= 3        # notes de la version 1.41 : tout le coup est triplé, bonus de Gear compris
        if u.nom == "Vagabond" and u.a(3) and e.gear:
            degats += 2
        return degats

    def frapper(self, u, cible, case, jeton):
        """Le coup part. Pour un tir, il touche un peu plus tard."""
        # Filmé : deux Batters qui se tuent au même instant meurent tous les deux. Le coup prévu à
        # l'instant même de sa mort part donc quand même.
        meurt = not u.vivant and u.mort_a == self.t and jeton == u.jeton - 1
        if not (u.vivant and jeton == u.jeton or meurt) or self.temps_ecoule:
            return
        if cible:
            cible = u.vise                # elle a pu changer de cible pendant son élan
            if cible and not cible.vivant and u.vivant:
                # Sa cible vient de mourir : pas de dégâts, mais le coup compte (bonus du Batter, mana...).
                u.attaques += 1
                self.apres_attaque(u, cible)
                return
            if not cible or not cible.vivant:
                return
        if cible and u.portee == 1 and not self.peut_toucher(u, u.pos, cible):
            # Vu en vidéo : sa cible s'est téléportée. Le coup part dans le vide, et l'unité
            # choisit tout de suite quoi faire ensuite.
            u.vise = None
            u.jeton += 1
            self.prevoir(0, self.agir, u, u.jeton)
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
            visees = [cible]
            if u.a(2):
                # Vu en vidéo : les 2 tirs partent sur 2 ennemis différents, les plus éloignés.
                # Il garde aussi sa deuxième cible tant qu'elle est à portée.
                visees.append(self.deuxieme_cible(u, cible) or cible)
            for e in visees:
                duree = ((u.x - e.x) ** 2 + (u.y - e.y) ** 2) ** 0.5 * 1000 / VOL["Lobber"]
                self.noter("tir", u.id, u.x, u.y, e.x, e.y, int(duree), "cloche")
                self.prevoir(duree, self.toucher, u, e, degats)
        elif u.portee > 1:
            distance = ((u.x - cible.x) ** 2 + (u.y - cible.y) ** 2) ** 0.5
            duree = distance * 1000 / VOL[u.nom]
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
        # Filmé : elle touche ceux qui sont sur sa ligne quand elle passe, pas au départ du tir.
        touches = []
        for demi_case in range(1, 19):
            self.prevoir(demi_case * 500 / VOL["Hunter"], self.avancer_fleche, u, (u.x, u.y),
                         (dx, dy), demi_case / 2, degats, touches)
        self.noter("tir", u.id, u.x, u.y, u.x + dx * 9, u.y + dy * 9, int(9000 / VOL["Hunter"]), "fleche")

    def avancer_fleche(self, u, depart, sens, parcouru, degats, touches):
        """La flèche du Hunter a fait « parcouru » cases : elle touche ceux qu'elle vient d'atteindre."""
        nouveaux = []
        for e in self.ennemis(u, True):
            avance = (e.x - depart[0]) * sens[0] + (e.y - depart[1]) * sens[1]
            de_cote = abs((e.x - depart[0]) * sens[1] - (e.y - depart[1]) * sens[0])
            if parcouru - 0.75 < avance <= parcouru + 0.01 and de_cote <= 0.5 and e.id not in touches:
                nouveaux.append((avance, e.id))
        nouveaux.sort()
        for _, numero in nouveaux:
            bonus = 2 * len(touches) if u.a(1) else 0
            touches.append(numero)
            self.toucher(u, self.unites[numero], degats + bonus)

    def apres_attaque(self, u, cible):
        """Ce que rapporte chaque attaque : mana, bonus cumulés, soins."""
        if not u.vivant:
            return
        self.gagner_mana(u, 1)
        if u.nom == "Batter":
            self.ajouter_effet(u, "vitesse", 0.14, None, "cumul", None if u.a(2) else 12)
        elif u.nom == "Slinger":
            self.ajouter_effet(u, "vitesse", 0.10 if u.a(1) else 0.07, None, "cumul")
        elif u.nom == "Farmer" and u.attaques % 4 == 0:
            self.prevoir(0, self.soin_du_coup, u, 0.16 if u.a(1) else 0.10, u.a(3))
        elif u.nom == "Beekeeper" and u.a(3) and u.zone and u.zone["fin"] > self.t:
            u.zone["fin"] += 1000
            self.noter("miel", self.zones.index(u.zone), [list(c) for c in u.zone["cases"]],
                       u.zone["fin"])
        gear = self.gear(u)
        if gear == "honey_band_aid":
            self.prevoir(0, self.soin_du_coup, u, 0.03, False)
        elif gear == "turtle_charm":
            for e in u.effets:
                if e[3] == "tortue":
                    e[1] = max(0, e[1] - 0.35)
                    self.noter("effet", u.id, "defense", e[2] if e[1] else self.t, e[1])

    def soin_du_coup(self, u, part, plus):
        """Farmer et Honey Band Aid. Filmé : deux Farmers à 2 PV se tuent, même si ce coup-là les soigne.
        Les dégâts de tout le monde passent donc d'abord, puis les soins, au même instant."""
        if u.vivant and plus:
            self.plus_de_pv_max(u, 2)
        self.soigner(u, u.pv_max * part, u)

    # --- SPECIAL! ---------------------------------------------------------------------

    def special(self, u, reveil=False):
        """Lance le SPECIAL!. Renvoie sa durée, ou None s'il ne peut pas partir."""
        duree = self.temps_attaque(u)
        ennemis = self.par_distance(u, self.ennemis(u))
        avance = REVEIL if reveil and u.nom == "Mossy Elk" else 0
        if u.nom == "Herbalist":
            blesse = min(self.allies(u), key=lambda a: (a.pv / a.pv_max, ecart(u.pos, a.pos)))
            # Filmé deux fois : la potion part après 0,6 s, et le geste entier dure 1,05 s.
            rythme = duree / u.attaque
            duree = 1050 * rythme
            self.prevoir(600 * rythme, self.lancer, u, blesse, "soin",
                         self.potion, u.jeton)
        elif u.nom == "Leafblower":
            if not any([a_portee(u.pos, e.pos, u.portee) for e in ennemis]):
                return None
            self.prevoir(300, self.souffler, u, u.jeton)
        elif u.nom == "Mossy Elk":
            cible = self.choisir_cible(u)
            if not cible:
                return None
            duree = ELAN_ELK + SUITE_ELK - avance
            self.prevoir(ELAN_ELK - avance, self.coup_de_bois, u, cible, u.jeton)
        elif u.nom == "Forest Spirit":
            # Filmé deux fois : l'accélération arrive 0,6 s après le début du geste, qui dure 1 s.
            rythme = duree / u.attaque
            duree = 1000 * rythme
            self.prevoir(0.6 * duree, self.accelerer, u, u.jeton)
        elif u.nom == "Juggernut":
            # Filmé : il ne le lance que s'il voit quelqu'un dans son losange. Sinon il avance d'abord.
            if not any([ecart(u.pos, self.vue(e)) <= (3 if u.a(1) else 2) for e in ennemis]):
                return None
            self.noter("charge", u.id, 1000)
            self.prevoir(1000, self.secousse, u, u.jeton)
            duree = 1300
        elif u.nom == "Assassin":
            if not any([self.cases_libres_autour(e.x, e.y) for e in ennemis]):
                return None
            self.prevoir(650, self.disparaitre, u, u.jeton)      # l'élan, mesuré 3 fois
            duree = 1000                     # mesuré : il attaque 0,35 s après son arrivée
        elif u.nom == "Frog Witch":
            rythme = duree / u.attaque       # filmé avec Sun Dagger : tout va plus vite, même les trous
            if not self.squelettes(u, 600 * rythme):
                return None
            duree = 1000 * rythme            # mesuré entre deux tirs
        elif u.nom == "Hexcaster":
            visees = [e for e in ennemis if not self.a_effet(e, "maudit")]
            if not visees:
                return None
            self.prevoir(ELAN[u.nom] * duree / u.attaque, self.lancer, u, visees[0], "malediction",
                         self.maudire, u.jeton)
            duree += 300                     # mesuré : il recommence à tirer un peu plus tard
        else:
            return None
        self.mot(u, "SPECIAL!")
        # Vu sur les barres de mana (4 unités) : le mana ne retombe à 0 qu'à la fin de l'élan. Ce
        # qui est gagné pendant l'élan est donc perdu.
        elan = {"Leafblower": 700, "Mossy Elk": ELAN_ELK - avance,
                "Assassin": 650, "Juggernut": 1000, "Frog Witch": 0.6 * duree,
                "Forest Spirit": 0.6 * duree}.get(u.nom, ELAN.get(u.nom, u.attaque * ELAN_ESTIME) * duree / u.attaque)
        self.prevoir(min(elan, duree - PAS), self.vider_mana, u, u.jeton)
        return duree

    def trop_tard(self, u, jeton):
        """Vrai si le SPECIAL! est annulé. Filmé : deux Juggernuts qui frappent le sol au même instant
        s'étourdissent tous les deux. Être étourdi à cet instant même n'annule donc rien."""
        return not u.vivant or not (jeton == u.jeton or jeton == u.jeton - 1 and u.etourdi_a == self.t)

    def vider_mana(self, u, jeton):
        if self.trop_tard(u, jeton) if u.nom == "Juggernut" else not u.vivant or jeton != u.jeton:
            return
        u.mana = 0
        self.noter("mana", u.id, 0, u.mana_max)
        if u.nom == "Forest Spirit" and u.a(3):
            self.gagner_mana(u, 1)

    def lancer(self, u, e, genre, effet, jeton):
        """Après l'élan, le tir d'un SPECIAL! part vers sa cible."""
        if not u.vivant or jeton != u.jeton or not e.vivant:
            return
        duree = int(ecart(u.pos, e.pos) * 1000 / VOL[u.nom])
        self.noter("tir", u.id, u.x, u.y, e.x, e.y, duree, genre)
        self.prevoir(duree, effet, u, e)

    def accelerer(self, u, jeton):
        """SPECIAL! du Forest Spirit. Filmé : il passe par-dessus les squelettes et accélère la vraie
        unité la plus proche."""
        if not u.vivant or jeton != u.jeton:
            return
        autres = self.par_distance(u, [a for a in self.allies(u) if a is not u and a.nom not in INVOCATIONS])
        for a in [u] + autres[:2 if u.a(1) else 1]:
            self.ajouter_effet(a, "vitesse", 0.5 if u.a(2) else 0.35, 4000)
            if u.a(3) and a is not u:
                self.gagner_mana(a, 1)

    def souffler(self, u, jeton):
        """Le Leafblower choisit les ennemis les plus proches, même hors de portée. Filmé 3 fois : ni au
        début du geste (il vise des squelettes sortis 0,15 s après), ni au départ des feuilles (il ignore
        un Haymaker redevenu visible 0,5 s après). Entre les deux, 0,3 s est estimé."""
        if u.vivant and jeton == u.jeton:
            for e in self.par_distance(u, self.ennemis(u))[:4 if u.a(2) else 2]:
                self.prevoir(400, self.lancer, u, e, "feuille", self.feuille, jeton)    # départ à 0,7 s : mesuré

    def potion(self, u, blesse):
        cibles = [blesse]
        if u.a(2):
            cibles = [a for a in self.allies(u) if ecart(a.pos, blesse.pos) <= 1]
        for a in cibles:
            if u.a(3):
                self.retirer(a, NEGATIFS)
                a.brule = False
                a.feu += 1
            self.soigner(a, a.pv_max * 0.10, u)
            for n in (1, 2):
                self.prevoir(1000 * n, self.soigner, a, a.pv_max * 0.10, u, True)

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
        """Projette l'ennemi. Filmé 4 fois : il vole au-dessus des haies, des rochers et de l'eau, et retombe
        sur la dernière case libre du trajet. Une unité ou le bord du plateau l'arrêtent."""
        # Filmé : enraciné, un Juggernut prend les dégâts du Mossy Elk mais ne recule pas.
        if self.a_effet(e, "inarretable") or self.a_effet(e, "enracine"):
            return
        sx, sy = signe(e.x - u.x), signe(e.y - u.y)      # vu en vidéo : en diagonale aussi
        arrivee = e.pos
        for pas in range(1, cases + 1):
            c = (e.x + sx * pas, e.y + sy * pas)
            if not (0 <= c[0] < COLONNES and 0 <= c[1] < LIGNES) or c in self.cases:
                break
            if self.terrain.get(c, ".") not in BLOQUE_PASSAGE:
                arrivee = c
        if arrivee != e.pos:
            depart = e.pos
            self.deplacer_vers(e, arrivee, "recule", 600)
            # Filmé : sa case reste prise pendant le vol. Le Mossy Elk contourne, et elle y revient.
            self.quittees[depart] = self.t + POUSSEE
            self.pas[depart] = 0
            self.departs[depart] = self.quittees[depart]
            e.fin_poussee = self.t + POUSSEE
            # Filmé : un Slinger qui la visait annule son tir et cherche ailleurs, sans attendre qu'elle
            # se pose. Un Batter, lui, finit son geste.
            e.vu = e.fin_poussee
            self.perdre_de_vue(e, 2)
            e.jeton += 1                     # le geste en cours est annulé
            e.a_frappe = False
            self.prevoir(POUSSEE, self.agir, e, e.jeton)

    def secousse(self, u, jeton):
        if self.trop_tard(u, jeton):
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

    def disparaitre(self, u, jeton):
        if u.vivant and jeton == u.jeton:
            # Filmé : deux Assassins face à face disparaissent ensemble, et chacun arrive derrière
            # la case que l'autre vient de quitter.
            ensemble = [e for e in self.ennemis(u, True) if e.disparu == self.t]
            arrivees = [e.pos for e in ensemble]
            for e in ensemble:
                e.x, e.y = e.depart
            vus = [e for e in self.ennemis(u, True) if e in ensemble or e in self.ennemis(u)]
            choix = self.choisir_case(u, self.par_distance(u, vus))
            for e, case in zip(ensemble, arrivees):
                e.x, e.y = case
            if choix:
                self.teleporter(u, *choix)

    def teleporter(self, u, e, case):
        self.deplacer_vers(u, case, "teleporte", 200)
        u.disparu = self.t
        u.cible = e
        self.ajouter_effet(u, "invisible", 1, 500)
        u.coup_double = u.a(1)

    def choisir_case(self, u, ennemis):
        """Où l'Assassin réapparaît, et contre qui."""
        # Filmé 18 fois : d'abord dans le dos de l'ennemi, en diagonale, à gauche puis à droite. S'il est
        # contre le bord : à côté de lui, à droite puis à gauche. Sinon devant lui, en diagonale.
        for e in reversed(ennemis):
            def note(c):
                dos, droite = u.devant * (c[1] - e.y), self.droite(u) * (c[0] - e.x)
                return dos, abs(droite), -droite if dos > 0 else droite
            libres = self.cases_libres_autour(e.x, e.y)
            if libres:
                return e, max(libres, key=note)
        return None

    def squelettes(self, u, attente):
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
        self.noter("zone", "trou", choisies, int(attente))
        self.prevoir(attente, self.sortir, u, choisies, u.jeton)
        return True

    def case_libre(self, case):
        return (0 <= case[0] < 5 and 0 <= case[1] < 8 and case not in self.cases
                and case not in self.trous and self.terrain.get(case, ".") not in BLOQUE_PASSAGE)

    def case_de_secours(self, u, prise):
        """Où sort un squelette dont la case est prise ou hors du plateau : sur la case libre la plus
        proche d'elle (1 case autour, puis 2...) et, à égalité, du côté de la cible, puis en avant,
        puis à droite. Vérifié sur 18 placements filmés exprès et sur les anciens films."""
        ennemis = self.par_distance(u, self.ennemis(u))
        but = u.cible if u.cible and u.cible.vivant else ennemis[0] if ennemis else u

        def ordre(c):
            anneau = max(abs(c[0] - prise[0]), abs(c[1] - prise[1]))
            return (anneau, (c[0] - but.x) ** 2 + (c[1] - but.y) ** 2, -u.devant * c[1],
                    -self.droite(u) * c[0])
        libres = [(x, y) for y in range(8) for x in range(5) if self.case_libre((x, y))]
        return min(libres, key=ordre) if libres else None

    def sortir(self, u, choisies, jeton):
        for case in choisies:
            del self.trous[case]
        if not u.vivant or jeton != u.jeton:
            return          # filmé : tuée ou étourdie pendant que les trous s'ouvrent, ils se referment
        for case in choisies:
            if not self.case_libre(case):       # quelqu'un est venu dessus entre-temps
                case = self.case_de_secours(u, case)
            if case:
                self.invoquer("Skeleton", u.camp, case, 14 if u.a(2) else 10, 200)
                # Filmé 3 fois : dès son premier pas, il contourne ceux qui ne bougent pas.
                self.unites[-1].patience = 1

    def invoquer(self, nom, camp, case, pv, attente):
        u = Unite(len(self.unites), nom, camp, case[0], case[1], INVOCATIONS[nom])
        if pv:
            u.pv = u.pv_max = pv
        self.poser(u)
        self.noter("invoque", self.fiche(u))
        self.prevoir(attente, self.agir, u, 0)

    def maudire(self, u, e):
        if u.a(3):
            self.retirer(e, POSITIFS)
            e.bonus_mana += 1      # filmé : le Mossy Elk T2 maudit ne gagne plus que le mana des coups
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

    def bruler(self, u, feu):
        """Sun Dagger : 2 dégâts par seconde."""
        if u.vivant and feu == u.feu:
            if self.gear(u) == "sun_dagger":      # sauf si le Gear est désarmé
                self.blesser(u, 2, None, True)
            self.prevoir(1000, self.bruler, u, feu)

    def rallumer(self):
        """Filmé : si un Herbalist T3 a éteint la brûlure, elle revient (contrôle toutes les 3 s)."""
        for u in self.unites:
            if self.gear(u) == "sun_dagger" and not u.brule:
                u.brule = True
                self.prevoir(1000, self.bruler, u, u.feu)
        self.prevoir(3000, self.rallumer)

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
        for u in self.dans_l_ordre():         # filmé : après la Defense du Bucketeer, avant les roulades
            if u.nom == "Root Wizard":
                self.racines(u)
        self.roulades()

    def dans_l_ordre(self):
        """Au même instant : l'unité la plus proche du centre d'abord (vu en vidéo).

        Encore à égalité : le camp « premier », puis l'ordre de pose (estimé).
        """
        return sorted([u for u in self.unites if u.vivant],
                      key=lambda u: (loin_du_centre(u.pos), u.camp != self.premier, u.id))

    def agir_dans_l_ordre(self, premier):
        """Filmé le 25/12/2026 : pendant tout le combat, pas seulement au départ, les unités qui jouent au même
        instant passent de la plus proche du centre à la plus loin. À égalité, la colonne du milieu d'abord.
        Les squelettes gardent l'ordre de leurs trous (filmé)."""
        groupe = [premier]
        while self.agenda and self.agenda[0][0] == self.t and self.agenda[0][3] == self.agir:
            groupe.append(heapq.heappop(self.agenda)[4])

        def ordre(arguments):
            u = arguments[0]
            return (1, 0, 0) if u.nom == "Skeleton" else (0, loin_du_centre(u.pos), abs(u.x - 2))
        for arguments in sorted(groupe, key=ordre):
            self.agir(*arguments)

    def commencer(self, haymakers):
        """Vu en vidéo : après sa roulade, le Haymaker repart un peu avant les autres."""
        for u in self.dans_l_ordre():
            # Une unité étourdie avant le départ est déjà attendue à la fin de l'étourdissement.
            if ((u.nom == "Haymaker") == haymakers and u.fin_poussee <= self.t
                    and not self.a_effet(u, "etourdi")):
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
                if affiche(u.pv) % 5 == 0:
                    self.noter_pv(u, 0)
                if u.pv <= 0:
                    self.mourir(u)
        self.prevoir(PERTE_FIN, self.perdre_un_pv)

    def camps_vivants(self):
        return sorted(set([u.camp for u in self.unites if u.vivant]))

    def jouer(self):
        """Joue tout le combat et renvoie le camp gagnant (None = égalité)."""
        self.prevoir(100, self.annonce)
        for u in self.unites:
            if self.gear(u) == "sun_dagger":
                self.prevoir(DEBUT + 1000, self.bruler, u, 0)      # filmé
        self.prevoir(100 + RETARD_GEAR + 3000, self.rallumer)
        self.prevoir(DEBUT - AVANCE_FOIN, self.commencer, True)
        self.prevoir(DEBUT, self.commencer, False)
        self.prevoir(CHRONO, self.fin_du_temps)
        while self.agenda:
            self.t, _, _, fonction, arguments = heapq.heappop(self.agenda)
            if fonction == self.agir:
                self.agir_dans_l_ordre(arguments)
            else:
                fonction(*arguments)
            # On finit l'instant en cours : deux unités peuvent tomber en même temps.
            if len(self.camps_vivants()) < 2 and self.agenda[0][0] > self.t:
                break
        vivants = self.camps_vivants()
        return vivants[0] if len(vivants) == 1 else None

    def bilan(self):
        return [{"id": u.id, "nom": u.nom, "camp": u.camp, "pv": affiche(max(0, u.pv)), "pv_max": u.pv_max,
                 "inflige": affiche(u.inflige), "recu": affiche(u.recu), "soigne": affiche(u.soigne),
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
    premier = demande.get("premier", 0)      # dans un match contre Kregg, il est tiré au sort
    combat = Combat(STATS, demande["equipes"], demande.get("carte"), 1, premier)
    gagnants = [combat.jouer()]
    gagnants.append(Combat(STATS, demande["equipes"], demande.get("carte"), 1, 1 - premier, False).jouer())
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
