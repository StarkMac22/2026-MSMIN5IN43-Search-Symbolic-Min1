"""Graphiques PNG des benchmarks (matplotlib, sans affichage écran).

Chaque algorithme garde la même couleur ET le même marqueur dans tous les
graphiques ; les courbes portent aussi une étiquette directe, pour ne pas
dépendre de la couleur seule.
"""

import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

STYLE = {  # palette catégorielle validée (ordre fixe), une entité = une couleur
    "A*": {"color": "#257de0", "marker": "o"},
    "HPA*": {"color": "#f47230", "marker": "s"},
    "Flow field": {"color": "#00b894", "marker": "^"},
}
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
SCENARIOS = {"multi": "Destinations différentes", "partage": "Destination commune"}

plt.rcParams.update({
    "figure.dpi": 130, "font.size": 10, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlesize": 11, "axes.titlecolor": TEXT,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8, "legend.frameon": False,
})


def _series(summary, scenario, varied, algo, key):
    pts = sorted((s["value"], s[key]) for s in summary
                 if s["scenario"] == scenario and s["varied"] == varied
                 and s["algorithm"] == algo and s[key] is not None)
    return [p[0] for p in pts], [p[1] for p in pts]


def _line(ax, xs, ys, algo, label=None, scale=1.0, linestyle="-", end_label=True):
    st = STYLE[algo]
    ys = [y * scale for y in ys]
    ax.plot(xs, ys, color=st["color"], marker=st["marker"], markersize=7, linewidth=2,
            linestyle=linestyle, label=label or algo,
            markeredgecolor="white", markeredgewidth=1.2)
    if end_label and xs:
        ax.annotate(label or algo, (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", color=TEXT, fontsize=9)


def _legend_below(fig, ax):
    """Légende sous la figure : elle ne recouvre jamais les données."""
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), bbox_to_anchor=(0.5, 0))
    fig.subplots_adjust(bottom=0.22)


def _save(fig, path):
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def plot_time_vs_size(summary, out):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, scenario in zip(axes, SCENARIOS):
        for algo in STYLE:
            xs, ys = _series(summary, scenario, "size", algo, "query_mean_s")
            if xs:
                _line(ax, xs, ys, algo, scale=1000)
        ax.set_yscale("log")
        ax.set_title(SCENARIOS[scenario])
        ax.set_xlabel("Côté de la carte (cases)")
        ax.set_xticks(sorted({s["value"] for s in summary if s["varied"] == "size"}))
        ax.margins(x=0.15)
    axes[0].set_ylabel("Temps moyen par requête (ms, log)")
    _legend_below(fig, axes[1])
    fig.suptitle("Temps par requête selon la taille de la carte (prétraitement exclu)", color=TEXT)
    _save(fig, out / "temps_vs_taille.png")


def plot_total_vs_agents(summary, out):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for algo in STYLE:
        xs, ys = _series(summary, "partage", "n_queries", algo, "total_s")
        if xs:
            _line(ax, xs, ys, algo, scale=1000)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(sorted({s["value"] for s in summary if s["varied"] == "n_queries"}))
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.set_xlabel("Nombre d'agents (destination commune)")
    ax.set_ylabel("Temps total, prétraitement inclus (ms, log)")
    ax.set_title("Temps total selon le nombre d'agents")
    _legend_below(fig, ax)
    ax.margins(x=0.12)
    _save(fig, out / "temps_total_vs_agents.png")


