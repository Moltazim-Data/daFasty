"""What is coming next month: shopping dates, holidays and season notes per market and business type.
Plus optional current headlines (Google News RSS) so the AI can relate advice to what is happening now.
"""
from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import quote_plus

import pandas as pd

MARKETS = {"AT": "Österreich", "DE": "Deutschland", "CH": "Schweiz", "UK": "United Kingdom",
           "US": "United States", "FR": "France"}
BUSINESS_TYPES = ["ecommerce", "retail", "restaurant", "salon", "hotel", "services"]


def easter(year: int) -> date:
    """Gregorian Easter Sunday (Anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def nth_weekday(year, month, weekday, n):
    """n-th weekday (0=Mon) of a month; n=-1 = last."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def events(year: int, market: str) -> list[dict]:
    """Retail-relevant dates. kind: shopping | holiday | season."""
    e = easter(year)
    thanksgiving = nth_weekday(year, 11, 3, 4)
    ev = [
        (date(year, 1, 1), "Neujahr / New Year", "holiday", "*"),
        (date(year, 1, 6), "Heilige Drei Könige / Epiphany", "holiday", "AT"),
        (date(year, 2, 14), "Valentinstag / Valentine's Day", "shopping", "*"),
        (e - timedelta(days=2), "Karfreitag / Good Friday", "holiday", "AT DE CH UK FR"),
        (e, "Ostern / Easter", "shopping", "*"),
        (e + timedelta(days=1), "Ostermontag / Easter Monday", "holiday", "AT DE CH UK FR"),
        (date(year, 5, 1), "Staatsfeiertag / Labour Day", "holiday", "AT DE CH FR"),
        (e + timedelta(days=39), "Christi Himmelfahrt / Ascension", "holiday", "AT DE CH FR"),
        (e + timedelta(days=50), "Pfingstmontag / Whit Monday", "holiday", "AT DE CH FR"),
        (e + timedelta(days=60), "Fronleichnam / Corpus Christi", "holiday", "AT DE"),
        (nth_weekday(year, 5, 6, 2), "Muttertag / Mother's Day", "shopping", "AT DE CH US"),
        (e - timedelta(days=21), "Mother's Day (UK)", "shopping", "UK"),
        (nth_weekday(year, 6, 6, 2), "Vatertag (AT)", "shopping", "AT"),
        (e + timedelta(days=39), "Vatertag (DE)", "shopping", "DE"),
        (nth_weekday(year, 6, 6, 3), "Father's Day", "shopping", "US UK"),
        (date(year, 7, 4), "Independence Day", "holiday", "US"),
        (date(year, 7, 14), "Fête nationale", "holiday", "FR"),
        (date(year, 8, 1), "Bundesfeiertag", "holiday", "CH"),
        (date(year, 8, 15), "Mariä Himmelfahrt / Assumption", "holiday", "AT FR"),
        (date(year, 10, 3), "Tag der Deutschen Einheit", "holiday", "DE"),
        (date(year, 10, 26), "Nationalfeiertag", "holiday", "AT"),
        (date(year, 10, 31), "Halloween", "shopping", "*"),
        (date(year, 11, 1), "Allerheiligen / All Saints", "holiday", "AT FR"),
        (date(year, 11, 11), "Singles' Day (11.11)", "shopping", "*"),
        (thanksgiving, "Thanksgiving", "holiday", "US"),
        (thanksgiving + timedelta(days=1), "Black Friday", "shopping", "*"),
        (thanksgiving + timedelta(days=4), "Cyber Monday", "shopping", "*"),
        (date(year, 12, 8), "Mariä Empfängnis (Geschäfte oft offen)", "holiday", "AT"),
        (date(year, 12, 24), "Heiligabend / Christmas Eve", "shopping", "*"),
        (date(year, 12, 25), "Weihnachten / Christmas", "holiday", "*"),
        (date(year, 12, 26), "Stefanitag / Boxing Day", "shopping", "AT DE CH UK"),
        (date(year, 12, 31), "Silvester / New Year's Eve", "shopping", "*"),
    ]
    # Advent Saturdays (strong retail days in DACH): 4th Advent = Sunday on or before 24 Dec
    fourth = date(year, 12, 24) - timedelta(days=(date(year, 12, 24).weekday() + 1) % 7)
    for i in range(4):
        sat = fourth - timedelta(weeks=3 - i) - timedelta(days=1)
        ev.append((sat, f"{i + 1}. Adventsamstag", "shopping", "AT DE CH"))
    out = []
    for d, name, kind, mk in ev:
        if mk == "*" or market in mk.split():
            out.append({"date": d, "name": name, "kind": kind})
    return sorted(out, key=lambda x: x["date"])


