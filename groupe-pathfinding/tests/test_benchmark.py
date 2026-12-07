import csv
import math

import pytest

from src import benchmark
from src.benchmark import (breakeven, compute_metrics, make_instance, quality_ratio, run_algorithms,
                           run_benchmark, run_dynamic, summarize, write_csv)
from src.grid import Grid

TINY = {
    "seeds": [0, 1],
    "reference": {"size": 16, "density": 0.2, "cluster_size": 5, "n_queries": 6},
    "variations": {"size": [12, 16], "cluster_size": [4, 5], "n_queries": [1, 6]},
    "dynamic": {"size": 15, "density": 0.2, "n_modifs": 4, "n_requetes": 3},
}


def by_algo(rows):
    return {r["algorithm"]: r for r in rows}


# --- Reproductibilité ---------------------------------------------------------


@pytest.mark.parametrize("scenario", ["multi", "partage"])
def test_instances_reproductibles(scenario):
    g1, p1 = make_instance(scenario, 20, 0.2, 15, seed=3)
    g2, p2 = make_instance(scenario, 20, 0.2, 15, seed=3)
    assert g1.cells == g2.cells and p1 == p2
    _, p3 = make_instance(scenario, 20, 0.2, 15, seed=4)
    assert p1 != p3


def test_destination_commune():
    _, pairs = make_instance("partage", 20, 0.2, 15, seed=0)
    assert len({g for _, g in pairs}) == 1
    assert all(s != g for s, g in pairs)


def test_benchmark_reproductible_hors_temps():
    """Deux exécutions donnent les mêmes métriques, temps mis à part."""
    a, b = run_benchmark(TINY, log=lambda *_: None), run_benchmark(TINY, log=lambda *_: None)
    deterministes = ["algorithm", "n_accessible", "n_inaccessible", "success_rate", "n_invalid",
                     "query_nodes_mean", "ratio_mean", "ratio_max"]
    assert [[r[k] for k in deterministes] for r in a] == [[r[k] for k in deterministes] for r in b]


# --- Fonctions de métriques ------------------------------------------------------


def test_quality_ratio_couts_nuls_et_infinis():
    assert quality_ratio(12, 10) == 1.2
    assert quality_ratio(0, 0) is None
    assert quality_ratio(math.inf, math.inf) is None
    assert quality_ratio(5, math.inf) is None


def test_breakeven():
    assert breakeven(10.0, 2.0, 1.0) == 10.0
    assert breakeven(0.0, 2.0, 1.0) == 0.0
    assert math.isinf(breakeven(1.0, 1.0, 2.0))  # pas plus rapide : jamais rentable


# --- Cohérence des métriques -------------------------------------------------


def test_requetes_inaccessibles_et_cout_nul():
    # (0,4) est emmurée ; (0,0)->(0,0) est de coût nul.
    g = Grid([
        [0, 0, 0, 1, 0],
        [0, 0, 0, 0, 1],
        [0, 0, 0, 0, 0],
    ])
    pairs = [((0, 0), (2, 4)), ((0, 0), (0, 4)), ((0, 0), (0, 0)), ((2, 0), (0, 4))]
    rows = by_algo(compute_metrics(g, pairs, run_algorithms(g, pairs, 2, with_flow=True)))
    for algo, r in rows.items():
        assert r["n_accessible"] == 2 and r["n_inaccessible"] == 2
        assert r["n_zero_cost"] == 1
        assert r["success_rate"] == 1.0
        assert r["n_false_positive"] == 0 and r["n_invalid"] == 0
        # Seule la requête de coût non nul entre dans le ratio : pas de division par zéro.
        assert r["ratio_mean"] is not None and r["ratio_mean"] >= 1.0
        assert r["query_mean_inaccessible_s"] is not None
    assert rows["A*"]["breakeven_queries"] is None


def test_aucune_requete_accessible():
    g = Grid([[0, 1, 0]])
    pairs = [((0, 0), (0, 2))]
    for r in compute_metrics(g, pairs, run_algorithms(g, pairs, 2, with_flow=True)):
        assert r["success_rate"] is None  # pas de taux de réussite sur 0 requête
        assert r["ratio_mean"] is None and r["ratio_max"] is None


