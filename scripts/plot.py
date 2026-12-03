import matplotlib.pyplot as plt
import numpy as np
from argparse import ArgumentParser
from pathlib import Path
import pandas as pd
from scipy.stats import spearmanr

def load_combined(csv: Path) -> pd.DataFrame:
    if not csv.exists():
        raise FileNotFoundError(f"{csv} does not exist - run main.py first")
    return pd.read_csv(csv, dtype={"benchmark": str})


def prepare(data: pd.DataFrame, solver: str, min_size: int):

    data = data[data["solver"] == solver]

    family_count = data["family"].value_counts()
    fams_to_keep = family_count[family_count >= min_size].index
    return data[data["family"].isin(fams_to_keep)], family_count


def family_to_realtime_plot(data: pd.DataFrame, solver: str, min_fams: int = 5, time_limit: float = 5000):

    data, family_count = prepare(data, solver=solver, min_size=min_fams)

    order = data.groupby("family")["real_time"].median().sort_values().index

    fig, ax = plt.subplots(figsize=(14, 6))
    rng = np.random.default_rng(0)

    for index, family in enumerate(order):

        group = data[data["family"] == family]
        sat = group[group["status"] == "SATISFIABLE"]
        unsat = group[group["status"] == "UNSATISFIABLE"]
        unknown = group[group["status"] == "UNKNOWN"]

        x_sat = index + rng.uniform(-0.3, 0.3, size=len(sat))
        x_unsat = index + rng.uniform(-0.3, 0.3, size=len(unsat))
        x_unknown = index + rng.uniform(-0.3, 0.3, size=len(unknown))

        
        ax.scatter(x_sat, sat["real_time"], marker="^", s=14, alpha=0.6, color="tab:green", label="SAT" if index == 0 else None)
        ax.scatter(x_unsat, unsat["real_time"], marker="o", s=14, alpha=0.6, color="tab:red", label="UNSAT" if index == 0 else None)
        ax.scatter(x_unknown, unknown["real_time"], marker="x", s=14, alpha=0.6, color="tab:purple", label="UNKNOWN" if index == 0 else None)
        
        ax.hlines(y=group["real_time"].median(), xmin=index - 0.35, xmax=index + 0.35, color="black", linewidth=2)
 
    ax.axhline(time_limit, linestyle="--", color="gray", linewidth=1)
    ax.set_yscale("log")

    ax.set_xticks(range(len(order)), labels=[f"{f} (n={family_count[f]})" for f in order], rotation=60, ha="right")

    ax.set_ylabel("Runtime (Real Time) [s]")
    ax.set_xlabel("Family")
    ax.set_title(f"{solver}: runtime per family (families with n >= {min_fams})")

    ax.legend()

    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()

    return fig


def family_to_size_plot(data: pd.DataFrame, solver: str, min_fams: int = 5, size_stat: str = "cs_clauses", time_limit: int = 5000):

    data, fam_count = prepare(data, solver=solver, min_size=min_fams)
    data = data.dropna(subset=[size_stat])

    families = data.groupby("family")["real_time"].median().sort_values().index

    colors = plt.get_cmap("tab10").colors # type: ignore
    markers = ["o", "s"]

    fig, ax = plt.subplots(figsize=(12, 7))

    for index, family in enumerate(families):

        group = data[data["family"] == family ]
        sat = group[group["status"] == "SATISFIABLE" ]
        unsat = group[group["status"] == "UNSATISFIABLE" ]
        unknown = group[group["status"] == "UNKNOWN"]

        color = colors[index % 10]
        marker = markers[index // 10 % 2]

        ax.scatter(sat[size_stat], sat["real_time"], marker=marker, s=22, color=color, alpha=0.8, zorder=3, label=f"{family} (n={fam_count[family]})")
        ax.scatter(unsat[size_stat], unsat["real_time"], marker=marker, s=22, color=color, edgecolors=color, zorder=3)
        ax.scatter(unknown[size_stat], unknown["real_time"], marker=marker, s=22, color="none", edgecolors=color, zorder=3)
        
    ax.axhline(time_limit, linestyle="--", color="grey", linewidth=1)

    ax.set_xscale("log")
    ax.set_yscale("log")

    ax.set_xlabel("Clauses (GBD instance)")
    ax.set_ylabel("Runtime (Real Time) [s]")

    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8, title="family (hollow = timeout)", title_fontsize=8)
    ax.grid(alpha=0.3)

    fig.tight_layout()

    return fig