# Season notes per calendar month and business type (what usually happens)
SEASON_DE = {
    "ecommerce": {1: "Nach Weihnachten: Retouren, Sale, Neujahrsvorsätze", 2: "Ruhiger Monat, Valentinstag",
                  3: "Frühjahr, neue Kollektionen", 4: "Ostern", 5: "Muttertag", 6: "Sommerbeginn",
                  7: "Sommerschlussverkauf, Urlaubszeit", 8: "Urlaubszeit, Back-to-School-Start",
                  9: "Schulbeginn, Herbst-Sortiment", 10: "Vorbereitung Q4", 11: "Black Friday – stärkster Monat für viele Shops",
                  12: "Weihnachtsgeschäft bis ca. 20.12., danach Versandschluss"},
    "retail": {1: "Inventur, Abverkauf", 2: "Faschingszeit, Valentinstag", 3: "Frühjahrssortiment",
               4: "Ostergeschäft", 5: "Muttertag, Feiertage", 6: "Sommerbeginn", 7: "Sommerschlussverkauf",
               8: "Urlaubszeit, weniger Frequenz", 9: "Schulbeginn", 10: "Herbst", 11: "Black Friday, Advent beginnt",
               12: "Weihnachtsgeschäft, Adventsamstage"},
    "restaurant": {1: "Ruhiger Jänner", 2: "Valentinstag, Fasching", 3: "Terrassensaison vorbereiten",
                   4: "Ostern, Schanigarten öffnet", 5: "Muttertag, Feiertage", 6: "Schanigarten, Events",
                   7: "Sommer – Touristen in der Stadt, Einheimische im Urlaub", 8: "Sommer", 9: "Rückkehr aus dem Urlaub",
                   10: "Herbst, Wild/Saisonkarte", 11: "Firmenfeiern buchen", 12: "Weihnachtsfeiern, Silvester"},
    "salon": {1: "Neujahrs-Look, ruhigere Wochen", 2: "Fasching, Bälle", 3: "Frühlingslooks",
              4: "Ostern, Hochzeitssaison startet", 5: "Hochzeiten, Firmungen", 6: "Hochzeiten, Sommerstyling",
              7: "Urlaubszeit", 8: "Urlaubszeit", 9: "Nach dem Urlaub, Herbstfarben", 10: "Herbst",
              11: "Vor Weihnachten früh buchen", 12: "Weihnachts- und Silvestertermine – Hochsaison"},
    "hotel": {1: "Wintersaison / Städtetourismus ruhig", 2: "Semesterferien", 3: "Kongresse, Ostern planen",
              4: "Ostern", 5: "Feiertagsbrücken", 6: "Sommersaison startet", 7: "Hochsaison Sommer",
              8: "Hochsaison Sommer", 9: "Kongresse, Herbstreisen", 10: "Herbstferien", 11: "Ruhiger, Weihnachtsmärkte",
              12: "Weihnachtsmärkte, Silvester"},
    "services": {1: "Neue Budgets, Planung", 2: "Projekte starten", 3: "Quartalsende", 4: "Ostern",
                 5: "Feiertage", 6: "Halbjahresende", 7: "Urlaubszeit", 8: "Urlaubszeit", 9: "Neustart nach Sommer",
                 10: "Budgetplanung Kund:innen", 11: "Jahresendbudgets", 12: "Weniger Arbeitstage"},
}


