"""La liste des informations à relever dans le jeu.

Pour ajouter une question au site, il suffit d'ajouter une ligne ici.
Chaque champ est un dictionnaire :
  cle      : le nom utilisé dans le fichier JSON
  nom      : le texte affiché sur le site
  type     : "entier", "nombre" (à virgule), "texte" ou "choix"
  aide     : une explication courte
  requis   : True si l'étape 2 (le combat) en a besoin
"""

# Les Tricksters visibles dans le Tactics Hub (v1.41), dans l'ordre du jeu.
# Nugget n'y est pas : ce n'est pas une unité.
TRICKSTERS = [
    "Batter", "Bucketeer", "Archer", "Garden Gnome", "Haymaker", "Farmer",
    "Dart Thrower", "Slinger", "Woodcarver", "Scarecrow", "Herbalist",
    "Leafblower", "Mossy Elk", "Forest Spirit", "Hunter", "Seedling",
    "Juggernut", "Assassin", "Vagabond", "Frog Witch", "Beekeeper",
    "Hexcaster", "Lobber", "Root Wizard",
]

# Nombre de Tricksters complets nécessaires pour commencer l'étape 2.
TRICKSTERS_MINIMUM = 3


def texte(cle, nom, aide="", requis=False):
    """Raccourci pour écrire un champ de type texte sur une ligne."""
    return {"cle": cle, "nom": nom, "type": "texte", "aide": aide, "requis": requis}


def nombre(cle, nom, aide="", requis=False, type="nombre"):
    """Raccourci pour écrire un champ de type nombre sur une ligne."""
    return {"cle": cle, "nom": nom, "type": type, "aide": aide, "requis": requis}


# Les règles générales, rangées par section.
SECTIONS = {
    "plateau": {
        "titre": "Plateau",
        "champs": [
            {"cle": "forme", "nom": "Forme des cases", "type": "choix", "requis": True,
             "options": ["carrées", "hexagonales", "autre"], "aide": ""},
            nombre("colonnes", "Colonnes", requis=True, type="entier"),
            nombre("lignes", "Lignes", "Les deux camps compris.", requis=True, type="entier"),
            texte("zone_placement", "Zone de placement", "Où as-tu le droit de poser tes unités ?", True),
            texte("calcul_portee", "Calcul de la portée"),
            texte("notes", "Notes"),
        ],
    },
    "manche": {
        "titre": "Déroulement d'une manche",
        "champs": [
            texte("deck", "Contenu du deck"),
            texte("ressources", "Ressources", "Combien en reçoit-on à chaque manche, et pour quoi faire ?", True),
            texte("unites", "Nombre d'unités", "Combien peut-on en poser, manche par manche ?", True),
            texte("victoire", "Condition de victoire", "Comment gagne-t-on une manche ? Et le match ?", True),
            texte("temps_limite", "Temps limite du combat", "Que se passe-t-il si le combat dure trop longtemps ?"),
        ],
    },
    "comportement": {
        "titre": "Ciblage et déplacement",
        "champs": [
            texte("ciblage", "Choix de la cible", "L'ennemi le plus proche ? Et en cas d'égalité ?", True),
            texte("changement_cible", "Changement de cible", "Une unité garde-t-elle sa cible jusqu'à sa mort ?", True),
            texte("deplacement", "Déplacement", "Case par case ? En diagonale ? Peut-on traverser les alliés ?", True),
            texte("ligne_de_vue", "Ligne de vue", "Qu'est-ce qui bloque un tir ?"),
            texte("mana", "Gain de mana", "Par coup donné ? Par coup reçu ? Avec le temps ?"),
            texte("bonus_vitesse", "Bonus de vitesse"),
            texte("arrondis", "Arrondis"),
        ],
    },
    "mots_cles": {
        "titre": "Mots-clés du jeu",
        "champs": [
            texte("go", "GO!"), texte("special", "SPECIAL!"), texte("crush", "CRUSH!"),
            texte("wounded", "WOUNDED!"), texte("revenge", "REVENGE!"),
            texte("healthy", "Healthy"), texte("isolated", "Isolated"),
            texte("speed", "Speed"), texte("slow", "Slow"),
            texte("defense", "Defense"), texte("shield", "Shield"),
            texte("unstoppable", "Unstoppable"), texte("taunt", "Taunt"),
            texte("root", "Root"), texte("disarm", "Disarm"), texte("stun", "Stun"),
            texte("hex", "Hex"), texte("burn", "Burn"), texte("invisible", "Invisible"),
            texte("anti_heal", "Anti-Heal"),
        ],
    },
    "terrain": {
        "titre": "Terrain",
        "champs": [
            texte("haie", "Haie", "Bloque le passage ? Bloque les tirs ? Destructible ?"),
            texte("rocher", "Rocher"), texte("eau", "Eau"), texte("ronces", "Ronces"),
            texte("baril_jaune", "Baril jaune"), texte("baril_rouge", "Baril rouge"),
        ],
    },
    "gears": {
        "titre": "Gears",
        # Les noms viennent du fan kit officiel.
        "champs": [
            texte("acorn_bomb", "Acorn Bomb"), texte("frog_charm", "Frog Charm"),
            texte("honey_band_aid", "Honey Band Aid"), texte("magical_hourglass", "Magical Hourglass"),
            texte("piranha", "Piranha"), texte("shadow_veil", "Shadow Veil"),
            texte("shell_sprout", "Shell Sprout"), texte("spicy_pepper", "Spicy Pepper"),
            texte("strawman", "Strawman"), texte("sun_dagger", "Sun Dagger"),
            texte("turtle_charm", "Turtle Charm"),
        ],
    },
}

