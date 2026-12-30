"""Draw docs/ranking.png from data/ranking.csv."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
MIN_HOUSEHOLDS = 10_000
MAX_BARS = 15
# State-wide figure from IBGE table 9585; it cannot be derived from city percentages.
STATE_AVERAGE = 58.5

SURFACE, INK, MUTED = "#fcfcfb", "#0b0b0b", "#52514e"
HIGHLIGHT, OTHER = "#2a78d6", "#b9b8b2"


def read_cities():
    with open(ROOT / "data" / "ranking.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def eligible(cities):
    return [c for c in cities
            if c["pct_households"] and int(c["households"]) >= MIN_HOUSEHOLDS]


def select_cities(cities):
    """The largest eligible cities, sorted by share of households without trees."""
    largest = sorted(eligible(cities), key=lambda c: int(c["households"]), reverse=True)
    return sorted(largest[:MAX_BARS], key=lambda c: float(c["pct_households"]), reverse=True)


def main():
    cities = read_cities()
    shown = select_cities(cities)
    names = [c["city"].removesuffix(" - SC") for c in shown]
    values = [float(c["pct_households"]) for c in shown]

    fig, ax = plt.subplots(figsize=(9, 7), dpi=160, facecolor=SURFACE)
    fig.subplots_adjust(left=0.22, right=0.96, top=0.85, bottom=0.11)
    ax.set_facecolor(SURFACE)
    bars = ax.barh(names, values, height=0.68,
                   color=[HIGHLIGHT] + [OTHER] * (len(shown) - 1))
    ax.bar_label(bars, labels=[f"{v:.1f}%" for v in values], padding=4,
                 color=INK, fontsize=9,
                 zorder=3, bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 2})
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="y", length=0, labelcolor=INK, labelsize=10)

    ax.axvline(STATE_AVERAGE, color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=0)
    ax.text(STATE_AVERAGE, 1.01, f"Statewide: {STATE_AVERAGE}%",
            transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", color=MUTED, fontsize=9)

    fig.text(0.03, 0.95, f"In {names[0]}, {values[0]:.0f}% of households live on streets with no trees",
             color=INK, fontsize=14, fontweight="bold")
    fig.text(0.03, 0.912,
             f"Santa Catarina, Brazil: the {len(shown)} largest of the "
             f"{len(eligible(cities))} cities with {MIN_HOUSEHOLDS:,}+ surveyed households",
             color=MUTED, fontsize=10)
    fig.text(0.03, 0.035,
             "Source: IBGE, 2022 Census, table 9585. Surveyed urban areas only.\n"
             f"Cutoff: {MIN_HOUSEHOLDS:,}+ surveyed households, then the {MAX_BARS} with the most.",
             color=MUTED, fontsize=8.5)
    fig.savefig(ROOT / "docs" / "ranking.png", facecolor=SURFACE)


if __name__ == "__main__":
    main()
