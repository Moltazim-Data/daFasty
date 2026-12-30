from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from datafast import context
from datafast.analysis import analyse
from datafast.loaders import detect_columns, last_full_month, normalise, read_file
from datafast.pipeline import run
from datafast.recommend import ai_recommendations, rule_recommendations

DEMO = Path(__file__).parent.parent / "sample_data" / "demo_shop_orders.csv"


@pytest.fixture(scope="module")
def demo():
    return normalise(read_file(str(DEMO), "demo.csv"))


# ---------- loaders
def test_detects_german_columns(demo):
    raw = read_file(str(DEMO), "demo.csv")
    m = detect_columns(raw)
    assert m["date"] == "Datum" and m["revenue"] == "Umsatz" and m["product"] == "Artikel"
    assert demo["revenue"].dtype.kind == "f" and demo["revenue"].gt(0).all()


def test_german_number_and_date_format():
    raw = pd.DataFrame({"Datum": ["03.02.2026", "15.02.2026"], "Betrag": ["1.234,50", "10,00"]})
    df = normalise(raw)
    assert df["revenue"].tolist() == [1234.5, 10.0]
    assert df["date"].iloc[0] == pd.Timestamp("2026-02-03")


def test_price_times_quantity_and_shopify_export():
    raw = pd.DataFrame({"Created at": ["2026-01-05 10:00:00 +0100"] * 2, "Name": ["#1", "#1"],
                        "Total": ["30.00", ""], "Lineitem price": ["10.00", "5.00"],
                        "Lineitem quantity": [2, 2], "Lineitem name": ["A", "B"]})
    df = normalise(raw)
    assert df["revenue"].sum() == 30.0 and df["order_id"].nunique() == 1


def test_missing_columns_explained():
    with pytest.raises(ValueError, match="date"):
        normalise(pd.DataFrame({"x": [1]}))
    with pytest.raises(ValueError, match="revenue"):
        normalise(pd.DataFrame({"date": ["2026-01-01"], "x": [1]}))


def test_last_full_month():
    assert str(last_full_month(date(2027, 1, 5))) == "2026-12"


# ---------- analysis
def test_kpis_match_raw_sums(demo):
    a = analyse(demo, pd.Period("2026-11", "M"))
    nov = demo[demo["date"].dt.to_period("M") == pd.Period("2026-11", "M")]
    assert a.kpi.revenue == pytest.approx(nov["revenue"].sum())
    assert a.kpi.orders == nov["order_id"].nunique()
    assert a.kpi.aov == pytest.approx(a.kpi.revenue / a.kpi.orders)
    assert a.change_ly["revenue"] is not None and a.prev is not None
    assert a.top_products["share"].sum() <= 100.01


def test_finds_black_friday_and_offline_day(demo):
    nov = analyse(demo, pd.Period("2026-11", "M")).unusual_days
    assert pd.Timestamp("2026-11-28") in set(nov["date"])
    jun = analyse(demo, pd.Period("2026-06", "M")).unusual_days
    assert pd.Timestamp("2026-06-12") in set(jun["date"])


def test_forecast_backtest_reasonable(demo):
    """Forecast Dec 2026 from data up to Nov; real Dec must fall near the band."""
    a = analyse(demo[demo["date"] < "2026-12-01"])
    real = demo[demo["date"].dt.to_period("M") == pd.Period("2026-12", "M")]["revenue"].sum()
    assert a.forecast_low * 0.9 <= real <= a.forecast_high * 1.1


def test_summary_has_no_customer_rows(demo):
    s = str(analyse(demo).summary_dict())
    assert "@example.com" not in s


def test_short_history_works():
    df = normalise(pd.DataFrame({"date": pd.date_range("2026-10-01", periods=60, freq="D"),
                                 "revenue": 100.0}))
    a = analyse(df)
    assert a.last_year is None and a.seasonal_index is None
    r = run(df, {"name": "Neu", "language": "en"}, use_ai=False)
    assert r.pdf[:4] == b"%PDF"


# ---------- context
def test_easter_and_black_friday():
    assert context.easter(2026) == date(2026, 4, 5)
    assert context.easter(2027) == date(2027, 3, 28)
    bf = [e for e in context.events(2026, "AT") if e["name"] == "Black Friday"][0]
    assert bf["date"] == date(2026, 11, 27)
    adv = [e["date"] for e in context.events(2026, "AT") if "Adventsamstag" in e["name"]]
    assert adv == [date(2026, 11, 28), date(2026, 12, 5), date(2026, 12, 12), date(2026, 12, 19)]


def test_upcoming_flags_black_friday_from_october():
    ctx = context.upcoming(pd.Period("2026-09", "M"), "AT", "ecommerce", "de")
    assert any("Black Friday" in e["name"] for e in ctx["prepare_for"])


def test_market_filter():
    us = {e["name"] for e in context.events(2026, "US")}
    at = {e["name"] for e in context.events(2026, "AT")}
    assert "Thanksgiving" in us and "Thanksgiving" not in at and "Nationalfeiertag" in at


# ---------- recommendations
def test_rules_flag_weak_august(demo):
    a = analyse(demo, pd.Period("2026-08", "M"))
    ctx = context.upcoming(a.month, "AT", "ecommerce", "en")
    titles = [r["title"] for r in rule_recommendations(a, ctx, "en")]
    assert "Revenue below last year" in titles


class FakeClient:
    def __init__(self, text):
        self.text = text
        self.messages = self

    def create(self, **kw):
        self.kw = kw
        return type("M", (), {"content": [type("B", (), {"text": self.text})()]})()


def test_ai_layer_parses_and_links_sources(demo):
    a = analyse(demo, pd.Period("2026-10", "M"))
    ctx = context.upcoming(a.month, "AT", "ecommerce", "de")
    heads = [{"title": "Konsum zieht an", "link": "https://example.com/a", "source": "Example", "date": "x"}]
    fake = FakeClient('Here: {"summary": "Gut.", "recommendations": [{"priority": "high", "title": "Black Friday",'
                      ' "why": "Starker Vorjahres-November.", "action": "Angebot bis 10.11. fertig.", "sources": [1, 9]}]}')
    out = ai_recommendations(a, ctx, heads, {"name": "Demo"}, "de", client=fake)
    assert out["recommendations"][0]["links"] == heads
    assert "@example.com" not in fake.kw["messages"][0]["content"]


def test_ai_garbage_falls_back_to_rules(demo):
    a = analyse(demo, pd.Period("2026-10", "M"))
    ctx = context.upcoming(a.month, "AT", "ecommerce", "de")
    assert ai_recommendations(a, ctx, [], {}, "de", client=FakeClient("sorry, no json")) is None
    r = run(demo, {"name": "Demo"}, pd.Period("2026-10", "M"), use_news=False, ai_client=FakeClient("nope"))
    assert not r.used_ai and r.recommendations


# ---------- report
@pytest.mark.parametrize("lang", ["de", "en"])
def test_pdf_and_email(demo, lang):
    r = run(demo, {"name": "Demo Shop", "language": lang}, pd.Period("2026-11", "M"), use_ai=False)
    assert r.pdf[:4] == b"%PDF" and len(r.pdf) > 20_000
    assert "2026" in r.subject and "Demo Shop" in r.subject and r.recommendations[0]["title"] in r.html
