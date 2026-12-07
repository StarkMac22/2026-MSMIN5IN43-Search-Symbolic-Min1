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
| `src/dynamic_experiment.py` | Expérience : mise à jour incrémentale vs reconstruction complète après ajout/retrait d'obstacles |
| `src/benchmark.py` | Benchmarks comparatifs reproductibles (scénarios, métriques, CSV, tableaux Markdown) |
| `src/plots.py` | Graphiques PNG des benchmarks (matplotlib) |
| `src/demo.py` | Démo interactive (pygame) : les trois chemins sur la même carte, structure HPA\*, champ de flux, obstacles à la souris, agents |
| `src/salles.py` | Générateur de cartes structurées « salles et portes », reproductible par seed |
| `notebooks/analyse.ipynb` | Notebook d'analyse : les méthodes en images, qualité de HPA\* selon la longueur, benchmarks commentés, obstacles dynamiques, expérience sur cartes en salles |
| `data/results/` | Résultats réels : CSV, PNG, `tableaux.md` (généré), `SYNTHESE.md` (interprétation) |

`HPAStar` et `FlowField` offrent `add_obstacle(pos)`, `remove_obstacle(pos)` (modifient la grille puis mettent à jour la structure) et `update(pos)` (la grille a déjà été modifiée : utile quand plusieurs structures partagent la même grille). `update` renvoie ce qui a été recalculé et le temps mis.

Les trois algorithmes renvoient un `SearchResult` (chemin, coût, nœuds développés, temps) ; `HPAResult` et `FlowFieldResult` y ajoutent le temps de prétraitement. Tous les chemins sont contrôlés par `verifier.py`, qui ne dépend d'aucun algorithme.

### Fonctionnement des champs de flux

1. **Champ de distances** : un BFS part de la destination et numérote chaque case libre par sa distance exacte (le coût est uniforme, donc BFS = plus court chemin). Les cases non atteintes sont inaccessibles.
2. **Champ de directions** : chaque case pointe vers un voisin dont la distance vaut un de moins.
3. **Agents** : un agent suit les flèches. Il fait exactement `distance` pas, sans recherche, et ne peut pas boucler puisque la distance diminue de 1 à chaque pas.

Le champ est calculé une fois et partagé par tous les agents qui vont vers la même destination.

### Obstacles dynamiques : mise à jour incrémentale

**HPA\*.** Une case ne change que la sous-grille de son cluster et, si elle est au bord, la ou les frontières qui la contiennent. `update(pos)` :
1. recopie la case dans la sous-grille de son cluster ;
2. rescanne seulement les frontières qui contiennent la case (arêtes inter-clusters supprimées puis recréées) ;
3. reconstruit les nœuds et arêtes internes du cluster de la case, plus ceux des clusters voisins **seulement si les transitions de leur frontière commune ont changé** ;
4. supprime les nœuds devenus isolés. Le reste du graphe n'est pas touché.

**Champ de flux.** Deux cas, car ajouter un obstacle ne peut qu'allonger les distances, et en retirer un ne peut que les raccourcir :
- *retrait* : la case prend la distance (meilleur voisin + 1), puis un BFS propage les améliorations à partir d'elle. Une zone déconnectée peut ainsi redevenir accessible ;
- *ajout* : seules les cases dont la chaîne de flèches passait par la case bloquée (son « sous-arbre ») peuvent changer. On les invalide, puis on les recalcule à partir de leurs bords encore valides (Dijkstra limité au sous-arbre, car ces points de départ n'ont pas tous la même distance). Les cases jamais atteintes deviennent inaccessibles ;
- les flèches sont recalculées pour les cases modifiées et leurs voisines ;
- *exception* : si la case modifiée est la destination elle-même, on fait une **reconstruction complète**, signalée par `reconstruction_complete: True`.

**Garantie testée** : après chaque modification, le graphe HPA\* et le champ de flux mis à jour sont **identiques** à ceux d'une reconstruction complète (750 modifications aléatoires dans les tests, 40 dans l'expérience).

## Installation

