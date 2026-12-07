"""Démo interactive : A*, HPA* et champ de flux sur la même carte.

Lancement :
    python -m src.demo                       # carte 64x64, 20 % d'obstacles, clusters 8
    python -m src.demo --taille 100 --cluster 10 --densite 0.25 --seed 7
    python -m src.demo --capture demo.png    # enregistre une image et quitte (sans fenêtre)

Commandes :
    1 / 2 / 3 / 4   chemin A* / HPA* / champ de flux / les trois superposés
    clic gauche     ajouter ou retirer un obstacle (mise à jour incrémentale)
    clic droit      déplacer la destination
    Maj + clic      déplacer le départ
    C               clusters, nœuds de transition et graphe abstrait de HPA*
    F               champ de flux : distances (couleur) et flèches
    A               lâcher des agents qui suivent le champ de flux
    Espace          pause / reprise des agents
    N               nouvelle carte (seed suivante)
    Échap           quitter

Le fichier est en deux parties :
- `DemoState` : l'état de la démo (carte, algorithmes, agents), sans pygame,
  donc testable ;
- `DemoApp` : l'affichage et les événements pygame.
"""

import argparse
import os
import random

from src.astar import astar
from src.flow_field import INACCESSIBLE, FlowField
from src.grid import Grid
from src.hpa import HPAStar, quality_ratio
from src.verifier import verify_path

ALGOS = ("A*", "HPA*", "Champ de flux")


# ----------------------------------------------------------------------
# État de la démo (sans affichage)
# ----------------------------------------------------------------------


class DemoState:
    """Carte, structures de recherche, chemins courants et agents.

    HPA* et le champ de flux partagent la même grille : après chaque
    modification de la grille, on appelle leur `update(pos)`.
    """

    def __init__(self, taille=64, densite=0.2, cluster=8, seed=42, n_agents=60):
        self.taille = taille
        self.densite = densite
        self.cluster = cluster
        self.n_agents = n_agents
        self.rng = random.Random(seed)
        self.nouvelle_carte(seed)

    def nouvelle_carte(self, seed):
        """Génère une carte, place départ et arrivée dans deux coins, reconstruit tout."""
        self.seed = seed
        self.grid = Grid.generate(self.taille, self.taille, self.densite, seed)
        self.start = (0, 0)
        self.goal = (self.taille - 1, self.taille - 1)
        # Départ, arrivée et leurs voisins sont libérés pour qu'aucun des deux
        # ne soit emmuré dans son coin dès le départ.
        for r0, c0 in (self.start, self.goal):
            for dr, dc in ((0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)):
                if self.grid.in_bounds((r0 + dr, c0 + dc)):
                    self.grid.remove_obstacle((r0 + dr, c0 + dc))
        self.hpa = HPAStar(self.grid, self.cluster)
        self.field = FlowField(self.grid, self.goal)
        self.agents = []
        self.arrives = 0
        self.derniere_maj = None  # infos de la dernière mise à jour incrémentale
        self.version = 0  # augmente à chaque changement (l'affichage s'en sert pour son cache)
        self.calculer()

    def calculer(self):
        """Recalcule les trois chemins entre départ et arrivée, et les vérifie."""
        self.resultats = {
            "A*": astar(self.grid, self.start, self.goal),
            "HPA*": self.hpa.find_path(self.start, self.goal),
            "Champ de flux": self.field.path_from(self.start),
        }
        self.erreurs = {}
        for nom, res in self.resultats.items():
            # verify_path est indépendant des algorithmes : liste vide = chemin valide.
            self.erreurs[nom] = verify_path(self.grid, res.path, self.start, self.goal, res.cost) if res.found else []
        self.version += 1

    def ratio_hpa(self):
        """Longueur du chemin HPA* rapportée à l'optimum A* (None si pas de chemin)."""
        a, h = self.resultats["A*"], self.resultats["HPA*"]
        if not (a.found and h.found):
            return None
        return quality_ratio(h.cost, a.cost)

    # -- modifications -------------------------------------------------

    def basculer_obstacle(self, pos):
        """Ajoute ou retire un obstacle, puis met à jour HPA* et le champ de flux.

        Refusé (retourne False) hors de la carte, sur le départ ou sur l'arrivée.
        """
        if not self.grid.in_bounds(pos) or pos in (self.start, self.goal):
            return False
        if self.grid.is_free(pos):
            self.grid.add_obstacle(pos)
            self.agents = [a for a in self.agents if a != pos]  # un agent écrasé disparaît
        else:
            self.grid.remove_obstacle(pos)
        # La grille est partagée : on signale le changement aux deux structures.
        self.derniere_maj = {
            "pos": pos,
            "hpa": self.hpa.update(pos),
            "flux": self.field.update(pos),
        }
        self.calculer()
        return True

    def deplacer_arrivee(self, pos):
        """Nouvelle destination : le champ de flux doit être reconstruit (un champ par destination)."""
        if not self.grid.is_free(pos) or pos == self.start:
            return False
        self.goal = pos
        self.field = FlowField(self.grid, self.goal)
        self.derniere_maj = None
        self.calculer()
        return True

    def deplacer_depart(self, pos):
        """Nouveau départ : aucun prétraitement à refaire, seulement les requêtes."""
        if not self.grid.is_free(pos) or pos == self.goal:
            return False
        self.start = pos
        self.calculer()
        return True

    # -- agents --------------------------------------------------------

    def lacher_agents(self, n=None):
        """Place n agents sur des cases libres qui mènent à la destination."""
        n = self.n_agents if n is None else n
        candidates = [
            (r, c)
            for r in range(self.grid.height)
            for c in range(self.grid.width)
            if self.field.distance[r][c] > 0  # accessible et différent de l'arrivée
        ]
        self.agents += self.rng.sample(candidates, min(n, len(candidates)))
        self.version += 1

    def avancer_agents(self):
        """Chaque agent lit la flèche de sa case et avance d'un pas (aucune recherche).

        Les agents ne se gênent pas entre eux : le champ de flux ne gère pas
        les collisions (limite connue de la méthode, voir README).
        """
        restants = []
        for r, c in self.agents:
            suivant = self.field.next_cell[r][c]
            pos = suivant if suivant is not None else (r, c)  # bloqué : il attend
            if pos == self.goal:
                self.arrives += 1
            else:
                restants.append(pos)
        self.agents = restants


