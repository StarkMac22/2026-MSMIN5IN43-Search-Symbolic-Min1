"""Représentation d'une carte en grille 2D.

Convention :
- une position est un tuple (ligne, colonne) ;
- 0 = case libre, 1 = obstacle.
"""

import random

LIBRE = 0
OBSTACLE = 1

# Déplacements autorisés : haut, bas, gauche, droite (4-connexité).
DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


class Grid:
    """Carte en grille : une liste de lignes, chaque ligne une liste de 0/1."""

    def __init__(self, cells):
        self.cells = [list(ligne) for ligne in cells]  # copie défensive
        self.height = len(self.cells)
        self.width = len(self.cells[0]) if self.cells else 0

    @classmethod
    def generate(cls, width, height, obstacle_ratio=0.2, seed=None):
        """Génère une carte aléatoire.

        Chaque case devient un obstacle avec la probabilité `obstacle_ratio`.
        La même `seed` produit toujours la même carte (reproductibilité).
        """
        if not 0.0 <= obstacle_ratio <= 1.0:
            raise ValueError("obstacle_ratio doit être compris entre 0 et 1")
        rng = random.Random(seed)  # générateur local : n'affecte pas le reste du programme
        cells = [
            [OBSTACLE if rng.random() < obstacle_ratio else LIBRE for _ in range(width)]
            for _ in range(height)
        ]
        return cls(cells)

    def in_bounds(self, pos):
        """Vrai si la position est dans les limites de la carte."""
        r, c = pos
        return 0 <= r < self.height and 0 <= c < self.width

    def is_free(self, pos):
        """Vrai si la case est dans la carte et n'est pas un obstacle."""
        return self.in_bounds(pos) and self.cells[pos[0]][pos[1]] == LIBRE

    def neighbors(self, pos):
        """Liste des voisins accessibles dans les 4 directions."""
        r, c = pos
        return [(r + dr, c + dc) for dr, dc in DIRECTIONS if self.is_free((r + dr, c + dc))]

    def add_obstacle(self, pos):
        """Place dynamiquement un obstacle sur la case."""
        self._set(pos, OBSTACLE)

    def remove_obstacle(self, pos):
        """Libère dynamiquement la case."""
        self._set(pos, LIBRE)

    def _set(self, pos, value):
        if not self.in_bounds(pos):
            raise ValueError(f"position hors de la carte : {pos}")
        self.cells[pos[0]][pos[1]] = value

    def __str__(self):
        """Affichage texte : '.' libre, '#' obstacle (utile pour déboguer)."""
        return "\n".join("".join("#" if v else "." for v in ligne) for ligne in self.cells)
