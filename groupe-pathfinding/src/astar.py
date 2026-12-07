"""A* classique sur grille 4-connexe : baseline optimale du projet."""

import heapq
import itertools
import time
from dataclasses import dataclass


@dataclass
class SearchResult:
    """Résultat d'une recherche de chemin."""

    path: list | None  # liste de positions du départ à l'arrivée, None si aucun chemin
    cost: float  # nombre de déplacements (coût uniforme 1), inf si aucun chemin
    nodes_expanded: int  # nombre de nœuds retirés de la file et développés
    time_s: float  # temps de calcul en secondes

    @property
    def found(self):
        return self.path is not None


def manhattan(a, b):
    """Heuristique admissible et cohérente pour des déplacements 4-connexes de coût 1."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(grid, start, goal):
    """Cherche un plus court chemin de `start` à `goal` sur `grid`."""
    t0 = time.perf_counter()

    # Départ ou arrivée hors carte / sur un obstacle : aucun chemin possible.
    if not grid.is_free(start) or not grid.is_free(goal):
        return SearchResult(None, float("inf"), 0, time.perf_counter() - t0)

    # g[n] = meilleur coût connu depuis le départ ; parent[n] sert à reconstruire le chemin.
    g = {start: 0}
    parent = {start: None}
    # Compteur pour départager les égalités de f sans comparer les positions.
    compteur = itertools.count()
    # File de priorité : (f = g + h, ordre d'insertion, position)
    file = [(manhattan(start, goal), next(compteur), start)]
    fermes = set()
    nodes_expanded = 0

    while file:
        _, _, courant = heapq.heappop(file)
        if courant in fermes:
            continue  # entrée périmée : ce nœud a déjà été développé avec un meilleur g
        if courant == goal:
            # Couvre aussi le cas départ == arrivée (chemin [start], coût 0).
            return SearchResult(
                _reconstruire(parent, goal), g[goal], nodes_expanded, time.perf_counter() - t0
            )
        fermes.add(courant)
        nodes_expanded += 1

        for voisin in grid.neighbors(courant):
            nouveau_g = g[courant] + 1  # coût uniforme
            if nouveau_g < g.get(voisin, float("inf")):
                g[voisin] = nouveau_g
                parent[voisin] = courant
                heapq.heappush(file, (nouveau_g + manhattan(voisin, goal), next(compteur), voisin))

    # File vide sans atteindre l'arrivée : arrivée inaccessible.
    return SearchResult(None, float("inf"), nodes_expanded, time.perf_counter() - t0)


def _reconstruire(parent, goal):
    """Remonte les parents depuis l'arrivée puis inverse la liste."""
    chemin = []
    n = goal
    while n is not None:
        chemin.append(n)
        n = parent[n]
    return chemin[::-1]