@pytest.mark.parametrize("scenario", ["multi", "partage"])
def test_metriques_coherentes(scenario):
    grid, pairs = make_instance(scenario, 30, 0.25, 20, seed=5)
    runs = run_algorithms(grid, pairs, 10, with_flow=scenario == "partage")
    rows = by_algo(compute_metrics(grid, pairs, runs))
    assert set(rows) == ({"A*", "HPA*", "Flow field"} if scenario == "partage" else {"A*", "HPA*"})
    for algo, r in rows.items():
        assert r["n_accessible"] + r["n_inaccessible"] == 20
        assert r["n_invalid"] == 0 and r["n_false_positive"] == 0
        assert r["success_rate"] in (None, 1.0)
        assert math.isclose(r["total_s"], r["preprocessing_s"] + r["query_mean_s"] * 20)
        assert r["query_median_s"] >= 0
    assert rows["A*"]["ratio_mean"] == 1.0 and rows["A*"]["speedup_query"] == 1.0
    assert rows["HPA*"]["ratio_mean"] >= 1.0
    assert rows["HPA*"]["preprocessing_s"] > 0
    if scenario == "partage":
        assert rows["Flow field"]["ratio_max"] == 1.0  # champ de flux exact
        assert rows["Flow field"]["query_nodes_mean"] == 0
        assert rows["Flow field"]["preprocessing_nodes"] > 0


def test_plan_un_parametre_a_la_fois():
    for var, value, params in benchmark.plan(TINY):
        for k, ref in TINY["reference"].items():
            assert params[k] == (value if k == var else ref)


def test_summarize_agrege_les_graines():
    rows = run_benchmark(TINY, log=lambda *_: None)
    summary = summarize(rows)
    assert all(s["n_seeds"] == 2 for s in summary)
    n_configs = sum(len(v) for v in TINY["variations"].values())
    assert len(summary) == n_configs * (2 + 3)  # multi : 2 algos, partage : 3 algos
    # Le seuil de rentabilité agrégé est cohérent avec l'accélération agrégée.
    for s in summary:
        if s["algorithm"] == "A*":
            assert s["breakeven_queries"] is None and s["speedup_query"] == 1.0
        else:
            assert math.isinf(s["breakeven_queries"]) == (s["speedup_query"] <= 1.0)


# --- Fichiers ------------------------------------------------------------------


def test_generation_des_csv(tmp_path):
    rows = run_benchmark(TINY, log=lambda *_: None)
    per_modif, per_seed = run_dynamic(TINY)
    write_csv(tmp_path / "raw.csv", rows)
    write_csv(tmp_path / "summary.csv", summarize(rows))
    write_csv(tmp_path / "dyn.csv", per_modif)
    with open(tmp_path / "raw.csv") as f:
        lus = list(csv.DictReader(f))
    assert len(lus) == len(rows)
    assert {"scenario", "algorithm", "seed", "query_mean_s", "ratio_mean", "breakeven_queries"} <= set(lus[0])
    assert (tmp_path / "summary.csv").stat().st_size > 0
    assert len(per_modif) == 4 * 2
    assert all(d["identical_to_rebuild"] == 4 for d in per_seed)
    assert all(d["hpa_valid"] == d["flow_valid"] == d["queries_accessible"] for d in per_seed)


def test_main_rapide_produit_tous_les_fichiers(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(benchmark, "QUICK", TINY)
    benchmark.main(["--quick"])
    noms = {p.name for p in (tmp_path / "quick").iterdir()}
    assert {"benchmark_raw.csv", "benchmark_summary.csv", "dynamic_raw.csv", "dynamic_summary.csv",
            "tableaux.md", "temps_vs_taille.png", "temps_total_vs_agents.png",
            "hpa_taille_clusters.png", "ratio_qualite.png", "dynamique.png"} <= noms
