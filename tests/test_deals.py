import json
import shutil
import subprocess

import pytest

from common import PROJECT, RESULTS
from deals import borrowed_sales, extra_sales, margin_needed, profit_change


def test_a_worked_example():
    # Normal week: 100 units at $10, and $4 profit on each, so $400.
    # 20% off with a sensitivity of -2 sells 156.25 units at $2 profit, so $312.50.
    extra = extra_sales(0.20, -2, 0)
    assert extra == pytest.approx(0.5625)
    assert profit_change(0.20, 0.40, extra, 0) == pytest.approx(312.5 / 400 - 1)


def test_at_the_margin_needed_the_deal_breaks_even():
    extra = extra_sales(0.20, -2.4, 0.15)
    borrowed = borrowed_sales(0.20, 0.17)
    margin = margin_needed(0.20, extra, borrowed)
    assert profit_change(0.20, margin, extra, borrowed) == pytest.approx(0)
    assert profit_change(0.20, margin + 0.05, extra, borrowed) > 0
    assert profit_change(0.20, margin - 0.05, extra, borrowed) < 0


def test_a_deal_nobody_reacts_to_never_pays():
    assert margin_needed(0.20, extra_sales(0.20, 0, 0), 0) is None
    assert margin_needed(0.20, extra_sales(0.20, -0.5, 0), 0) is None


def test_stocking_up_lowers_profit():
    extra = extra_sales(0.20, -2, 0)
    assert borrowed_sales(0.20, 0.17) > 0
    assert borrowed_sales(0.20, -0.1) == 0
    assert profit_change(0.20, 0.4, extra, 0.04) < profit_change(0.20, 0.4, extra, 0)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_web_page_uses_the_same_math():
    script = (PROJECT / "page" / "math.js").read_text() + """
        const extra = extraSales(0.25, -1.7, 0.12);
        const borrowed = borrowedSales(0.25, 0.17);
        console.log(JSON.stringify([extra, borrowed, profitChange(0.25, 0.45, extra, borrowed),
            marginNeeded(0.25, extra, borrowed), marginNeeded(0.25, 0.01, borrowed)]));
    """
    answer = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    extra = extra_sales(0.25, -1.7, 0.12)
    borrowed = borrowed_sales(0.25, 0.17)
    expected = [extra, borrowed, profit_change(0.25, 0.45, extra, borrowed), margin_needed(0.25, extra, borrowed)]
    assert answer[:4] == pytest.approx(expected)
    assert answer[4] is None


def test_the_web_page_has_the_latest_results():
    page = (PROJECT / "calculator.html").read_text()
    measured = json.loads((RESULTS / "sensitivity.json").read_text())["categories"]
    for name in measured:
        assert f'"{name}": {{"middle": {round(measured[name]["sensitivity"], 3)}' in page
