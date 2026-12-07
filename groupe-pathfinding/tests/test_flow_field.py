import pytest

from src.astar import SearchResult, astar
from src.flow_field import FlowField
from src.grid import Grid
from src.verifier import verify_path


def check(grid, res, start, goal):
    """Le chemin doit passer le vérificateur indépendant."""
    assert res.found
    assert verify_path(grid, res.path, start, goal, res.cost) == []


def test_carte_sans_obstacle():
    g = Grid.generate(10, 10, 0.0, seed=0)
    field = FlowField(g, (9, 9))
    res = field.path_from((0, 0))
    check(g, res, (0, 0), (9, 9))
    assert res.cost == 18
    assert field.cells_visited == 100  # toutes les cases sont atteintes


def test_carte_avec_obstacles():
    g = Grid([
        [0, 1, 0],
        [0, 1, 0],
        [0, 0, 0],
    ])
    res = FlowField(g, (0, 2)).path_from((0, 0))
    check(g, res, (0, 0), (0, 2))
    assert res.cost == 6


def test_champ_de_distances():
    g = Grid([
        [0, 1, 0],
        [0, 0, 0],
    ])
    field = FlowField(g, (0, 0))
    assert field.distance_to_goal((0, 0)) == 0
    assert field.distance_to_goal((1, 2)) == 3
    assert field.distance_to_goal((0, 2)) == 4
    assert field.distance_to_goal((0, 1)) is None  # obstacle


def test_destination_inaccessible():
    g = Grid([
        [0, 1, 0],
        [0, 0, 1],
    ])
    field = FlowField(g, (0, 2))  # destination emmurée
    res = field.path_from((0, 0))
    assert not res.found and res.cost == float("inf")


@pytest.mark.parametrize("goal", [(0, 1), (9, 9)])  # obstacle, hors carte
def test_destination_invalide(goal):
    field = FlowField(Grid([[0, 1], [0, 0]]), goal)
    assert not field.path_from((0, 0)).found


@pytest.mark.parametrize("start", [(0, 1), (-1, 0), (5, 5)])  # obstacle, hors carte
def test_depart_invalide(start):
    field = FlowField(Grid([[0, 1], [0, 0]]), (1, 1))
    assert not field.path_from(start).found


def test_depart_egal_arrivee():
    res = FlowField(Grid([[0, 0], [0, 0]]), (1, 1)).path_from((1, 1))
    assert res.path == [(1, 1)] and res.cost == 0


def test_resultat_compatible_searchresult():
    res = FlowField(Grid.generate(10, 10, 0.0, seed=0), (0, 0)).path_from((5, 5))
    assert isinstance(res, SearchResult)
    assert res.build_time_s > 0 and res.time_s >= 0
    assert res.nodes_expanded == 0  # aucune recherche par agent


def test_plusieurs_agents_meme_destination():
    g = Grid.generate(30, 30, 0.2, seed=7)
    goal = (15, 15)
    g.remove_obstacle(goal)
    field = FlowField(g, goal)
    agents = [(r, c) for r in range(0, 30, 3) for c in range(0, 30, 3) if g.is_free((r, c))]
    trouves = 0
    for a in agents:
        res = field.path_from(a)
        if res.found:
            trouves += 1
            check(g, res, a, goal)
    assert trouves > len(agents) // 2


def test_reutilisation_sans_recalcul(monkeypatch):
    g = Grid.generate(20, 20, 0.2, seed=1)
    g.remove_obstacle((0, 0))
    field = FlowField(g, (0, 0))

    # Après construction, toute nouvelle construction ferait échouer le test.
    def interdit(self):
        raise AssertionError("le champ a été recalculé")

    monkeypatch.setattr(FlowField, "_build", interdit)
    for r in range(20):
        for c in range(20):
            res = field.path_from((r, c))
            if res.found:
                check(g, res, (r, c), (0, 0))


def test_absence_de_boucle_et_deplacements_valides():
    g = Grid.generate(25, 25, 0.3, seed=3)
    goal = (12, 12)
    g.remove_obstacle(goal)
    field = FlowField(g, goal)
    for r in range(25):
        for c in range(25):
            res = field.path_from((r, c))
            if not res.found:
                continue
            assert len(set(res.path)) == len(res.path)  # aucune case visitée deux fois
            # Les distances décroissent strictement de 1 à chaque pas.
            dists = [field.distance_to_goal(p) for p in res.path]
            assert dists == list(range(dists[0], -1, -1))
            check(g, res, (r, c), goal)


@pytest.mark.parametrize("seed", range(30))
def test_comparaison_avec_astar(seed):
    """Même accessibilité et même coût qu'A* (le BFS donne les distances exactes)."""
    g = Grid.generate(23, 19, 0.25, seed=seed)
    goal = (9, 11)
    g.remove_obstacle(goal)
    field = FlowField(g, goal)
    for start in [(0, 0), (18, 22), (0, 22), (18, 0), (5, 17)]:
        if not g.is_free(start):
            continue
        ref = astar(g, start, goal)
        res = field.path_from(start)
        assert res.found == ref.found
        if ref.found:
            assert res.cost == ref.cost
            check(g, res, start, goal)
