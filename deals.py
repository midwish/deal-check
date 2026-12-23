"""Did the discounts pay for themselves?

A deal sells more units but earns less on each one, including the ones people would have
bought anyway. Whether that is worth it depends on the margin: the profit on one unit at
full price, as a share of the price. The data has no costs, so instead of guessing a
margin, this works out the margin each deal would have needed.
"""
import json

import numpy as np

from common import RESULTS, load_weekly, save
from model import DEAL

MARGINS = [0.30, 0.40, 0.50, 0.60]


def extra_sales(discount, sensitivity, support):
    """Extra units, as a share of normal. support is the lift from display and ads."""
    return (1 - discount) ** sensitivity * (1 + support) - 1


def borrowed_sales(discount, last_week_effect):
    """Units lost the week after, because people stocked up."""
    return max(0.0, 1 - (1 - discount) ** last_week_effect)


def profit_change(discount, margin, extra, borrowed):
    """Change in profit, as a share of a normal week's profit."""
    during = (margin - discount) * (1 + extra)
    after = -margin * borrowed
    return (during + after - margin) / margin


def margin_needed(discount, extra, borrowed):
    """The margin where profit_change is exactly zero. None if no margin is enough."""
    if extra <= borrowed:
        return None
    needed = discount * (1 + extra) / (extra - borrowed)
    if needed >= 1:
        return None
    return needed


def review_typical_deals(categories, last_week_effect):
    """One typical deal per category: its usual discount with its usual display and ads."""
    review = {}
    for category in categories:
        found = categories[category]
        discount = found["usual_discount"]
        borrowed = borrowed_sales(discount, last_week_effect)
        answers = {}
        for name in ["sensitivity", "low", "high"]:
            extra = extra_sales(discount, found[name], found["display_and_ad_lift"])
            answers[name] = {"extra": extra, "margin_needed": margin_needed(discount, extra, borrowed)}
        price_alone = extra_sales(discount, found["sensitivity"], 0)
        review[category] = {
            "discount": discount,
            "extra_sales": answers["sensitivity"]["extra"],
            "margin_needed": answers["sensitivity"]["margin_needed"],
            "margin_needed_best_case": answers["low"]["margin_needed"],
            "margin_needed_worst_case": answers["high"]["margin_needed"],
            "margin_needed_without_display": margin_needed(discount, price_alone, borrowed),
        }
    return review


def review_real_deals(table, categories, last_week_effect):
    """Every real deal week in the data: what margin would it have needed?"""
    normal = table[table["price"] > DEAL].groupby("line")[["display", "ad"]].mean()
    needed = []
    for row in table[table["price"] <= DEAL].itertuples():
        if row.line not in normal.index:
            continue  # always on deal, so there is no normal week to compare with
        found = categories[row.category]
        more_display = row.display - normal.loc[row.line, "display"]
        more_ad = row.ad - normal.loc[row.line, "ad"]
        support = np.exp(found["display_effect"] * more_display + found["ad_effect"] * more_ad) - 1
        discount = 1 - row.price
        extra = extra_sales(discount, found["sensitivity"], support)
        needed.append(margin_needed(discount, extra, borrowed_sales(discount, last_week_effect)))

    paid_off = {}
    for margin in MARGINS:
        count = 0
        for value in needed:
            if value is not None and value <= margin:
                count = count + 1
        paid_off[f"{margin:.0%}"] = count / len(needed)
    return {"deals": len(needed), "share_that_paid_off_by_margin": paid_off}


def main():
    measured = json.loads((RESULTS / "sensitivity.json").read_text())
    categories = measured["categories"]
    last_week_effect = measured["overall"]["last_week"]["value"]
    typical = review_typical_deals(categories, last_week_effect)
    real = review_real_deals(load_weekly(), categories, last_week_effect)

    def by_margin(category):
        needed = typical[category]["margin_needed"]
        return 9 if needed is None else needed

    def show(value):
        return "never" if value is None else f"{value:.0%}"

    for category in sorted(typical, key=by_margin):
        deal = typical[category]
        print(f"{category:22} {deal['discount']:.0%} off sells {deal['extra_sales']:.0%} more."
              f"  Margin needed: {show(deal['margin_needed'])}"
              f" ({show(deal['margin_needed_best_case'])} to {show(deal['margin_needed_worst_case'])}),"
              f" without display: {show(deal['margin_needed_without_display'])}")
    print(real)
    save("deals.json", {"typical": typical, "real": real, "last_week_effect": last_week_effect})


if __name__ == "__main__":
    main()
