import matplotlib.pyplot as plt
import numpy as np
from argparse import ArgumentParser
from pathlib import Path
import pandas as pd
from scipy.stats import spearmanr

STATUS_MARKER = {
    "SATISFIABLE": ("^", "tab:green", "SAT"),
    "UNSATISFIABLE": ("o", "tab:red", "UNSAT"),
    "UNKNOWN": ("x", "tab:purple", "UNKNOWN")
}


def load_combined(csv: Path) -> pd.DataFrame:
    if not csv.exists():
        raise FileNotFoundError(f"{csv} does not exist - run main.py first")
    return pd.read_csv(csv, dtype={"benchmark": str})


def yield_slope(x, y):
    slope, interception = np.polyfit(np.log10(x), np.log10(y), 1)
    return slope, interception


def ref_line(ax, x, y, slope: float = 1.0, label: str | None = None):
    log_x, log_y = np.log10(np.asarray(x)), np.log10(np.asarray(y))
    x0, y0 = np.median(log_x), np.median(log_y)
    xs = np.logspace(log_x.min(), log_x.max(), 50)
    ax.plot(xs, 10 ** (y0 + slope * (np.log10(xs) - x0)), linestyle="--", color="gray", linewidth=1, label=label)


def prepare(data: pd.DataFrame, solver: str, min_size: int):

    data = data[data["solver"] == solver]

    family_count = data["family"].value_counts()
    fams_to_keep = family_count[family_count >= min_size].index
    return data[data["family"].isin(fams_to_keep)], family_count


def extract_ticks(data: pd.DataFrame, time_metric: str, min_time: float = 1.0):

    data = data.dropna(subset=["ticks"])
    return data.assign(rate=data["ticks"] / data[time_metric], short=data[time_metric] < min_time)


def status_scatter(ax, x, y, status, s: float = 14, alpha: float = 0.6, label: bool = True):
    x, y, status = np.asarray(x), np.asarray(y), np.asarray(status)
    for key, (marker, color, name) in STATUS_MARKER.items():
        mask = status == key
        if mask.sum() == 0:
            continue
        ax.scatter(x[mask], y[mask], marker=marker, color=color, s=s, alpha=alpha, zorder=3, label=f"{name} (n={mask.sum()})" if label else None)

def family_to_realtime_plot(data: pd.DataFrame, solver: str, time_metric: str = "real_time" ,min_fams: int = 5, time_limit: float = 5000):

    data, family_count = prepare(data, solver=solver, min_size=min_fams)

    order = data.groupby("family")[time_metric].median().sort_values().index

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
        
        ax.scatter(x_sat, sat[time_metric], marker="^", s=14, alpha=0.6, color="tab:green", label="SAT" if index == 0 else None)
        ax.scatter(x_unsat, unsat[time_metric], marker="o", s=14, alpha=0.6, color="tab:red", label="UNSAT" if index == 0 else None)
        ax.scatter(x_unknown, unknown[time_metric], marker="x", s=14, alpha=0.6, color="tab:purple", label="UNKNOWN" if index == 0 else None)
        
        ax.hlines(y=group[time_metric].median(), xmin=index - 0.35, xmax=index + 0.35, color="black", linewidth=2)
 
    ax.axhline(time_limit, linestyle="--", color="gray", linewidth=1)
    ax.set_yscale("log")

    ax.set_xticks(range(len(order)), labels=[f"{f} (n={family_count[f]})" for f in order], rotation=60, ha="right")

    ax.set_ylabel(f"{time_metric} [s]")
    ax.set_xlabel("Family")
    ax.set_title(f"{solver}: runtime per family (families with n >= {min_fams})")

    ax.legend()

    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()

    return fig


