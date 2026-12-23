"""Puts the results into one web page, calculator.html, that opens without a server."""
import json

from common import PROJECT, RESULTS


def main():
    measured = json.loads((RESULTS / "sensitivity.json").read_text())
    categories = {}
    for name in measured["categories"]:
        found = measured["categories"][name]
        categories[name] = {
            "middle": round(found["sensitivity"], 3),
            "strong": round(found["low"], 3),
            "weak": round(found["high"], 3),
            "support": round(found["display_and_ad_lift"], 4),
            "typical": round(found["usual_discount"] * 100),
            # Do not let anyone ask about discounts deeper than the data has seen.
            "deepest": int(found["deepest_discount"] * 100),
        }
    data = {"last_week_effect": round(measured["overall"]["last_week"]["value"], 4), "categories": categories}
    page = (PROJECT / "page" / "template.html").read_text()
    page = page.replace("/*MATH*/", (PROJECT / "page" / "math.js").read_text())
    page = page.replace("/*DATA*/", json.dumps(data))
    (PROJECT / "calculator.html").write_text(page)
    print("Saved calculator.html")


if __name__ == "__main__":
    main()
