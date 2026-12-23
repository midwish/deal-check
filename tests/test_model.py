import json

import numpy as np
import pandas as pd
import pytest

from common import FULL, PRICE_ONLY, RESULTS, fit_model, load_weekly, make_inputs
from model import DEAL, average_change, measure_category


def make_store(sensitivity, display_effect):
    """Made-up sales for 10 products. Displays show up mostly when there is a deal."""
    dice = np.random.default_rng(1)
    rows = []
    for product in range(10):
        for week in range(2, 54):
            is_deal = dice.random() < 0.3
            price = 0.75 if is_deal else 1.0
            display = 0.4 if is_deal and dice.random() < 0.8 else 0.0
            expected = (20 + 5 * product) * price ** sensitivity * np.exp(display_effect * display)
            rows.append({"line": "p" + str(product), "week": week, "price": price, "display": display,
                         "ad": 0.0, "units": dice.poisson(expected), "log_price": np.log(price),
                         "log_price_last_week": dice.random(), "log_baskets": dice.random(),
                         "season": (week - 2) // 4})
    return pd.DataFrame(rows)


def test_the_model_finds_a_known_answer_and_price_alone_does_not():
    table = make_store(-1.5, 1.2)
    full = fit_model(table["units"], make_inputs(table, FULL))
    simple = fit_model(table["units"], make_inputs(table, PRICE_ONLY, with_season=False))
    assert full.params["log_price"] == pytest.approx(-1.5, abs=0.15)
    assert full.params["display"] == pytest.approx(1.2, abs=0.2)
    assert simple.params["log_price"] < -2.4


def test_a_category_without_ads_still_works():
    found = measure_category(make_store(-1.5, 1.2))
    assert found["ad_effect"] == 0
    assert found["low"] < -1.5 < found["high"]


def test_change_is_measured_within_each_product():
    table = pd.DataFrame({
        "line": ["a", "a", "b", "b"], "price": [0.8, 1.0, 0.8, 1.0], "display": [0.5, 0.4, 0.2, 0.0]})
    assert average_change(table, "display") == pytest.approx(0.15)


def test_the_data_is_what_the_readme_says():
    table = load_weekly()
    assert table["line"].nunique() == 360
    assert table["category"].nunique() == 27
    assert table.groupby(["line", "week"]).size().max() == 1
    assert table["display"].between(0, 1).all() and table["ad"].between(0, 1).all()
    assert table["units"].min() > 0


def test_saved_results_match_a_fresh_run():
    table = load_weekly()
    rows = table[table["category"] == "Soup"].reset_index(drop=True)
    saved = json.loads((RESULTS / "sensitivity.json").read_text())["categories"]["Soup"]
    fresh = measure_category(rows)
    for name in ["sensitivity", "low", "high", "price_only", "display_and_ad_lift"]:
        assert fresh[name] == pytest.approx(saved[name], rel=1e-4)
    assert int((rows["price"] <= DEAL).sum()) == saved["deal_weeks"]


def test_price_alone_overstates_in_every_category():
    saved = json.loads((RESULTS / "sensitivity.json").read_text())["categories"]
    for name in saved:
        assert saved[name]["price_only"] < saved[name]["sensitivity"]
