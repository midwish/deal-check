"""Loads the weekly table and holds the model that every script shares."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

PROJECT = Path(__file__).parent
RESULTS = PROJECT / "results"

# What the full model uses to explain sales.
FULL = ["log_price", "log_price_last_week", "display", "ad", "log_baskets"]
PRICE_ONLY = ["log_price"]

NICE_NAMES = {
    "BAG SNACKS": "Bagged snacks",
    "BAKED BREAD/BUNS/ROLLS": "Bread and buns",
    "BAKED SWEET GOODS": "Baked sweets",
    "BEANS - CANNED GLASS & MW": "Canned beans",
    "CANDY - CHECKLANE": "Checkout candy",
    "CANNED JUICES": "Bottled juice",
    "CHEESE": "Cheese",
    "COLD CEREAL": "Cereal",
    "CONVENIENT BRKFST/WHLSM SNACKS": "Breakfast bars",
    "CRACKERS/MISC BKD FD": "Crackers",
    "DINNER MXS:DRY": "Dinner mixes",
    "DRY NOODLES/PASTA": "Pasta",
    "FLUID MILK PRODUCTS": "Milk",
    "FROZEN PIZZA": "Frozen pizza",
    "FRUIT - SHELF STABLE": "Canned fruit",
    "FRZN MEAT/MEAT DINNERS": "Frozen dinners",
    "ICE CREAM/MILK/SHERBTS": "Ice cream",
    "LUNCHMEAT": "Lunch meat",
    "MEAT - SHELF STABLE": "Canned meat",
    "MILK BY-PRODUCTS": "Cream and sour cream",
    "REFRGRATD DOUGH PRODUCTS": "Refrigerated dough",
    "REFRGRATD JUICES/DRNKS": "Chilled juice",
    "SALAD MIX": "Salad mix",
    "SALD DRSNG/SNDWCH SPRD": "Dressing and mayo",
    "SOFT DRINKS": "Soft drinks",
    "SOUP": "Soup",
    "VEGETABLES - SHELF STABLE": "Canned vegetables",
    "WATER - CARBONATED/FLVRD DRINK": "Water and sparkling",
    "YOGURT": "Yogurt",
}


def load_weekly():
    table = pd.read_csv(PROJECT / "data" / "weekly.csv")
    # A few weeks have impossible prices, such as four times the usual one. Drop them.
    table = table[(table["price"] > 0.3) & (table["price"] < 1.3)]
    table = table.sort_values(["line", "week"]).reset_index(drop=True)

    names = []
    for category in table["category"]:
        names.append(NICE_NAMES[category])
    table["category"] = names

    table["log_price"] = np.log(table["price"])
    table["log_baskets"] = np.log(table["baskets"])
    # Last week's price shows whether a deal borrows sales from the week after.
    last_week = table.groupby("line")["log_price"].shift(1)
    usual = table.groupby("line")["log_price"].transform("mean")
    table["log_price_last_week"] = last_week.fillna(usual)
    table["season"] = (table["week"] - 2) // 4
    return table


def make_inputs(table, columns, with_season=True):
    """Build the grid of numbers the model learns from.

    Every product line gets its own column, so the model compares a line with itself in
    other weeks. It never compares a popular brand with an unpopular one.
    """
    inputs = pd.DataFrame(index=table.index)
    for column in columns:
        # Skip anything that never happened, such as displays in a category that had none.
        if table[column].nunique() > 1:
            inputs[column] = table[column]
    if with_season:
        inputs = inputs.join(pd.get_dummies(table["season"], prefix="season", drop_first=True, dtype=float))
    inputs = inputs.join(pd.get_dummies(table["line"], prefix="line", dtype=float))
    return inputs


def fit_model(units, inputs, lines=None):
    """Poisson regression: suited to counts such as units sold.

    Weeks of the same product line are related, so the error margins treat each line as
    one group instead of pretending every week is new evidence.
    """
    model = sm.GLM(units, inputs, family=sm.families.Poisson())
    plain = model.fit()
    if lines is None:
        return plain
    groups = pd.factorize(lines)[0]
    result = model.fit(cov_type="cluster", cov_kwds={"groups": groups})
    result.plain_errors = plain.bse
    return result


def range_95(result, column, groups):
    """The 95% range for one effect.

    There are two ways to work out the error: one allows for each product line being its own
    group, the other for sales being noisier than plain counting. With few lines, the first
    can come out too small, so this uses whichever is larger.
    """
    by_line = result.bse[column]
    noise = max(result.pearson_chi2 / result.df_resid, 1)
    by_noise = result.plain_errors[column] * np.sqrt(noise)
    # With few product lines the range has to be wider still, so use Student's t.
    reach = stats.t.ppf(0.975, groups - 1) * max(by_line, by_noise)
    return result.params[column] - reach, result.params[column] + reach


def effect(result, column):
    """The size of one effect, or 0 if the category never had it."""
    if column in result.params:
        return result.params[column]
    return 0.0


def save(name, result):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(result, indent=2) + "\n")
