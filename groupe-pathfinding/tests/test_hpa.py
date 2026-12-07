import pytest

from src.astar import SearchResult, astar
from src.grid import Grid
from src.hpa import HPAStar, quality_ratio
from src.verifier import verify_path


def check(grid, res, start, goal):
    """Le chemin HPA* doit passer le vérificateur indépendant."""
    assert res.found
    assert verify_path(grid, res.path, start, goal, res.cost) == []


# --- Structure du graphe abstrait -------------------------------------------


def test_decoupage_en_clusters():
    hpa = HPAStar(Grid.generate(40, 30, 0.0, seed=0), cluster_size=10)
    assert (hpa.n_cluster_rows, hpa.n_cluster_cols) == (3, 4)
    assert hpa.cluster_of((25, 39)) == (2, 3)


def test_carte_non_divisible():
    # 23 colonnes x 17 lignes avec des clusters 10x10 : les derniers clusters sont plus petits.
    g = Grid.generate(23, 17, 0.0, seed=0)
    hpa = HPAStar(g, cluster_size=10)
    assert (hpa.n_cluster_rows, hpa.n_cluster_cols) == (2, 3)
    assert hpa.cluster_bounds((1, 2)) == (10, 17, 20, 23)
    res = hpa.find_path((0, 0), (16, 22))
    check(g, res, (0, 0), (16, 22))
    assert res.cost == astar(g, (0, 0), (16, 22)).cost


def test_noeuds_sur_les_frontieres():
    g = Grid.generate(30, 30, 0.2, seed=3)
    hpa = HPAStar(g, cluster_size=10)
    for n in hpa.graph:
        assert g.is_free(n)
        r, c = n
        # Une transition est sur la première ou la dernière ligne/colonne de son cluster.
        assert r % 10 in (0, 9) or c % 10 in (0, 9)


def test_entree_courte_une_transition_entree_longue_deux():
    # Entrée longue (10 cases libres) : 2 transitions par côté.
    hpa = HPAStar(Grid.generate(20, 10, 0.0, seed=0), cluster_size=10)
    assert len(hpa.cluster_nodes[(0, 0)]) == 2
    # Entrée courte : mur vertical sur la frontière avec une ouverture de 3 cases.
    cells = [[0] * 20 for _ in range(10)]
    for r in range(10):
        if r not in (4, 5, 6):
            cells[r][10] = 1
    hpa = HPAStar(Grid(cells), cluster_size=10)
    assert hpa.cluster_nodes[(0, 0)] == {(5, 9)}  # une transition, au milieu
    assert hpa.cluster_nodes[(0, 1)] == {(5, 10)}


def test_frontiere_bloquee_pas_de_transition():
    cells = [[0] * 20 for _ in range(10)]
    for r in range(10):
        cells[r][10] = 1  # mur complet le long de la frontière
    hpa = HPAStar(Grid(cells), cluster_size=10)
    assert hpa.cluster_nodes[(0, 0)] == set()


# --- Requêtes ----------------------------------------------------------------


def test_resultat_compatible_searchresult():
    g = Grid.generate(20, 20, 0.0, seed=0)
    res = HPAStar(g).find_path((0, 0), (19, 19))
    assert isinstance(res, SearchResult)
    assert res.preprocessing_time_s > 0
    assert res.time_s >= 0 and res.nodes_expanded > 0 and res.abstract_nodes_expanded > 0


def test_carte_ouverte_traverse_les_clusters():
    g = Grid.generate(30, 30, 0.0, seed=0)
    res = HPAStar(g).find_path((0, 0), (29, 29))
    check(g, res, (0, 0), (29, 29))
    assert res.cost == 58


