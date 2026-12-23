"""Measures how much sales change when the price changes, one category at a time.

The main number is price sensitivity (economists say price elasticity). At -2, a 1% lower
price sells about 2% more units.
"""
import numpy as np
import pandas as pd

from common import FULL, PRICE_ONLY, effect, fit_model, load_weekly, make_inputs, range_95, save

DEAL = 0.90  # a deal week is one where people paid at least 10% less than usual


def measure_category(table):
    lines = table["line"]
    how_many = lines.nunique()
    full = fit_model(table["units"], make_inputs(table, FULL), lines)
    simple = fit_model(table["units"], make_inputs(table, PRICE_ONLY, with_season=False), lines)
    low, high = range_95(full, "log_price", how_many)

    # How much extra display and ad space does a deal usually come with here?
    is_deal = table["price"] <= DEAL
    extra_display = average_change(table, "display")
    extra_ad = average_change(table, "ad")
    boost = effect(full, "display") * extra_display + effect(full, "ad") * extra_ad

    return {
        "lines": how_many,
        "units": int(table["units"].sum()),
        "sensitivity": full.params["log_price"],
        "low": low,
        "high": high,
        "price_only": simple.params["log_price"],
        "display_effect": effect(full, "display"),
        "ad_effect": effect(full, "ad"),
        "usual_extra_display": extra_display,
        "usual_extra_ad": extra_ad,
        "display_and_ad_lift": np.exp(boost) - 1,
        "deal_weeks": int(is_deal.sum()),
        "usual_discount": 1 - table[is_deal]["price"].median(),
        "deepest_discount": 1 - table["price"].quantile(0.02),
    }


def average_change(table, column):
    """Compare each line's deal weeks with its own other weeks, then average over the lines."""
    changes = []
    for line in table["line"].unique():
        rows = table[table["line"] == line]
        is_deal = rows["price"] <= DEAL
        if is_deal.any() and (~is_deal).any():
            changes.append(rows[is_deal][column].mean() - rows[~is_deal][column].mean())
    return float(np.mean(changes))


def measure_all_lines(table):
    """One model for every line at once. Used for the effects that are too small to see alone."""
    inputs = table[["log_price", "log_price_last_week", "display", "ad"]].copy()
    inputs = inputs.join(pd.get_dummies(table["week"], prefix="week", drop_first=True, dtype=float))
    inputs = inputs.join(pd.get_dummies(table["line"], prefix="line", dtype=float))
    return fit_model(table["units"], inputs, table["line"])


def measure_whole_categories(table):
    """The same question for whole categories: when prices fall across a category, how much
    more does the whole category sell? Sales that only move between brands cancel out here.
    """
    columns = ["log_price", "log_price_last_week", "display", "ad"]
    table = table.copy()
    table["weight"] = table.groupby("line")["units"].transform("sum")
    for column in columns:
        table[column] = table[column] * table["weight"]
    totals = table.groupby(["category", "week"])[columns + ["weight", "units"]].sum().reset_index()
    for column in columns:
        totals[column] = totals[column] / totals["weight"]

    inputs = totals[columns].copy()
    inputs = inputs.join(pd.get_dummies(totals["week"], prefix="week", drop_first=True, dtype=float))
    inputs = inputs.join(pd.get_dummies(totals["category"], prefix="category", dtype=float))
    return fit_model(totals["units"], inputs, totals["category"])


def count_always_on_deal(table):
    """How many product lines were on deal in more than 95% of their weeks?"""
    count = 0
    for share in (table["price"] <= DEAL).groupby(table["line"]).mean():
        if share > 0.95:
            count = count + 1
    return count


def describe(result, name, groups):
    low, high = range_95(result, name, groups)
    return {"value": result.params[name], "low": low, "high": high}


def main():
    table = load_weekly()
    categories = {}
    for category in sorted(table["category"].unique()):
        rows = table[table["category"] == category].reset_index(drop=True)
        categories[category] = measure_category(rows)
        found = categories[category]
        print(f"{category:22} {found['sensitivity']:6.2f}  ({found['low']:.2f} to {found['high']:.2f})"
              f"   price only: {found['price_only']:.2f}   usual deal: {found['usual_discount']:.0%} off,"
              f" display and ad add {found['display_and_ad_lift']:.0%}")

    lines = measure_all_lines(table)
    whole = measure_whole_categories(table)
    overall = {
        "rows": len(table),
        "lines": int(table["line"].nunique()),
        "categories": len(categories),
        "deal_weeks": int((table["price"] <= DEAL).sum()),
        "always_on_deal": count_always_on_deal(table),
        "one_line": describe(lines, "log_price", table["line"].nunique()),
        "whole_category": describe(whole, "log_price", len(categories)),
        "last_week": describe(lines, "log_price_last_week", table["line"].nunique()),
    }
    print(overall)
    save("sensitivity.json", {"overall": overall, "categories": categories})


if __name__ == "__main__":
    main()
