"""Expérience reproductible : mise à jour incrémentale vs reconstruction complète.

Lancement : python -m src.dynamic_experiment

Carte 100x100, 20 % d'obstacles, seed 42. On applique une suite de
modifications (ajouts d'obstacles sur des chemins existants et retraits
d'obstacles existants). Pour chacune, on mesure la mise à jour
incrémentale, puis une reconstruction complète de référence, et on
contrôle les chemins obtenus.
"""

import random
import time

from src.astar import astar
from src.flow_field import FlowField
from src.grid import Grid
from src.hpa import HPAStar
from src.verifier import is_valid_path

N_MODIFS = 40
N_REQUETES = 20  # requêtes de contrôle après chaque modification


def run(size=100, density=0.2, seed=42, n_modifs=N_MODIFS, n_requetes=N_REQUETES, cluster_size=10):
    """Exécute l'expérience et retourne toutes les mesures (aucun affichage)."""
    rng = random.Random(0)
    grid = Grid.generate(size, size, obstacle_ratio=density, seed=seed)
    libres = [(r, c) for r in range(size) for c in range(size) if grid.is_free((r, c))]
    goal = rng.choice(libres)
    hpa = HPAStar(grid, cluster_size=cluster_size)
    field = FlowField(grid, goal)

    mesures = {k: [] for k in ("hpa_inc", "hpa_full", "flow_inc", "flow_full", "clusters", "cases")}
    controles = {"hpa_valides": 0, "flow_valides": 0, "avec_chemin": 0, "accessibilite_ok": 0, "total": 0}
    ratios_hpa, ratios_flow = [], []
    identiques = 0

    for i in range(n_modifs):
        # Une modification sur deux : obstacle posé sur le chemin d'un agent ; sinon retrait.
        if i % 2 == 0:
            agent = rng.choice([p for p in libres if field.distance_to_goal(p)])
            chemin = field.path_from(agent).path
            pos = rng.choice(chemin[1:-1]) if len(chemin) > 2 else agent
            grid.add_obstacle(pos)
        else:
            obstacles = [(r, c) for r in range(size) for c in range(size) if not grid.is_free((r, c))]
            pos = rng.choice(obstacles)
            grid.remove_obstacle(pos)

        # Mises à jour incrémentales.
        s = hpa.update(pos)
        mesures["hpa_inc"].append(s["temps_s"])
        mesures["clusters"].append(s["clusters_recalcules"])
        s = field.update(pos)
        mesures["flow_inc"].append(s["temps_s"])
        mesures["cases"].append(s["cases_recalculees"])

        # Reconstructions complètes de référence (mesurées, puis comparées).
        t0 = time.perf_counter()
        hpa_neuf = HPAStar(grid, cluster_size=cluster_size)
        mesures["hpa_full"].append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        field_neuf = FlowField(grid, goal)
        mesures["flow_full"].append(time.perf_counter() - t0)
        identiques += (hpa.graph == hpa_neuf.graph and field.distance == field_neuf.distance
                       and field.next_cell == field_neuf.next_cell)

        # Contrôle des chemins après modification.
        libres_maintenant = [p for p in libres if grid.is_free(p) and p != goal]
        for start in rng.sample(libres_maintenant, n_requetes):
            ref = astar(grid, start, goal)
            rh, rf = hpa.find_path(start, goal), field.path_from(start)
            controles["total"] += 1
            controles["accessibilite_ok"] += rh.found == rf.found == ref.found
            if ref.found:
                controles["avec_chemin"] += 1
                controles["hpa_valides"] += rh.found and is_valid_path(grid, rh.path, start, goal, rh.cost)
                controles["flow_valides"] += rf.found and is_valid_path(grid, rf.path, start, goal, rf.cost)
                if rh.found:
                    ratios_hpa.append(rh.cost / ref.cost)
                if rf.found:
                    ratios_flow.append(rf.cost / ref.cost)

    return {"goal": goal, "n_modifs": n_modifs, "mesures": mesures, "controles": controles,
            "ratios_hpa": ratios_hpa, "ratios_flow": ratios_flow, "identiques": identiques}


def main():
    res = run()
    goal, mesures, controles = res["goal"], res["mesures"], res["controles"]
    ratios_hpa, ratios_flow, identiques = res["ratios_hpa"], res["ratios_flow"], res["identiques"]
    ms = lambda xs: sum(xs) / len(xs) * 1000
    print(f"Carte 100x100, 20 % d'obstacles, seed 42, destination {goal}, {N_MODIFS} modifications")
    print(f"(moitié ajouts sur un chemin existant, moitié retraits), {N_REQUETES} requêtes de contrôle par modification")
    print()
    print("HPA* (clusters 10x10, 100 clusters)")
    print(f"  reconstruction complète : moyenne {ms(mesures['hpa_full']):.2f} ms")
    print(f"  mise à jour incrémentale : moyenne {ms(mesures['hpa_inc']):.2f} ms, "
          f"max {max(mesures['hpa_inc']) * 1000:.2f} ms")
    print(f"  clusters recalculés : moyenne {sum(mesures['clusters']) / N_MODIFS:.2f}, "
          f"min {min(mesures['clusters'])}, max {max(mesures['clusters'])}")
    print("Flow field")
    print(f"  reconstruction complète : moyenne {ms(mesures['flow_full']):.2f} ms")
    print(f"  mise à jour incrémentale : moyenne {ms(mesures['flow_inc']):.3f} ms, "
          f"max {max(mesures['flow_inc']) * 1000:.2f} ms")
    print(f"  cases recalculées : moyenne {sum(mesures['cases']) / N_MODIFS:.0f}, "
          f"min {min(mesures['cases'])}, max {max(mesures['cases'])}")
    print()
    print(f"Structures identiques à la reconstruction complète : {identiques}/{N_MODIFS}")
    print(f"Accessibilité identique à A* : {controles['accessibilite_ok']}/{controles['total']}")
    print(f"Chemins valides (vérificateur) : HPA* {controles['hpa_valides']}/{controles['avec_chemin']}, "
          f"flow field {controles['flow_valides']}/{controles['avec_chemin']}")
    print(f"Ratio de qualité vs A* : HPA* moyen {sum(ratios_hpa) / len(ratios_hpa):.3f} max {max(ratios_hpa):.3f}"
          f" | flow field moyen {sum(ratios_flow) / len(ratios_flow):.3f} max {max(ratios_flow):.3f}")


if __name__ == "__main__":
    main()
