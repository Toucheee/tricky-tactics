"""Le dessin de la portée d'une unité."""

from combat import COLONNES, LIGNES, a_portee


def dessiner_portee(portee, unite=(2, 6)):
    """Renvoie les lignes du plateau : "U" = l'unité, "o" = à portée, "." = trop loin."""
    dessin = []
    for ligne in range(LIGNES):
        texte = ""
        for colonne in range(COLONNES):
            if (colonne, ligne) == unite:
                texte += "U"
            else:
                texte += "o" if a_portee(unite, (colonne, ligne), portee) else "."
        dessin.append(texte)
    return dessin