def test_depart_et_arrivee_sur_une_frontiere():
    g = Grid.generate(20, 20, 0.0, seed=0)
    start, goal = (5, 9), (5, 10)  # cases voisines de part et d'autre d'une frontière
    res = HPAStar(g).find_path(start, goal)
    check(g, res, start, goal)
    # Sous-optimalité connue de HPA* : la frontière libre ne porte que deux
    # transitions (lignes 0 et 9), le chemin doit donc passer par (9,9)->(9,10).
    # A* trouve 1, HPA* trouve 4 + 1 + 4 = 9.
    assert astar(g, start, goal).cost == 1
    assert res.cost == 9
    assert (9, 9) in res.path and (9, 10) in res.path


def test_obstacles_mur_avec_une_ouverture():
    # Mur horizontal sur la frontière entre les lignes 9 et 10, ouvert seulement en colonne 17.
    cells = [[0] * 20 for _ in range(20)]
    for c in range(20):
        if c != 17:
            cells[10][c] = 1
    g = Grid(cells)
    res = HPAStar(g).find_path((0, 0), (19, 0))
    check(g, res, (0, 0), (19, 0))
    assert (10, 17) in res.path
    assert res.cost == astar(g, (0, 0), (19, 0)).cost


def test_meme_cluster_mais_detour_par_un_autre():
    # Départ et arrivée dans le cluster (0,0), séparés par un mur interne :
    # le seul chemin passe par le cluster (1,0).
    cells = [[0] * 10 for _ in range(20)]
    for r in range(10):
        cells[r][5] = 1
    g = Grid(cells)
    res = HPAStar(g).find_path((0, 0), (0, 9))
    check(g, res, (0, 0), (0, 9))
    assert any(r >= 10 for r, _ in res.path)


def test_destination_inaccessible():
    cells = [[0] * 20 for _ in range(20)]
    for r, c in [(14, 15), (16, 15), (15, 14), (15, 16)]:
        cells[r][c] = 1  # (15, 15) est libre mais emmurée
    res = HPAStar(Grid(cells)).find_path((0, 0), (15, 15))
    assert not res.found and res.cost == float("inf")


@pytest.mark.parametrize("start, goal", [((0, 0), (0, 1)), ((0, 1), (0, 0)), ((0, 0), (50, 50))])
def test_depart_ou_arrivee_invalide(start, goal):
    g = Grid([[0, 1], [0, 0]])
    res = HPAStar(g).find_path(start, goal)
    assert not res.found and res.nodes_expanded == 0


def test_depart_egal_arrivee():
    res = HPAStar(Grid.generate(20, 20, 0.0, seed=0)).find_path((3, 3), (3, 3))
    assert res.path == [(3, 3)] and res.cost == 0


def test_requetes_ne_modifient_pas_le_graphe():
    g = Grid.generate(30, 30, 0.2, seed=1)
    hpa = HPAStar(g)
    avant = {n: dict(v) for n, v in hpa.graph.items()}
    for s, t in [((0, 0), (29, 29)), ((5, 5), (25, 3))]:
        if g.is_free(s) and g.is_free(t):
            hpa.find_path(s, t)
    assert hpa.graph == avant


# --- Comparaison avec A* -----------------------------------------------------


def test_quality_ratio():
    assert quality_ratio(12, 10) == 1.2
    assert quality_ratio(0, 0) == 1.0


@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("cluster_size", [4, 10])
def test_comparaison_avec_astar(seed, cluster_size):
    """HPA* trouve un chemin si et seulement si A* en trouve un (complétude),
    le chemin est valide, et il n'est jamais plus court que l'optimal."""
    g = Grid.generate(37, 29, 0.25, seed=seed)  # dimensions non divisibles
    start, goal = (0, 0), (28, 36)
    g.remove_obstacle(start)
    g.remove_obstacle(goal)
    ref = astar(g, start, goal)
    res = HPAStar(g, cluster_size).find_path(start, goal)
    assert res.found == ref.found
    if ref.found:
        check(g, res, start, goal)
        assert quality_ratio(res.cost, ref.cost) >= 1.0
