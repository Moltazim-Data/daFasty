"""One call does the whole month: data -> analysis -> context -> recommendations -> PDF + email text."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .analysis import Analysis, analyse
from .context import news_headlines, upcoming
from .recommend import ai_recommendations, build_summary, rule_recommendations
from .report import build_pdf, email_text


@dataclass
class MonthlyReport:
    analysis: Analysis
    recommendations: list
    context: dict
    headlines: list
    summary: str
    pdf: bytes
    subject: str
    plain: str
    html: str
    used_ai: bool

    @property
    def filename(self) -> str:
        return f"dataFast_{self.analysis.month}.pdf"


def run(data: pd.DataFrame, business: dict, month: pd.Period | None = None,
        use_ai: bool = True, use_news: bool = True, ai_client=None) -> MonthlyReport:
    lang = business.get("language", "de")
    cur = business.get("currency", "EUR")
    a = analyse(data, month)
    ctx = upcoming(a.month, business.get("market", "AT"), business.get("business_type", "ecommerce"), lang)
    heads = news_headlines(business.get("market", "AT"), business.get("news_topic", ""), lang) if (use_ai and use_news) else []

    rules = rule_recommendations(a, ctx, lang, cur)
    ai = ai_recommendations(a, ctx, heads, business, lang, client=ai_client) if use_ai else None
    if ai:
        recs = ai["recommendations"]
        # keep the strongest data rules the AI did not cover (max 8 total)
        titles = " ".join(r["title"].lower() for r in recs)
        recs += [r for r in rules if r["priority"] == "high" and r["title"].lower() not in titles][: max(0, 8 - len(recs))]
        summary = ai["summary"] or build_summary(a, lang, cur)
    else:
        recs, summary = rules, build_summary(a, lang, cur)

    pdf = build_pdf(a, recs, ctx, business, summary, heads, lang)
    subject, plain, html = email_text(a, recs, business, summary, lang)
    return MonthlyReport(a, recs, ctx, heads, summary, pdf, subject, plain, html, used_ai=bool(ai))
