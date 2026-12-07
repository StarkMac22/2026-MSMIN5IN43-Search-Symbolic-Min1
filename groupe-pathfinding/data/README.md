# Données

## Provenance

Le projet n'utilise **aucun jeu de données externe** et ne télécharge rien. Toutes les cartes sont générées par le code, de façon reproductible à partir d'une graine (`seed`) :

- `Grid.generate(largeur, hauteur, obstacle_ratio, seed)` (`src/grid.py`) : obstacles placés uniformément au hasard ;
- `carte_salles(taille, salle, porte, densite_interieure, seed)` (`src/salles.py`) : salles séparées par des murs et reliées par des portes.

La même graine redonne toujours la même carte et les mêmes couples départ/arrivée. Aucune donnée personnelle n'est utilisée.

## Contenu de `results/`

Tous les fichiers sont produits par les scripts du projet (une exécution sur la machine de développement ; les temps dépendent de la machine).

| Fichier | Produit par | Contenu |
|---|---|---|
| `benchmark_raw.csv` | `python -m src.benchmark` | Une ligne par configuration, graine et algorithme |
| `benchmark_summary.csv` | `python -m src.benchmark` | Moyennes sur les 3 graines, avec écarts-types |
| `dynamic_raw.csv` | `python -m src.benchmark` | Une ligne par modification d'obstacle : mise à jour incrémentale contre reconstruction |
| `dynamic_summary.csv` | `python -m src.benchmark` | Bilan par graine : égalité avec la reconstruction, validité, qualité |
| `*.png` | `python -m src.benchmark` (`src/plots.py`) | Graphiques des benchmarks |
| `tableaux.md` | `python -m src.benchmark` | Tous les chiffres en tableaux Markdown |
| `SYNTHESE.md` | rédigé à la main | Protocole et interprétation des benchmarks |

`python -m src.benchmark --quick` écrit une version réduite dans `results/quick/`, ignorée par Git. Le notebook `notebooks/analyse.ipynb` lit ces CSV et génère ses propres mesures (cartes en salles) à l'exécution, sans écrire de fichier.

## Licence

Données générées par le code du projet, distribuées sous la même licence MIT.
