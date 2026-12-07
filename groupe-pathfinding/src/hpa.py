"""HPA* (Hierarchical Path-Finding A*) à deux niveaux.

Référence : Botea, Müller & Schaeffer, « Near Optimal Hierarchical
Path-Finding », Journal of Game Development, 2004.

Principe :
1. Prétraitement (une seule fois par carte) :
   - découper la carte en clusters carrés ;
   - trouver les passages (« entrées ») entre clusters voisins ;
   - placer des nœuds de transition sur ces entrées ;
   - relier les nœuds d'un même cluster par leur distance réelle (A* local).
   On obtient un petit graphe abstrait.
2. Requête (pour chaque couple départ/arrivée) :
   - insérer temporairement le départ et l'arrivée dans le graphe abstrait ;
   - chercher un chemin dans le graphe abstrait (A*) ;
   - reconstruire le chemin concret en recollant les morceaux mémorisés.
"""

import heapq
import itertools
import time
from dataclasses import dataclass

from src.astar import SearchResult, astar, manhattan
from src.grid import Grid

# Une entrée d'au moins cette longueur reçoit deux transitions (une à chaque
# bout) au lieu d'une seule au milieu, comme dans l'article original.
LONGUEUR_ENTREE_DOUBLE = 6


@dataclass
class HPAResult(SearchResult):
    """SearchResult enrichi des mesures propres à HPA*.

    - time_s : temps de la requête seule (hors prétraitement) ;
    - nodes_expanded : nœuds développés au total pendant la requête
      (recherche abstraite + A* locaux d'insertion du départ et de l'arrivée).
    """

    preprocessing_time_s: float = 0.0  # temps de construction du graphe abstrait
    abstract_nodes_expanded: int = 0  # nœuds développés dans le graphe abstrait


