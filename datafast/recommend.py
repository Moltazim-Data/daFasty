"""Recommendations: rules on the numbers (always), plus an optional AI layer that adds
season, market and current-news context. The AI only gets aggregates, never customer rows.
"""
from __future__ import annotations

import json
import os
import re

from .analysis import Analysis
from .i18n import money

DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")


def _r(priority, title, why, action, lang):
    return {"priority": priority, "title": title, "why": why, "action": action, "source": "rule"}


def rule_recommendations(a: Analysis, ctx: dict, lang: str = "de", currency: str = "EUR") -> list[dict]:
    de = lang == "de"
    out = []
    k, cp, cl = a.kpi, a.change_prev, a.change_ly
    m = lambda v: money(v, currency, lang)  # noqa: E731

    # 1. Revenue: compare with last year first (removes season), then with last month
    if cl.get("revenue") is not None and cl["revenue"] <= -10:
        driver = ("orders" if (cl.get("orders") or 0) < (cl.get("aov") or 0) else "aov")
        out.append(_r("high",
                      "Umsatz unter Vorjahr" if de else "Revenue below last year",
                      (f"{m(k.revenue)} – {cl['revenue']:+.0f} % zum Vorjahresmonat. Haupttreiber: "
                       f"{'weniger Bestellungen' if driver == 'orders' else 'kleinerer Bestellwert'}.")
                      if de else
                      (f"{m(k.revenue)} – {cl['revenue']:+.0f} % vs. same month last year. Main driver: "
                       f"{'fewer orders' if driver == 'orders' else 'smaller order value'}."),
                      ("Mehr Reichweite: Newsletter + Kampagne an bestehende Kund:innen in den ersten 10 Tagen."
                       if driver == "orders" else
                       "Bestellwert erhöhen: Bundles, Gratisversand ab Schwelle über dem aktuellen Ø-Bestellwert.")
                      if de else
                      ("Get reach back: newsletter + campaign to existing customers in the first 10 days."
                       if driver == "orders" else
                       "Raise order value: bundles, free shipping above a threshold just over today's average."),
                      lang))
    elif cl.get("revenue") is not None and cl["revenue"] >= 10:
        out.append(_r("low", "Wachstum zum Vorjahr" if de else "Growth vs. last year",
                      (f"{cl['revenue']:+.0f} % zum Vorjahresmonat." if de else f"{cl['revenue']:+.0f} % vs. last year."),
                      ("Was hat funktioniert? Kanal/Produkt mit dem größten Plus weiter ausbauen."
                       if de else "Find what worked and put more budget on the channel/product that grew most."),
                      lang))
    elif cp.get("revenue") is not None and cp["revenue"] <= -15 and cl.get("revenue") is None:
        seasonal = a.seasonal_index is not None and a.seasonal_index < 0.9
        out.append(_r("medium" if seasonal else "high",
                      "Umsatz unter Vormonat" if de else "Revenue below last month",
                      (f"{cp['revenue']:+.0f} % zum Vormonat." if de else f"{cp['revenue']:+.0f} % vs. last month."),
                      ("Prüfen: Werbung pausiert? Lagerstand? Preisänderung?" if de
                       else "Check: ads paused? Out of stock? Price change?"), lang))

    # 2. Order value
    if cp.get("aov") is not None and cp["aov"] <= -8:
        out.append(_r("medium", "Bestellwert gesunken" if de else "Order value dropped",
                      (f"Ø {m(k.aov)} ({cp['aov']:+.0f} % zum Vormonat)." if de
                       else f"Avg. {m(k.aov)} ({cp['aov']:+.0f} % vs. last month)."),
                      ("Rabatte prüfen und Cross-Selling im Warenkorb zeigen." if de
                       else "Check discounts and show cross-sell in the cart."), lang))

    # 3. Product concentration and falling products
    if a.top_products is not None and len(a.top_products):
        top = a.top_products.iloc[0]
        if top["share"] >= 40:
            out.append(_r("medium", "Abhängig von einem Produkt" if de else "Depends on one product",
                          (f"„{top['product']}“ bringt {top['share']:.0f} % des Umsatzes." if de
                           else f"'{top['product']}' brings {top['share']:.0f} % of revenue."),
                          ("Lagerbestand absichern und ein zweites Produkt gezielt bewerben." if de
                           else "Secure stock and actively promote a second product."), lang))
    if a.falling_products is not None and len(a.falling_products):
        f = a.falling_products.iloc[0]
        out.append(_r("medium", "Produkt verliert stark" if de else "Product losing fast",
                      (f"„{f['product']}“: {f['change_prev']:+.0f} % zum Vormonat." if de
                       else f"'{f['product']}': {f['change_prev']:+.0f} % vs. last month."),
                      ("Verfügbarkeit, Preis und Bewertungen prüfen; ggf. neu bewerben." if de
                       else "Check availability, price and reviews; promote again if needed."), lang))

    # 4. Customers
    if a.has_customers and k.returning_share is not None:
        if k.returning_share < 25 and k.customers >= 20:
            out.append(_r("medium", "Wenige Stammkund:innen" if de else "Few returning customers",
                          (f"Nur {k.returning_share:.0f} % haben schon einmal gekauft." if de
                           else f"Only {k.returning_share:.0f} % bought before."),
                          ("E-Mail-Flow nach dem Kauf (Tag 7 + Tag 30) mit Gutschein einrichten." if de
                           else "Set up a post-purchase email flow (day 7 + day 30) with a voucher."), lang))
        if cp.get("new_customers") is not None and cp["new_customers"] <= -25:
            out.append(_r("high", "Weniger Neukund:innen" if de else "Fewer new customers",
                          (f"{cp['new_customers']:+.0f} % Neukund:innen zum Vormonat." if de
                           else f"{cp['new_customers']:+.0f} % new customers vs. last month."),
                          ("Werbebudget und Anzeigen-Ermüdung prüfen; neue Creatives testen." if de
                           else "Check ad budget and ad fatigue; test new creatives."), lang))

    # 5. Channels
    if a.channels is not None and len(a.channels) > 1:
        ch = a.channels.dropna(subset=["change_prev"])
        if len(ch):
            worst = ch.sort_values("change_prev").iloc[0]
            if worst["change_prev"] <= -30 and worst["share"] >= 10:
                out.append(_r("medium", "Kanal bricht ein" if de else "Channel dropping",
                              (f"{worst['channel']}: {worst['change_prev']:+.0f} % zum Vormonat." if de
                               else f"{worst['channel']}: {worst['change_prev']:+.0f} % vs. last month."),
                              ("Tracking und Kampagnen in diesem Kanal prüfen." if de
                               else "Check tracking and campaigns on this channel."), lang))

    # 6. Weekday focus
    if a.weekdays is not None and a.weekdays.sum():
        best = int(a.weekdays.idxmax())
        names = (["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"] if de
                 else ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        if a.weekdays.max() >= 22:
            out.append(_r("low", "Stärkster Tag" if de else "Strongest day",
                          (f"{names[best]} bringt {a.weekdays.max():.0f} % des Umsatzes." if de
                           else f"{names[best]} brings {a.weekdays.max():.0f} % of revenue."),
                          (f"Newsletter und Posts am Tag davor planen, Personal am {names[best]} sichern." if de
                           else f"Send newsletters/posts the day before; staff up on {names[best]}."), lang))

    # 7. Next month calendar (big shopping days first)
    key_words = ("Black Friday", "Heiligabend", "Muttertag", "Mother", "Valentin", "Ostern", "Vatertag",
                 "Father", "Halloween", "Singles", "Cyber")
    cands = [e for e in ctx.get("events", []) if e["kind"] == "shopping"] + ctx.get("prepare_for", [])
    cands = sorted(cands, key=lambda e: (not any(w in e["name"] for w in key_words), e["date"]))
    if cands:
        big = any(w in e["name"] for e in cands for w in ("Black Friday", "Heiligabend"))
        names = ", ".join(e["name"].split(" / ")[0 if de else -1] for e in cands[:3])
        out.append(_r("high" if big else "medium",
                      "Termine vorbereiten" if de else "Prepare for key dates",
                      (f"Demnächst: {names}." if de else f"Coming up: {names}."),
                      ("Angebot, Lager und Anzeigen 2–3 Wochen vorher fertig haben." if de
                       else "Have offer, stock and ads ready 2–3 weeks before."), lang))

    # 7b. Unusually weak days (shop down? payment problem?)
    if a.unusual_days is not None and len(a.unusual_days):
        low = a.unusual_days[a.unusual_days["z"] < 0]
        if len(low):
            days = ", ".join(d.strftime("%d.%m." if de else "%d %b") for d in low["date"].head(3))
            out.append(_r("high", "Auffällig schwache Tage" if de else "Unusually weak days",
                          (f"{days}: Umsatz weit unter normal." if de else f"{days}: revenue far below normal."),
                          ("Prüfen: Shop offline, Zahlung oder Werbekonto gestört? Monitoring/Alarm einrichten." if de
                           else "Check: shop offline, payments or ad account down? Set up an alert."), lang))

    # 8. Forecast
    if a.forecast_next is not None:
        out.append(_r("low", "Prognose" if de else "Forecast",
                      (f"Nächster Monat: ca. {m(a.forecast_next)} (Spanne {m(a.forecast_low)}–{m(a.forecast_high)})."
                       if de else
                       f"Next month: about {m(a.forecast_next)} (range {m(a.forecast_low)}–{m(a.forecast_high)})."),
                      ("Einkauf und Personal an der unteren Spanne planen, Werbung an der oberen." if de
                       else "Plan stock and staff on the low end, ad budget on the high end."), lang))

    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(out, key=lambda r: order[r["priority"]])[:8]


AI_SYSTEM = """You are dataFast, a careful senior business data analyst for small businesses.
You get monthly aggregates, the next month's calendar and recent public headlines.
Write 3-6 recommendations the owner can act on this month.
Rules:
- Use ONLY numbers that appear in the input. Never invent figures.
- Tie each recommendation to the data, the season/calendar, or a headline.
- Use a headline only if it plausibly matters for this business; cite it by its number in "sources".
- Plain language, short, no jargon. Each action must be concrete (what, when).
- Reply with JSON only: {"summary": "...2 sentences...", "recommendations":
  [{"priority": "high|medium|low", "title": "...", "why": "...", "action": "...", "sources": [1,2]}]}
"""


def ai_recommendations(a: Analysis, ctx: dict, headlines: list[dict], business: dict,
                       lang: str = "de", client=None) -> dict | None:
    """Returns {"summary", "recommendations"} or None (no key / error) -> caller uses rules."""
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    payload = {
        "language": "German (Austria)" if lang == "de" else "English",
        "business": {k: business.get(k) for k in ("name", "business_type", "market", "currency")},
        "data": a.summary_dict(),
        "next_month": {"month": str(ctx["month"]), "season_note": ctx["season_note"],
                       "workdays": ctx["workdays"],
                       "dates": [{"date": e["date"].isoformat(), "name": e["name"], "kind": e["kind"]}
                                 for e in ctx["events"] + ctx.get("prepare_for", [])]},
        "headlines": [{"n": i + 1, "title": h["title"], "source": h["source"], "date": h["date"]}
                      for i, h in enumerate(headlines)],
    }
    try:
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        msg = client.messages.create(model=DEFAULT_MODEL, max_tokens=1800, system=AI_SYSTEM,
                                     messages=[{"role": "user", "content": json.dumps(payload, default=str)}])
        text = "".join(getattr(b, "text", "") for b in msg.content)
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        recs = []
        for r in data.get("recommendations", [])[:6]:
            if not all(r.get(x) for x in ("title", "why", "action")):
                continue
            pri = r.get("priority") if r.get("priority") in ("high", "medium", "low") else "medium"
            srcs = [headlines[n - 1] for n in r.get("sources", []) if isinstance(n, int) and 0 < n <= len(headlines)]
            recs.append({"priority": pri, "title": str(r["title"])[:120], "why": str(r["why"])[:400],
                         "action": str(r["action"])[:400], "source": "ai", "links": srcs})
        if not recs:
            return None
        return {"summary": str(data.get("summary", ""))[:600], "recommendations": recs}
    except Exception:
        return None


def build_summary(a: Analysis, lang: str = "de", currency: str = "EUR") -> str:
    """Two-sentence plain summary without AI."""
    de = lang == "de"
    k = a.kpi
    parts = [(f"Umsatz {money(k.revenue, currency, lang)} aus {k.orders} Bestellungen "
              f"(Ø {money(k.aov, currency, lang)}).") if de else
             (f"Revenue {money(k.revenue, currency, lang)} from {k.orders} orders "
              f"(avg. {money(k.aov, currency, lang)}).")]
    bits = []
    if a.change_prev.get("revenue") is not None:
        bits.append(f"{a.change_prev['revenue']:+.0f} % " + ("zum Vormonat" if de else "vs. last month"))
    if a.change_ly.get("revenue") is not None:
        bits.append(f"{a.change_ly['revenue']:+.0f} % " + ("zum Vorjahr" if de else "vs. last year"))
    if bits:
        parts.append(("Das sind " if de else "That is ") + (" und " if de else " and ").join(bits) + ".")
    return " ".join(parts)