def family_to_size_plot(data: pd.DataFrame, solver: str, time_metric: str = "real_time" ,min_fams: int = 5, size_stat: str = "cs_clauses", time_limit: int = 5000):

    data, fam_count = prepare(data, solver=solver, min_size=min_fams)
    data = data.dropna(subset=[size_stat])

    families = data.groupby("family")[time_metric].median().sort_values().index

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

        ax.scatter(sat[size_stat], sat[time_metric], marker=marker, s=22, color=color, alpha=0.8, zorder=3, label=f"{family} (n={fam_count[family]})")
        ax.scatter(unsat[size_stat], unsat[time_metric], marker=marker, s=22, color=color, edgecolors=color, zorder=3)
        ax.scatter(unknown[size_stat], unknown[time_metric], marker=marker, s=22, color="none", edgecolors=color, zorder=3)
        
    ax.axhline(time_limit, linestyle="--", color="grey", linewidth=1)

    ax.set_xscale("log")
    ax.set_yscale("log")

    ax.set_xlabel("Clauses (GBD instance)")
    ax.set_ylabel(f"{time_metric} [s]")

    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8, title="family (hollow = timeout)", title_fontsize=8)
    ax.grid(alpha=0.3)

    fig.tight_layout()

    return fig


def stat_box_plot(data: pd.DataFrame, solver: str, time_metric: str = "real_time" ,time_limit: int = 5000, min_fams: int = 5, stat: str = "cs_bytes", x_label: str | None = None):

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

    ax.boxplot([group[time_metric] for group in groups], positions=range(len(bins)), widths=0.6, showfliers=False)

    for index, group in enumerate(groups):
        x = index + rng.uniform(-0.25, 0.25, size=len(group))
        sat = (group["status"] == "SATISFIABLE").to_numpy()
        unsat = (group["status"] == "UNSATISFIABLE").to_numpy()
        unknown = (group["status"] == "UNKNOWN").to_numpy()

        ax.scatter(x[sat], group[time_metric][sat], marker="^", s=10, alpha=0.6, color="tab:green", zorder=3, label="SAT" if index == 0 else None)
        ax.scatter(x[unsat], group[time_metric][unsat], marker="o", s=10, alpha=0.6, color="tab:red", zorder=3, label="UNSAT" if index == 0 else None)
        ax.scatter(x[unknown], group[time_metric][unknown], marker="x", s=10, alpha=0.6, color="tab:purple", zorder=3, label="UNKNOWN" if index == 0 else None)
    
    
    ax.axhline(time_limit, linestyle="--", color="grey", linewidth=1)
    ax.set_yscale("log")
    labels = [f"$10^{{{int(np.log10(b.left))}}}$–$10^{{{int(np.log10(b.right))}}}$\n(n={len(g)})" for b, g in zip(bins, groups)]
    ax.set_xticks(range(len(bins)), labels=labels)

    ax.set_xlabel(x_label)
    ax.set_ylabel(f"{time_metric} [s]")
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


def runtime_data(data: pd.DataFrame, time_limit: float, time_metric: str = "real_time"):
    """Timeouts: capped at the limit (all share the top rank). Crashes (UNKNOWN well before the limit): dropped."""
    data = data.dropna(subset=[time_metric])
    solved = data["status"].isin(["SATISFIABLE", "UNSATISFIABLE"])
    data = data[solved | (data[time_metric] >= 0.95 * time_limit)]
    timeout = data["status"] == "UNKNOWN"
    return data.assign(runtime=data[time_metric].clip(upper=time_limit).mask(timeout, time_limit))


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


def spearman_plot(data: pd.DataFrame, solver: str, time_metric: str = "real_time" ,stat: str = "cs_bytes", min_fams: int = 10, time_limit: float = 5000, n_boot: int = 2000):
    """One stat vs. runtime, one row per family."""
    data, _ = prepare(data, solver=solver, min_size=min_fams)
    data = runtime_data(data.dropna(subset=[stat]), time_limit, time_metric)

    rng = np.random.default_rng(0)
    rows = [(family, len(group), *spearman_ci(group[stat], group[time_metric], rng, n_boot)) for family, group in data.groupby("family")]
    table = pd.DataFrame(rows, columns=["family", "n", "rho", "low", "high"]).sort_values("rho")

    fig = rho_plot(table, [f"{f} (n={n})" for f, n in zip(table["family"], table["n"])],
                   f"{solver}: {stat} vs. runtime per family (families with n >= {min_fams})",
                   f"Spearman rho ({stat} vs. runtime), 95% bootstrap interval")

    return fig, table