# ----------------------------------------------------------------------
# Affichage pygame
# ----------------------------------------------------------------------

COULEURS = {
    "fond": (24, 26, 33),
    "libre": (236, 236, 230),
    "obstacle": (52, 55, 66),
    "grille_cluster": (150, 120, 200),
    "noeud": (110, 60, 170),
    "arete": (185, 160, 225),
    "fleche": (90, 90, 110),
    "depart": (30, 170, 80),
    "arrivee": (215, 45, 45),
    "agent": (235, 120, 20),
    "texte": (230, 230, 235),
    "gris": (150, 152, 165),
    "ok": (90, 200, 120),
    "erreur": (240, 90, 90),
    "A*": (220, 55, 55),
    "HPA*": (45, 115, 225),
    "Champ de flux": (25, 160, 95),
}
LARGEUR_PANNEAU = 360
HAUTEUR_CARTE_MAX = 760
FPS = 30
PAS_AGENTS_MS = 90  # durée d'un pas d'agent


def _degrade(t):
    """Couleur d'une distance normalisée t dans [0, 1] : jaune clair (proche) -> bleu (loin)."""
    a, b = (255, 244, 190), (120, 160, 225)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class DemoApp:
    def __init__(self, state, headless=False):
        if headless:
            os.environ["SDL_VIDEODRIVER"] = "dummy"
        import pygame  # importé ici : DemoState reste utilisable sans pygame

        self.pg = pygame
        pygame.init()
        self.state = state
        self.case = max(3, HAUTEUR_CARTE_MAX // state.taille)  # taille d'une case en pixels
        self.cote = self.case * state.taille
        self.ecran = pygame.display.set_mode((self.cote + LARGEUR_PANNEAU, max(self.cote, 620)))
        pygame.display.set_caption("Pathfinding : A*, HPA* et champ de flux")
        self.police = pygame.font.SysFont("consolas,dejavusansmono,monospace", 15)
        self.police_titre = pygame.font.SysFont("consolas,dejavusansmono,monospace", 18, bold=True)

        self.mode = "tous"  # "A*", "HPA*", "Champ de flux" ou "tous"
        self.voir_clusters = False
        self.voir_flux = False
        self.pause = False
        self._cache = None  # (clé, surface) : fond de carte, redessiné seulement s'il change

    # -- conversions ---------------------------------------------------

    def centre(self, pos):
        r, c = pos
        return (c * self.case + self.case // 2, r * self.case + self.case // 2)

    def case_sous(self, xy):
        x, y = xy
        if x >= self.cote or y >= self.cote:
            return None
        return (y // self.case, x // self.case)

    # -- dessin --------------------------------------------------------

    def _fond(self):
        """Cases, carte des distances et structure HPA* (mis en cache)."""
        cle = (self.state.version, self.voir_clusters, self.voir_flux)
        if self._cache and self._cache[0] == cle:
            return self._cache[1]
        pg, st, k = self.pg, self.state, self.case
        surf = pg.Surface((self.cote, self.cote))
        dist = st.field.distance
        dmax = max((d for ligne in dist for d in ligne), default=1) or 1

        for r in range(st.grid.height):
            for c in range(st.grid.width):
                if st.grid.cells[r][c]:
                    couleur = COULEURS["obstacle"]
                elif self.voir_flux and dist[r][c] != INACCESSIBLE:
                    couleur = _degrade(dist[r][c] / dmax)
                elif self.voir_flux:
                    couleur = (205, 190, 190)  # libre mais inaccessible
                else:
                    couleur = COULEURS["libre"]
                pg.draw.rect(surf, couleur, (c * k, r * k, k, k))

        if self.voir_flux and k >= 6:
            for r in range(st.grid.height):
                for c in range(st.grid.width):
                    nxt = st.field.next_cell[r][c]
                    if nxt is not None:
                        x, y = self.centre((r, c))
                        dx, dy = (nxt[1] - c) * k * 0.35, (nxt[0] - r) * k * 0.35
                        pg.draw.line(surf, COULEURS["fleche"], (x - dx, y - dy), (x + dx, y + dy))
                        pg.draw.circle(surf, COULEURS["fleche"], (int(x + dx), int(y + dy)), max(1, k // 8))

        if self.voir_clusters:
            hpa = st.hpa
            for i in range(1, hpa.n_cluster_rows):
                y = i * hpa.cluster_size * k
                pg.draw.line(surf, COULEURS["grille_cluster"], (0, y), (self.cote, y), 2)
            for j in range(1, hpa.n_cluster_cols):
                x = j * hpa.cluster_size * k
                pg.draw.line(surf, COULEURS["grille_cluster"], (x, 0), (x, self.cote), 2)
            # Arêtes du graphe abstrait (segments droits entre nœuds de transition).
            for a, voisins in hpa.graph.items():
                for b in voisins:
                    if a < b:
                        pg.draw.line(surf, COULEURS["arete"], self.centre(a), self.centre(b), 1)
            for noeud in hpa.graph:
                pg.draw.circle(surf, COULEURS["noeud"], self.centre(noeud), max(2, k // 3))

        self._cache = (cle, surf)
        return surf

    def _chemin(self, nom, decalage=0):
        res = self.state.resultats[nom]
        if not res.found or len(res.path) < 2:
            return
        pts = [(x + decalage, y + decalage) for x, y in map(self.centre, res.path)]
        self.pg.draw.lines(self.ecran, COULEURS[nom], False, pts, max(2, self.case // 3))

    def _texte(self, txt, xy, couleur="texte", titre=False):
        police = self.police_titre if titre else self.police
        surf = police.render(txt, True, COULEURS.get(couleur, couleur))
        self.ecran.blit(surf, xy)
        return xy[1] + surf.get_height() + 3

    def _panneau(self):
        st, x = self.state, self.cote + 16
        y = self._texte("Pathfinding hiérarchique", (x, 12), titre=True)
        y = self._texte(f"Carte {st.taille}x{st.taille}, {st.densite:.0%} obstacles, seed {st.seed}", (x, y), "gris")
        y = self._texte(f"Clusters {st.cluster}x{st.cluster}, {len(st.hpa.graph)} nœuds abstraits", (x, y), "gris")
        y += 8

        for nom in ALGOS:
            res = st.resultats[nom]
            actif = self.mode in (nom, "tous")
            y = self._texte(("> " if actif else "  ") + nom, (x, y), nom if actif else "gris", titre=True)
            if not res.found:
                y = self._texte("   aucun chemin", (x, y), "erreur")
            else:
                y = self._texte(f"   coût {res.cost:<5.0f} requête {res.time_s * 1000:6.2f} ms", (x, y))
                if nom == "A*":
                    y = self._texte(f"   nœuds développés {res.nodes_expanded}", (x, y))
                elif nom == "HPA*":
                    y = self._texte(f"   nœuds développés {res.nodes_expanded}", (x, y))
                    y = self._texte(f"   prétraitement {res.preprocessing_time_s * 1000:.1f} ms", (x, y))
                else:
                    y = self._texte(f"   construction {st.field.build_time_s * 1000:.1f} ms (partagée)", (x, y))
                ok = not st.erreurs[nom]
                y = self._texte("   vérificateur : " + ("valide" if ok else st.erreurs[nom][0][:30]),
                                (x, y), "ok" if ok else "erreur")
            y += 4

        ratio = st.ratio_hpa()
        if ratio is not None:
            y = self._texte(f"Ratio HPA*/A* : {ratio:.3f}", (x, y))
        y += 6

        maj = st.derniere_maj
        if maj:
            y = self._texte(f"Dernière modif. en {maj['pos']} :", (x, y), titre=True)
            h, f = maj["hpa"], maj["flux"]
            y = self._texte(f"  HPA* {h['clusters_recalcules']} cluster(s), {h['temps_s'] * 1000:.2f} ms", (x, y))
            complet = " (reconstruit)" if f["reconstruction_complete"] else ""
            y = self._texte(f"  flux {f['cases_recalculees']} case(s), {f['temps_s'] * 1000:.2f} ms{complet}", (x, y))
            y += 6

        if st.agents or st.arrives:
            etat = " (pause)" if self.pause else ""
            y = self._texte(f"Agents : {len(st.agents)} en route, {st.arrives} arrivés{etat}", (x, y))
            y += 6

        aide = [
            "1/2/3/4  A* / HPA* / flux / tous",
            "clic g.  obstacle   clic d. arrivée",
            "Maj+clic départ",
            f"C clusters [{'x' if self.voir_clusters else ' '}]  "
            f"F flux [{'x' if self.voir_flux else ' '}]",
            "A agents  Espace pause  N carte",
            "Échap    quitter",
        ]
        y = max(y, self.ecran.get_height() - len(aide) * 18 - 12)
        for ligne in aide:
            y = self._texte(ligne, (x, y), "gris")

    def dessiner(self):
        pg, st = self.pg, self.state
        self.ecran.fill(COULEURS["fond"])
        self.ecran.blit(self._fond(), (0, 0))

        if self.mode == "tous":
            decalage = max(1, self.case // 4)
            for i, nom in enumerate(ALGOS):  # léger décalage pour voir les chemins confondus
                self._chemin(nom, (i - 1) * decalage)
        else:
            self._chemin(self.mode)

        rayon_agent = max(2, self.case // 3)
        for a in st.agents:
            pg.draw.circle(self.ecran, COULEURS["agent"], self.centre(a), rayon_agent)
            pg.draw.circle(self.ecran, (60, 30, 0), self.centre(a), rayon_agent, 1)

        rayon = max(4, self.case * 2 // 3)
        pg.draw.circle(self.ecran, COULEURS["depart"], self.centre(st.start), rayon)
        pg.draw.circle(self.ecran, COULEURS["arrivee"], self.centre(st.goal), rayon)
        pg.draw.circle(self.ecran, (255, 255, 255), self.centre(st.goal), rayon, 2)

        self._panneau()
        pg.display.flip()

    # -- boucle --------------------------------------------------------

    def _clic(self, event):
        pos = self.case_sous(event.pos)
        if pos is None:
            return
        maj = self.pg.key.get_mods() & self.pg.KMOD_SHIFT
        if event.button == 1 and maj:
            self.state.deplacer_depart(pos)
        elif event.button == 1:
            self.state.basculer_obstacle(pos)
        elif event.button == 3:
            self.state.deplacer_arrivee(pos)

    def _touche(self, key):
        pg, st = self.pg, self.state
        modes = {pg.K_1: "A*", pg.K_2: "HPA*", pg.K_3: "Champ de flux", pg.K_4: "tous",
                 pg.K_KP1: "A*", pg.K_KP2: "HPA*", pg.K_KP3: "Champ de flux", pg.K_KP4: "tous"}
        if key in modes:
            self.mode = modes[key]
        elif key == pg.K_c:
            self.voir_clusters = not self.voir_clusters
        elif key == pg.K_f:
            self.voir_flux = not self.voir_flux
        elif key == pg.K_a:
            st.lacher_agents()
        elif key == pg.K_SPACE:
            self.pause = not self.pause
        elif key == pg.K_n:
            st.nouvelle_carte(st.seed + 1)
        elif key == pg.K_ESCAPE:
            return False
        return True

    def lancer(self):
        pg = self.pg
        horloge = pg.time.Clock()
        dernier_pas = 0
        continuer = True
        while continuer:
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    continuer = False
                elif event.type == pg.MOUSEBUTTONDOWN:
                    self._clic(event)
                elif event.type == pg.KEYDOWN:
                    continuer = self._touche(event.key)
            maintenant = pg.time.get_ticks()
            if not self.pause and self.state.agents and maintenant - dernier_pas >= PAS_AGENTS_MS:
                self.state.avancer_agents()
                dernier_pas = maintenant
            self.dessiner()
            horloge.tick(FPS)
        pg.quit()

    def capture(self, fichier):
        """Image de démonstration : les trois chemins, la structure HPA* et des agents."""
        self.voir_clusters = True
        self.voir_flux = True
        self.state.lacher_agents()
        for _ in range(5):
            self.state.avancer_agents()
        self.dessiner()
        self.pg.image.save(self.ecran, fichier)
        self.pg.quit()


def main(argv=None):
    p = argparse.ArgumentParser(description="Démo interactive A* / HPA* / champ de flux")
    p.add_argument("--taille", type=int, default=64, help="côté de la carte (défaut 64)")
    p.add_argument("--densite", type=float, default=0.2, help="proportion d'obstacles (défaut 0.2)")
    p.add_argument("--cluster", type=int, default=8, help="taille des clusters HPA* (défaut 8)")
    p.add_argument("--seed", type=int, default=42, help="graine de la carte (défaut 42)")
    p.add_argument("--agents", type=int, default=60, help="agents lâchés par appui sur A (défaut 60)")
    p.add_argument("--capture", metavar="FICHIER.png", help="enregistre une image et quitte")
    args = p.parse_args(argv)

    state = DemoState(args.taille, args.densite, args.cluster, args.seed, args.agents)
    app = DemoApp(state, headless=bool(args.capture))
    if args.capture:
        app.capture(args.capture)
        print(f"Image enregistrée : {args.capture}")
    else:
        app.lancer()


if __name__ == "__main__":
    main()
