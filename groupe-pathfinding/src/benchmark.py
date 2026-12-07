"""Benchmarks comparatifs reproductibles : A*, HPA* et champs de flux.

Commandes :
    python -m src.benchmark --quick   # rapide (petites cartes) -> data/results/quick/
    python -m src.benchmark           # complet                 -> data/results/

Protocole : on part d'une configuration de référence et on fait varier UN
paramètre à la fois (taille, densité, taille des clusters, nombre de requêtes),
pour plusieurs graines. Deux scénarios :
- "multi"   : destinations différentes à chaque requête -> A* vs HPA* ;
- "partage" : tous les agents vont vers la même destination -> A*, HPA*, champ de flux.
Pour une configuration et une graine, tous les algorithmes reçoivent
exactement la même carte et les mêmes couples départ/arrivée.
"""

import argparse
import csv
import math
import random
import statistics
from pathlib import Path

from src import dynamic_experiment
from src.astar import astar
from src.flow_field import FlowField
from src.grid import Grid
from src.hpa import HPAStar
from src.verifier import is_valid_path

RESULTS_DIR = Path(__file__).resolve().parent.parent / "data" / "results"

FULL = {
    "seeds": [0, 1, 2],
    "reference": {"size": 100, "density": 0.2, "cluster_size": 10, "n_queries": 100},
    "variations": {
        "size": [50, 100, 200],
        "density": [0.1, 0.2, 0.3],
        "cluster_size": [5, 10, 20],
        "n_queries": [1, 10, 50, 100, 200],
    },
    "dynamic": {"size": 100, "density": 0.2, "n_modifs": 40, "n_requetes": 20},
}

QUICK = {
    "seeds": [0, 1],
    "reference": {"size": 40, "density": 0.2, "cluster_size": 10, "n_queries": 10},
    "variations": {
        "size": [20, 40],
        "density": [0.1, 0.3],
        "cluster_size": [5, 10],
        "n_queries": [1, 10],
    },
    "dynamic": {"size": 30, "density": 0.2, "n_modifs": 6, "n_requetes": 5},
}

ALGOS = ["A*", "HPA*", "Flow field"]


# ----------------------------------------------------------------------------
# Instances
# ----------------------------------------------------------------------------


def make_instance(scenario, size, density, n_queries, seed):
    """Carte et couples (départ, arrivée) reproductibles pour une graine donnée."""
    grid = Grid.generate(size, size, obstacle_ratio=density, seed=seed)
    libres = [(r, c) for r in range(size) for c in range(size) if grid.is_free((r, c))]
    rng = random.Random(seed)
    if scenario == "multi":
        pairs = [tuple(rng.sample(libres, 2)) for _ in range(n_queries)]
    else:  # "partage" : une destination commune
        goal = rng.choice(libres)
        pairs = [(s, goal) for s in rng.sample([p for p in libres if p != goal], n_queries)]
    return grid, pairs


def run_algorithms(grid, pairs, cluster_size, with_flow):
    """Lance les algorithmes sur les mêmes couples.

    Retourne {algo: {"pre_s", "pre_nodes", "results"}}. Le champ de flux
    construit un champ par destination distincte (un seul dans le scénario partagé).
    """
    runs = {"A*": {"pre_s": 0.0, "pre_nodes": 0, "results": [astar(grid, s, g) for s, g in pairs]}}

    hpa = HPAStar(grid, cluster_size)
    # Nœuds développés pendant le prétraitement HPA* : non comptés par HPAStar -> None.
    runs["HPA*"] = {"pre_s": hpa.preprocessing_time_s, "pre_nodes": None,
                    "results": [hpa.find_path(s, g) for s, g in pairs]}

    if with_flow:
        fields, results = {}, []
        for s, g in pairs:
            if g not in fields:
                fields[g] = FlowField(grid, g)
            results.append(fields[g].path_from(s))
        runs["Flow field"] = {"pre_s": sum(f.build_time_s for f in fields.values()),
                              "pre_nodes": sum(f.cells_visited for f in fields.values()),
                              "results": results}
    return runs