SEASON_EN = {
    "ecommerce": {1: "After Christmas: returns, sales, New Year resolutions", 2: "Quiet month, Valentine's Day",
                  3: "Spring, new collections", 4: "Easter", 5: "Mother's Day", 6: "Start of summer",
                  7: "Summer sales, holiday season", 8: "Holidays, back-to-school starts", 9: "School starts, autumn range",
                  10: "Prepare Q4", 11: "Black Friday - strongest month for many shops",
                  12: "Christmas sales until about 20 Dec, then shipping cut-off"},
    "retail": {1: "Stocktaking, clearance", 2: "Carnival, Valentine's Day", 3: "Spring range", 4: "Easter",
               5: "Mother's Day, holidays", 6: "Start of summer", 7: "Summer sales", 8: "Holidays, less footfall",
               9: "School starts", 10: "Autumn", 11: "Black Friday, Advent begins", 12: "Christmas, Advent Saturdays"},
    "restaurant": {1: "Quiet January", 2: "Valentine's Day, carnival", 3: "Prepare outdoor season",
                   4: "Easter, terraces open", 5: "Mother's Day, holidays", 6: "Terraces, events",
                   7: "Summer - tourists in town, locals away", 8: "Summer", 9: "Locals back from holidays",
                   10: "Autumn, seasonal menu", 11: "Company parties get booked", 12: "Christmas parties, New Year's Eve"},
    "salon": {1: "New Year look, quieter weeks", 2: "Carnival, balls", 3: "Spring looks", 4: "Easter, weddings start",
              5: "Weddings", 6: "Weddings, summer styling", 7: "Holiday season", 8: "Holiday season",
              9: "After holidays, autumn colours", 10: "Autumn", 11: "Early Christmas bookings",
              12: "Christmas and New Year's Eve - peak season"},
    "hotel": {1: "Winter season / city tourism quiet", 2: "School holidays", 3: "Congresses, plan Easter",
              4: "Easter", 5: "Long weekends", 6: "Summer season starts", 7: "Summer peak", 8: "Summer peak",
              9: "Congresses, autumn trips", 10: "Autumn holidays", 11: "Quieter, Christmas markets",
              12: "Christmas markets, New Year's Eve"},
    "services": {1: "New budgets, planning", 2: "Projects start", 3: "Quarter end", 4: "Easter", 5: "Holidays",
                 6: "Half-year end", 7: "Holiday season", 8: "Holiday season", 9: "Restart after summer",
                 10: "Clients plan budgets", 11: "Year-end budgets", 12: "Fewer working days"},
}


def upcoming(month: pd.Period, market: str = "AT", business_type: str = "ecommerce", lang: str = "de") -> dict:
    """Dates and season note for the month AFTER the report month."""
    nxt = month + 1
    evs = [e for e in events(nxt.year, market) if e["date"].month == nxt.month]
    # Early next-next-month dates you must prepare for now (e.g. Black Friday when reporting Sep)
    after = month + 2
    soon = [e for e in events(after.year, market)
            if e["date"].month == after.month and e["kind"] == "shopping" and e["date"].day <= 31]
    workdays = len(pd.bdate_range(nxt.start_time, nxt.end_time)) - sum(
        1 for e in evs if e["kind"] == "holiday" and e["date"].weekday() < 5)
    return {"month": nxt, "events": evs, "prepare_for": soon[:3],
            "season_note": (SEASON_DE if lang == "de" else SEASON_EN).get(business_type, SEASON_EN["ecommerce"]).get(nxt.month, ""),
            "workdays": workdays}


def news_headlines(market: str = "AT", topic: str = "", lang: str = "de", limit: int = 8) -> list[dict]:
    """Recent business headlines from Google News RSS. Returns [] if offline."""
    import urllib.request
    import xml.etree.ElementTree as ET

    gl = {"UK": "GB"}.get(market, market)
    hl = "de" if lang == "de" and market in ("AT", "DE", "CH") else ("fr" if market == "FR" else "en")
    q = topic or {"de": "Wirtschaft Konsum Handel", "fr": "économie consommation", "en": "economy consumer spending retail"}[hl]
    url = (f"https://news.google.com/rss/search?q={quote_plus(q + ' when:30d')}"
           f"&hl={hl}-{gl}&gl={gl}&ceid={gl}:{hl}")
    try:
        with urllib.request.urlopen(url, timeout=15) as r:  # noqa: S310 - fixed public feed
            root = ET.fromstring(r.read())
    except Exception:
        return []
    items = []
    for it in root.iter("item"):
        items.append({"title": (it.findtext("title") or "").strip(),
                      "link": (it.findtext("link") or "").strip(),
                      "date": (it.findtext("pubDate") or "")[:16],
                      "source": (it.findtext("source") or "").strip()})
        if len(items) >= limit:
            break
    return items
