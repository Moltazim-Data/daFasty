"""dataFast – Streamlit app.  streamlit run app.py"""
from __future__ import annotations

import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from datafast.context import BUSINESS_TYPES, MARKETS
from datafast.i18n import money, month_name, pct
from datafast.loaders import STANDARD, detect_columns, load_shopify, load_url, normalise, read_file
from datafast.mailer import send_report, smtp_ready
from datafast.pipeline import run

st.set_page_config(page_title="dataFast – monthly AI data reports", page_icon="📊", layout="wide")

# Secrets -> env (Streamlit Cloud)
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, str) and _k.isupper():
            os.environ.setdefault(_k, _v)
except Exception:
    pass

PRIMARY, ACCENT, MUTED = "#0F766E", "#D97706", "#6B7480"
st.markdown(f"""<style>
.block-container {{padding-top: 1.6rem; max-width: 1200px}}
h1 span.df {{color:{PRIMARY}}}
div[data-testid="stMetricValue"] {{font-size: 1.6rem}}
.rec {{border-left: 4px solid var(--c); padding: 6px 12px; margin: 6px 0; background: rgba(15,118,110,.04)}}
.rec small {{color:{MUTED}}}
</style>""", unsafe_allow_html=True)

DEMO = Path(__file__).parent / "sample_data" / "demo_shop_orders.csv"
L = {"Deutsch": "de", "English": "en"}

# ------------------------------------------------------------------ sidebar: business settings
with st.sidebar:
    st.markdown(f"## <span style='color:{PRIMARY}'>data</span>Fast", unsafe_allow_html=True)
    st.caption("Your data analyst, every month on the 5th.")
    name = st.text_input("Business name", "Demo Shop")
    lang = L[st.radio("Report language", list(L), horizontal=True)]
    market = st.selectbox("Market", list(MARKETS), format_func=lambda k: f"{k} – {MARKETS[k]}")
    btype = st.selectbox("Business type", BUSINESS_TYPES)
    currency = st.selectbox("Currency", ["EUR", "USD", "GBP", "CHF"])
    st.divider()
    ai_ok = bool(os.environ.get("ANTHROPIC_API_KEY"))
    use_ai = st.toggle("AI recommendations", value=ai_ok, disabled=not ai_ok,
                       help="Needs ANTHROPIC_API_KEY in the app secrets. Without it, rule-based advice is used.")
    use_news = st.toggle("Use current news", value=ai_ok, disabled=not ai_ok)
    if not ai_ok:
        st.caption("AI off (optional): rule-based advice is used. Add ANTHROPIC_API_KEY to switch AI on.")
    st.divider()
    _need = ["SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"]
    _missing = [k for k in _need if not os.environ.get(k)]
    if _missing:
        st.error("Email: missing secrets → " + ", ".join(_missing))
    else:
        st.success("Email: all secrets found")

business = {"name": name, "language": lang, "market": market, "business_type": btype, "currency": currency}

st.markdown(f"# <span class='df'>data</span>Fast", unsafe_allow_html=True)
st.write("Import your sales data → get a dashboard, a PDF report and clear recommendations. "
         "Set it once and the report arrives by email every month on the 5th.")

# ------------------------------------------------------------------ 1. data
st.subheader("1 · Your data")
src = st.radio("Source", ["Demo data", "Upload CSV / Excel", "Link (Google Sheet CSV)", "Shopify"], horizontal=True)
data, err = None, None
try:
    if src == "Demo data":
        data = normalise(read_file(str(DEMO), "demo.csv"))
        st.caption("Invented online shop, Jan 2025 – Dec 2026.")
    elif src == "Upload CSV / Excel":
        f = st.file_uploader("Orders or sales export (one row per order or order line)", type=["csv", "xlsx", "xls"])
        if f:
            raw = read_file(f.getvalue(), f.name)
            found = detect_columns(raw)
            with st.expander("Columns (change if detected wrong)", expanded="revenue" not in found or "date" not in found):
                opts = ["–"] + list(raw.columns)
                mapping = {}
                cols = st.columns(4)
                for i, std in enumerate(STANDARD):
                    cur = found.get(std, "–")
                    mapping[std] = cols[i % 4].selectbox(std, opts, index=opts.index(cur) if cur in opts else 0)
                mapping = {k: v for k, v in mapping.items() if v != "–"}
            data = normalise(raw, mapping)
    elif src == "Link (Google Sheet CSV)":
        url = st.text_input("CSV link", placeholder="https://docs.google.com/spreadsheets/d/…/pub?output=csv")
        if url:
            data = load_url(url)
    else:
        c1, c2 = st.columns(2)
        store = c1.text_input("Store", placeholder="your-store.myshopify.com")
        token = os.environ.get("SHOPIFY_TOKEN", "")
        c2.text_input("Admin API token", value="set in secrets" if token else "", type="password", disabled=True,
                      help="Add SHOPIFY_TOKEN to the app secrets (custom app, read_orders scope). Never paste it in chat.")
        if store and token and st.button("Load orders"):
            with st.spinner("Downloading orders…"):
                st.session_state["shopify_df"] = load_shopify(store, token)
        data = st.session_state.get("shopify_df")