def stat_box_plot(data: pd.DataFrame, solver: str, time_limit: int = 5000, min_fams: int = 5, stat: str = "cs_bytes", x_label: str | None = None):

    if x_label is None:
        x_label = stat 

    data = data[data["solver"] == solver].dropna(subset=[stat])
    data = data[data[stat] > 0]

    low = int(np.floor(np.log10(data[stat].min())))
    high = int(np.ceil(np.log10(data[stat].max()))) + 1
    edges = 10.0 ** np.arange(low, high + 1)
    data = data.assign(bin=pd.cut(data[stat], edges, right=False)) # type: ignore   
    bins = data["bin"].cat.categories
    groups = [data[data["bin"] == b] for b in bins]

    fig, ax = plt.subplots(figsize=(10, 6))
    rng = np.random.default_rng(0)

    ax.boxplot([group["real_time"] for group in groups], positions=range(len(bins)), widths=0.6, showfliers=False)

    for index, group in enumerate(groups):
        x = index + rng.uniform(-0.25, 0.25, size=len(group))
        sat = (group["status"] == "SATISFIABLE").to_numpy()
        unsat = (group["status"] == "UNSATISFIABLE").to_numpy()
        unknown = (group["status"] == "UNKNOWN").to_numpy()

        ax.scatter(x[sat], group["real_time"][sat], marker="^", s=10, alpha=0.6, color="tab:green", zorder=3, label="SAT" if index == 0 else None)
        ax.scatter(x[unsat], group["real_time"][unsat], marker="o", s=10, alpha=0.6, color="tab:red", zorder=3, label="UNSAT" if index == 0 else None)
        ax.scatter(x[unknown], group["real_time"][unknown], marker="x", s=10, alpha=0.6, color="tab:purple", zorder=3, label="UNKNOWN" if index == 0 else None)
    
    
    ax.axhline(time_limit, linestyle="--", color="grey", linewidth=1)
    ax.set_yscale("log")
    labels = [f"$10^{{{int(np.log10(b.left))}}}$–$10^{{{int(np.log10(b.right))}}}$\n(n={len(g)})" for b, g in zip(bins, groups)]
    ax.set_xticks(range(len(bins)), labels=labels)

    ax.set_xlabel(x_label)
    ax.set_ylabel("Total Realtime [s]")
    ax.set_title(f"{solver}: runtime by {stat}")

    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    return fig


def spearman_ci(x, y, rng, n_boot: int = 2000):
    """Spearman rho plus 95% percentile bootstrap interval (pairs resampled together)."""
    x, y = np.asarray(x), np.asarray(y)
    rho = spearmanr(x, y)[0]
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    boot = np.array([spearmanr(x[i], y[i])[0] for i in idx])
    low, high = np.nanpercentile(boot, [2.5, 97.5])
    return rho, low, high

CNF_STATS = ["cs_variables", "cs_clauses", "cs_literals", "cs_bytes", "cs_clause_variable_ratio",
             "cs_smallest_size", "cs_median_size", "cs_average_size", "cs_largest_size",
             "cs_smallest_size_count", "cs_largest_size_count", "cs_sum_of_size_squares",
             "cs_maximum_literal_occurrence", "cs_maximum_variable_occurrence"]


def runtime_data(data: pd.DataFrame, time_limit: float):
    """Timeouts: capped at the limit (all share the top rank). Crashes (UNKNOWN well before the limit): dropped."""
    data = data.dropna(subset=["real_time"])
    solved = data["status"].isin(["SATISFIABLE", "UNSATISFIABLE"])
    data = data[solved | (data["real_time"] >= 0.95 * time_limit)]
    return data.assign(runtime=data["real_time"].clip(upper=time_limit))


def rho_plot(table: pd.DataFrame, labels: list[str], title: str, xlabel: str):
    """Dot plot of rho with interval, one row per entry of the (sorted) table."""
    y = np.arange(len(table))
    xerr = [(table["rho"] - table["low"]).clip(lower=0), (table["high"] - table["rho"]).clip(lower=0)]

    fig, ax = plt.subplots(figsize=(7, 0.35 * len(table) + 1.5))
    ax.errorbar(table["rho"], y, xerr=xerr, fmt="o", color="tab:blue", capsize=3)
    ax.axvline(0, linestyle="--", color="gray", linewidth=1)

    ax.set_yticks(y, labels=labels)
    ax.set_xlim(-1, 1)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.grid(axis="x", alpha=0.3)

    fig.tight_layout()

    return fig