# ----------------------------------------------------------------------------
# Métriques
# ----------------------------------------------------------------------------


def quality_ratio(cost, ref_cost):
    """Ratio coût / coût optimal, ou None quand il n'a pas de sens (coût nul ou infini)."""
    if ref_cost == 0 or math.isinf(ref_cost) or math.isinf(cost):
        return None
    return cost / ref_cost


def breakeven(pre_s, t_ref, t_algo):
    """Nombre de requêtes à partir duquel le prétraitement est rentabilisé.

    pre + N * t_algo < N * t_ref  <=>  N > pre / (t_ref - t_algo).
    inf si l'algorithme n'est pas plus rapide par requête que la référence.
    """
    if t_algo >= t_ref:
        return math.inf
    return pre_s / (t_ref - t_algo)


def compute_metrics(grid, pairs, runs):
    """Une ligne de métriques par algorithme. A* sert de référence (optimal)."""
    ref = runs["A*"]["results"]
    accessible = [r.found for r in ref]
    n_acc = sum(accessible)
    t_ref = statistics.mean(r.time_s for r in ref)
    total_ref = sum(r.time_s for r in ref)

    rows = []
    for algo, run in runs.items():
        res = run["results"]
        times = [r.time_s for r in res]
        t_mean = statistics.mean(times)
        t_inacc = [r.time_s for r, a in zip(res, accessible) if not a]
        ratios = [q for r, rr, a in zip(res, ref, accessible)
                  if a and r.found and (q := quality_ratio(r.cost, rr.cost)) is not None]
        total = run["pre_s"] + sum(times)
        est_ref = algo == "A*"
        rows.append({
            "algorithm": algo,
            "n_accessible": n_acc,
            "n_inaccessible": len(pairs) - n_acc,
            "n_zero_cost": sum(1 for r in ref if r.found and r.cost == 0),
            "success_rate": (sum(r.found for r, a in zip(res, accessible) if a) / n_acc) if n_acc else None,
            "n_false_positive": sum(r.found for r, a in zip(res, accessible) if not a),
            "n_invalid": sum(1 for r, (s, g) in zip(res, pairs)
                             if r.found and not is_valid_path(grid, r.path, s, g, r.cost)),
            "preprocessing_s": run["pre_s"],
            "preprocessing_nodes": run["pre_nodes"],
            "query_mean_s": t_mean,
            "query_median_s": statistics.median(times),
            "query_mean_inaccessible_s": statistics.mean(t_inacc) if t_inacc else None,
            "total_s": total,
            "query_nodes_mean": statistics.mean(r.nodes_expanded for r in res),
            "ratio_mean": statistics.mean(ratios) if ratios else None,
            "ratio_max": max(ratios) if ratios else None,
            "speedup_query": t_ref / t_mean if t_mean > 0 else None,
            "speedup_total": total_ref / total if total > 0 else None,
            "breakeven_queries": None if est_ref else breakeven(run["pre_s"], t_ref, t_mean),
        })
    return rows


# ----------------------------------------------------------------------------
# Plan d'expériences
# ----------------------------------------------------------------------------


def plan(config):
    """(paramètre varié, valeur, paramètres) : un paramètre à la fois autour de la référence."""
    out = []
    for var, values in config["variations"].items():
        for v in values:
            params = dict(config["reference"])
            params[var] = v
            out.append((var, v, params))
    return out


def run_benchmark(config, log=print):
    """Toutes les mesures brutes (une ligne par scénario x configuration x graine x algorithme)."""
    rows, cache = [], {}
    for scenario in ("multi", "partage"):
        for var, value, p in plan(config):
            for seed in config["seeds"]:
                key = (scenario, p["size"], p["density"], p["cluster_size"], p["n_queries"], seed)
                if key not in cache:  # la configuration de référence revient dans chaque variation
                    grid, pairs = make_instance(scenario, p["size"], p["density"], p["n_queries"], seed)
                    runs = run_algorithms(grid, pairs, p["cluster_size"], with_flow=scenario == "partage")
                    cache[key] = compute_metrics(grid, pairs, runs)
                for m in cache[key]:
                    rows.append({"scenario": scenario, "varied": var, "value": value, "seed": seed, **p, **m})
            log(f"  {scenario:8s} {var}={value}")
    return rows


