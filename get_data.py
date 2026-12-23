"""Downloads the original grocery data and builds data/weekly.csv from it.

You do not need to run this. data/weekly.csv is already in the project. Run it to check
that file, or to change how it is built. It downloads 39 MB and takes a few minutes.
"""
import hashlib
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

from read_r_file import read_r_file

PROJECT = Path(__file__).parent
RAW = PROJECT / "raw"
SOURCE = "https://raw.githubusercontent.com/bradleyboehmke/completejourney/COMMIT/data/"
COMMIT = "5b5d06192b9856edd04e4d405787af2f2e4a1fef"
FILES = {
    "transactions.rds": "1fa0700033f1e5d9bb6b09e2be063d8d68474d346e95c50f2833e09d083e0007",
    "products.rda": "a80c6df33623b4af296ae9f317a6647e369db7e8ce7e7baed0e1bf44b9d979e5",
    "promotions.rds": "15a729fdad31b10d3afedb058da31bcd6e9e68cb0207a43b3121264cd80198ba",
}


def download(name, expected):
    """Get one file, and stop if it is not exactly the file this project was built on."""
    path = RAW / name
    if not path.exists():
        print("Downloading", name)
        urllib.request.urlretrieve(SOURCE.replace("COMMIT", COMMIT) + name, path)
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != expected:
        raise SystemExit(name + " has changed. Delete it from raw/ and try again.")
    return path


def main():
    RAW.mkdir(exist_ok=True)
    paths = {}
    for name in FILES:
        paths[name] = download(name, FILES[name])

    database = duckdb.connect()

    print("Reading purchases")
    table = read_r_file(paths["transactions.rds"])
    purchases = pd.DataFrame({
        "basket_id": table["basket_id"],
        "store_id": table["store_id"],
        "product_id": table["product_id"],
        "quantity": table["quantity"],
        "sales_value": table["sales_value"],
        "retail_disc": table["retail_disc"],
        "coupon_match_disc": table["coupon_match_disc"],
        "week": table["week"],
    })
    database.execute("CREATE TABLE purchases AS SELECT * FROM purchases")

    print("Reading products")
    table = read_r_file(paths["products.rda"])["products"]
    products = pd.DataFrame({
        "product_id": pd.to_numeric(pd.Series(table["product_id"])),
        "manufacturer_id": table["manufacturer_id"],
        "product_category": table["product_category"],
        "product_type": table["product_type"],
        "package_size": table["package_size"],
    })
    database.execute("CREATE TABLE products AS SELECT * FROM products")

    print("Reading 21 million display and ad records")
    table = read_r_file(paths["promotions.rds"])
    promotions = pd.DataFrame({
        "product_id": table["product_id"],
        "store_id": table["store_id"],
        "display": pd.Categorical(table["display_location"]),
        "ad": pd.Categorical(table["mailer_location"]),
        "week": table["week"],
    })
    del table
    database.execute("CREATE TABLE promotions AS SELECT * FROM promotions")
    del promotions

    print("Building the weekly table")
    database.execute((PROJECT / "sql" / "weekly.sql").read_text())
    weekly = database.execute("SELECT * FROM weekly").df()
    weekly.to_csv(PROJECT / "data" / "weekly.csv", index=False)
    print("Saved", len(weekly), "rows for", weekly["line"].nunique(), "product lines in",
          weekly["category"].nunique(), "categories")


if __name__ == "__main__":
    main()
