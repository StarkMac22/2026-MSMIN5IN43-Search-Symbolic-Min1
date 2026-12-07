import random

import pytest

from src.astar import astar
from src.flow_field import FlowField
from src.grid import Grid
from src.hpa import HPAStar
from src.verifier import verify_path


def check(grid, res, start, goal):
    assert res.found
    assert verify_path(grid, res.path, start, goal, res.cost) == []


def same_as_rebuild_hpa(hpa):
    """Le graphe mis à jour doit être identique à un graphe reconstruit de zéro."""
    neuf = HPAStar(hpa.grid, hpa.cluster_size)
    assert hpa.graph == neuf.graph
    assert hpa.cluster_nodes == neuf.cluster_nodes
    assert hpa.border_transitions == neuf.border_transitions


def same_as_rebuild_flow(field):
    neuf = FlowField(field.grid, field.goal)
    assert field.distance == neuf.distance
    assert field.next_cell == neuf.next_cell


def couloir():
    """Deux salles 10x10 séparées par un mur en colonne 10, ouvert en (5, 10)."""
    cells = [[0] * 20 for _ in range(10)]
    for r in range(10):
        if r != 5:
            cells[r][10] = 1
    return Grid(cells)


# --- HPA* ----------------------------------------------------------------------


def test_hpa_obstacle_sur_le_chemin():
    g = Grid.generate(30, 30, 0.0, seed=0)
    hpa = HPAStar(g)
    avant = hpa.find_path((0, 0), (29, 29))
    bloque = avant.path[len(avant.path) // 2]
    hpa.add_obstacle(bloque)
    apres = hpa.find_path((0, 0), (29, 29))
    check(g, apres, (0, 0), (29, 29))
    assert bloque not in apres.path
    same_as_rebuild_hpa(hpa)


def test_hpa_obstacle_sur_une_frontiere():
    g = Grid.generate(20, 20, 0.0, seed=0)
    hpa = HPAStar(g)
    assert ((0, 9), (0, 10)) in hpa.border_transitions[((0, 0), (0, 1))]
    stats = hpa.add_obstacle((0, 9))  # case de transition sur la frontière
    assert stats["clusters_recalcules"] == 2  # le cluster et son voisin
    assert ((0, 9), (0, 10)) not in hpa.border_transitions[((0, 0), (0, 1))]
    assert (0, 9) not in hpa.graph
    check(g, hpa.find_path((0, 0), (0, 19)), (0, 0), (0, 19))
    same_as_rebuild_hpa(hpa)


def test_hpa_obstacle_interieur_un_seul_cluster():
    hpa = HPAStar(Grid.generate(30, 30, 0.0, seed=0))
    stats = hpa.add_obstacle((15, 15))  # centre d'un cluster
    assert stats["clusters_recalcules"] == 1
    same_as_rebuild_hpa(hpa)


def test_hpa_blocage_puis_reouverture_passage():
    g = couloir()
    hpa = HPAStar(g)
    check(g, hpa.find_path((0, 0), (0, 19)), (0, 0), (0, 19))
    hpa.add_obstacle((5, 10))  # le seul passage est fermé
    assert not hpa.find_path((0, 0), (0, 19)).found
    assert hpa.border_transitions[((0, 0), (0, 1))] == []
    same_as_rebuild_hpa(hpa)
    hpa.remove_obstacle((5, 10))  # réouverture
    check(g, hpa.find_path((0, 0), (0, 19)), (0, 0), (0, 19))
    same_as_rebuild_hpa(hpa)


def test_hpa_suppression_obstacle_raccourcit():
    g = couloir()
    hpa = HPAStar(g)
    avant = hpa.find_path((0, 0), (0, 19)).cost
    hpa.remove_obstacle((0, 10))  # nouvelle ouverture en haut
    apres = hpa.find_path((0, 0), (0, 19))
    check(g, apres, (0, 0), (0, 19))
    assert apres.cost < avant
    same_as_rebuild_hpa(hpa)


# --- Flow field ----------------------------------------------------------------


def test_flow_obstacle_sur_le_chemin():
    g = Grid.generate(20, 20, 0.0, seed=0)
    field = FlowField(g, (19, 19))
    avant = field.path_from((0, 0))
    bloque = avant.path[5]
    stats = field.add_obstacle(bloque)
    assert not stats["reconstruction_complete"]
    apres = field.path_from((0, 0))
    check(g, apres, (0, 0), (19, 19))
    assert bloque not in apres.path
    assert apres.cost == astar(g, (0, 0), (19, 19)).cost
    same_as_rebuild_flow(field)


def test_flow_obstacle_hors_chemins_ne_touche_que_sa_case():
    # La destination est en (0, 0) : la flèche de chaque case pointe vers le haut ou la gauche
    # (ordre fixe des directions). Aucune case ne pointe vers (19, 19) : seule elle change.
    field = FlowField(Grid.generate(20, 20, 0.0, seed=0), (0, 0))
    stats = field.add_obstacle((19, 19))
    assert stats["cases_recalculees"] == 1
    same_as_rebuild_flow(field)


def test_flow_blocage_puis_reouverture_passage():
    g = couloir()
    field = FlowField(g, (0, 19))
    assert field.path_from((0, 0)).found
    field.add_obstacle((5, 10))
    assert not field.path_from((0, 0)).found  # zone déconnectée
    assert field.distance_to_goal((0, 0)) is None
    same_as_rebuild_flow(field)
    field.remove_obstacle((5, 10))
    check(g, field.path_from((0, 0)), (0, 0), (0, 19))  # nouveau chemin accessible
    same_as_rebuild_flow(field)


def test_flow_suppression_obstacle_raccourcit():
    g = couloir()
    field = FlowField(g, (0, 19))
    avant = field.path_from((0, 0)).cost
    field.remove_obstacle((0, 10))
    apres = field.path_from((0, 0))
    assert apres.cost == 19 < avant
    same_as_rebuild_flow(field)


def test_flow_modification_de_la_destination():
    g = Grid.generate(10, 10, 0.0, seed=0)
    field = FlowField(g, (5, 5))
    stats = field.add_obstacle((5, 5))
    assert stats["reconstruction_complete"]  # cas documenté : reconstruction complète
    assert not field.path_from((0, 0)).found
    field.remove_obstacle((5, 5))
    assert field.path_from((0, 0)).cost == 10


# --- Suites de modifications aléatoires --------------------------------------------


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("width, height, cluster_size", [(30, 30, 10), (37, 23, 10), (26, 19, 6)])
def test_modifications_successives(seed, width, height, cluster_size):
    """Suite de 25 ajouts/retraits aléatoires sur des cartes divisibles ou non.

    Après chaque modification : les structures mises à jour sont identiques à
    une reconstruction complète, et les chemins sont valides et cohérents avec A*.
    """
    rng = random.Random(seed)
    g = Grid.generate(width, height, 0.2, seed=seed)
    goal = (height // 2, width // 2)
    g.remove_obstacle(goal)
    hpa = HPAStar(g, cluster_size)
    field = FlowField(g, goal)
    toutes = [(r, c) for r in range(height) for c in range(width) if (r, c) != goal]

    for _ in range(25):
        pos = rng.choice(toutes)
        if g.is_free(pos):
            g.add_obstacle(pos)
        else:
            g.remove_obstacle(pos)
        hpa.update(pos)
        field.update(pos)

        same_as_rebuild_hpa(hpa)
        same_as_rebuild_flow(field)

        for start in rng.sample(toutes, 3):
            if not g.is_free(start):
                continue
            ref = astar(g, start, goal)
            r_hpa = hpa.find_path(start, goal)
            r_flow = field.path_from(start)
            assert r_hpa.found == ref.found == r_flow.found
            if ref.found:
                check(g, r_hpa, start, goal)
                check(g, r_flow, start, goal)
                assert r_flow.cost == ref.cost  # champ de flux : exact
                assert r_hpa.cost >= ref.cost  # HPA* : approché, jamais meilleur qu'A*
                assert len(set(r_flow.path)) == len(r_flow.path)  # pas de boucle


def test_flow_aucune_boucle_apres_modifications():
    rng = random.Random(1)
    g = Grid.generate(25, 25, 0.25, seed=1)
    goal = (12, 12)
    g.remove_obstacle(goal)
    field = FlowField(g, goal)
    for _ in range(40):
        pos = (rng.randrange(25), rng.randrange(25))
        if pos != goal:
            (field.add_obstacle if g.is_free(pos) else field.remove_obstacle)(pos)
    # Chaque flèche mène à une case strictement plus proche : aucun cycle possible.
    for r in range(25):
        for c in range(25):
            nxt = field.next_cell[r][c]
            if nxt is not None:
                assert field.distance[nxt[0]][nxt[1]] == field.distance[r][c] - 1
            res = field.path_from((r, c))
            if res.found:
                assert len(set(res.path)) == len(res.path)