def plot_clusters(summary, out):
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    xs, ys = _series(summary, "multi", "cluster_size", "HPA*", "preprocessing_s")
    _line(axes[0], xs, ys, "HPA*", scale=1000, end_label=False)
    axes[0].set_title("Prétraitement HPA* (ms)")
    for algo in ("A*", "HPA*"):
        xs, ys = _series(summary, "multi", "cluster_size", algo, "query_mean_s")
        _line(axes[1], xs, ys, algo, scale=1000)
    axes[1].set_title("Temps moyen par requête (ms)")
    _legend_below(fig, axes[1])
    xs, ys = _series(summary, "multi", "cluster_size", "HPA*", "ratio_mean")
    _line(axes[2], xs, ys, "HPA*", end_label=False)
    axes[2].axhline(1.0, color=TEXT2, linewidth=1, linestyle=":")
    axes[2].set_title("Ratio de qualité moyen (1 = optimal)")
    for ax in axes:
        ax.set_xlabel("Taille des clusters")
        ax.set_xticks(xs)
        ax.margins(x=0.15)
    fig.suptitle("Influence de la taille des clusters sur HPA* (destinations différentes)", color=TEXT)
    _save(fig, out / "hpa_taille_clusters.png")


def plot_quality(summary, out):
    variations = [("size", "Côté de la carte"), ("density", "Densité d'obstacles"),
                  ("cluster_size", "Taille des clusters")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
    for ax, (var, label) in zip(axes, variations):
        xs, ys = _series(summary, "multi", var, "HPA*", "ratio_mean")
        if not xs:  # variation absente de cette configuration
            ax.set_visible(False)
            continue
        _line(ax, xs, ys, "HPA*", label="HPA* moyen")
        xs, ys = _series(summary, "multi", var, "HPA*", "ratio_max")
        _line(ax, xs, ys, "HPA*", label="HPA* max", linestyle="--")
        ax.axhline(1.0, color=STYLE["A*"]["color"], linewidth=2)
        ax.annotate("A* / flow field = 1", (xs[0], 1.0), xytext=(0, 4), textcoords="offset points",
                    color=TEXT, fontsize=8)
        ax.set_xlabel(label)
        ax.set_xticks(xs)
        ax.margins(x=0.2)
    axes[0].set_ylabel("Coût / coût optimal (A*)")
    _legend_below(fig, axes[0])
    fig.suptitle("Qualité des chemins HPA* par rapport à l'optimal (destinations différentes)", color=TEXT)
    _save(fig, out / "ratio_qualite.png")


def plot_dynamic(per_modif, out):
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, (algo, prefix, unit) in zip(axes, [("HPA*", "hpa", "clusters"), ("Flow field", "flow", "cases")]):
        full = [r[f"{prefix}_full_s"] * 1000 for r in per_modif]
        inc = [r[f"{prefix}_incremental_s"] * 1000 for r in per_modif]
        means = [statistics.mean(full), statistics.mean(inc)]
        maxs = [max(full), max(inc)]
        color = STYLE[algo]["color"]
        bars = ax.bar([0, 1], means, width=0.6, color=color, edgecolor="white", linewidth=2)
        bars[1].set_hatch("//")
        bars[1].set_facecolor("white")
        bars[1].set_edgecolor(color)
        ax.scatter([0, 1], maxs, marker="_", s=400, color=TEXT, linewidths=2, zorder=3, label="maximum")
        for x, m, mx in zip([0, 1], means, maxs):
            ax.annotate(f"moy. {m:.2f}\nmax {mx:.2f}", (x, mx), xytext=(0, 6), textcoords="offset points",
                        ha="center", color=TEXT, fontsize=8)
        ax.set_xticks([0, 1], ["Reconstruction\ncomplète", "Mise à jour\nincrémentale"])
        ax.set_yscale("log")
        ax.set_title(algo)
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.25)
    axes[0].set_ylabel("Temps par modification (ms, log)")
    _legend_below(fig, axes[0])
    fig.suptitle("Obstacles dynamiques : reconstruction complète vs mise à jour incrémentale", color=TEXT)
    _save(fig, out / "dynamique.png")


def make_plots(summary, per_modif, out):
    plot_time_vs_size(summary, out)
    plot_total_vs_agents(summary, out)
    plot_clusters(summary, out)
    plot_quality(summary, out)
    plot_dynamic(per_modif, out)