# Les informations à relever pour chaque Trickster, rangées par groupe.
GROUPES_TRICKSTER = {
    "Stats de base": [
        nombre("cout", "Coût"),
        nombre("vie", "PV", requis=True),
        nombre("amelioration_vie", "PV gagnés par amélioration",
               "Le nombre vert à côté des PV. Le même pour T1, T2 et T3."),
        nombre("degats", "Dégâts", requis=True),
        nombre("intervalle_attaque", "Secondes entre deux coups", requis=True),
        nombre("portee", "Portée", "1 = les 8 cases autour.", True),
        nombre("mana_depart", "Mana au départ"),
        nombre("mana_max", "Mana nécessaire", "0 = cette unité n'utilise pas de mana."),
        nombre("intervalle_deplacement", "Secondes pour avancer d'une case",
               "À mesurer en vidéo : durée ÷ cases parcourues. 0 si l'unité ne bouge pas.", True),
    ],
    "Passif": [
        texte("passif_nom", "Nom"),
        texte("passif", "Effet", "Le texte exact du jeu.", True),
        texte("passif2_nom", "Nom du 2e passif", "Seulement Mossy Elk et Juggernut."),
        texte("passif2", "Effet du 2e passif"),
    ],
    "T1": [texte("t1_nom", "Nom"), texte("t1", "Effet")],
    "T2": [texte("t2_nom", "Nom"), texte("t2", "Effet")],
    "T3": [texte("t3_nom", "Nom"), texte("t3", "Effet")],
    "Divers": [
        texte("source", "Origine des valeurs"),
        texte("notes", "Notes"),
    ],
}

# La même chose à plat, plus pratique pour lire et vérifier.
CHAMPS_TRICKSTER = [champ for groupe in GROUPES_TRICKSTER.values() for champ in groupe]

# Les lettres utilisées pour dessiner les cartes dans donnees/cartes.json.
TERRAINS = {
    ".": "empty tile", "H": "hedge", "E": "water", "R": "rock",
    "P": "brambles", "J": "yellow barrel", "X": "red barrel",
}
