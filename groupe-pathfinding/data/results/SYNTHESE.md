# Synthèse des benchmarks — A*, HPA* et champs de flux

Tous les chiffres viennent de `python -m src.benchmark`, exécuté une fois sur la machine de développement (macOS, Python 3.13). Les valeurs détaillées sont dans `tableaux.md` et dans les CSV de ce dossier. Les temps absolus dépendent de la machine ; les rapports entre algorithmes sont plus stables.

## Protocole

- **Configuration de référence** : carte 100×100, 20 % d'obstacles, clusters HPA* 10×10, 100 requêtes.
- **Un paramètre varie à la fois** autour de la référence (11 configurations distinctes par scénario au lieu de 3×3×3×5 = 135) :
  - taille : 50, 100, 200 ;
  - densité : 10 %, 20 %, 30 % ;
  - clusters : 5, 10, 20 ;
  - requêtes/agents : 1, 10, 50, 100, 200.
- **3 graines** (0, 1, 2) : la graine fixe la carte et les couples départ/arrivée.
- **Deux scénarios** :
  - `multi` : chaque requête a sa propre destination → A* vs HPA* ;
  - `partage` : tous les agents vont vers la même destination → A*, HPA*, champ de flux.
- **Mêmes cartes et mêmes couples** pour tous les algorithmes d'une configuration.
- **Départs et arrivées** tirés parmi toutes les cases libres : certaines requêtes sont donc inaccessibles (poches isolées). Elles sont comptées à part.
- **Chemins** : tous sont contrôlés par le vérificateur indépendant.
- **Ratio de qualité** : calculé uniquement sur les requêtes accessibles de coût non nul ; aucun ratio 0/0 ou ∞/∞.
- **Seuil de rentabilité** : N tel que prétraitement + N × t_algo < N × t_A*, calculé à partir des moyennes sur les graines.
- **Obstacles dynamiques** : `dynamic_experiment.run`, carte 100×100, 3 graines, 40 modifications par graine (20 ajouts sur un chemin existant, 20 retraits).

## Résultats principaux

### Fiabilité

Les trois algorithmes, sur 5 766 requêtes distinctes (2 883 par scénario, configuration de référence comptée une fois), se comportent ainsi :

- **0 chemin invalide** et **0 chemin annoncé vers une destination inaccessible** ;
- **100 % de réussite** sur les requêtes accessibles.

Ces requêtes comptent :

- 18 requêtes inaccessibles dans `multi` (dont 13 à 30 % de densité) ;
- 14 requêtes inaccessibles dans `partage` (dont 12 à 30 % de densité).

### Champ de flux (destination commune)

| Carte | Construction du champ | Lecture par agent | A* par agent | Temps total, 100 agents : flow / A* |
|---|---|---|---|---|
| 50×50 | 3,08 ms | 0,002 ms | 0,447 ms | 3,24 ms / 44,73 ms |
| 100×100 | 13,57 ms | 0,003 ms | 1,325 ms | 13,92 ms / 132,47 ms |
| 200×200 | 52,79 ms | 0,009 ms | 5,590 ms | 53,70 ms / 559,04 ms |

- **Seuil de rentabilité** : 7 à 11 agents selon la configuration.
- **Agent unique** : le champ de flux est plus lent qu'A* (14,47 ms contre 1,54 ms).
- **200 agents** : il est 20,3 fois plus rapide (13,19 ms contre 267,83 ms).
- **Qualité** : ratio de qualité toujours 1,000, car les chemins sont optimaux.

### HPA* (référence 100×100, clusters 10)

- **Prétraitement** : 209,67 ms (`multi`) et 190,07 ms (`partage`).
- **Requête** : 1,44 à 1,59 fois plus rapide qu'A* (1,04 ms contre 1,50 ms en `multi`).
- **Seuil de rentabilité** : environ 400 requêtes (456 en `multi`, 386 en `partage`). Avec 100 à 200 requêtes, le temps total d'HPA* reste donc supérieur à celui d'A* (accélération totale 0,48 à 0,75).
- **Effet de la taille de carte** : le gain par requête grandit avec la carte.

  | Carte | Gain par requête (`multi`) | Rentable dès |
  |---|---|---|
  | 50×50 | 0,47 (HPA* plus lent) | jamais |
  | 100×100 | 1,44 | 456 requêtes |
  | 200×200 | 3,22 | 301 requêtes |

