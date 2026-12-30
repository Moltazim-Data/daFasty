import sqlite3

import pandas as pd
import pytest

from datafast.loaders import anonymise, load_sql, load_stripe, load_woocommerce, normalise


def test_customers_are_hashed_and_extra_columns_dropped():
    raw = pd.DataFrame({"date": ["2026-01-01", "2026-02-01"], "revenue": [10, 20],
                        "email": ["Anna@Example.at", "anna@example.at "], "phone": ["+43 1", "+43 1"],
                        "address": ["Gasse 1", "Gasse 1"]})
    df = normalise(raw)
    assert list(df.columns) == ["date", "order_id", "revenue", "quantity", "product", "category", "channel", "customer"]
    assert df["customer"].nunique() == 1 and df["customer"].iloc[0].startswith("K-")
    assert "anna" not in df.to_csv().lower() and "gasse" not in df.to_csv().lower()


def test_hash_stable_and_salted(monkeypatch):
    a = anonymise(pd.Series(["x@y.at"])).iloc[0]
    monkeypatch.setenv("DATAFAST_SALT", "other")
    assert anonymise(pd.Series(["x@y.at"])).iloc[0] != a
    assert anonymise(pd.Series(["–"])).iloc[0] == "–"


def test_sql_source(tmp_path):
    db = tmp_path / "shop.db"
    con = sqlite3.connect(db)
    con.execute("create table orders (order_date text, total real, product_name text, customer_id text)")
    con.executemany("insert into orders values (?,?,?,?)",
                    [("2026-11-02", 50, "A", "c1"), ("2026-11-03", 30, "B", "c2"), ("2026-12-01", 20, "A", "c1")])
    con.commit()
    con.close()
    df = load_sql(f"sqlite:///{db}", "SELECT order_date AS date, total AS revenue, product_name AS product, "
                                     "customer_id AS customer FROM orders;")
    assert df["revenue"].sum() == 100 and df["customer"].str.startswith("K-").all()


@pytest.mark.parametrize("q", ["DELETE FROM orders", "SELECT 1; DROP TABLE orders", "update orders set total=0"])
def test_sql_blocks_writes(q):
    with pytest.raises(ValueError, match="SELECT"):
        load_sql("sqlite://", q)


def test_woocommerce_pages_and_line_items():
    calls = []

    def fake(url, headers=None, auth=None):
        calls.append(url)
        assert auth == ("ck", "cs")
        if "page=1&" in url:
            return [{"date_created": "2026-11-05T10:00:00", "number": "101", "created_via": "checkout",
                     "billing": {"email": "a@b.at"},
                     "line_items": [{"name": "Tee", "quantity": 2, "total": "12.00"},
                                    {"name": "Tasse", "quantity": 1, "total": "8.00"}]}]
        return []
    df = load_woocommerce("shop.example.at", "ck", "cs", fetch=fake)
    assert df["revenue"].sum() == 20 and df["order_id"].nunique() == 1 and len(calls) == 1
    assert calls[0].startswith("https://shop.example.at/wp-json/wc/v3/orders")


def test_stripe_refunds_and_paging():
    pages = [
        {"has_more": True, "data": [
            {"id": "ch_1", "created": 1793000000, "amount": 5000, "amount_refunded": 1000, "status": "succeeded",
             "paid": True, "description": "Abo", "customer": "cus_1"},
            {"id": "ch_2", "created": 1793000100, "amount": 900, "amount_refunded": 0, "status": "failed",
             "paid": False}]},
        {"has_more": False, "data": [
            {"id": "ch_3", "created": 1793100000, "amount": 2000, "amount_refunded": 2000, "status": "succeeded",
             "paid": True}]},
    ]
    seen = []

    def fake(url, headers=None, auth=None):
        seen.append(url)
        assert headers["Authorization"] == "Bearer rk_test"
        return pages[len(seen) - 1]
    df = load_stripe("rk_test", fetch=fake)
    assert df["revenue"].tolist() == [40.0]
    assert "starting_after=ch_2" in seen[1]