def summarize(rows):
    """Agrège les graines : moyenne (et écart-type du temps), max pour ratio_max, somme des compteurs."""
    groups = {}
    for r in rows:
        groups.setdefault((r["scenario"], r["varied"], r["value"], r["algorithm"]), []).append(r)
    out = []
    for (scenario, var, value, algo), rs in groups.items():
        s = {"scenario": scenario, "varied": var, "value": value, "algorithm": algo, "n_seeds": len(rs)}
        for k in ("size", "density", "cluster_size", "n_queries"):
            s[k] = rs[0][k]
        for k, v in rs[0].items():
            if k in s or k == "seed":
                continue
            vals = [r[k] for r in rs if r[k] is not None]
            if not vals:
                s[k] = None
            elif k.startswith("n_"):
                s[k] = sum(vals)
            elif k == "ratio_max":
                s[k] = max(vals)
            else:
                s[k] = statistics.mean(vals)
        s["query_mean_s_std"] = statistics.pstdev([r["query_mean_s"] for r in rs])
        s["total_s_std"] = statistics.pstdev([r["total_s"] for r in rs])
        out.append(s)

    # Accélérations et seuil de rentabilité recalculés à partir des MOYENNES :
    # moyenner des seuils par graine donnerait inf dès qu'une seule graine vaut inf.
    ref = {(s["scenario"], s["varied"], s["value"]): s for s in out if s["algorithm"] == "A*"}
    for s in out:
        a = ref[(s["scenario"], s["varied"], s["value"])]
        s["speedup_query"] = a["query_mean_s"] / s["query_mean_s"]
        s["speedup_total"] = a["total_s"] / s["total_s"]
        s["breakeven_queries"] = (None if s["algorithm"] == "A*"
                                  else breakeven(s["preprocessing_s"], a["query_mean_s"], s["query_mean_s"]))
    return out


def run_dynamic(config):
    """Expérience d'obstacles dynamiques (réutilise dynamic_experiment.run) pour chaque graine."""
    d = config["dynamic"]
    per_modif, per_seed = [], []
    for seed in config["seeds"]:
        res = dynamic_experiment.run(size=d["size"], density=d["density"], seed=seed,
                                     n_modifs=d["n_modifs"], n_requetes=d["n_requetes"])
        m, c = res["mesures"], res["controles"]
        for i in range(res["n_modifs"]):
            per_modif.append({
                "seed": seed, "modif": i, "type": "ajout" if i % 2 == 0 else "retrait",
                "hpa_full_s": m["hpa_full"][i], "hpa_incremental_s": m["hpa_inc"][i],
                "hpa_clusters_recomputed": m["clusters"][i],
                "flow_full_s": m["flow_full"][i], "flow_incremental_s": m["flow_inc"][i],
                "flow_cells_recomputed": m["cases"][i],
            })
        per_seed.append({
            "seed": seed, "size": d["size"], "density": d["density"], "n_modifs": res["n_modifs"],
            "identical_to_rebuild": res["identiques"], "queries": c["total"],
            "queries_accessible": c["avec_chemin"], "accessibility_match": c["accessibilite_ok"],
            "hpa_valid": c["hpa_valides"], "flow_valid": c["flow_valides"],
            "hpa_ratio_mean": statistics.mean(res["ratios_hpa"]) if res["ratios_hpa"] else None,
            "hpa_ratio_max": max(res["ratios_hpa"]) if res["ratios_hpa"] else None,
            "flow_ratio_mean": statistics.mean(res["ratios_flow"]) if res["ratios_flow"] else None,
        })
    return per_modif, per_seed


# ----------------------------------------------------------------------------
# Sorties
# ----------------------------------------------------------------------------


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)  # None -> cellule vide, inf -> "inf"


def fmt(x, unit=1.0, digits=2):
    if x is None:
        return "—"
    if isinstance(x, float) and math.isinf(x):
        return "∞"
    return f"{x * unit:.{digits}f}"


