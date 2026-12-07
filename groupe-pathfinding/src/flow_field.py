"""Champ de flux (flow field) : une seule recherche pour tous les agents.

Principe :
1. Champ de distances : un BFS lancé DEPUIS la destination donne, pour
   chaque case libre, sa distance exacte à la destination (coût uniforme 1,
   donc BFS = plus court chemin).
2. Champ de directions : chaque case pointe vers un voisin dont la distance
   est inférieure de 1. Suivre les flèches mène donc à la destination par
   un plus court chemin.
3. Un agent n'a plus aucune recherche à faire : il lit la flèche de sa case,
   avance, recommence. Le champ est partagé par tous les agents qui vont
   vers la même destination.
"""

import heapq
import time
from collections import deque
from dataclasses import dataclass

from src.astar import SearchResult
from src.grid import DIRECTIONS

INACCESSIBLE = -1  # distance des cases qui ne mènent pas à la destination


@dataclass
class FlowFieldResult(SearchResult):
    """SearchResult enrichi des mesures du champ de flux.

    - time_s : temps de lecture du chemin de cet agent seulement ;
    - nodes_expanded : 0, car l'agent ne fait aucune recherche.
    """

    build_time_s: float = 0.0  # temps de construction du champ (partagé)


class FlowField:
    """Champs de distances et de directions vers une destination fixe."""

    def __init__(self, grid, goal):
        self.grid = grid
        self.goal = goal
        t0 = time.perf_counter()
        self.rebuild()
        self.build_time_s = time.perf_counter() - t0

    def rebuild(self):
        """Reconstruction complète du champ (repart de zéro)."""
        # distance[r][c] = nombre de pas jusqu'à la destination, ou INACCESSIBLE
        self.distance = [[INACCESSIBLE] * self.grid.width for _ in range(self.grid.height)]
        # next_cell[r][c] = case suivante sur le chemin, ou None
        self.next_cell = [[None] * self.grid.width for _ in range(self.grid.height)]
        self.cells_visited = 0  # nœuds développés par le BFS de construction
        self._build()

    def _build(self):
        """BFS depuis la destination, puis calcul des directions."""
        if not self.grid.is_free(self.goal):
            return  # destination invalide : tout reste INACCESSIBLE

        # 1. Champ de distances (BFS : les cases sortent dans l'ordre des distances).
        gr, gc = self.goal
        self.distance[gr][gc] = 0
        file = deque([self.goal])
        while file:
            r, c = file.popleft()
            self.cells_visited += 1
            for nr, nc in self.grid.neighbors((r, c)):
                if self.distance[nr][nc] == INACCESSIBLE:
                    self.distance[nr][nc] = self.distance[r][c] + 1
                    file.append((nr, nc))

        # 2. Champ de directions.
        for r in range(self.grid.height):
            for c in range(self.grid.width):
                self._set_direction((r, c))

    def _set_direction(self, pos):
        """La case pointe vers son premier voisin (ordre fixe de DIRECTIONS) à distance d - 1."""
        r, c = pos
        d = self.distance[r][c]
        self.next_cell[r][c] = None
        if d <= 0:
            return  # inaccessible, obstacle, ou destination elle-même
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            if self.grid.in_bounds((nr, nc)) and self.distance[nr][nc] == d - 1:
                self.next_cell[r][c] = (nr, nc)
                return

    # ------------------------------------------------------------------
    # Mise à jour incrémentale (obstacles dynamiques)
    # ------------------------------------------------------------------

    def add_obstacle(self, pos):
        """Ajoute un obstacle sur la carte et met à jour le champ."""
        self.grid.add_obstacle(pos)
        return self.update(pos)

    def remove_obstacle(self, pos):
        """Retire un obstacle de la carte et met à jour le champ."""
        self.grid.remove_obstacle(pos)
        return self.update(pos)

    def update(self, pos):
        """Met à jour le champ après un changement de la case `pos` dans la grille.

        Seules les cases dont la distance peut changer sont recalculées.
        Exception : si la case modifiée est la destination elle-même, on
        reconstruit tout (et le résultat l'indique).
        """
        t0 = time.perf_counter()
        if pos == self.goal:
            self.rebuild()
            n, complet = self.grid.width * self.grid.height, True
        else:
            modifiees = self._open(pos) if self.grid.is_free(pos) else self._close(pos)
            # Les directions changent pour les cases modifiées et leurs voisines.
            a_orienter = set(modifiees)
            for r, c in modifiees:
                a_orienter.update((r + dr, c + dc) for dr, dc in DIRECTIONS
                                  if self.grid.in_bounds((r + dr, c + dc)))
            for p in a_orienter:
                self._set_direction(p)
            n, complet = len(modifiees), False
        return {"cases_recalculees": n, "reconstruction_complete": complet,
                "temps_s": time.perf_counter() - t0}

    def _open(self, pos):
        """Une case devient libre : les distances ne peuvent que DIMINUER.

        On donne à la case la distance (meilleur voisin + 1), puis on propage
        en largeur les améliorations depuis elle. Une zone jusque-là coupée
        de la destination peut ainsi redevenir accessible.
        """
        voisins = [self.distance[r][c] for r, c in self.grid.neighbors(pos)
                   if self.distance[r][c] != INACCESSIBLE]
        if not voisins:
            return set()  # case encore coupée de la destination
        self.distance[pos[0]][pos[1]] = min(voisins) + 1
        modifiees = {pos}
        file = deque([pos])
        while file:
            u = file.popleft()
            du = self.distance[u[0]][u[1]]
            for r, c in self.grid.neighbors(u):
                if self.distance[r][c] == INACCESSIBLE or self.distance[r][c] > du + 1:
                    self.distance[r][c] = du + 1
                    modifiees.add((r, c))
                    file.append((r, c))
        return modifiees

    def _close(self, pos):
        """Une case devient obstacle : les distances ne peuvent qu'AUGMENTER.

        Seules les cases dont la chaîne de flèches passait par `pos` (le
        « sous-arbre » de pos) peuvent être touchées : les autres gardent
        un chemin intact. On invalide ce sous-arbre puis on le recalcule
        à partir de ses bords encore valides (Dijkstra limité au sous-arbre,
        car les points de départ n'ont pas tous la même distance).
        """
        # 1. Sous-arbre : cases dont la flèche mène (directement ou non) à pos.
        sous_arbre = {pos}
        file = deque([pos])
        while file:
            u = file.popleft()
            for dr, dc in DIRECTIONS:
                v = (u[0] + dr, u[1] + dc)
                if self.grid.in_bounds(v) and v not in sous_arbre and self.next_cell[v[0]][v[1]] == u:
                    sous_arbre.add(v)
                    file.append(v)

        # 2. Invalidation.
        for r, c in sous_arbre:
            self.distance[r][c] = INACCESSIBLE

        # 3. Points de départ : cases du sous-arbre voisines d'une case valide hors sous-arbre.
        tas = []
        for u in sous_arbre:
            if not self.grid.is_free(u):
                continue
            bords = [self.distance[r][c] for r, c in self.grid.neighbors(u)
                     if (r, c) not in sous_arbre and self.distance[r][c] != INACCESSIBLE]
            if bords:
                self.distance[u[0]][u[1]] = min(bords) + 1
                heapq.heappush(tas, (min(bords) + 1, u))

        # 4. Propagation à l'intérieur du sous-arbre. Les cases jamais atteintes
        # restent INACCESSIBLE : elles sont maintenant coupées de la destination.
        while tas:
            d, u = heapq.heappop(tas)
            if d > self.distance[u[0]][u[1]]:
                continue  # entrée périmée
            for r, c in self.grid.neighbors(u):
                if (r, c) in sous_arbre and (self.distance[r][c] == INACCESSIBLE
                                             or self.distance[r][c] > d + 1):
                    self.distance[r][c] = d + 1
                    heapq.heappush(tas, (d + 1, (r, c)))
        return sous_arbre

    def distance_to_goal(self, pos):
        """Distance de la case à la destination, None si inaccessible ou invalide."""
        if not self.grid.in_bounds(pos):
            return None
        d = self.distance[pos[0]][pos[1]]
        return None if d == INACCESSIBLE else d

    def path_from(self, start):
        """Chemin d'un agent : on suit les flèches jusqu'à la destination.

        Aucune recherche : coût proportionnel à la longueur du chemin.
        """
        t0 = time.perf_counter()
        d = self.distance_to_goal(start)
        if d is None:  # hors carte, obstacle, ou destination inaccessible
            return FlowFieldResult(None, float("inf"), 0, time.perf_counter() - t0, self.build_time_s)

        path = [start]
        pos = start
        # Les distances décroissent strictement de 1 à chaque pas :
        # exactement d pas, donc aucune boucle possible.
        for _ in range(d):
            pos = self.next_cell[pos[0]][pos[1]]
            path.append(pos)
        return FlowFieldResult(path, d, 0, time.perf_counter() - t0, self.build_time_s)