def spearman_stats_plot(data: pd.DataFrame, solver: str, time_metric: str = "real_time",stats: list[str] = CNF_STATS, time_limit: float = 5000, n_boot: int = 2000, min_time: float = 1.0):
    """Each stat vs. runtime, all instances pooled (families ignored), one row per stat."""

    data = data[data[time_metric] >= min_time]
    data = runtime_data(data[data["solver"] == solver], time_limit, time_metric)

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


def stat_to_rate_plot(data: pd.DataFrame, solver: str, stat: str = "cs_bytes", time_metric: str = "solve_time", time_limit: float = 5000, min_time: float = 1.0):
    data = runtime_data(data[data["solver"] == solver].dropna(subset=[stat]), time_limit)
    data = extract_ticks(data, time_metric, min_time)
    long = data[~data["short"]]
    short = data[data["short"] & np.isfinite(data["rate"])]

    slope, intercept = yield_slope(long[stat], long["rate"])
    table = pd.DataFrame([(stat, time_metric, len(long), slope)], columns=["stat", "time_metric", "n", "slope"])

    fig, ax = plt.subplots(figsize=(7, 6))
    status_scatter(ax, long[stat], long["rate"], long["status"])
    ylim = ax.get_ylim()
    ax.scatter(short[stat], short["rate"], marker=".", s=14, color="lightgray", zorder=2, label=f"below {min_time:g} s (n={len(short)}, not in fit)")

    xs = np.logspace(np.log10(long[stat].min()), np.log10(long[stat].max()), 50)
    ax.plot(xs, 10 ** (intercept + slope * np.log10(xs)), color="black", linewidth=1.5, label=f"fit in log-log, slope {slope:.3f}")
    ax.set_ylim(ylim)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(stat)
    ax.set_ylabel(f"Ticks per second ({time_metric})")
    ax.set_title(f"{solver}: tick rate vs. {stat}")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig, table


def scale_plot(data: pd.DataFrame, solver: str, stat: str = "cs_bytes", time_metric: str = "solve_time", time_limit: float = 5000, min_time: float = 1.0):
    data = runtime_data(data[data["solver"] == solver].dropna(subset=[stat]), time_limit, time_metric)
    data = extract_ticks(data, time_metric, min_time)
    long = data[~data["short"]]
    short = data[data["short"]]

    fig, (ax_ticks, ax_time) = plt.subplots(1, 2, figsize=(13, 6), sharex=True)

    for ax, y in ((ax_ticks, "ticks"), (ax_time, time_metric)):
        first = ax is ax_ticks
        status_scatter(ax, long[stat], long[y], long["status"], label=first)        
        ax.scatter(short[stat], short[y], marker=".", s=14, color="lightgray", zorder=2, label=f"below {min_time:g} s (n={len(short)})" if first else None)

        ref_line(ax, long[stat], long[y], label="slope 1 (linear)" if first else None)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel(stat)
        ax.grid(alpha=0.3)
    
    ax_time.axhline(time_limit, linestyle=":", color="gray", linewidth=1)
    ax_ticks.set_ylabel("Ticks")
    ax_time.set_ylabel(" solve time [s]")
    ax_ticks.set_title("Ticks")
    ax_time.set_title(time_metric)
    ax_ticks.legend(fontsize=8, loc="upper left")
    fig.suptitle(f"{solver}: effort vs. {stat} (x = timeout, lower bound)")
    fig.tight_layout()
    return fig


