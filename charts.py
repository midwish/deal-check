"""Draws the two charts used in the memo and the README."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from common import PROJECT, RESULTS

BLUE, ORANGE, TEXT, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5, "text.color": TEXT,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": TEXT})


def clean(axis, title, note):
    for side in ["top", "right", "left", "bottom"]:
        axis.spines[side].set_visible(False)
    axis.tick_params(length=0)
    axis.grid(axis="x", color=GRID, linewidth=1)
    axis.set_axisbelow(True)
    axis.figure.text(0.015, 0.975, title, fontsize=14, fontweight="bold", va="top")
    axis.figure.text(0.015, 0.941, note, fontsize=10.5, color=MUTED, va="top")


def draw_margins(typical):
    def order(category):
        return typical[category]["margin_needed"] or 9
    names = sorted(typical, key=order, reverse=True)
    figure, axis = plt.subplots(figsize=(8.6, 9.4))
    figure.subplots_adjust(left=0.29, right=0.97, top=0.895, bottom=0.065)
    for row in range(len(names)):
        deal = typical[names[row]]
        best = deal["margin_needed_best_case"] or 1
        worst = deal["margin_needed_worst_case"]
        axis.plot([best, worst or 1.0], [row, row], color="#b6d5f8", linewidth=5, solid_capstyle="round")
        if worst is None:
            axis.annotate("", (1.035, row), (0.995, row), arrowprops={"arrowstyle": "->", "color": "#6aabf1"})
        if deal["margin_needed"] is None:
            axis.text(1.0, row + 0.32, "never pays", ha="right", va="bottom", fontsize=9, color=MUTED)
        else:
            axis.plot(deal["margin_needed"], row, "o", color=BLUE, markersize=8, markeredgecolor="white")
            if row == len(names) - 1 or deal["margin_needed"] > 0.8:
                axis.text(deal["margin_needed"], row + 0.32, f"{deal['margin_needed']:.0%}", ha="center", va="bottom", fontsize=9)
    labels = []
    for name in names:
        labels.append(f"{name}, {typical[name]['discount']:.0%} off")
    axis.set_yticks(range(len(names)), labels)
    axis.set_ylim(-0.7, len(names) - 0.1)
    axis.set_xlim(0.25, 1.05)
    axis.set_xticks([0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], ["30%", "40%", "50%", "60%", "70%", "80%", "90%", "100%"])
    clean(axis, "How much margin a typical deal needs to pay for itself",
          "Profit on one unit at full price, as a share of the price. Bars show the 95% range.")
    figure.savefig(PROJECT / "charts" / "margin_needed.png", dpi=150)
    plt.close(figure)


def draw_sensitivity(categories):
    names = sorted(categories, key=lambda name: categories[name]["sensitivity"], reverse=True)
    figure, axis = plt.subplots(figsize=(8.6, 9.0))
    figure.subplots_adjust(left=0.18, right=0.97, top=0.86, bottom=0.065)
    for row in range(len(names)):
        found = categories[names[row]]
        axis.plot([found["price_only"], found["sensitivity"]], [row, row], color="#c2c2c2", linewidth=2)
        axis.plot(found["price_only"], row, "o", color=ORANGE, markersize=8, markeredgecolor="white")
        axis.plot(found["sensitivity"], row, "o", color=BLUE, markersize=8, markeredgecolor="white")
    axis.set_yticks(range(len(names)), names)
    axis.set_ylim(-0.7, len(names) - 0.3)
    axis.set_xlabel("Price sensitivity. At -2, a price 1% lower sells about 2% more.")
    clean(axis, "Looking at price alone makes shoppers seem more price-sensitive",
          "Deals usually come with a display or an ad, and those sell units too.")
    keys = [Line2D([], [], marker="o", linestyle="", color=BLUE, markersize=8, label="Displays and ads counted separately"),
            Line2D([], [], marker="o", linestyle="", color=ORANGE, markersize=8, label="Price alone")]
    figure.legend(handles=keys, loc="upper left", bbox_to_anchor=(0.003, 0.92), ncols=2, frameon=False, handletextpad=0.3)
    figure.savefig(PROJECT / "charts" / "price_sensitivity.png", dpi=150)
    plt.close(figure)


if __name__ == "__main__":
    draw_margins(json.loads((RESULTS / "deals.json").read_text())["typical"])
    draw_sensitivity(json.loads((RESULTS / "sensitivity.json").read_text())["categories"])
