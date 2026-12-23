"""Tests the method in two ways before anyone trusts it.

1. Hide some weeks, predict them, and compare with what really sold.
2. Make up sales where the right answer is known, and see if the model finds it.
"""
import numpy as np
import pandas as pd

from common import FULL, PRICE_ONLY, fit_model, load_weekly, make_inputs, range_95, save
from model import DEAL

TRUE_SENSITIVITY = -2.0
REPEATS = 20


def predict_hidden_weeks(table, is_hidden, columns, with_season):
    inputs = make_inputs(table, columns, with_season)
    known = inputs[~is_hidden]
    # A season or line that only appears in hidden weeks cannot be learned.
    usable = known.columns[known.nunique() > 1]
    result = fit_model(table["units"][~is_hidden], known[usable])
    return result.predict(inputs[is_hidden][usable])


def score(rows, column):
    """Average miss, as a share of units sold. Also whether deal weeks come out too low or high."""
    deals = rows[rows["is_deal"]]
    return {
        "miss": float((rows["units"] - rows[column]).abs().sum() / rows["units"].sum()),
        "miss_on_deals": float((deals["units"] - deals[column]).abs().sum() / deals["units"].sum()),
        "deals_off_by": float(deals[column].sum() / deals["units"].sum() - 1),
    }


def score_by_discount(rows):
    """The profit math needs good predictions for small and deep discounts alike."""
    steps = [(0.10, 0.20), (0.20, 0.30), (0.30, 0.40), (0.40, 0.70)]
    result = []
    for low, high in steps:
        discount = 1 - rows["price"]
        some = rows[(discount >= low) & (discount < high)]
        result.append({"from": low, "to": high, "weeks": len(some),
                       "sold": int(some["units"].sum()), "predicted": float(some["full"].sum()),
                       "average_method": float(some["average"].sum())})
    return result


def test_on_hidden_weeks(table, hide, with_season):
    methods = {"average": ["log_baskets"], "price_only": PRICE_ONLY + ["log_baskets"], "full": FULL}
    parts = []
    for category in table["category"].unique():
        rows = table[table["category"] == category].reset_index(drop=True)
        is_hidden = hide(rows["week"])
        part = pd.DataFrame({"units": rows["units"][is_hidden],
                             "price": rows["price"][is_hidden],
                             "is_deal": rows["price"][is_hidden] <= DEAL})
        for name in methods:
            part[name] = predict_hidden_weeks(rows, is_hidden, methods[name], with_season)
        parts.append(part)
    everything = pd.concat(parts)
    result = {"weeks_tested": len(everything)}
    for name in methods:
        result[name] = score(everything, name)
    result["by_discount"] = score_by_discount(everything)
    return result


def every_fifth_week(week):
    return week % 5 == 0


def last_twelve_weeks(week):
    return week >= 42


def test_on_made_up_sales(table):
    """Keep the real prices, displays and ads. Replace the sales with made-up ones whose
    true price sensitivity is exactly -2, with as much random noise as the real data."""
    dice = np.random.default_rng(7)
    found_full = []
    found_simple = []
    inside = 0
    for category in table["category"].unique():
        rows = table[table["category"] == category].reset_index(drop=True)
        inputs = make_inputs(rows, FULL)
        real = fit_model(rows["units"], inputs)
        # The real expected sales, with only the price effect swapped for the planted one.
        change = TRUE_SENSITIVITY - real.params["log_price"]
        expected = real.predict(inputs) * np.exp(change * rows["log_price"])
        extra_noise = ((rows["units"] - real.predict(inputs)) ** 2 - real.predict(inputs)).sum()
        extra_noise = max(extra_noise / (real.predict(inputs) ** 2).sum(), 0.001)

        for repeat in range(REPEATS):
            wobble = dice.gamma(1 / extra_noise, extra_noise, len(rows))
            made_up = pd.Series(dice.poisson(expected * wobble))
            full = fit_model(made_up, inputs, rows["line"])
            simple = fit_model(made_up, make_inputs(rows, PRICE_ONLY, with_season=False))
            low, high = range_95(full, "log_price", rows["line"].nunique())
            found_full.append(full.params["log_price"])
            found_simple.append(simple.params["log_price"])
            if low <= TRUE_SENSITIVITY <= high:
                inside = inside + 1
    return {
        "truth": TRUE_SENSITIVITY,
        "tries": len(found_full),
        "full_model_average": float(np.mean(found_full)),
        "price_only_average": float(np.mean(found_simple)),
        "truth_inside_95_range": inside / len(found_full),
    }


def main():
    table = load_weekly()
    result = {
        "every_fifth_week": test_on_hidden_weeks(table, every_fifth_week, with_season=True),
        "last_twelve_weeks": test_on_hidden_weeks(table, last_twelve_weeks, with_season=False),
        "made_up_sales": test_on_made_up_sales(table),
    }
    for name in result:
        print(name)
        for key in result[name]:
            print("   ", key, result[name][key])
    save("checks.json", result)


if __name__ == "__main__":
    main()