except Exception as e:
    err = str(e)

if err:
    st.error(err)
if data is None:
    st.info("Choose a source to start.")
    st.stop()

months = sorted(data["date"].dt.to_period("M").unique())
c1, c2, c3 = st.columns(3)
c1.metric("Rows", f"{len(data):,}")
c2.metric("From – to", f"{data['date'].min():%d.%m.%Y} – {data['date'].max():%d.%m.%Y}")
c3.metric("Months", len(months))

# ------------------------------------------------------------------ 2. analysis
st.subheader("2 · Monthly analysis")
default = len(months) - 2 if len(months) > 1 and data["date"].max().day < 28 else len(months) - 1
month = st.selectbox("Report month", months, index=max(default, 0), format_func=lambda p: month_name(lang, p))


@st.cache_data(show_spinner="Analysing…")
def _report(df_hash, _df, business, month, use_ai, use_news):
    return run(_df, business, month, use_ai=use_ai, use_news=use_news)


rep = _report(pd.util.hash_pandas_object(data).sum(), data, business, month, use_ai, use_news)
a = rep.analysis
k = a.kpi
st.info(rep.summary)

cols = st.columns(4)
cols[0].metric("Revenue", money(k.revenue, currency, lang), pct(a.change_prev.get("revenue")))
cols[1].metric("Orders", f"{k.orders:,}", pct(a.change_prev.get("orders")))
cols[2].metric("Avg. order value", money(k.aov, currency, lang), pct(a.change_prev.get("aov")))
if a.has_customers:
    cols[3].metric("New customers", f"{k.new_customers:,}", pct(a.change_prev.get("new_customers")))
else:
    cols[3].metric("Units", f"{k.units:,.0f}", pct(a.change_prev.get("units")))
st.caption("Change vs. previous month. vs. same month last year: " +
           " · ".join(f"{n} {pct(a.change_ly.get(f))}" for n, f in
                      [("revenue", "revenue"), ("orders", "orders"), ("avg. order", "aov")]))

m = a.monthly.reset_index().rename(columns={"index": "period"}).tail(24)
m["month"] = m["period"].dt.to_timestamp()
m["selected"] = m["period"] == month
trend = alt.Chart(m).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
    x=alt.X("yearmonth(month):T", title=None),
    y=alt.Y("revenue:Q", title=None, axis=alt.Axis(format="~s")),
    color=alt.condition("datum.selected", alt.value(ACCENT), alt.value(PRIMARY)),
    tooltip=[alt.Tooltip("yearmonth(month):T", title="Month"), alt.Tooltip("revenue:Q", format=",.0f"),
             alt.Tooltip("orders:Q")]).properties(height=260, title="Revenue, last 24 months")
st.altair_chart(trend, width="stretch")

c1, c2 = st.columns(2)
if a.top_products is not None and len(a.top_products):
    tp = a.top_products.head(8)
    c1.altair_chart(alt.Chart(tp).mark_bar(color=PRIMARY).encode(
        x=alt.X("revenue:Q", title=None), y=alt.Y("product:N", sort="-x", title=None),
        tooltip=["product", alt.Tooltip("revenue:Q", format=",.0f"), alt.Tooltip("share:Q", format=".1f"),
                 alt.Tooltip("change_prev:Q", format="+.0f", title="vs prev %")]
    ).properties(height=260, title="Top products"), width="stretch")