def spearman_plot(data: pd.DataFrame, solver: str, stat: str = "cs_bytes", min_fams: int = 10, time_limit: float = 5000, n_boot: int = 2000):
    """One stat vs. runtime, one row per family."""
    data, _ = prepare(data, solver=solver, min_size=min_fams)
    data = runtime_data(data.dropna(subset=[stat]), time_limit)

    rng = np.random.default_rng(0)
    rows = [(family, len(group), *spearman_ci(group[stat], group["runtime"], rng, n_boot)) for family, group in data.groupby("family")]
    table = pd.DataFrame(rows, columns=["family", "n", "rho", "low", "high"]).sort_values("rho")

    fig = rho_plot(table, [f"{f} (n={n})" for f, n in zip(table["family"], table["n"])],
                   f"{solver}: {stat} vs. runtime per family (families with n >= {min_fams})",
                   f"Spearman rho ({stat} vs. runtime), 95% bootstrap interval")

    return fig, table


def spearman_stats_plot(data: pd.DataFrame, solver: str, stats: list[str] = CNF_STATS, time_limit: float = 5000, n_boot: int = 2000):
    """Each stat vs. runtime, all instances pooled (families ignored), one row per stat."""
    data = runtime_data(data[data["solver"] == solver], time_limit)

    rng = np.random.default_rng(0)
    rows = []
    for stat in stats:
        group = data.dropna(subset=[stat])
        rows.append((stat, len(group), *spearman_ci(group[stat], group["runtime"], rng, n_boot)))
    table = pd.DataFrame(rows, columns=["stat", "n", "rho", "low", "high"]).sort_values("rho")

    fig = rho_plot(table, [s.removeprefix("cs_") for s in table["stat"]],
                   f"{solver}: CNF stats vs. runtime, all instances (n={table['n'].max()})",
                   "Spearman rho (stat vs. runtime), 95% bootstrap interval")

    return fig, table


if __name__ == "__main__":
    parser: ArgumentParser = ArgumentParser()
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--o", type=Path, help="Directory to save the plot")
    parser.add_argument("--solver", type=str, default="cadical")
    parser.add_argument("--stat", type=str, help="stat to do the boxplot with", default="cs_bytes")
    parser.add_argument("--box_only", action="store_true", help="flag to only run the boxplot for a given cnfstat")

    args = parser.parse_args()

    df = load_combined(args.csv)
    real_time_plot = family_to_realtime_plot(df, args.solver)
    family_size_plot = family_to_size_plot(df, args.solver)
    box_plot = stat_box_plot(df, args.solver, stat=args.stat)
    spearman, spearman_table = spearman_plot(df, args.solver, stat=args.stat)
    stats_spearman, stats_spearman_table = spearman_stats_plot(df, args.solver)
    print(spearman_table.to_string(index=False))
    print(stats_spearman_table.to_string(index=False))

    if not args.box_only:
        real_time_plot.savefig(args.o / "families" / f"runtime_family_{args.solver}.pdf", bbox_inches="tight")
        family_size_plot.savefig(args.o / "families" / f"family_size_{args.solver}.pdf", bbox_inches="tight")        

    if args.o is not None:

        (args.o / "cnfstats").mkdir(parents=True, exist_ok=True)
        box_plot.savefig(args.o / "cnfstats" / f"{args.stat}_boxplot_{args.solver}.pdf", bbox_inches="tight")
        spearman.savefig(args.o / "cnfstats" / f"{args.stat}_spearman_{args.solver}.pdf", bbox_inches="tight")
        spearman_table.to_csv(args.o / "cnfstats" / f"{args.stat}_spearman_{args.solver}.csv", index=False)
        stats_spearman.savefig(args.o / "cnfstats" / f"all_stats_spearman_{args.solver}.pdf", bbox_inches="tight")
        stats_spearman_table.to_csv(args.o / "cnfstats" / f"all_stats_spearman_{args.solver}.csv", index=False)

        if not args.box_only:
            args.o.mkdir(parents=True, exist_ok=True)
            (args.o / "families").mkdir(parents=True, exist_ok=True)
            (args.o / "cnfstats").mkdir(parents=True, exist_ok=True)
            real_time_plot.savefig(args.o / "families" / f"runtime_family_{args.solver}.pdf", bbox_inches="tight")
            family_size_plot.savefig(args.o / "families" / f"family_size_{args.solver}.pdf", bbox_inches="tight")
    else:
        plt.show()
