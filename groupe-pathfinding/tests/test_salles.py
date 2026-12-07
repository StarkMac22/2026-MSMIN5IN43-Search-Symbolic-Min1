"""Tests du générateur de cartes en salles."""

import pytest

from src.astar import astar
from src.hpa import HPAStar
from src.salles import carte_salles, densite


def test_reproductible():
    a = carte_salles(50, salle=10, densite_interieure=0.1, seed=4)
    b = carte_salles(50, salle=10, densite_interieure=0.1, seed=4)
    c = carte_salles(50, salle=10, densite_interieure=0.1, seed=5)
    assert a.cells == b.cells
    assert a.cells != c.cells


def test_murs_et_portes():
    g = carte_salles(40, salle=10, porte=2, seed=0)
    assert g.width == g.height == 40
    for m in (10, 20, 30):
        # Chaque mur a exactement une porte de 2 cases par salle traversée (4 salles).
        assert sum(1 - v for v in g.cells[m]) == 4 * 2
        assert sum(1 - g.cells[r][m] for r in range(40)) == 4 * 2
    # Sans obstacles intérieurs, seuls les murs sont bloqués.
    assert g.cells[5][5] == 0 and g.cells[0][0] == 0


def test_toutes_les_salles_communiquent():
    # Les portes ne sont jamais bouchées : toute case libre atteint toute autre.
    g = carte_salles(60, salle=10, porte=2, densite_interieure=0.0, seed=1)
    libres = [(r, c) for r in range(60) for c in range(60) if g.is_free((r, c))]
    for cible in (libres[-1], libres[len(libres) // 2]):
        assert astar(g, libres[0], cible).found


def test_derniere_salle_plus_petite():
    # 45 n'est pas un multiple de 10 : la dernière bande fait 4 cases, elle a quand même ses portes.
    g = carte_salles(45, salle=10, porte=2, seed=2)
    assert all(astar(g, (0, 0), p).found for p in [(44, 44), (0, 44), (44, 0)])


def test_densite_proche_de_la_carte_de_reference():
    g = carte_salles(100, salle=10, porte=2, densite_interieure=0.08, seed=0)
    assert 0.18 < densite(g) < 0.22


def test_hpa_aligne_moins_de_noeuds():
    # Clusters alignés sur les murs : seules les portes créent des transitions.
    g = carte_salles(60, salle=10, porte=2, seed=3)
    aligne = HPAStar(g, cluster_size=10)
    for cl, noeuds in aligne.cluster_nodes.items():
        assert len(noeuds) <= 4 * 2  # au plus 4 frontières x 2 cases de porte
    assert len(HPAStar(g, cluster_size=12).graph) > len(aligne.graph)


@pytest.mark.parametrize("salle, porte", [(1, 1), (10, 0), (5, 5)])
def test_parametres_invalides(salle, porte):
    with pytest.raises(ValueError):
        carte_salles(30, salle=salle, porte=porte)