if a.channels is not None and len(a.channels) > 1:
    c2.altair_chart(alt.Chart(a.channels.head(8)).mark_bar(color=PRIMARY).encode(
        x=alt.X("share:Q", title="% of revenue"), y=alt.Y("channel:N", sort="-x", title=None),
        tooltip=["channel", alt.Tooltip("revenue:Q", format=",.0f"), alt.Tooltip("change_prev:Q", format="+.0f")]
    ).properties(height=260, title="Channels"), width="stretch")

# ------------------------------------------------------------------ 3. recommendations
st.subheader("3 · Recommendations")
st.caption("AI + news" if rep.used_ai else "Rule-based (switch on AI in the sidebar for season + news context)")
colors = {"high": "#B91C1C", "medium": ACCENT, "low": PRIMARY}
for i, r in enumerate(rep.recommendations, 1):
    links = " · ".join(f"<a href='{lk['link']}' target='_blank'>{lk['source'] or 'source'}</a>"
                       for lk in r.get("links") or [])
    st.markdown(f"<div class='rec' style='--c:{colors[r['priority']]}'><b>{i}. {r['title']}</b> "
                f"<small>({r['priority']})</small><br>{r['why']}<br><b>→</b> {r['action']}"
                f"{'<br><small>' + links + '</small>' if links else ''}</div>", unsafe_allow_html=True)

ctx = rep.context
with st.expander(f"Next month: {month_name(lang, ctx['month'])} – {ctx['season_note']}"):
    st.dataframe(pd.DataFrame([{"date": e["date"], "event": e["name"], "type": e["kind"]}
                               for e in ctx["events"] + ctx["prepare_for"]]), hide_index=True)
    if a.forecast_next:
        st.write(f"Forecast: **{money(a.forecast_next, currency, lang)}** "
                 f"({money(a.forecast_low, currency, lang)} – {money(a.forecast_high, currency, lang)})")

# ------------------------------------------------------------------ 4. report + email
st.subheader("4 · Report & monthly email")
c1, c2 = st.columns(2)
c1.download_button("⬇ Download PDF report", rep.pdf, file_name=rep.filename, mime="application/pdf",
                   type="primary", width="stretch")
to = c2.text_input("Send to email", placeholder="owner@business.com", label_visibility="collapsed")
if c2.button("✉ Send test email", width="stretch", disabled=not smtp_ready()):
    if not to or "@" not in to:
        c2.warning("Type an email address first.")
        st.stop()
    try:
        send_report(to, rep.subject, rep.plain, rep.html, rep.pdf, rep.filename)
        c2.success(f"Sent to {to}")
    except Exception as e:
        msg = str(e)
        if "535" in msg or "Username and Password not accepted" in msg:
            msg = ("Gmail refused the login. Use the 16-letter APP password (not your normal password), "
                   "created in the SAME Gmail account as SMTP_USER, with 2-Step Verification on.")
        c2.error(msg)
if not smtp_ready():
    c2.caption("Email off: add SMTP_HOST, SMTP_USER, SMTP_PASSWORD (+ MAIL_FROM) to secrets.")

with st.expander("Automate: send this report every month on the 5th"):
    st.write("Add this block to the `CLIENTS_TOML` GitHub secret. The GitHub Action runs on the 5th, "
             "loads fresh data, builds the report and emails it.")
    src_line = {"Shopify": 'source = { type = "shopify", store = "your-store", token_env = "SHOPIFY_TOKEN" }',
                "Link (Google Sheet CSV)": 'source = { type = "url", url_env = "SHEET_URL_1" }'}.get(
        src, 'source = { type = "file", path = "data/your_file.csv" }')
    st.code(f'''[[client]]
name = "{name}"
email = "{to or 'owner@business.com'}"
language = "{lang}"
market = "{market}"
business_type = "{btype}"
currency = "{currency}"
ai = true
news = true
{src_line}''', language="toml")

st.caption("dataFast · Your data stays yours: the AI only receives monthly totals, never customer rows.")
