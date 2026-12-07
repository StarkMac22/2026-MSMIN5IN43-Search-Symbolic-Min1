# Pathfinding hiérarchique pour mondes ouverts : HPA* et champs de flux

## Groupe

| Membre | Contribution principale |
|---|---|
| @StarkMac22 | À compléter |
| @Will-emma | À compléter |

## Sujet

- **Identifiant du catalogue :** A2
- **Problématique :** sur une grande carte où de nombreux agents se déplacent, un A* global devient coûteux. On compare A* (baseline optimale), HPA* et les champs de flux, et on mesure le compromis longueur de chemin / temps de calcul.
- **MVP :** à compléter

## Architecture

| Fichier | Rôle |
|---|---|
| `src/grid.py` | Carte en grille 2D (0 = libre, 1 = obstacle), génération aléatoire reproductible par seed, voisins 4-connexes, ajout/retrait dynamique d'obstacles |
| `src/astar.py` | A* classique (`heapq`, heuristique de Manhattan, coût uniforme 1) : retourne chemin, coût, nœuds développés et temps |
| `src/verifier.py` | Vérificateur indépendant d'un chemin (départ, arrivée, obstacles, limites, déplacements, coût) |
| `src/hpa.py` | HPA* à deux niveaux : clusters, entrées et transitions, graphe abstrait (prétraitement), puis recherche abstraite et raffinement en chemin concret |

À venir : champs de flux, visualisation, benchmarks.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Utilisation

```python
from src.grid import Grid
from src.astar import astar
from src.verifier import verify_path

g = Grid.generate(50, 50, obstacle_ratio=0.2, seed=42)
res = astar(g, (0, 0), (49, 49))
print(res.cost, res.nodes_expanded, res.time_s)
print(verify_path(g, res.path, (0, 0), (49, 49), res.cost))  # [] si valide

from src.hpa import HPAStar
hpa = HPAStar(g, cluster_size=10)   # prétraitement, une fois par carte
r = hpa.find_path((0, 0), (49, 49))  # requête
print(r.cost, r.time_s, r.preprocessing_time_s, r.nodes_expanded)
```

Mesure rapide HPA* vs A* (carte 100x100, seed 42, 200 requêtes) : `python -m src.hpa`.

## Tests

```bash
source .venv/bin/activate
python -m pytest -v
```

Cas couverts : génération reproductible, carte sans obstacle, détour, destination inaccessible, départ/arrivée invalide, départ = arrivée, obstacle ajouté dynamiquement, chemins invalides (obstacle, hors carte, diagonale, saut, coût faux) et optimalité de A* comparée à un BFS sur 50 cartes aléatoires ; pour HPA* : découpage en clusters, cartes non divisibles, entrées courtes/longues, frontières bloquées, départ/arrivée sur une frontière, détour hors du cluster, destination inaccessible, et comparaison à A* sur 60 cas (complétude, validité, ratio ≥ 1).

## Résultats et évaluation

À compléter.

## Limites et plan B

À compléter.

## Répartition du travail

À compléter.

## Utilisation d'un assistant IA

Ce projet a été développé avec l'aide de l'assistant de code Claude Code (Anthropic). Il a participé à l'écriture du code et des tests ; le groupe a relu, exécuté et validé chaque contribution.

## Licence et références

- Botea, Müller & Schaeffer, *Near Optimal Hierarchical Path-Finding (HPA\*)*, JGD, 2004.
- Millington & Funge, *Artificial Intelligence for Games*, 3e éd.
