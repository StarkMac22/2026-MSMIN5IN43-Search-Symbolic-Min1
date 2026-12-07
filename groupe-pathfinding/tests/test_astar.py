from collections import deque

import pytest

from src.astar import astar, manhattan
from src.grid import Grid
from src.verifier import verify_path


def bfs_cost(grid, start, goal):
    """Référence indépendante : BFS donne la distance optimale quand tous les coûts valent 1."""
    if grid.cells[start[0]][start[1]] or grid.cells[goal[0]][goal[1]]:
        return None
    dist = {start: 0}
    file = deque([start])
    while file:
        r, c = file.popleft()
        if (r, c) == goal:
            return dist[goal]
        for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if (
                0 <= nr < grid.height
                and 0 <= nc < grid.width
                and grid.cells[nr][nc] == 0
                and (nr, nc) not in dist
            ):
                dist[(nr, nc)] = dist[(r, c)] + 1
                file.append((nr, nc))
    return None


def test_manhattan():
    assert manhattan((0, 0), (3, 4)) == 7


def test_carte_sans_obstacle():
    g = Grid.generate(10, 10, obstacle_ratio=0.0, seed=0)
    res = astar(g, (0, 0), (9, 9))
    assert res.found
    assert res.cost == 18  # distance de Manhattan
    assert verify_path(g, res.path, (0, 0), (9, 9), res.cost) == []
    assert res.nodes_expanded > 0 and res.time_s >= 0


def test_chemin_avec_detour():
    # Un mur vertical oblige à contourner par la ligne du bas.
    g = Grid([
        [0, 1, 0],
        [0, 1, 0],
        [0, 0, 0],
    ])
    res = astar(g, (0, 0), (0, 2))
    assert res.cost == 6  # Manhattan = 2, mais il faut faire le tour
    assert res.path == [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2)]
    assert verify_path(g, res.path, (0, 0), (0, 2), res.cost) == []


def test_destination_inaccessible():
    # L'arrivée (0, 2) est libre mais entourée d'obstacles.
    g = Grid([
        [0, 1, 0],
        [0, 0, 1],
    ])
    res = astar(g, (0, 0), (0, 2))
    assert not res.found
    assert res.path is None and res.cost == float("inf")


@pytest.mark.parametrize("start, goal", [((0, 1), (0, 0)), ((0, 0), (0, 1)), ((0, 0), (5, 5))])
def test_depart_ou_arrivee_invalide(start, goal):
    g = Grid([[0, 1], [0, 0]])
    res = astar(g, start, goal)
    assert not res.found and res.nodes_expanded == 0


def test_depart_egal_arrivee():
    g = Grid([[0, 0], [0, 0]])
    res = astar(g, (1, 1), (1, 1))
    assert res.path == [(1, 1)]
    assert res.cost == 0


def test_obstacle_dynamique_change_le_chemin():
    g = Grid.generate(5, 5, obstacle_ratio=0.0, seed=0)
    avant = astar(g, (0, 0), (0, 4))
    assert avant.cost == 4
    g.add_obstacle((0, 2))  # bloque la ligne droite
    apres = astar(g, (0, 0), (0, 4))
    assert apres.cost == 6
    assert (0, 2) not in apres.path
    assert verify_path(g, apres.path, (0, 0), (0, 4), apres.cost) == []


@pytest.mark.parametrize("seed", range(50))
def test_optimalite_contre_bfs(seed):
    g = Grid.generate(12, 12, obstacle_ratio=0.25, seed=seed)
    start, goal = (0, 0), (11, 11)
    g.remove_obstacle(start)  # on garantit des extrémités libres
    g.remove_obstacle(goal)
    res = astar(g, start, goal)
    ref = bfs_cost(g, start, goal)
    if ref is None:
        assert not res.found
    else:
        assert res.cost == ref
        assert verify_path(g, res.path, start, goal, res.cost) == []
