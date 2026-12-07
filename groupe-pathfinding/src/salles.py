"""Cartes structurées « salles et portes », plus proches d'une carte de jeu.

Les cartes de `Grid.generate` placent les obstacles uniformément au hasard.
Ici, la carte est découpée en salles carrées par des murs pleins ; deux
salles voisines communiquent par une porte. Quelques obstacles isolés
peuvent être semés à l'intérieur des salles.
"""

import random

from src.grid import Grid


def carte_salles(taille, salle=10, porte=2, densite_interieure=0.0, seed=None):
    """Carte carrée `taille` x `taille` en salles de côté `salle - 1` (mur compris : `salle`).

    - un mur plein sur chaque ligne et chaque colonne multiple de `salle` ;
    - entre deux salles voisines, une porte de largeur `porte` placée au hasard ;
    - dans les salles, un obstacle par case avec la probabilité `densite_interieure`,
      jamais juste devant une porte (pour ne pas la boucher).
    La même `seed` donne toujours la même carte.
    """
    if salle < 2 or porte < 1 or porte > salle - 1:
        raise ValueError("il faut salle >= 2 et 1 <= porte <= salle - 1")
    rng = random.Random(seed)
    cells = [[0] * taille for _ in range(taille)]
    murs = list(range(salle, taille, salle))
    for m in murs:
        for i in range(taille):
            cells[m][i] = 1  # mur horizontal
            cells[i][m] = 1  # mur vertical

    # Intervalles [debut, fin) des salles le long d'un axe.
    bandes, debut = [], 0
    for m in murs + [taille]:
        bandes.append((debut, m))
        debut = m + 1

    devant_porte = set()
    for m in murs:
        for d, f in bandes:
            largeur = min(porte, f - d)
            if largeur < 1:
                continue
            p = rng.randrange(d, f - largeur + 1)
            for k in range(p, p + largeur):  # porte dans le mur horizontal m
                cells[m][k] = 0
                devant_porte.update({(m - 1, k), (m + 1, k)})
            q = rng.randrange(d, f - largeur + 1)
            for k in range(q, q + largeur):  # porte dans le mur vertical m
                cells[k][m] = 0
                devant_porte.update({(k, m - 1), (k, m + 1)})

    murs_set = set(murs)
    for r in range(taille):
        for c in range(taille):
            if r in murs_set or c in murs_set or (r, c) in devant_porte:
                continue
            if rng.random() < densite_interieure:
                cells[r][c] = 1
    return Grid(cells)


def densite(grid):
    """Proportion de cases occupées par un obstacle."""
    return sum(map(sum, grid.cells)) / (grid.width * grid.height)