if __name__ == "__main__":
    # Comparaison reproductible : python -m src.flow_field
    import random

    from src.astar import astar
    from src.grid import Grid
    from src.verifier import is_valid_path

    N_AGENTS = 200
    grid = Grid.generate(100, 100, obstacle_ratio=0.2, seed=42)
    libres = [(r, c) for r in range(grid.height) for c in range(grid.width) if grid.is_free((r, c))]
    rng = random.Random(0)
    goal = rng.choice(libres)
    agents = rng.sample([p for p in libres if p != goal], N_AGENTS)

    # A* : une recherche complète par agent.
    t0 = time.perf_counter()
    res_astar = [astar(grid, a, goal) for a in agents]
    total_astar = time.perf_counter() - t0

    # Champ de flux : une construction, puis une lecture par agent.
    t0 = time.perf_counter()
    field = FlowField(grid, goal)
    res_flow = [field.path_from(a) for a in agents]
    total_flow = time.perf_counter() - t0

    valides_astar = sum(r.found and is_valid_path(grid, r.path, a, goal, r.cost) for r, a in zip(res_astar, agents))
    valides_flow = sum(r.found and is_valid_path(grid, r.path, a, goal, r.cost) for r, a in zip(res_flow, agents))
    ratios = [f.cost / a.cost for f, a in zip(res_flow, res_astar) if a.found and a.cost > 0]
    lecture = sum(r.time_s for r in res_flow)

    print(f"Carte 100x100, 20 % d'obstacles, seed 42, {N_AGENTS} agents, destination {goal}")
    print("A*          : prétraitement 0 ms"
          f" | moyen/agent {total_astar / N_AGENTS * 1000:.3f} ms | total {total_astar * 1000:.1f} ms")
    print(f"Flow field  : prétraitement {field.build_time_s * 1000:.1f} ms"
          f" | moyen/agent {lecture / N_AGENTS * 1000:.3f} ms | total {total_flow * 1000:.1f} ms")
    print(f"Nœuds développés : A* {sum(r.nodes_expanded for r in res_astar)} (total),"
          f" flow field {field.cells_visited} (construction unique)")
    print(f"Ratio de qualité flow field / A* : moyen {sum(ratios) / len(ratios):.3f}, max {max(ratios):.3f}")
    print(f"Chemins valides : A* {valides_astar}/{N_AGENTS}, flow field {valides_flow}/{N_AGENTS}")
