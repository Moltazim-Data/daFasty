"""Get data in: CSV / Excel files, a file URL (e.g. a Google Sheet CSV export), or Shopify.

Every loader returns one clean table with these columns:
    date, order_id, revenue, quantity, product, category, channel, customer
Missing optional columns are filled ("–" or a generated id).
"""
from __future__ import annotations

import io
import os
import re
from datetime import date, datetime, timedelta

import pandas as pd

STANDARD = ["date", "order_id", "revenue", "quantity", "product", "category", "channel", "customer"]

# Column names we recognise (German + English, lower case, no spaces/underscores)
SYNONYMS = {
    "date": ["date", "datum", "orderdate", "createdat", "created", "bestelldatum", "rechnungsdatum",
             "day", "tag", "zeitpunkt", "timestamp", "paidat", "processedat"],
    "order_id": ["orderid", "order", "name", "bestellnummer", "bestellung", "rechnungsnummer",
                 "invoice", "invoiceid", "belegnummer", "beleg", "transactionid", "id"],
    "revenue": ["revenue", "umsatz", "total", "totalprice", "amount", "betrag", "brutto", "netto",
                "sales", "gesamt", "gesamtbetrag", "subtotal", "lineitemtotal", "price_total", "erlös", "erloes"],
    "price": ["price", "preis", "unitprice", "einzelpreis", "lineitemprice"],
    "quantity": ["quantity", "qty", "menge", "anzahl", "stück", "stueck", "units", "lineitemquantity"],
    "product": ["product", "produkt", "item", "artikel", "lineitemname", "title", "producttitle",
                "dienstleistung", "service", "leistung", "gericht"],
    "category": ["category", "kategorie", "producttype", "type", "warengruppe", "gruppe"],
    "channel": ["channel", "kanal", "source", "quelle", "salesschannel", "saleschannel", "referringsite",
                "utmsource", "plattform", "platform"],
    "customer": ["customer", "kunde", "kundin", "customerid", "email", "customeremail", "kundennummer",
                 "client", "gast", "guest"],
}


def _key(col: str) -> str:
    return re.sub(r"[\s_\-\.()]", "", str(col).strip().lower())


def detect_columns(df: pd.DataFrame) -> dict:
    """Map our standard names -> the column in df. First match wins."""
    keys = {_key(c): c for c in df.columns}
    found = {}
    for std, names in SYNONYMS.items():
        for n in names:
            if n in keys and keys[n] not in found.values():
                found[std] = keys[n]
                break
    return found