def cactus_plot(data: pd.DataFrame, solver: str, time_metric: str = "solve_time", time_limit: float = 5000):
    data = runtime_data(data[data["solver"] == solver], time_limit, time_metric)
    data = data.dropna(subset=["ticks"])    
    solved = data[data["status"].isin(["SATISFIABLE", "UNSATISFIABLE"])]

    fig, (ax_ticks, ax_time) = plt.subplots(1, 2, figsize=(13, 6), sharex=True)
    for ax, y in ((ax_ticks, "ticks"), (ax_time, time_metric)):
        values = np.sort(solved[y].to_numpy())
        ax.plot(np.arange(1, len(values) + 1), values, color="tab:blue", linewidth=2)
        ax.set_yscale("log")
        ax.set_xlabel(f"Solved instances ({len(solved)} of {len(data)})")
        ax.grid(alpha=0.3)

    ax_time.axhline(time_limit, linestyle="--", color="gray", linewidth=1, label=f"time limit {time_limit:g} s")
    ax_time.legend(fontsize=8, loc="upper left")
    ax_time.set_ylabel(f"{time_metric} [s]")
    ax_ticks.set_ylabel("Ticks")
    ax_time.set_title(time_metric)
    ax_ticks.set_title("Ticks")
    fig.suptitle(f"{solver}: cactus plot (each panel sorted on its own)")
    fig.tight_layout()
    return fig

if __name__ == "__main__":
    parser: ArgumentParser = ArgumentParser()
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--o", type=Path, help="Directory to save the plot")
    parser.add_argument("--solver", type=str, default="cadical")
    parser.add_argument("--stat", type=str, help="stat to do the boxplot with", default="cs_bytes")
    parser.add_argument("--time-metric", type=str, default="ticks")


    args = parser.parse_args()

    df = load_combined(args.csv)
    real_time_plot = family_to_realtime_plot(df, args.solver)
    family_size_plot = family_to_size_plot(df, args.solver)
    box_plot = stat_box_plot(df, args.solver, stat=args.stat)
    spearman, spearman_table = spearman_plot(df, args.solver, stat=args.stat)
    stats_spearman, stats_spearman_table = spearman_stats_plot(df, args.solver)
    rate_plot, rate_table = stat_to_rate_plot(df, args.solver, stat=args.stat,  time_metric=args.time_metric)


    if args.o is not None:

        (args.o / "families").mkdir(parents=True, exist_ok=True)
        (args.o / "cnfstats").mkdir(parents=True, exist_ok=True)
        (args.o / "ticks").mkdir(parents=True, exist_ok=True)
        box_plot.savefig(args.o / "cnfstats" / f"{args.stat}_boxplot_{args.solver}.pdf", bbox_inches="tight")
        spearman.savefig(args.o / "cnfstats" / f"{args.stat}_spearman_{args.solver}.pdf", bbox_inches="tight")
        spearman_table.to_csv(args.o / "cnfstats" / f"{args.stat}_spearman_{args.solver}.csv", index=False)
        stats_spearman.savefig(args.o / "cnfstats" / f"all_stats_spearman_{args.solver}.pdf", bbox_inches="tight")
        stats_spearman_table.to_csv(args.o / "cnfstats" / f"all_stats_spearman_{args.solver}.csv", index=False)
        real_time_plot.savefig(args.o / "families" / f"runtime_family_{args.solver}.pdf", bbox_inches="tight")
        family_size_plot.savefig(args.o / "families" / f"family_size_{args.solver}.pdf", bbox_inches="tight") 
        rate_plot.savefig(args.o / "ticks" / f"{args.stat}_rate_{args.solver}.pdf", bbox_inches="tight")
        rate_table.to_csv(args.o / "ticks" / f"{args.stat}_rate_{args.solver}.csv", index=False)
        scaling_plot = scale_plot(df, args.solver, stat=args.stat,  time_metric=args.time_metric)
        cactus = cactus_plot(df, args.solver, time_metric=args.time_metric)

        args.o.mkdir(parents=True, exist_ok=True)
        (args.o / "families").mkdir(parents=True, exist_ok=True)
        (args.o / "cnfstats").mkdir(parents=True, exist_ok=True)
        real_time_plot.savefig(args.o / "families" / f"runtime_family_{args.solver}_{args.time_metric}.pdf", bbox_inches="tight")
        family_size_plot.savefig(args.o / "families" / f"family_size_{args.solver}_{args.time_metric}.pdf", bbox_inches="tight")
        scaling_plot.savefig(args.o / "ticks" / f"{args.stat}_scale_{args.solver}_{args.time_metric}.pdf", bbox_inches="tight")
        cactus.savefig(args.o / "ticks" / f"cactus_{args.solver}_{args.time_metric}.pdf", bbox_inches="tight")
        
    else:
        plt.show()
