"""Vérificateur de chemin indépendant des algorithmes de recherche.

Il ne réutilise ni A* ni les méthodes de Grid : il lit directement
`grid.cells`, afin qu'une erreur dans le code testé ne puisse pas
se propager au vérificateur.
"""


def verify_path(grid, path, start, goal, claimed_cost=None):
    """Retourne la liste des erreurs trouvées (liste vide = chemin valide)."""
    if not path:
        return ["chemin vide ou absent"]

    erreurs = []
    if path[0] != start:
        erreurs.append(f"le chemin commence en {path[0]} au lieu de {start}")
    if path[-1] != goal:
        erreurs.append(f"le chemin se termine en {path[-1]} au lieu de {goal}")

    for r, c in path:
        if not (0 <= r < len(grid.cells) and 0 <= c < len(grid.cells[0])):
            erreurs.append(f"position hors de la carte : {(r, c)}")
        elif grid.cells[r][c] != 0:
            erreurs.append(f"le chemin traverse un obstacle en {(r, c)}")

    # Un déplacement valide change exactement une coordonnée de 1.
    for a, b in zip(path, path[1:]):
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
            erreurs.append(f"déplacement invalide de {a} vers {b}")

    # Coût réel = nombre de déplacements (coût uniforme 1).
    cout_reel = len(path) - 1
    if claimed_cost is not None and claimed_cost != cout_reel:
        erreurs.append(f"coût annoncé {claimed_cost} différent du coût réel {cout_reel}")

    return erreurs


def is_valid_path(grid, path, start, goal, claimed_cost=None):
    """Raccourci booléen de verify_path."""
    return not verify_path(grid, path, start, goal, claimed_cost)