def _to_number(s: pd.Series) -> pd.Series:
    if s.dtype.kind in "if":
        return s.astype(float)
    txt = s.astype(str).str.replace(r"[€$£\s]|CHF|EUR|USD", "", regex=True)
    # German format 1.234,56 -> 1234.56
    german = txt.str.contains(r"\d,\d{1,2}$", regex=True)
    txt = txt.where(~german, txt.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    txt = txt.str.replace(",", "", regex=False)
    return pd.to_numeric(txt, errors="coerce")


def normalise(df: pd.DataFrame, mapping: dict | None = None) -> pd.DataFrame:
    """Turn any sales table into the standard table. `mapping` overrides detection."""
    if df is None or df.empty:
        raise ValueError("The file has no rows.")
    m = detect_columns(df)
    if mapping:
        m.update({k: v for k, v in mapping.items() if v})
    if "date" not in m:
        raise ValueError("No date column found. Name it e.g. 'date' or 'Datum'.")
    out = pd.DataFrame()
    out["date"] = pd.to_datetime(df[m["date"]], errors="coerce", dayfirst=_looks_dayfirst(df[m["date"]]))
    if getattr(out["date"].dt, "tz", None) is not None:
        out["date"] = out["date"].dt.tz_localize(None)

    qty = _to_number(df[m["quantity"]]) if "quantity" in m else pd.Series(1.0, index=df.index)
    line_price = {_key(c): c for c in df.columns}.get("lineitemprice")
    if line_price is not None and not (mapping and mapping.get("revenue")):
        # Shopify order export: "Total" sits only on the first line, so use line price x qty
        rev = _to_number(df[line_price]) * qty.fillna(1)
    elif "revenue" in m:
        rev = _to_number(df[m["revenue"]])
    elif "price" in m:
        rev = _to_number(df[m["price"]]) * qty.fillna(1)
    else:
        raise ValueError("No revenue column found. Name it e.g. 'revenue', 'Umsatz' or 'Betrag'.")
    out["revenue"] = rev
    out["quantity"] = qty.fillna(1)
    out["order_id"] = (df[m["order_id"]].astype(str) if "order_id" in m
                       else pd.Series(range(1, len(df) + 1), index=df.index).astype(str))
    for col in ["product", "category", "channel", "customer"]:
        out[col] = df[m[col]].astype(str).str.strip() if col in m else "–"
    out = out.dropna(subset=["date", "revenue"])
    out = out[out["revenue"] != 0]
    if out.empty:
        raise ValueError("No usable rows after cleaning (check date and revenue columns).")
    return out[STANDARD].sort_values("date").reset_index(drop=True)


def _looks_dayfirst(s: pd.Series) -> bool:
    sample = s.dropna().astype(str).head(50)
    return bool(sample.str.match(r"^\d{1,2}\.\d{1,2}\.\d{2,4}").any())


def read_file(data: bytes | str, filename: str = "") -> pd.DataFrame:
    """Read CSV or Excel from bytes or a path."""
    name = (filename or (data if isinstance(data, str) else "")).lower()
    raw = open(data, "rb").read() if isinstance(data, str) and os.path.exists(data) else data
    if name.endswith((".xlsx", ".xls", ".xlsm")):
        return pd.read_excel(io.BytesIO(raw))
    text = raw.decode("utf-8-sig", errors="replace") if isinstance(raw, bytes) else raw
    sep = ";" if text.split("\n", 1)[0].count(";") > text.split("\n", 1)[0].count(",") else ","
    return pd.read_csv(io.StringIO(text), sep=sep)


def load_url(url: str) -> pd.DataFrame:
    """CSV/Excel from a link, e.g. Google Sheets 'File > Share > Publish as CSV'."""
    import urllib.request
    with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 - user-supplied data link
        raw = r.read()
    return normalise(read_file(raw, url))


# ---------------- Shopify (Admin GraphQL API, read_orders scope) ----------------

ORDERS_QUERY = """
query($cursor: String, $q: String) {
  orders(first: 100, after: $cursor, query: $q, sortKey: CREATED_AT) {
    pageInfo { hasNextPage endCursor }
    nodes {
      name createdAt sourceName
      customer { id }
      lineItems(first: 50) {
        nodes { title quantity product { productType }
                discountedTotalSet { shopMoney { amount } } }
      }
    }
  }
}"""


def load_shopify(store: str, token: str, months: int = 25, api_version: str = "2025-10") -> pd.DataFrame:
    """Download orders of the last `months` months. One row per line item."""
    import json
    import urllib.request

    store = store.replace("https://", "").strip("/")
    if not store.endswith(".myshopify.com"):
        store = store + ".myshopify.com"
    since = (date.today().replace(day=1) - timedelta(days=31 * months)).isoformat()
    url = f"https://{store}/admin/api/{api_version}/graphql.json"
    rows, cursor = [], None
    for _ in range(500):  # safety limit: 50,000 orders
        body = json.dumps({"query": ORDERS_QUERY,
                           "variables": {"cursor": cursor, "q": f"created_at:>={since} -status:cancelled"}})
        req = urllib.request.Request(url, data=body.encode(), method="POST",
                                     headers={"Content-Type": "application/json",
                                              "X-Shopify-Access-Token": token})
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
            payload = json.loads(r.read())
        if payload.get("errors"):
            raise RuntimeError(f"Shopify error: {payload['errors']}")
        block = payload["data"]["orders"]
        for o in block["nodes"]:
            cust = (o.get("customer") or {}).get("id") or o["name"]
            for li in o["lineItems"]["nodes"]:
                rows.append({
                    "date": o["createdAt"], "order_id": o["name"],
                    "revenue": float(li["discountedTotalSet"]["shopMoney"]["amount"]),
                    "quantity": li["quantity"], "product": li["title"],
                    "category": (li.get("product") or {}).get("productType") or "–",
                    "channel": o.get("sourceName") or "–", "customer": cust,
                })
        if not block["pageInfo"]["hasNextPage"]:
            break
        cursor = block["pageInfo"]["endCursor"]
    if not rows:
        raise ValueError("Shopify returned no orders for this period.")
    return normalise(pd.DataFrame(rows))


def load_source(source: dict) -> pd.DataFrame:
    """Load from a config dict: {type: file|url|shopify, ...}. Secrets come from env vars."""
    kind = source.get("type", "file")
    if kind == "file":
        return normalise(read_file(source["path"], source["path"]))
    if kind == "url":
        return load_url(os.environ.get(source.get("url_env", ""), source.get("url", "")))
    if kind == "shopify":
        token = os.environ.get(source.get("token_env", "SHOPIFY_TOKEN"), "")
        if not token:
            raise ValueError(f"Missing env var {source.get('token_env', 'SHOPIFY_TOKEN')} for Shopify.")
        return load_shopify(source["store"], token)
    raise ValueError(f"Unknown source type: {kind}")


def last_full_month(today: date | None = None) -> pd.Period:
    today = today or datetime.now().date()
    return pd.Period(today.replace(day=1) - timedelta(days=1), freq="M")
