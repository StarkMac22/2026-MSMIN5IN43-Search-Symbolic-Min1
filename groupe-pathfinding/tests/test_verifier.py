from src.grid import Grid
from src.verifier import is_valid_path, verify_path

# Carte commune : un obstacle au centre.
G = Grid([
    [0, 0, 0],
    [0, 1, 0],
    [0, 0, 0],
])
START, GOAL = (0, 0), (2, 2)
VALIDE = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]


def test_chemin_valide():
    assert verify_path(G, VALIDE, START, GOAL, 4) == []
    assert is_valid_path(G, VALIDE, START, GOAL)


def test_chemin_vide():
    assert verify_path(G, [], START, GOAL)
    assert verify_path(G, None, START, GOAL)


def test_mauvais_depart():
    assert not is_valid_path(G, VALIDE[1:], START, GOAL)


def test_mauvaise_arrivee():
    assert not is_valid_path(G, VALIDE[:-1], START, GOAL)


def test_traverse_un_obstacle():
    chemin = [(0, 0), (0, 1), (1, 1), (2, 1), (2, 2)]
    erreurs = verify_path(G, chemin, START, GOAL, 4)
    assert any("obstacle" in e for e in erreurs)


def test_hors_limites():
    chemin = [(0, 0), (-1, 0), (0, 0)]
    erreurs = verify_path(G, chemin, START, START)
    assert any("hors de la carte" in e for e in erreurs)


def test_deplacement_diagonal_invalide():
    chemin = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]
    chemin_diag = [(0, 0), (0, 1), (1, 2), (2, 2)]  # (0,1) -> (1,2) est une diagonale
    assert is_valid_path(G, chemin, START, GOAL)
    assert any("déplacement invalide" in e for e in verify_path(G, chemin_diag, START, GOAL))


def test_saut_invalide():
    chemin = [(0, 0), (0, 2), (1, 2), (2, 2)]  # saut de 2 cases
    assert any("déplacement invalide" in e for e in verify_path(G, chemin, START, GOAL))


def test_surplace_invalide():
    chemin = [(0, 0), (0, 0), (0, 1), (0, 2), (1, 2), (2, 2)]  # rester sur place n'est pas un déplacement
    assert not is_valid_path(G, chemin, START, GOAL)


def test_cout_annonce_faux():
    erreurs = verify_path(G, VALIDE, START, GOAL, claimed_cost=3)
    assert any("coût" in e for e in erreurs)
