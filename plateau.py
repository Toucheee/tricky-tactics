"""Les distances sur le plateau (servira aussi au combat, étape 2)."""

COLONNES, LIGNES = 5, 8


def a_portee(depart, arrivee, portee):
    """Dit si la case « arrivee » est à portée. Une case = (colonne, ligne).

    Règle déduite des zones en pointillés du Tactics Hub :
      portée 1 (contact) : les 8 cases autour, diagonales comprises ;
      portée 2 et plus   : écart en colonnes + écart en lignes <= portée.
    """
    colonnes = abs(depart[0] - arrivee[0])
    lignes = abs(depart[1] - arrivee[1])
    if portee == 1:
        return max(colonnes, lignes) <= 1
    return colonnes + lignes <= portee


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
