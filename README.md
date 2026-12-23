# Deal Check

Did the discount pay for itself? This project uses a year of real grocery sales to measure how shoppers react to price cuts, displays and ads in 27 categories. Then it works out the profit margin a deal needs to break even.

- **[Read the one-page memo](memo.md)**
- **Try the calculator:** open `calculator.html` in a browser. There is nothing to install.

![Margin needed by category](charts/margin_needed.png)

## What it found

- A typical deal needs a margin of 38% in soft drinks and over 85% in canned vegetables. In bread, almost no margin is enough.
- At a 40% margin, about 6% of the 7,721 real deals in the data would have paid for themselves.
- Looking at price alone makes shoppers seem about 39% more price-sensitive than they are, because deals usually come with a display or an ad.

![Price sensitivity by category](charts/price_sensitivity.png)

## How it works

1. **Build the table** (`sql/weekly.sql`). 1.47 million purchases and 21 million display and ad records become one row per product line per week: units, price, displays, ads and store traffic.
2. **Measure** (`model.py`). A Poisson regression per category. Every product line is compared with itself in other weeks, never with another brand.
3. **Do the profit math** (`deals.py`). Extra units, minus the money given away, minus the dip the week after from people stocking up.
4. **Show it** (`charts.py`, `build_page.py`).

## Can you trust it?

`check.py` tests the method in two ways.

**Predicting weeks it has not seen.** Average miss, as a share of units sold:

| Method | Deals in hidden weeks | Deals in the last 12 weeks |
| --- | --- | --- |
| Average sales | 42% | 44% |
| Price alone | 28% | 32% |
| Full model | 26% | 29% |

In total, predictions land within 2% of real sales at every discount depth in the hidden weeks, and within 8% in the last 12.

**Finding a known answer.** Made-up sales with a true price sensitivity of -2.0, tried 540 times:

| Method | Average answer |
| --- | --- |
| Price alone | -2.72 |
| Full model | -2.00 |

The model's 95% ranges held the true answer 94% of the time.

## What went wrong along the way

- **The ranges were too narrow at first.** They held the true answer only 87% of the time. Some categories have just 8 product lines, which fools the usual formula. The fix is in `range_95`.
- **Drink mixes looked amazing, but were an illusion.** Its 9 "products" were one brand's packets in slightly different sizes. A category now needs at least 3 makers.
- **I could not measure brand switching.** I wanted to know how much of a deal's lift is taken from other brands. The answer moved from -1.4 to -1.7 depending on which categories were included, so I left it out of the memo.

## Run it

Needs Python 3.12 or newer.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python model.py
python deals.py
python check.py
python charts.py
python build_page.py
python -m pytest
```

`data/weekly.csv` is included. `python get_data.py` rebuilds it from the original files (39 MB). Those are in a format made by the R language, so `read_r_file.py` reads them without needing R.

## Limits

- 2,469 households who shop often at one grocer are not everyone. Shoppers won from other stores are mostly missing.
- Stores choose when to run deals, often when demand is already high. Season and store traffic are accounted for, but only an experiment can rule this out.
- These are one-week deals. A lasting price cut would work differently.
- Costs are not in the data, and neither is the price of a display or an ad.

## Data

The Complete Journey by 84.51°, from the [completejourney](https://github.com/bradleyboehmke/completejourney) R package, which releases it as CC0. Prices are what shoppers paid after store discounts, compared with the usual shelf price.
