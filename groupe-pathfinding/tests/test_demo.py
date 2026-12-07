"""Tests de l'état de la démo (DemoState), sans ouvrir de fenêtre."""

import pytest

from src.astar import astar
from src.demo import ALGOS, DemoApp, DemoState, main
from src.flow_field import FlowField
from src.hpa import HPAStar


@pytest.fixture
def state():
    return DemoState(taille=24, densite=0.2, cluster=6, seed=3, n_agents=20)


def _identique_a_reconstruction(st):
    """HPA* et champ de flux mis à jour == reconstruits de zéro sur la même grille."""
    neuf = HPAStar(st.grid, st.cluster)
    champ = FlowField(st.grid, st.goal)
    return neuf.graph == st.hpa.graph and champ.distance == st.field.distance


def test_etat_initial(state):
    assert state.grid.is_free(state.start) and state.grid.is_free(state.goal)
    assert set(state.resultats) == set(ALGOS)
    for nom in ALGOS:
        assert state.erreurs[nom] == []  # tout chemin trouvé passe le vérificateur


def test_meme_accessibilite_et_couts(state):
    ref = state.resultats["A*"]
    assert state.resultats["Champ de flux"].cost == ref.cost  # champ de flux optimal
    assert state.resultats["HPA*"].found == ref.found
    if ref.found:
        assert state.ratio_hpa() >= 1.0


def test_basculer_obstacle_aller_retour(state):
    pos = next((r, c) for r in range(24) for c in range(24)
               if state.grid.is_free((r, c)) and (r, c) not in (state.start, state.goal))
    assert state.basculer_obstacle(pos)
    assert not state.grid.is_free(pos)
    assert state.derniere_maj["pos"] == pos
    assert _identique_a_reconstruction(state)
    assert state.basculer_obstacle(pos)
    assert state.grid.is_free(pos)
    assert _identique_a_reconstruction(state)


def test_suite_de_modifications_reste_coherente(state):
    import random

    rng = random.Random(0)
    for _ in range(30):
        pos = (rng.randrange(24), rng.randrange(24))
        state.basculer_obstacle(pos)
        ref = astar(state.grid, state.start, state.goal)
        for nom in ALGOS:
            assert state.resultats[nom].found == ref.found
            assert state.erreurs[nom] == []
        assert state.resultats["Champ de flux"].cost == ref.cost
    assert _identique_a_reconstruction(state)


def test_depart_arrivee_et_hors_carte_proteges(state):
    v = state.version
    assert not state.basculer_obstacle(state.start)
    assert not state.basculer_obstacle(state.goal)
    assert not state.basculer_obstacle((-1, 0))
    assert not state.basculer_obstacle((24, 24))
    assert state.version == v  # rien n'a changé


def test_deplacer_arrivee_reconstruit_le_champ(state):
    nouvelle = next((r, c) for r in range(24) for c in range(24)
                    if state.grid.is_free((r, c)) and (r, c) not in (state.start, state.goal))
    assert state.deplacer_arrivee(nouvelle)
    assert state.goal == nouvelle and state.field.goal == nouvelle
    assert state.resultats["A*"].path is None or state.resultats["A*"].path[-1] == nouvelle


def test_deplacements_refuses(state):
    mur = next(((r, c) for r in range(24) for c in range(24) if not state.grid.is_free((r, c))))
    assert not state.deplacer_arrivee(mur)
    assert not state.deplacer_depart(mur)
    assert not state.deplacer_arrivee(state.start)  # départ et arrivée distincts
    assert not state.deplacer_depart(state.goal)


def test_agents_arrivent_tous(state):
    state.lacher_agents(20)
    assert len(state.agents) == 20
    for a in state.agents:
        assert state.field.distance_to_goal(a) > 0  # placés sur des cases accessibles
    distance_max = max(state.field.distance_to_goal(a) for a in state.agents)
    for _ in range(distance_max):
        state.avancer_agents()
    assert state.agents == [] and state.arrives == 20


def test_agent_ecrase_par_un_obstacle(state):
    state.lacher_agents(1)
    pos = state.agents[0]
    state.basculer_obstacle(pos)
    assert state.agents == []


def test_capture_sans_fenetre(tmp_path):
    fichier = tmp_path / "demo.png"
    main(["--taille", "20", "--cluster", "5", "--capture", str(fichier)])
    assert fichier.exists() and fichier.stat().st_size > 0


def test_affichage_toutes_options(tmp_path):
    app = DemoApp(DemoState(taille=16, cluster=4, seed=1), headless=True)
    for mode in (*ALGOS, "tous"):
        app.mode = mode
        app.voir_clusters = app.voir_flux = True
        app.dessiner()
    assert app.case_sous((0, 0)) == (0, 0)
    assert app.case_sous((app.cote + 5, 0)) is None  # clic dans le panneau
    app.pg.quit()
