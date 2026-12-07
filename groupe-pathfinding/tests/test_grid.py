import pytest

from src.grid import Grid


def test_generation_reproductible():
    a = Grid.generate(30, 20, obstacle_ratio=0.3, seed=42)
    b = Grid.generate(30, 20, obstacle_ratio=0.3, seed=42)
    assert a.cells == b.cells


def test_seeds_differentes_cartes_differentes():
    a = Grid.generate(30, 20, obstacle_ratio=0.3, seed=1)
    b = Grid.generate(30, 20, obstacle_ratio=0.3, seed=2)
    assert a.cells != b.cells


def test_dimensions():
    g = Grid.generate(15, 7, seed=0)
    assert (g.width, g.height) == (15, 7)
    assert len(g.cells) == 7 and all(len(ligne) == 15 for ligne in g.cells)


def test_pourcentage_obstacles():
    assert sum(map(sum, Grid.generate(10, 10, 0.0, seed=0).cells)) == 0
    assert sum(map(sum, Grid.generate(10, 10, 1.0, seed=0).cells)) == 100
    # Avec 10 000 cases, la proportion réelle est proche de la proportion demandée.
    g = Grid.generate(100, 100, 0.25, seed=0)
    assert abs(sum(map(sum, g.cells)) / 10_000 - 0.25) < 0.02


def test_ratio_invalide():
    with pytest.raises(ValueError):
        Grid.generate(5, 5, obstacle_ratio=1.5)


def test_is_free():
    g = Grid([[0, 1], [0, 0]])
    assert g.is_free((0, 0))
    assert not g.is_free((0, 1))  # obstacle
    assert not g.is_free((-1, 0))  # hors carte
    assert not g.is_free((2, 0))


def test_voisins_quatre_directions():
    g = Grid([[0, 0, 0], [0, 0, 0], [0, 0, 0]])
    assert sorted(g.neighbors((1, 1))) == [(0, 1), (1, 0), (1, 2), (2, 1)]
    assert sorted(g.neighbors((0, 0))) == [(0, 1), (1, 0)]  # coin : bords exclus


def test_voisins_excluent_obstacles():
    g = Grid([[0, 1, 0], [1, 0, 0], [0, 0, 0]])
    assert sorted(g.neighbors((1, 1))) == [(1, 2), (2, 1)]


def test_ajout_retrait_obstacle():
    g = Grid([[0, 0], [0, 0]])
    g.add_obstacle((0, 1))
    assert not g.is_free((0, 1))
    assert (0, 1) not in g.neighbors((0, 0))
    g.remove_obstacle((0, 1))
    assert g.is_free((0, 1))


def test_ajout_obstacle_hors_carte():
    with pytest.raises(ValueError):
        Grid([[0]]).add_obstacle((3, 3))
