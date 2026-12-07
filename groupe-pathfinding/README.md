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
| `src/flow_field.py` | Champ de flux : BFS depuis la destination (champ de distances), flèche vers un voisin plus proche (champ de directions), lecture du chemin de chaque agent sans recherche |

Les trois algorithmes renvoient un `SearchResult` (chemin, coût, nœuds développés, temps) ; `HPAResult` et `FlowFieldResult` y ajoutent le temps de prétraitement. Tous les chemins sont contrôlés par `verifier.py`, qui ne dépend d'aucun algorithme.

### Fonctionnement des champs de flux

1. **Champ de distances** : un BFS part de la destination et numérote chaque case libre par sa distance exacte (le coût est uniforme, donc BFS = plus court chemin). Les cases non atteintes sont inaccessibles.
2. **Champ de directions** : chaque case pointe vers un voisin dont la distance vaut un de moins.
3. **Agents** : un agent suit les flèches. Il fait exactement `distance` pas, sans recherche, et ne peut pas boucler puisque la distance diminue de 1 à chaque pas.

Le champ est calculé une fois et partagé par tous les agents qui vont vers la même destination.

À venir : visualisation, benchmarks complets, mise à jour incrémentale.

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

Champ de flux partagé par plusieurs agents :

```python
from src.flow_field import FlowField
field = FlowField(g, (49, 49))       # construction, une fois par destination
r = field.path_from((0, 0))          # lecture du chemin d'un agent
print(r.cost, r.time_s, r.build_time_s)
```

Mesures reproductibles (carte 100x100, 20 % d'obstacles, seed 42) :

```bash
python -m src.hpa          # HPA* vs A*, 200 requêtes aléatoires
python -m src.flow_field   # champ de flux vs A*, 200 agents vers une même destination
```

## Tests

```bash
source .venv/bin/activate
python -m pytest -v
```

Cas couverts : génération reproductible, carte sans obstacle, détour, destination inaccessible, départ/arrivée invalide, départ = arrivée, obstacle ajouté dynamiquement, chemins invalides (obstacle, hors carte, diagonale, saut, coût faux) et optimalité de A* comparée à un BFS sur 50 cartes aléatoires ; pour HPA* : découpage en clusters, cartes non divisibles, entrées courtes/longues, frontières bloquées, départ/arrivée sur une frontière, détour hors du cluster, destination inaccessible, et comparaison à A* sur 60 cas (complétude, validité, ratio ≥ 1) ; pour les champs de flux : carte avec et sans obstacles, champ de distances, destination inaccessible ou invalide, départ invalide, départ = arrivée, plusieurs agents, absence de boucle, réutilisation du champ sans recalcul, et même coût qu'A* sur 113 comparaisons (30 cartes).

## Résultats et évaluation

Première mesure, une seule exécution (`python -m src.flow_field`) : carte 100x100, 20 % d'obstacles, seed 42, 200 agents vers la même destination. Les temps dépendent de la machine.

| | A* (une recherche par agent) | Champ de flux |
|---|---|---|
| Prétraitement | 0 ms | 12,2 ms |
| Temps moyen par agent | 0,853 ms | 0,003 ms |
| Temps total (200 agents) | 170,5 ms | 12,9 ms |
| Nœuds développés | 95 760 | 7 961 (construction unique) |
| Ratio de qualité vs A* | 1 | 1,000 (moyen et max) |
| Chemins valides | 200/200 | 200/200 |

Benchmarks complets à venir.

## Limites et plan B

À compléter.

## Répartition du travail

À compléter.

## Utilisation d'un assistant IA

Ce projet a été développé avec l'aide de l'assistant de code Claude Code (Anthropic). Il a participé à l'écriture du code et des tests ; le groupe a relu, exécuté et validé chaque contribution.

## Licence et références

- Botea, Müller & Schaeffer, *Near Optimal Hierarchical Path-Finding (HPA\*)*, JGD, 2004.
- Millington & Funge, *Artificial Intelligence for Games*, 3e éd.
