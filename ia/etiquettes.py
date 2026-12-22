"""Les tags des unités : leur rôle, leurs capacités (lues dans les textes du jeu) et leur comportement (statistiques)."""

import re

import monde

FICHES = monde.stockage.charger()["tricksters"]

ROLES = monde.stockage.lire_json("tags.json", {})["roles"]
# Capacité : le mot anglais qui la trahit dans les textes du jeu, et son explication.
CAPACITES = {
    "GO!": (r"GO!", "Un effet au tout début du combat"),
    "SPECIAL!": (r"SPECIAL!", "Un sort qui coûte du mana"),
    "CRUSH!": (r"CRUSH!", "Un effet quand elle élimine un ennemi"),
    "WOUNDED!": (r"WOUNDED!", "Un effet quand elle tombe sous la moitié de ses PV"),
    "REVENGE!": (r"REVENGE!", "Un effet à sa mort"),
    "Soin": (r"(?<!Anti-)\bHeal\b|Healing \d", "Rend des PV"),
    "Étourdit": (r"\bStun(?!ned)", "Empêche l'ennemi d'agir"),
    "Enracine": (r"\bRoot(s|ing|ed)?\b(?! Wizard)", "Empêche l'ennemi de bouger"),
    "Provoque": (r"Taunt", "Attire les attaques"),
    "Pousse": (r"Push", "Fait reculer l'ennemi"),
    "Désarme": (r"Disarm", "Empêche l'ennemi d'attaquer"),
    "Maudit": (r"Hex\b", "Pose un maléfice"),
    "Accélère": (r"(?<!-20% Attack )Speed", "Va plus vite, ou accélère ses alliés"),
    "Protège": (r"Defense|Shield", "Gagne ou donne de la défense ou un bouclier"),
    "Zone": (r"area|surrounding|pierce|within \d|in the way|Fields", "Touche plusieurs cases"),
    "Se déplace": (r"Roll|teleport", "Traverse le plateau d'un coup"),
    "Invisible": (r"Invisib", "Peut disparaître"),
    "Invoque": (r"Summon", "Fait apparaître des alliés"),
    "Monte en puissance": (r"[Ss]tack (\+|up)|until the end of the round|Every \d attacks, gain", "Devient plus forte au fil du combat"),
}


def capacites(nom):
    """{capacité: "" si elle l'a toujours, sinon l'amélioration qui la donne (T1, T2, T3)}."""
    f, trouvees = FICHES[nom], {}
    for tag, (mot, _) in CAPACITES.items():
        for cle, ou in (("passif", ""), ("passif2", ""), ("t1", "T1"), ("t2", "T2"), ("t3", "T3")):
            # « Deals 3X DMG to enemies with Defense » parle de l'ennemi, pas d'elle.
            texte = re.sub(r"(enemies|units) with [^.]*|to stunned units", "", f[cle] or "", flags=re.I)
            if re.search(mot, texte):
                trouvees[tag] = ou
                break
    return trouvees


def fiche(nom):
    f = FICHES[nom]
    portee = "Contact" if f["portee"] <= 1 else "Moyenne portée" if f["portee"] <= 4 else "Longue portée"
    return {"role": next(r for r, noms in ROLES.items() if nom in noms), "portee": portee, "cout": f["cout"], "capacites": capacites(nom)}
