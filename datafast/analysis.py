"""The numbers: monthly KPIs, comparisons, top lists, unusual days and a simple forecast."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


def _change(now, before):
    if before in (None, 0) or now is None or pd.isna(before) or pd.isna(now):
        return None
    return (now - before) / abs(before) * 100


@dataclass
class MonthKPI:
    revenue: float = 0.0
    orders: int = 0
    aov: float = 0.0
    customers: int = 0
    new_customers: int = 0
    returning_share: float | None = None  # % of customers who bought before
    units: float = 0.0


@dataclass
class Analysis:
    month: pd.Period
    kpi: MonthKPI
    prev: MonthKPI | None
    last_year: MonthKPI | None
    change_prev: dict = field(default_factory=dict)
    change_ly: dict = field(default_factory=dict)
    monthly: pd.DataFrame = None          # index Period, cols revenue, orders, aov, customers
    top_products: pd.DataFrame = None     # product, revenue, share, change_prev
    falling_products: pd.DataFrame = None
    channels: pd.DataFrame = None         # channel, revenue, share, change_prev
    weekdays: pd.Series = None            # 0..6 -> revenue share in month
    unusual_days: pd.DataFrame = None     # date, revenue, expected, z
    forecast_next: float | None = None
    forecast_low: float | None = None
    forecast_high: float | None = None
    months_of_history: int = 0
    has_customers: bool = False
    has_products: bool = False
    has_channels: bool = False
    seasonal_index: float | None = None   # this month's usual level vs average month (1.0 = normal)

    def summary_dict(self) -> dict:
        """Aggregates only (no customer data) - safe to send to an AI model."""
        def k(x):
            return None if x is None else {kk: (round(v, 2) if isinstance(v, float) else v)
                                           for kk, v in x.__dict__.items()}
        return {
            "month": str(self.month),
            "kpi": k(self.kpi), "previous_month": k(self.prev), "same_month_last_year": k(self.last_year),
            "change_vs_previous_pct": {a: (None if b is None else round(b, 1)) for a, b in self.change_prev.items()},
            "change_vs_last_year_pct": {a: (None if b is None else round(b, 1)) for a, b in self.change_ly.items()},
            "top_products": _records(self.top_products),
            "falling_products": _records(self.falling_products),
            "channels": _records(self.channels),
            "unusual_days": _records(self.unusual_days),
            "forecast_next_month": None if self.forecast_next is None else round(self.forecast_next),
            "seasonal_index_this_month": None if self.seasonal_index is None else round(self.seasonal_index, 2),
            "months_of_history": self.months_of_history,
        }


def _records(df):
    if df is None or len(df) == 0:
        return []
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_datetime64_any_dtype(d[c]):
            d[c] = d[c].dt.strftime("%Y-%m-%d")
        elif d[c].dtype.kind == "f":
            d[c] = d[c].round(2)
    return d.head(10).to_dict("records")


def _kpi(df: pd.DataFrame, first_seen: pd.Series | None) -> MonthKPI:
    if df.empty:
        return MonthKPI()
    orders = df["order_id"].nunique()
    rev = float(df["revenue"].sum())
    k = MonthKPI(revenue=rev, orders=int(orders), aov=rev / orders if orders else 0.0,
                 units=float(df["quantity"].sum()))
    cust = df.loc[df["customer"] != "–", "customer"]
    if len(cust) and first_seen is not None:
        uniq = cust.unique()
        k.customers = len(uniq)
        start = df["date"].min().to_period("M")
        new = [c for c in uniq if first_seen.get(c) == start]
        k.new_customers = len(new)
        k.returning_share = (1 - len(new) / len(uniq)) * 100 if len(uniq) else None
    return k


def analyse(data: pd.DataFrame, month: pd.Period | None = None) -> Analysis:
    df = data.copy()
    df["period"] = df["date"].dt.to_period("M")
    month = month or df["period"].max()
    has_cust = (df["customer"] != "–").any()
    first_seen = df[df["customer"] != "–"].groupby("customer")["period"].min() if has_cust else None

    def part(p):
        return df[df["period"] == p]

    cur, prev_df, ly_df = part(month), part(month - 1), part(month - 12)
    kpi = _kpi(cur, first_seen)
    prev = _kpi(prev_df, first_seen) if len(prev_df) else None
    ly = _kpi(ly_df, first_seen) if len(ly_df) else None

    fields = ["revenue", "orders", "aov", "customers", "new_customers", "units"]
    ch_prev = {f: _change(getattr(kpi, f), getattr(prev, f)) if prev else None for f in fields}
    ch_ly = {f: _change(getattr(kpi, f), getattr(ly, f)) if ly else None for f in fields}

    hist = df[df["period"] <= month]
    monthly = hist.groupby("period").agg(revenue=("revenue", "sum"), orders=("order_id", "nunique"))
    full = pd.period_range(monthly.index.min(), month, freq="M")
    monthly = monthly.reindex(full, fill_value=0)
    monthly["aov"] = (monthly["revenue"] / monthly["orders"].replace(0, np.nan)).fillna(0)

    a = Analysis(month=month, kpi=kpi, prev=prev, last_year=ly, change_prev=ch_prev, change_ly=ch_ly,
                 monthly=monthly, months_of_history=len(monthly), has_customers=bool(has_cust),
                 has_products=(df["product"] != "–").any(), has_channels=(df["channel"] != "–").any())

    if a.has_products and len(cur):
        a.top_products, a.falling_products = _products(cur, prev_df, kpi.revenue)
    if a.has_channels and len(cur):
        a.channels = _share_table(cur, prev_df, "channel", kpi.revenue)
    if len(cur):
        wd = cur.groupby(cur["date"].dt.weekday)["revenue"].sum().reindex(range(7), fill_value=0)
        a.weekdays = wd / wd.sum() * 100 if wd.sum() else wd
        a.unusual_days = _unusual_days(hist, month)
    a.seasonal_index = _seasonal_index(monthly, month)
    a.forecast_next, a.forecast_low, a.forecast_high = _forecast(monthly)
    return a


def _share_table(cur, prev_df, col, total):
    t = cur.groupby(col)["revenue"].sum().sort_values(ascending=False).to_frame("revenue")
    t["share"] = t["revenue"] / total * 100 if total else 0
    p = prev_df.groupby(col)["revenue"].sum() if len(prev_df) else pd.Series(dtype=float)
    t["change_prev"] = [_change(r, p.get(i)) for i, r in t["revenue"].items()]
    return t.reset_index()


def _products(cur, prev_df, total):
    t = _share_table(cur, prev_df, "product", total)
    top = t.head(10)
    falling = pd.DataFrame(columns=t.columns)
    if len(prev_df):
        p = prev_df.groupby("product")["revenue"].sum()
        big_before = p[p >= p.sum() * 0.05].index  # only products that mattered last month
        cur_rev = cur.groupby("product")["revenue"].sum()
        rows = []
        for prod in big_before:
            now = float(cur_rev.get(prod, 0.0))
            ch = _change(now, p[prod])
            if ch is not None and ch <= -30:
                rows.append({"product": prod, "revenue": now, "share": now / total * 100 if total else 0,
                             "change_prev": ch, "revenue_prev": float(p[prod])})
        if rows:
            falling = pd.DataFrame(rows).sort_values("change_prev").head(5)
    return top, falling


def _unusual_days(hist, month):
    daily = hist.groupby(hist["date"].dt.normalize())["revenue"].sum()
    if len(daily) < 40:
        return pd.DataFrame(columns=["date", "revenue", "expected", "z"])
    full = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    daily = daily.reindex(full, fill_value=0)
    base = daily.rolling(28, min_periods=14).median().shift(1)
    spread = (daily - base).abs().rolling(28, min_periods=14).median().shift(1) * 1.4826
    z = (daily - base) / spread.replace(0, np.nan)
    sel = pd.DataFrame({"date": daily.index, "revenue": daily.values, "expected": base.values, "z": z.values})
    in_month = sel["date"].dt.to_period("M") == month
    high = sel["z"] >= 3.5
    low = (sel["z"] <= -2.0) & (sel["revenue"] < sel["expected"] * 0.3)   # near-zero day = something broke
    sel = sel[in_month & (high | low)]
    return sel.reindex(sel["z"].abs().sort_values(ascending=False).index).head(5).reset_index(drop=True)


def _seasonal_index(monthly, month):
    """How strong this calendar month usually is vs. the average month (needs 13+ months)."""
    if len(monthly) < 13:
        return None
    r = monthly["revenue"]
    by_m = r.groupby(r.index.month).mean()
    return float(by_m.get(month.month, np.nan) / by_m.mean()) if by_m.mean() else None


def _forecast(monthly):
    """Next month: same month last year x recent growth (12+ months), else linear trend on last 6."""
    r = monthly["revenue"].astype(float)
    n = len(r)
    if n < 3:
        return None, None, None
    if n >= 13:
        k = min(3, n - 12)
        recent = r.iloc[-k:].sum()
        year_before = r.iloc[-12 - k:-12].sum()
        growth = recent / year_before if year_before else 1.0
        growth = float(np.clip(growth, 0.5, 2.0))
        point = float(r.iloc[-12] * growth)
        # error band from how wrong this method would have been in past months
        errs = []
        for i in range(max(13, n - 12), n):
            past = r.iloc[:i]
            if len(past) < 15:
                continue
            g = past.iloc[-3:].sum() / past.iloc[-15:-12].sum() if past.iloc[-15:-12].sum() else 1.0
            est = past.iloc[-12] * float(np.clip(g, 0.5, 2.0))
            if est:
                errs.append(abs(r.iloc[i] - est) / est)
        band = float(np.median(errs)) if errs else 0.15
    else:
        y = r.iloc[-6:].values
        x = np.arange(len(y))
        slope, inter = np.polyfit(x, y, 1)
        point = float(max(inter + slope * len(y), 0))
        band = 0.25
    band = float(np.clip(band, 0.05, 0.5))
    return point, point * (1 - band), point * (1 + band)