def write_tables(path, summary, per_seed, config):
    """Tableaux Markdown générés automatiquement à partir des moyennes sur les graines."""
    lignes = [
        "# Tableaux de résultats (générés par `src/benchmark.py`)",
        "",
        f"Référence : {config['reference']} ; graines : {config['seeds']}. "
        "Valeurs = moyennes sur les graines (compteurs : sommes ; ratio max : max). Temps en ms. "
        "Accélérations et seuil de rentabilité : calculés à partir des moyennes. "
        "« invalides » = chemins refusés par le vérificateur + chemins annoncés vers une destination inaccessible. "
        "Ratios calculés uniquement sur les requêtes accessibles de coût non nul.",
        "",
    ]
    for scenario in ("multi", "partage"):
        for var in config["variations"]:
            lignes += [f"## Scénario `{scenario}` — variation de `{var}`", "",
                       "| valeur | algorithme | prétrait. | moy./req. | méd./req. | total | nœuds/req. "
                       "| acc. / inacc. | réussite | invalides | ratio moy. | ratio max | accél. req. "
                       "| accél. totale | rentable dès |",
                       "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for s in summary:
                if s["scenario"] == scenario and s["varied"] == var:
                    be = s["breakeven_queries"]
                    lignes.append(
                        f"| {s['value']} | {s['algorithm']} | {fmt(s['preprocessing_s'], 1000)} "
                        f"| {fmt(s['query_mean_s'], 1000, 3)} | {fmt(s['query_median_s'], 1000, 3)} "
                        f"| {fmt(s['total_s'], 1000)} | {fmt(s['query_nodes_mean'], 1, 0)} "
                        f"| {s['n_accessible']} / {s['n_inaccessible']} "
                        f"| {fmt(s['success_rate'], 100, 0)} % | {s['n_invalid'] + s['n_false_positive']} "
                        f"| {fmt(s['ratio_mean'], 1, 3)} | {fmt(s['ratio_max'], 1, 3)} "
                        f"| {fmt(s['speedup_query'])} | {fmt(s['speedup_total'])} "
                        f"| {'—' if be is None else ('jamais' if math.isinf(be) else f'{math.ceil(be)} req.')} |")
            lignes.append("")
    lignes += ["## Obstacles dynamiques", "",
               "| graine | modifs | identiques à la reconstruction | accessibilité = A* "
               "| HPA* valides | flow valides | HPA* ratio moy. / max |", "|---|---|---|---|---|---|---|"]
    for d in per_seed:
        lignes.append(f"| {d['seed']} | {d['n_modifs']} | {d['identical_to_rebuild']}/{d['n_modifs']} "
                      f"| {d['accessibility_match']}/{d['queries']} | {d['hpa_valid']}/{d['queries_accessible']} "
                      f"| {d['flow_valid']}/{d['queries_accessible']} "
                      f"| {fmt(d['hpa_ratio_mean'], 1, 3)} / {fmt(d['hpa_ratio_max'], 1, 3)} |")
    path.write_text("\n".join(lignes) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="petites cartes, quelques secondes")
    parser.add_argument("--no-plots", action="store_true", help="ne pas générer les PNG")
    args = parser.parse_args(argv)

    config = QUICK if args.quick else FULL
    out = RESULTS_DIR / "quick" if args.quick else RESULTS_DIR
    print(f"Benchmark {'rapide' if args.quick else 'complet'} -> {out}")

    rows = run_benchmark(config)
    summary = summarize(rows)
    print("  obstacles dynamiques...")
    per_modif, per_seed = run_dynamic(config)

    write_csv(out / "benchmark_raw.csv", rows)
    write_csv(out / "benchmark_summary.csv", summary)
    write_csv(out / "dynamic_raw.csv", per_modif)
    write_csv(out / "dynamic_summary.csv", per_seed)
    write_tables(out / "tableaux.md", summary, per_seed, config)
    if not args.no_plots:
        from src.plots import make_plots
        make_plots(summary, per_modif, out)
    print("Terminé.")


if __name__ == "__main__":
    main()