- **Qualité** : ratio moyen entre 1,009 et 1,036 selon la configuration.
- **Ratio maximal de 2,0** : il vient d'une seule requête courte de la graine 1 (A* : 2 pas, HPA* : 4 pas). Sur la carte de référence, aucune autre requête ne dépasse 1,4. Les chemins très courts sont les plus pénalisés par le passage obligé par les transitions.

### Taille des clusters (100×100, `multi`)

| Clusters | Prétraitement | Requête HPA* | Nœuds/requête | Ratio moyen | Rentable dès |
|---|---|---|---|---|---|
| 5 | 78,54 ms | 0,478 ms | 256 | 1,036 | 125 requêtes |
| 10 | 209,67 ms | 1,039 ms | 478 | 1,022 | 456 requêtes |
| 20 | 481,70 ms | 3,976 ms | 2 174 | 1,013 | jamais |

- **Des clusters plus grands** donnent de meilleurs chemins, mais un prétraitement et des requêtes plus coûteux.
- **Avec des clusters de 20**, HPA* devient plus lent qu'A*. Dans notre implémentation, l'insertion du départ et de l'arrivée lance un A* local vers chaque nœud de transition de leur cluster, et un grand cluster porte beaucoup de transitions.
- **Sur ces cartes**, les clusters de 5 donnent le meilleur compromis temps/qualité.

### Obstacles dynamiques (100×100, 120 modifications)

| | Reconstruction complète moy. / max | Mise à jour incrémentale moy. / max | Recalculé |
|---|---|---|---|
| HPA* | 198,70 / 341,02 ms | 2,47 / 6,36 ms | 1,23 cluster en moyenne (max 2) |
| Champ de flux | 13,30 / 18,93 ms | 4,96 / 34,37 ms | 961 cases en moyenne (1 à 6 491) |

- **Structures identiques** à une reconstruction complète après chaque modification : 120/120.
- **Accessibilité identique à A*** : 2 400/2 400 requêtes.
- **Chemins valides** : HPA* 2 397/2 397, champ de flux 2 397/2 397.
- **HPA*** : la mise à jour est environ 80 fois plus rapide que la reconstruction.
- **Champ de flux** : le gain est modeste et irrégulier.
  - Un retrait d'obstacle coûte 0,03 ms en moyenne.
  - Un ajout sur un chemin coûte 9,90 ms, proche d'une reconstruction.
  - La mise à jour a été **plus lente** que la reconstruction pour 21 modifications sur 120, quand l'obstacle coupe un grand sous-arbre.

## Interprétation

| Algorithme | Avantages | Inconvénients | À utiliser quand |
|---|---|---|---|
| A* | Optimal, aucun prétraitement, simple | Coût par requête qui croît vite avec la carte | Peu de requêtes, petites cartes |
| HPA* | Requêtes plus rapides sur grandes cartes, mise à jour locale très efficace | Prétraitement lourd (rentable après ~120 à 450 requêtes), chemins légèrement plus longs, réglage de la taille des clusters | Beaucoup de requêtes vers des destinations variées sur une grande carte qui change peu |
| Champ de flux | Lecture quasi gratuite par agent, chemins optimaux, rentable dès ~10 agents | Un champ par destination, parcourt toute la carte, mise à jour coûteuse si l'obstacle est proche de la destination | Beaucoup d'agents vers une même destination (foule, unités d'un jeu de stratégie) |

## Limites expérimentales

- **Une seule exécution** sur une seule machine : pas d'intervalle de confiance. L'écart-type entre graines est disponible dans `benchmark_summary.csv` (`query_mean_s_std`, `total_s_std`).
- **Cartes aléatoires uniformes** : elles ne ressemblent pas à des cartes de jeu (couloirs, salles, grands espaces ouverts), sur lesquelles HPA* est généralement plus avantageux.
- **Python pur** : les temps reflètent aussi le coût de l'interpréteur ; une implémentation compilée changerait les valeurs absolues.
- **Nœuds du prétraitement HPA*** : non comptés (seul le temps est mesuré). Pour le champ de flux, ce sont les cases visitées par le BFS.
- **Requêtes HPA*** : leurs nœuds développés incluent les A* locaux d'insertion du départ et de l'arrivée.
- **Paramètres variés un par un** : les interactions (par exemple grande carte × grands clusters) ne sont pas explorées.
- **Une seule mesure de temps par requête**, sans répétition ; les requêtes très courtes (champ de flux, de l'ordre de la microseconde) sont les plus bruitées.