Python 3.12 recommandé (pygame 2.6 n'a pas encore de paquet prêt à installer pour les versions plus récentes). Toutes les commandes se lancent depuis le dossier `groupe-pathfinding`.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell refuse d'exécuter le script d'activation, lancer une fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Une fois l'environnement activé (`(.venv)` en début de ligne), la commande est `python` sur tous les systèmes, et toutes les commandes ci-dessous sont identiques sous macOS, Linux et Windows.

## Démo interactive

```bash
python -m src.demo                                   # carte 64x64, 20 % d'obstacles, clusters 8x8
python -m src.demo --taille 100 --cluster 10 --seed 7
python -m src.demo --capture demo.png                # enregistre une image et quitte, sans fenêtre
```

Options : `--taille`, `--densite` (0 à 1), `--cluster`, `--seed`, `--agents`.

| Commande | Effet |
|---|---|
| `1` / `2` / `3` / `4` | Chemin A\* / HPA\* / champ de flux / les trois superposés |
| Clic gauche | Ajouter ou retirer un obstacle (mise à jour incrémentale, temps affiché) |
| Clic droit | Déplacer l'arrivée (le champ de flux est reconstruit) |
| Maj + clic gauche | Déplacer le départ |
| `C` | Clusters, nœuds de transition et arêtes du graphe abstrait de HPA\* |
| `F` | Champ de flux : distance à l'arrivée en couleur et flèches |
| `A` | Lâcher des agents qui suivent le champ de flux |
| `Espace` / `N` / `Échap` | Pause des agents / nouvelle carte / quitter |

Le panneau affiche pour chaque algorithme le coût, le temps de requête, les nœuds développés, le prétraitement et le verdict du vérificateur, ainsi que le coût de la dernière mise à jour incrémentale. Pour la démo, le départ, l'arrivée et leurs voisins immédiats sont libérés afin qu'ils ne soient pas emmurés. Les agents ne gèrent pas les collisions entre eux : plusieurs agents peuvent occuper la même case.

## Notebook d'analyse

```bash
python -m notebook notebooks/analyse.ipynb       # ou ouvrir le fichier dans VS Code
python -m nbconvert --to notebook --execute --inplace notebooks/analyse.ipynb   # réexécution complète (~45 s)
```

Le notebook est livré déjà exécuté. Sous Windows, si le lanceur `jupyter` est bloqué par le contrôle des applications, la forme `python -m ...` ci-dessus fonctionne.

Contenu :
1. les trois méthodes en images sur une carte 40×40 (chemin A\*, graphe abstrait HPA\*, champ de distances et flèches) ;
2. qualité de HPA\* selon la longueur du chemin : 58 % de chemins optimaux, surcoût moyen 2,2 %, pire cas sur les trajets courts (1,4 sous 20 pas contre 1,06 au-delà de 100) ;
3. benchmarks commentés : rentabilité selon le nombre d'agents, effet de la taille de carte et des clusters ;
4. obstacles dynamiques : les 21 mises à jour du champ de flux plus lentes qu'une reconstruction sont toutes des ajouts d'obstacle qui invalident 2 863 à 6 491 cases ;
5. **expérience nouvelle, cartes en salles** (`src/salles.py`) : à densité d'obstacles égale (20 %), HPA\* est environ 3,5 à 4 fois plus rapide qu'A\* par requête et rentable après quelques dizaines de requêtes quand les clusters sont alignés sur les murs (salles de 10, clusters de 10), contre environ 1,2× et plusieurs centaines de requêtes sur une carte aléatoire. Sans alignement (salles de 12), l'avantage disparaît presque. Le balayage des tailles de clusters confirme que c'est l'alignement qui compte, à condition que les clusters restent petits.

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
python -m src.dynamic_experiment  # mise à jour incrémentale vs reconstruction complète, 40 modifications
```

Benchmarks complets :

```bash
python -m src.benchmark --quick   # ~2 s, petites cartes -> data/results/quick/
python -m src.benchmark           # ~70 s, protocole complet -> data/results/
```

## Tests

Environnement activé (voir Installation) :

```bash
python -m pytest -v
```

Cas couverts : génération reproductible, carte sans obstacle, détour, destination inaccessible, départ/arrivée invalide, départ = arrivée, obstacle ajouté dynamiquement, chemins invalides (obstacle, hors carte, diagonale, saut, coût faux) et optimalité de A* comparée à un BFS sur 50 cartes aléatoires ; pour HPA* : découpage en clusters, cartes non divisibles, entrées courtes/longues, frontières bloquées, départ/arrivée sur une frontière, détour hors du cluster, destination inaccessible, et comparaison à A* sur 60 cas (complétude, validité, ratio ≥ 1) ; pour les champs de flux : carte avec et sans obstacles, champ de distances, destination inaccessible ou invalide, départ invalide, départ = arrivée, plusieurs agents, absence de boucle, réutilisation du champ sans recalcul, et même coût qu'A* sur 113 comparaisons (30 cartes) ; pour les obstacles dynamiques (`test_dynamic_obstacles.py`) : obstacle sur un chemin, sur une frontière de clusters, à l'intérieur d'un cluster, suppression d'obstacle, blocage puis réouverture d'un passage, modification de la destination, 30 suites de 25 modifications sur cartes divisibles ou non (égalité stricte avec une reconstruction complète, validité, accessibilité identique à A*, coût exact pour le champ de flux, coût ≥ A* pour HPA*), absence de boucle ; pour les benchmarks (`test_benchmark.py`) : reproductibilité des instances et des métriques, destination commune, ratios sans division par zéro (coût nul, coût infini), seuil de rentabilité, requêtes inaccessibles, cohérence des métriques, validité des chemins, plan « un paramètre à la fois », agrégation des graines, génération des CSV et de tous les fichiers ; pour la démo (`test_demo.py`, sans fenêtre) : chemins vérifiés, ajout/retrait d'obstacles identique à une reconstruction complète, départ et arrivée protégés, déplacement de l'arrivée, agents qui arrivent tous, rendu de toutes les vues ; pour les cartes en salles (`test_salles.py`) : reproductibilité, murs et portes, salles toutes reliées, dernière salle incomplète, densité, HPA\* aligné limité aux portes, paramètres invalides. Aucun test ne repose sur un seuil de temps.

## Résultats et évaluation

### Benchmarks comparatifs (`python -m src.benchmark`)

**Protocole.** On part de la configuration de référence : carte 100×100, 20 % d'obstacles, clusters 10×10, 100 requêtes. On fait varier **un paramètre à la fois** :
- taille de la carte : 50, 100, 200 ;
- densité d'obstacles : 10, 20, 30 % ;
- taille des clusters : 5, 10, 20 ;
- nombre de requêtes : 1, 10, 50, 100, 200.

Chaque configuration est mesurée sur **3 graines**. Deux scénarios :
- `multi` : destinations différentes, A* contre HPA* ;
- `partage` : destination commune, A*, HPA* et champ de flux.

Tous les algorithmes d'une configuration reçoivent les mêmes cartes et les mêmes couples départ/arrivée. Les requêtes inaccessibles sont comptées à part, et le ratio n'est calculé que sur les requêtes accessibles de coût non nul. Détails : [`data/results/SYNTHESE.md`](data/results/SYNTHESE.md) ; tous les chiffres : [`data/results/tableaux.md`](data/results/tableaux.md).

Principaux résultats (une exécution, temps dépendant de la machine) :

| | A* | HPA* (clusters 10) | Champ de flux |
|---|---|---|---|
| Prétraitement (100×100) | 0 | 190 à 210 ms | 13,57 ms par destination |
| Temps par requête, 100×100 / 200×200 (`partage`) | 1,325 / 5,590 ms | 0,832 / 1,605 ms | 0,003 / 0,009 ms |
| Rentable dès (100×100) | — | environ 400 requêtes | 7 à 11 agents |
| Ratio de qualité moyen (max) | 1 | 1,009 à 1,036 (max 2,0 sur un chemin de 2 pas) | 1,000 |
| Chemins invalides | 0 | 0 | 0 |

- **200 agents vers une même destination** : temps total de 13,19 ms pour le champ de flux, contre 267,83 ms pour A* et 359,10 ms pour HPA* (prétraitement compris).
- **HPA\*** : le gain par requête grandit avec la carte (0,47× en 50×50, 1,44× en 100×100, 3,22× en 200×200, scénario `multi`). Des clusters de 20 le rendent plus lent qu'A* (3,98 ms par requête), à cause de l'insertion du départ et de l'arrivée.
- **Obstacles dynamiques** (120 modifications) :
  - HPA* : mise à jour en 2,47 ms en moyenne, contre 198,70 ms pour une reconstruction ;
  - champ de flux : 4,96 ms contre 13,30 ms, mais plus lente que la reconstruction dans 21 cas sur 120 ;
  - structures identiques à la reconstruction dans 120 cas sur 120.

Graphiques : [temps selon la taille](data/results/temps_vs_taille.png), [temps total selon le nombre d'agents](data/results/temps_total_vs_agents.png), [taille des clusters](data/results/hpa_taille_clusters.png), [qualité des chemins](data/results/ratio_qualite.png), [obstacles dynamiques](data/results/dynamique.png).

| Algorithme | Avantages | Inconvénients |
|---|---|---|
| A* | Optimal, sans prétraitement, simple | Coût par requête qui croît vite avec la carte |
| HPA* | Requêtes plus rapides sur grande carte ; mise à jour locale environ 80 fois plus rapide qu'une reconstruction | Prétraitement lourd, rentable seulement après des centaines de requêtes ; chemins un peu plus longs ; sensible à la taille des clusters |
| Champ de flux | Lecture quasi gratuite par agent, chemins optimaux, rentable dès environ 10 agents | Un champ par destination ; mise à jour coûteuse quand l'obstacle est proche de la destination |

### Premières mesures (missions 3 et 4)

Première mesure, une seule exécution (`python -m src.flow_field`) : carte 100x100, 20 % d'obstacles, seed 42, 200 agents vers la même destination. Les temps dépendent de la machine.

| | A* (une recherche par agent) | Champ de flux |
|---|---|---|
| Prétraitement | 0 ms | 12,2 ms |
| Temps moyen par agent | 0,853 ms | 0,003 ms |
| Temps total (200 agents) | 170,5 ms | 12,9 ms |
| Nœuds développés | 95 760 | 7 961 (construction unique) |
| Ratio de qualité vs A* | 1 | 1,000 (moyen et max) |
| Chemins valides | 200/200 | 200/200 |

Mise à jour incrémentale, une seule exécution (`python -m src.dynamic_experiment`) : même carte, destination (86, 53), 40 modifications (20 obstacles posés sur un chemin existant, 20 obstacles retirés), 20 requêtes de contrôle après chaque modification.

| | Reconstruction complète (moyenne) | Mise à jour incrémentale (moyenne / max) | Quantité recalculée |
|---|---|---|---|
| HPA\* (100 clusters) | 187,02 ms | 2,16 ms / 4,91 ms | 1,25 cluster en moyenne (min 1, max 3) |
| Champ de flux | 12,67 ms | 2,353 ms / 15,53 ms | 416 cases en moyenne (min 0, max 3 200) |

- Structures identiques à la reconstruction complète : 40/40.
- Accessibilité identique à A\* : 800/800 requêtes.
- Chemins valides : HPA\* 799/799, champ de flux 799/799.
- Ratio de qualité vs A\* : HPA\* moyen 1,042 (max 1,800), champ de flux 1,000 (max 1,000).

## Limites et plan B

- **HPA\*** : chemins non optimaux (ratio max mesuré 1,8 après modifications), pas de lissage ; un seul niveau de hiérarchie ; prétraitement coûteux ; mémoire des chemins internes. La mise à jour reconstruit entièrement les arêtes internes d'un cluster touché (toutes les paires de nœuds), même si une seule arête est concernée.
- **Champ de flux** : un champ par destination ; la construction parcourt toute la zone accessible ; agents indépendants (pas d'évitement entre agents). La mise à jour incrémentale n'est pas toujours rentable : un obstacle posé près de la destination invalide un grand sous-arbre (jusqu'à 3 200 cases mesurées), et la mise à jour a alors été plus lente que la reconstruction complète (15,53 ms contre 12,67 ms en moyenne). Modifier la destination elle-même provoque une reconstruction complète.
- **Partage de la grille** : `add_obstacle` d'une structure ne prévient pas les autres. Si plusieurs structures partagent une grille, il faut appeler `update(pos)` sur chacune.
- Déplacements limités à 4 directions et coût uniforme.
- **Benchmarks** :
  - une seule exécution sur une seule machine, en Python pur ;
  - cartes aléatoires uniformes, peu représentatives des cartes de jeu (couloirs, salles) ;
  - paramètres variés un par un, sans étudier leurs interactions ;
  - nœuds développés pendant le prétraitement HPA* non comptés (seul le temps est mesuré) ;
  - requêtes du champ de flux de l'ordre de la microseconde, donc bruitées.

## Répartition du travail

À compléter.

## Utilisation d'un assistant IA

Ce projet a été développé avec l'aide de l'assistant de code Claude Code (Anthropic). Il a participé à l'écriture du code et des tests ; le groupe a relu, exécuté et validé chaque contribution.

## Licence et références

- Botea, Müller & Schaeffer, *Near Optimal Hierarchical Path-Finding (HPA\*)*, JGD, 2004.
- Millington & Funge, *Artificial Intelligence for Games*, 3e éd.
