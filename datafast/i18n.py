"""Labels in German and English. Use t(lang, key)."""

TEXT = {
    "de": {
        "report_title": "Monatsbericht",
        "for_month": "Berichtsmonat",
        "created": "Erstellt am",
        "kpis": "Kennzahlen",
        "revenue": "Umsatz",
        "orders": "Bestellungen",
        "aov": "Ø Bestellwert",
        "customers": "Kund:innen",
        "new_customers": "Neue Kund:innen",
        "returning_share": "Anteil Stammkund:innen",
        "units": "Verkaufte Stück",
        "vs_prev": "vs. Vormonat",
        "vs_ly": "vs. Vorjahresmonat",
        "vs_prev_s": "Vormonat",
        "vs_ly_s": "Vorjahr",
        "trend": "Umsatz der letzten 24 Monate",
        "this_year": "Umsatz",
        "last_year": "Vorjahr",
        "top_products": "Top-Produkte nach Umsatz",
        "channels": "Umsatz nach Kanal",
        "weekdays": "Umsatz nach Wochentag",
        "recommendations": "Empfehlungen",
        "why": "Warum",
        "action": "Was tun",
        "upcoming": "Nächster Monat: Termine & Saison",
        "forecast": "Prognose nächster Monat",
        "news": "Aktuelle Lage (Quellen)",
        "summary": "Zusammenfassung",
        "disclaimer": "Automatisch erstellt von dataFast. Empfehlungen basieren auf Ihren Daten und öffentlichen Quellen. Bitte vor wichtigen Entscheidungen prüfen.",
        "high": "Hoch", "medium": "Mittel", "low": "Niedrig",
        "weekday_names": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
        "no_data": "keine Daten",
        "email_subject": "dataFast Monatsbericht {month} – {name}",
        "email_intro": "Hallo,\n\nhier ist Ihr dataFast Monatsbericht für {month}.",
        "email_outro": "Den vollständigen Bericht finden Sie im PDF-Anhang.\n\nIhr dataFast Team",
        "months": ["Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli",
                   "August", "September", "Oktober", "November", "Dezember"],
    },
    "en": {
        "report_title": "Monthly report",
        "for_month": "Report month",
        "created": "Created on",
        "kpis": "Key figures",
        "revenue": "Revenue",
        "orders": "Orders",
        "aov": "Avg. order value",
        "customers": "Customers",
        "new_customers": "New customers",
        "returning_share": "Returning customer share",
        "units": "Units sold",
        "vs_prev": "vs. previous month",
        "vs_ly": "vs. same month last year",
        "vs_prev_s": "prev. month",
        "vs_ly_s": "last year",
        "trend": "Revenue, last 24 months",
        "this_year": "Revenue",
        "last_year": "Last year",
        "top_products": "Top products by revenue",
        "channels": "Revenue by channel",
        "weekdays": "Revenue by weekday",
        "recommendations": "Recommendations",
        "why": "Why",
        "action": "What to do",
        "upcoming": "Next month: dates & season",
        "forecast": "Forecast next month",
        "news": "Current situation (sources)",
        "summary": "Summary",
        "disclaimer": "Created automatically by dataFast. Recommendations are based on your data and public sources. Please check them before important decisions.",
        "high": "High", "medium": "Medium", "low": "Low",
        "weekday_names": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "no_data": "no data",
        "email_subject": "dataFast monthly report {month} – {name}",
        "email_intro": "Hello,\n\nhere is your dataFast monthly report for {month}.",
        "email_outro": "The full report is in the attached PDF.\n\nYour dataFast team",
        "months": ["January", "February", "March", "April", "May", "June", "July",
                   "August", "September", "October", "November", "December"],
    },
}


def t(lang: str, key: str):
    lang = lang if lang in TEXT else "en"
    return TEXT[lang].get(key, TEXT["en"].get(key, key))


def month_name(lang: str, period) -> str:
    return f"{t(lang, 'months')[period.month - 1]} {period.year}"


def money(value: float, currency: str = "EUR", lang: str = "de") -> str:
    sym = {"EUR": "€", "USD": "$", "GBP": "£", "CHF": "CHF "}.get(currency, currency + " ")
    if value is None:
        return "–"
    s = f"{value:,.0f}"
    if lang == "de":
        s = s.replace(",", ".")
    return f"{sym}{s}" if sym in ("$", "£") else (f"{s} {sym.strip()}" if lang == "de" else f"{sym}{s}")


def pct(value) -> str:
    if value is None:
        return "–"
    return f"{value:+.1f} %"