class HPAStar:
    """Graphe abstrait d'une carte, construit une fois, interrogé plusieurs fois."""

    def __init__(self, grid, cluster_size=10):
        if cluster_size < 1:
            raise ValueError("cluster_size doit être >= 1")
        self.grid = grid
        self.cluster_size = cluster_size
        # Nombre de clusters par colonne / par ligne (arrondi au supérieur :
        # les clusters du bord sont plus petits si la carte n'est pas divisible).
        self.n_cluster_rows = -(-grid.height // cluster_size)
        self.n_cluster_cols = -(-grid.width // cluster_size)

        # Graphe abstrait : graph[noeud] = {voisin: coût}
        self.graph = {}
        # Chemin concret de chaque arête : paths[(a, b)] = [a, ..., b]
        self.paths = {}
        # Nœuds de transition de chaque cluster
        self.cluster_nodes = {}
        # Sous-grille de chaque cluster, pour lancer A* localement
        self._sub_grids = {}

        t0 = time.perf_counter()
        self._build()
        self.preprocessing_time_s = time.perf_counter() - t0

    # ------------------------------------------------------------------
    # Outils sur les clusters
    # ------------------------------------------------------------------

    def cluster_of(self, pos):
        """Indice (ligne, colonne) du cluster contenant la case."""
        return (pos[0] // self.cluster_size, pos[1] // self.cluster_size)

    def cluster_bounds(self, cluster):
        """Limites (r0, r1, c0, c1) du cluster, bornes hautes exclues."""
        s = self.cluster_size
        r0, c0 = cluster[0] * s, cluster[1] * s
        return r0, min(r0 + s, self.grid.height), c0, min(c0 + s, self.grid.width)

    def _local_path(self, cluster, a, b):
        """Plus court chemin de a à b SANS sortir du cluster (A* sur la sous-grille).

        Retourne (chemin en coordonnées globales ou None, nœuds développés).
        """
        r0, _, c0, _ = self.cluster_bounds(cluster)
        res = astar(self._sub_grids[cluster], (a[0] - r0, a[1] - c0), (b[0] - r0, b[1] - c0))
        if not res.found:
            return None, res.nodes_expanded
        return [(r + r0, c + c0) for r, c in res.path], res.nodes_expanded

    # ------------------------------------------------------------------
    # Prétraitement
    # ------------------------------------------------------------------

    def _build(self):
        clusters = [(i, j) for i in range(self.n_cluster_rows) for j in range(self.n_cluster_cols)]
        for cl in clusters:
            r0, r1, c0, c1 = self.cluster_bounds(cl)
            self._sub_grids[cl] = Grid([ligne[c0:c1] for ligne in self.grid.cells[r0:r1]])
            self.cluster_nodes[cl] = set()

        # 1. Entrées entre chaque cluster et ses voisins de droite et du bas.
        for i, j in clusters:
            if j + 1 < self.n_cluster_cols:
                self._add_entrances((i, j), (i, j + 1))
            if i + 1 < self.n_cluster_rows:
                self._add_entrances((i, j), (i + 1, j))

        # 2. Arêtes internes : distance réelle entre chaque paire de nœuds du cluster.
        for cl in clusters:
            nodes = sorted(self.cluster_nodes[cl])
            for k, a in enumerate(nodes):
                for b in nodes[k + 1:]:
                    path, _ = self._local_path(cl, a, b)
                    if path is not None:
                        self._add_edge(a, b, path)

    def _add_entrances(self, cl_a, cl_b):
        """Trouve les entrées sur la frontière entre deux clusters voisins.

        Une entrée est une suite maximale de paires de cases face à face,
        libres des deux côtés de la frontière.
        """
        r0, r1, c0, c1 = self.cluster_bounds(cl_a)
        if cl_b[1] > cl_a[1]:  # voisin à droite : frontière verticale
            paires = [((r, c1 - 1), (r, c1)) for r in range(r0, r1)]
        else:  # voisin en dessous : frontière horizontale
            paires = [((r1 - 1, c), (r1, c)) for c in range(c0, c1)]

        segment = []
        for a, b in paires + [(None, None)]:  # sentinelle pour fermer le dernier segment
            if a is not None and self.grid.is_free(a) and self.grid.is_free(b):
                segment.append((a, b))
            elif segment:
                self._add_transitions(segment, cl_a, cl_b)
                segment = []

    def _add_transitions(self, segment, cl_a, cl_b):
        """Place une transition au milieu (entrée courte) ou deux aux bouts (entrée longue)."""
        if len(segment) >= LONGUEUR_ENTREE_DOUBLE:
            choisies = [segment[0], segment[-1]]
        else:
            choisies = [segment[len(segment) // 2]]
        for a, b in choisies:
            self.cluster_nodes[cl_a].add(a)
            self.cluster_nodes[cl_b].add(b)
            self._add_edge(a, b, [a, b])  # arête inter-cluster de coût 1

    def _add_edge(self, a, b, path):
        """Ajoute l'arête a <-> b dans les deux sens avec son chemin concret."""
        cost = len(path) - 1
        if cost < self.graph.setdefault(a, {}).get(b, float("inf")):
            self.graph[a][b] = cost
            self.graph.setdefault(b, {})[a] = cost
            self.paths[(a, b)] = path
            self.paths[(b, a)] = path[::-1]

    # ------------------------------------------------------------------
    # Requête
    # ------------------------------------------------------------------

    def find_path(self, start, goal):
        """Cherche un chemin de start à goal via le graphe abstrait."""
        t0 = time.perf_counter()

        def resultat(path, expanded, abstract_expanded):
            cost = len(path) - 1 if path else float("inf")
            return HPAResult(
                path, cost, expanded, time.perf_counter() - t0,
                self.preprocessing_time_s, abstract_expanded,
            )

        if not self.grid.is_free(start) or not self.grid.is_free(goal):
            return resultat(None, 0, 0)
        if start == goal:
            return resultat([start], 0, 0)

        # Arêtes temporaires de la requête : elles ne modifient pas self.graph,
        # le graphe abstrait reste donc réutilisable pour les requêtes suivantes.
        extra = {}  # extra[noeud] = {voisin: coût}
        extra_paths = {}
        expanded = 0

        def ajouter(a, b, path):
            extra.setdefault(a, {})[b] = len(path) - 1
            extra_paths[(a, b)] = path

        # Insertion : start -> nœuds de son cluster, nœuds du cluster de goal -> goal.
        cl_s, cl_g = self.cluster_of(start), self.cluster_of(goal)
        for n in self.cluster_nodes[cl_s]:
            path, e = self._local_path(cl_s, start, n)
            expanded += e
            if path:
                ajouter(start, n, path)
        for n in self.cluster_nodes[cl_g]:
            path, e = self._local_path(cl_g, n, goal)
            expanded += e
            if path:
                ajouter(n, goal, path)
        # Même cluster : on autorise aussi le chemin direct à l'intérieur du cluster.
        if cl_s == cl_g:
            path, e = self._local_path(cl_s, start, goal)
            expanded += e
            if path:
                ajouter(start, goal, path)

        abstract_path, abstract_expanded = self._abstract_search(start, goal, extra)
        expanded += abstract_expanded
        if abstract_path is None:
            return resultat(None, expanded, abstract_expanded)

        # Raffinement : on recolle les chemins concrets de chaque arête abstraite.
        concret = [start]
        for a, b in zip(abstract_path, abstract_path[1:]):
            morceau = extra_paths.get((a, b)) or self.paths[(a, b)]
            concret.extend(morceau[1:])  # [1:] évite de dupliquer la case de jonction
        return resultat(concret, expanded, abstract_expanded)

    def _abstract_search(self, start, goal, extra):
        """A* sur le graphe abstrait (coûts pondérés, heuristique de Manhattan).

        Manhattan reste admissible : chaque arête coûte au moins la distance
        de Manhattan entre ses extrémités.
        """
        g = {start: 0}
        parent = {start: None}
        compteur = itertools.count()
        file = [(manhattan(start, goal), next(compteur), start)]
        fermes = set()
        expanded = 0

        while file:
            _, _, n = heapq.heappop(file)
            if n in fermes:
                continue
            if n == goal:
                chemin = []
                while n is not None:
                    chemin.append(n)
                    n = parent[n]
                return chemin[::-1], expanded
            fermes.add(n)
            expanded += 1
            voisins = list(self.graph.get(n, {}).items()) + list(extra.get(n, {}).items())
            for v, cout in voisins:
                nouveau_g = g[n] + cout
                if nouveau_g < g.get(v, float("inf")):
                    g[v] = nouveau_g
                    parent[v] = n
                    heapq.heappush(file, (nouveau_g + manhattan(v, goal), next(compteur), v))
        return None, expanded


def quality_ratio(hpa_cost, astar_cost):
    """Ratio de qualité du chemin : 1.0 = optimal, 1.1 = 10 % plus long que A*."""
    if astar_cost == 0:
        return 1.0
    return hpa_cost / astar_cost


if __name__ == "__main__":
    # Petite mesure reproductible : python -m src.hpa
    import random

    grid = Grid.generate(100, 100, obstacle_ratio=0.2, seed=42)
    hpa = HPAStar(grid, cluster_size=10)
    libres = [(r, c) for r in range(grid.height) for c in range(grid.width) if grid.is_free((r, c))]
    rng = random.Random(0)

    ratios, t_hpa, t_astar, n_hpa, n_astar = [], [], [], [], []
    for _ in range(200):
        s, g = rng.sample(libres, 2)
        ref = astar(grid, s, g)
        res = hpa.find_path(s, g)
        if ref.found and res.found:
            ratios.append(quality_ratio(res.cost, ref.cost))
            t_hpa.append(res.time_s)
            t_astar.append(ref.time_s)
            n_hpa.append(res.nodes_expanded)
            n_astar.append(ref.nodes_expanded)

    moy = lambda xs: sum(xs) / len(xs)
    print(f"Carte 100x100, 20 % d'obstacles, seed 42, clusters 10x10")
    print(f"Graphe abstrait : {len(hpa.graph)} nœuds, prétraitement {hpa.preprocessing_time_s * 1000:.1f} ms")
    print(f"Requêtes avec chemin : {len(ratios)} / 200")
    print(f"Ratio de qualité : moyen {moy(ratios):.3f}, max {max(ratios):.3f}")
    print(f"Temps moyen par requête : HPA* {moy(t_hpa) * 1000:.2f} ms, A* {moy(t_astar) * 1000:.2f} ms")
    print(f"Nœuds développés moyens : HPA* {moy(n_hpa):.0f}, A* {moy(n_astar):.0f}")
