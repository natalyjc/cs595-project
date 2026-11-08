"""Figures for the modeling section of the README.

Run from the project root after evaluate.py and multi_horizon.py:
    python modeling/make_figures.py
Writes PNGs to modeling/figures/.
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evaluate import OUT, ROOT
from multi_horizon import LAST_YEAR, evaluate_horizon

FIG = ROOT / "modeling" / "figures"

# Reference palette (light mode), assigned by role in fixed order.
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
GRAY, INK, INK2, GRID = "#9b9a94", "#0b0b0b", "#52514e", "#e6e5e0"
SURFACE = "#fcfcfb"
SERIES = {"blend": BLUE, "ridge": ORANGE, "trend_longrun": AQUA, "naive": GRAY}
LABEL = {"blend": "Ridge + trend (final)", "ridge": "Ridge", "trend_longrun": "Long-run trend",
         "naive": "Naive (no change)", "momentum_3y": "3-year momentum",
         "random_forest": "Random forest", "lightgbm": "LightGBM"}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False, "lines.linewidth": 2,
})


def save(fig, name):
    fig.savefig(FIG / name, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print("wrote", FIG / name)


def fig_one_year():
    """Test MAE for every model at 1 year ahead: baselines vs learned."""
    r = pd.read_csv(OUT / "test_results.csv")
    r = r[r.target_year.isna()].sort_values("mae_growth_pp", ascending=False)
    baselines = {"naive", "momentum_3y", "trend_longrun"}
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    colors = [GRAY if m in baselines else BLUE for m in r.model]
    ax.barh([LABEL[m] for m in r.model], r.mae_growth_pp, color=colors, height=0.6)
    for y, v in enumerate(r.mae_growth_pp):
        ax.text(v + 0.03, y, f"{v:.2f}", va="center", color=INK2, fontsize=9)
    ax.set_xlabel("Mean absolute error in growth (percentage points), test years 2024-2026")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, r.mae_growth_pp.max() * 1.12)
    ax.set_title("One year ahead: learned models beat every baseline, by ~10%")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=GRAY), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
              labels=["Baseline (no training)", "Learned model"], loc="upper center",
              bbox_to_anchor=(0.4, -0.2), ncol=2)
    save(fig, "1_one_year_models.png")


def fig_by_horizon():
    """Test MAE by horizon for the multi-horizon candidates."""
    r = pd.read_csv(OUT / "multi_horizon_results.csv")
    p = r.pivot(index="horizon", columns="model", values="test_mae_growth_pp")
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    for m in ["naive", "trend_longrun", "ridge", "blend"]:
        ax.plot(p.index, p[m], color=SERIES[m], marker="o", markersize=5,
                linewidth=2.6 if m == "blend" else 2, label=LABEL[m], zorder=3 if m == "blend" else 2)
    ax.set_xticks(p.index, [f"{h}\n({LAST_YEAR + h})" for h in p.index])
    ax.set_xlabel("Years ahead (forecast year)")
    ax.set_ylabel("Test MAE, growth (pct points)")
    ax.set_ylim(0, None)
    ax.set_title("Combining ridge with the trend is best at every horizon")
    ax.legend(loc="upper left")
    save(fig, "2_error_by_horizon.png")


def fig_horizon_cap():
    """Why the slider stops at 2031: training windows and interval reliability for h = 1..9."""
    rows = []
    for h in range(1, 10):
        res, s, X, _ = evaluate_horizon(h)
        n_train = res[0]["n_train"]
        rows.append({"h": h, "year": LAST_YEAR + h, "windows": n_train / X.country.nunique(),
                     "width": 100 * (np.exp(s["q_val"]) - 1), "coverage": 100 * s["test_coverage"]})
    d = pd.DataFrame(rows)
    d.to_csv(OUT / "horizon_cap.csv", index=False)

    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.2), sharex=True)
    kept = d.h <= 5
    colors = np.where(kept, BLUE, GRAY)
    panels = [("windows", "Training windows per country", "{:.0f}"),
              ("width", "90% interval half-width (% of CO2)", "{:.0f}%"),
              ("coverage", "Test coverage of the 90% interval (%)", "{:.0f}%")]
    for ax, (col, title, fmt) in zip(axes, panels):
        ax.bar(d.year, d[col], color=colors, width=0.7)
        for x, v in zip(d.year, d[col]):
            ax.text(x, v, fmt.format(v), ha="center", va="bottom", fontsize=8, color=INK2)
        ax.set_title(title, fontsize=10)
        ax.set_xticks(d.year, [str(y)[2:] for y in d.year])
        ax.grid(axis="x", visible=False)
    axes[2].axhline(90, color=INK2, linewidth=1, linestyle="--")
    axes[2].set_ylim(0, 105)
    axes[1].set_xlabel("Forecast year (20xx)")
    fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=GRAY)],
               labels=["Kept (2027-2031)", "Dropped (2032-2035, originally planned)"],
               loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("Past 2031, training data keeps shrinking and the 90% interval jumps to +/-16-26%",
                 x=0.01, ha="left", y=1.02, fontweight="bold", fontsize=11)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.24)
    save(fig, "3_horizon_cap.png")
    return d


def fig_examples():
    """History + forecast with 90% interval for four countries."""
    data = json.loads((OUT / "forecasts.json").read_text())["countries"]
    countries = ["China", "United States", "Germany", "Kenya"]
    fig, axes = plt.subplots(1, 4, figsize=(11, 2.9))
    for ax, c in zip(axes, countries):
        hist = {int(k): v for k, v in data[c]["history"].items()}
        fc = data[c]["forecast"]
        hy = [y for y in hist if y >= 2014]
        ax.plot(hy, [hist[y] for y in hy], color=INK2, linewidth=2)
        fy = [LAST_YEAR] + [f["year"] for f in fc]
        ax.fill_between(fy, [hist[LAST_YEAR]] + [f["lo"] for f in fc],
                        [hist[LAST_YEAR]] + [f["hi"] for f in fc], color=BLUE, alpha=0.18, linewidth=0)
        ax.plot(fy, [hist[LAST_YEAR]] + [f["co2_mt"] for f in fc], color=BLUE, linewidth=2)
        ax.axvline(LAST_YEAR, color=GRID, linewidth=1)
        ax.set_title(c, fontsize=10)
        ax.set_xticks([2015, 2020, 2025, 2030])
    axes[0].set_ylabel("CO2 (Mt)")
    fig.legend(handles=[plt.Line2D([], [], color=INK2), plt.Line2D([], [], color=BLUE),
                        plt.Rectangle((0, 0), 1, 1, color=BLUE, alpha=0.18)],
               labels=["History", "Forecast", "90% interval"], loc="upper right", ncol=3,
               bbox_to_anchor=(1.0, 1.1))
    fig.suptitle("Example forecasts, 2027-2031", x=0.01, ha="left", y=1.1, fontweight="bold", fontsize=11)
    fig.tight_layout()
    save(fig, "4_example_forecasts.png")


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    fig_one_year()
    fig_by_horizon()
    print(fig_horizon_cap().round(1).to_string(index=False))
    fig_examples()
