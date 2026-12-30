"""Charts (matplotlib), the PDF report (reportlab) and the email text."""
from __future__ import annotations

import io
import os
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer,  # noqa: E402
                                Table, TableStyle)

from .analysis import Analysis  # noqa: E402
from .i18n import money, month_name, pct, t  # noqa: E402

INK = "#1B2430"
MUTED = "#6B7480"
PRIMARY = "#0F766E"      # teal: this year / main series
PRIMARY_LIGHT = "#99D5CF"
ACCENT = "#D97706"       # amber: highlight the report month
GRID = "#E5E7EB"
GOOD, BAD = "#15803D", "#B91C1C"
PRI_COLOR = {"high": BAD, "medium": ACCENT, "low": PRIMARY}

_FONT, _BOLD = "Helvetica", "Helvetica-Bold"
for reg, bold in [("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]:
    if os.path.exists(reg) and os.path.exists(bold):
        pdfmetrics.registerFont(TTFont("DF", reg))
        pdfmetrics.registerFont(TTFont("DF-Bold", bold))
        _FONT, _BOLD = "DF", "DF-Bold"

plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "axes.axisbelow": True})


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def _short(v):
    return f"{v / 1000:.0f}k" if abs(v) >= 1000 else f"{v:.0f}"


def chart_trend(a: Analysis, lang="de") -> bytes:
    m = a.monthly["revenue"].iloc[-24:]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    x = range(len(m))
    cols = [ACCENT if p == a.month else PRIMARY for p in m.index]
    ax.bar(x, m.values, color=cols, width=0.7, label=t(lang, "this_year"))
    full = a.monthly["revenue"]
    ly = [full.get(p - 12) for p in m.index]
    if any(v is not None for v in ly):
        ax.plot(x, [v if v is not None else float("nan") for v in ly], color=MUTED, lw=1.4,
                ls="--", marker="o", ms=2.5, label=t(lang, "last_year"))
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"{t(lang, 'months')[p.month - 1][:3]}\n{str(p.year)[2:]}" if p.month in (1, 7) or i == 0
                        else t(lang, "months")[p.month - 1][:1] for i, p in enumerate(m.index)], fontsize=7)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _short(v)))
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, loc="upper left", fontsize=7, ncol=2)
    return _png(fig)


def chart_bars(labels, values, title_fmt=None, highlight_first=True, figsize=(3.5, 2.4), pct_axis=False) -> bytes:
    fig, ax = plt.subplots(figsize=figsize)
    labels = [str(lb)[:26] + ("…" if len(str(lb)) > 26 else "") for lb in labels][::-1]
    values = list(values)[::-1]
    cols = [PRIMARY_LIGHT] * len(values)
    if highlight_first and cols:
        cols[-1] = PRIMARY
    ax.barh(labels, values, color=cols, height=0.65)
    for i, v in enumerate(values):
        ax.text(v, i, f" {v:.0f} %" if pct_axis else f" {_short(v)}", va="center", fontsize=7, color=INK)
    ax.grid(axis="y", visible=False)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=7.5)
    ax.set_xlim(0, max(values) * 1.25 if values else 1)
    return _png(fig)


def chart_weekdays(a: Analysis, lang="de") -> bytes:
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    v = a.weekdays.values
    best = v.argmax()
    ax.bar(t(lang, "weekday_names"), v, color=[PRIMARY if i == best else PRIMARY_LIGHT for i in range(7)], width=0.65)
    for i, val in enumerate(v):
        ax.text(i, val, f"{val:.0f}%", ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(visible=False)
    return _png(fig)


def charts(a: Analysis, lang="de") -> dict:
    out = {"trend": chart_trend(a, lang)}
    if a.top_products is not None and len(a.top_products):
        tp = a.top_products.head(6)
        out["products"] = chart_bars(tp["product"], tp["revenue"])
    if a.channels is not None and len(a.channels) > 1:
        ch = a.channels.head(6)
        out["channels"] = chart_bars(ch["channel"], ch["share"], pct_axis=True)
    if a.weekdays is not None and a.weekdays.sum():
        out["weekdays"] = chart_weekdays(a, lang)
    return out


# ---------------------------------------------------------------- PDF

def _styles():
    base = dict(fontName=_FONT, textColor=colors.HexColor(INK), alignment=TA_LEFT)
    return {
        "h1": ParagraphStyle("h1", fontName=_BOLD, fontSize=20, leading=24, textColor=colors.HexColor(INK)),
        "sub": ParagraphStyle("sub", fontSize=9.5, leading=13, textColor=colors.HexColor(MUTED), fontName=_FONT),
        "h2": ParagraphStyle("h2", fontName=_BOLD, fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=5,
                             textColor=colors.HexColor(INK)),
        "body": ParagraphStyle("body", fontSize=9.5, leading=13.5, **base),
        "small": ParagraphStyle("small", fontSize=8, leading=10.5, **{**base, "textColor": colors.HexColor(MUTED)}),
        "kpi_v": ParagraphStyle("kv", fontName=_BOLD, fontSize=15, leading=18, textColor=colors.HexColor(INK)),
        "kpi_l": ParagraphStyle("kl", fontSize=8, leading=10, fontName=_FONT, textColor=colors.HexColor(MUTED)),
        "rec_t": ParagraphStyle("rt", fontName=_BOLD, fontSize=10, leading=13, textColor=colors.HexColor(INK)),
    }


def _delta(v, good_up=True):
    if v is None:
        return f'<font color="{MUTED}">–</font>'
    good = (v >= 0) == good_up
    return f'<font color="{GOOD if good else BAD}">{pct(v)}</font>'


def _esc(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_pdf(a: Analysis, recs: list[dict], ctx: dict, business: dict, summary: str,
              headlines: list[dict] | None = None, lang: str = "de") -> bytes:
    cur = business.get("currency", "EUR")
    S = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=16 * mm,
                            title=f"dataFast {t(lang, 'report_title')} {a.month}", author="dataFast")
    W = A4[0] - 32 * mm
    ch = charts(a, lang)
    story = []

    # Header band
    head = Table([[Paragraph('<font color="#0F766E">data</font>Fast', S["h1"]),
                   Paragraph(f"{t(lang, 'report_title')}<br/><b>{_esc(business.get('name', ''))}</b><br/>"
                             f"{month_name(lang, a.month)}", ParagraphStyle("r", parent=S["sub"], alignment=2))]],
                 colWidths=[W * 0.5, W * 0.5])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("LINEBELOW", (0, 0), (-1, 0), 1.2, colors.HexColor(PRIMARY)),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [head, Spacer(1, 8)]

    # Summary
    story += [Paragraph(t(lang, "summary"), S["h2"]), Paragraph(_esc(summary), S["body"])]

    # KPI cards
    k = a.kpi
    cards = [
        (t(lang, "revenue"), money(k.revenue, cur, lang), a.change_prev.get("revenue"), a.change_ly.get("revenue")),
        (t(lang, "orders"), f"{k.orders:,}".replace(",", "."), a.change_prev.get("orders"), a.change_ly.get("orders")),
        (t(lang, "aov"), money(k.aov, cur, lang), a.change_prev.get("aov"), a.change_ly.get("aov")),
    ]
    if a.has_customers:
        cards.append((t(lang, "new_customers"), f"{k.new_customers:,}".replace(",", "."),
                      a.change_prev.get("new_customers"), a.change_ly.get("new_customers")))
    else:
        cards.append((t(lang, "units"), f"{k.units:,.0f}".replace(",", "."), a.change_prev.get("units"),
                      a.change_ly.get("units")))
    cells = []
    for label, val, dp, dl in cards:
        cells.append([Paragraph(label, S["kpi_l"]), Paragraph(val, S["kpi_v"]),
                      Paragraph(f"{_delta(dp)} {t(lang, 'vs_prev_s')}<br/>{_delta(dl)} {t(lang, 'vs_ly_s')}", S["small"])])
    kt = Table([[Table([[x] for x in c], colWidths=[W / 4 - 8]) for c in cells]], colWidths=[W / 4] * 4)
    kt.setStyle(TableStyle([("BOX", (i, 0), (i, 0), 0.6, colors.HexColor(GRID)) for i in range(4)] +
                           [("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFA")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [Paragraph(t(lang, "kpis"), S["h2"]), kt]
    if a.has_customers and k.returning_share is not None:
        story.append(Paragraph(f"{t(lang, 'customers')}: {k.customers} · {t(lang, 'returning_share')}: "
                               f"{k.returning_share:.0f} %", S["small"]))

    # Trend
    story += [Paragraph(t(lang, "trend"), S["h2"]), Image(io.BytesIO(ch["trend"]), width=W, height=W * 2.6 / 7.2)]

    # Two small charts side by side
    pairs = [(t(lang, "top_products"), ch.get("products")), (t(lang, "channels"), ch.get("channels")),
             (t(lang, "weekdays"), ch.get("weekdays"))]
    pairs = [p for p in pairs if p[1]]
    for i in range(0, len(pairs), 2):
        row = pairs[i:i + 2]
        tbl = Table([[Paragraph(r[0], S["h2"]) for r in row],
                     [Image(io.BytesIO(r[1]), width=W / 2 - 6, height=(W / 2 - 6) * 2.4 / 3.5) for r in row]],
                    colWidths=[W / 2] * len(row))
        tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        story.append(KeepTogether(tbl))

    # Recommendations
    story.append(Paragraph(t(lang, "recommendations"), S["h2"]))
    for i, r in enumerate(recs, 1):
        col = PRI_COLOR[r["priority"]]
        links = r.get("links") or []
        src = ""
        if links:
            src = "<br/>" + " · ".join(f'<link href="{_esc(lk["link"])}" color="{PRIMARY}">{_esc(lk["source"] or "Quelle")}</link>'
                                       for lk in links)
        body = [Paragraph(f'<font color="{col}">●</font> {i}. {_esc(r["title"])} '
                          f'<font size="7.5" color="{MUTED}">({t(lang, r["priority"])})</font>', S["rec_t"]),
                Paragraph(f'<b>{t(lang, "why")}:</b> {_esc(r["why"])}', S["body"]),
                Paragraph(f'<b>{t(lang, "action")}:</b> {_esc(r["action"])}{src}', S["body"])]
        box = Table([[body]], colWidths=[W])
        box.setStyle(TableStyle([("LINEBEFORE", (0, 0), (0, 0), 2.5, colors.HexColor(col)),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 4),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [KeepTogether(box), Spacer(1, 4)]

    # Next month
    rows = [[Paragraph(f"<b>{month_name(lang, ctx['month'])}</b>", S["body"]),
             Paragraph(f"{_esc(ctx['season_note'])} · {ctx['workdays']} "
                       f"{'Werktage' if lang == 'de' else 'working days'}", S["body"])]]
    for e in ctx["events"] + ctx.get("prepare_for", []):
        rows.append([Paragraph(e["date"].strftime("%d.%m.%Y" if lang == "de" else "%d %b %Y"), S["body"]),
                     Paragraph(_esc(e["name"]), S["body"])])
    if a.forecast_next is not None:
        rows.append([Paragraph(f"<b>{t(lang, 'forecast')}</b>", S["body"]),
                     Paragraph(f"{money(a.forecast_next, cur, lang)} ({money(a.forecast_low, cur, lang)} – "
                               f"{money(a.forecast_high, cur, lang)})", S["body"])])
    ut = Table(rows, colWidths=[W * 0.25, W * 0.75])
    ut.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(GRID)),
                            ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [KeepTogether([Paragraph(t(lang, "upcoming"), S["h2"]), ut])]

    # Headlines used
    used = {h["link"] for r in recs for h in (r.get("links") or [])}
    shown = [h for h in (headlines or []) if h["link"] in used]
    if shown:
        story.append(Paragraph(t(lang, "news"), S["h2"]))
        for h in shown:
            story.append(Paragraph(f'<link href="{_esc(h["link"])}" color="{PRIMARY}">{_esc(h["title"])}</link> '
                                   f'<font color="{MUTED}">– {_esc(h["source"])}, {_esc(h["date"])}</font>', S["small"]))

    story += [Spacer(1, 10), Paragraph(f"{t(lang, 'created')} {date.today().strftime('%d.%m.%Y')} · "
                                       f"{t(lang, 'disclaimer')}", S["small"])]

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont(_FONT, 7.5)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(16 * mm, 9 * mm, f"dataFast · {business.get('name', '')} · {a.month}")
        canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, str(d.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def email_text(a: Analysis, recs: list[dict], business: dict, summary: str, lang: str = "de") -> tuple[str, str, str]:
    """(subject, plain text, html)"""
    mn = month_name(lang, a.month)
    subject = t(lang, "email_subject").format(month=mn, name=business.get("name", ""))
    top = recs[:3]
    plain = (t(lang, "email_intro").format(month=mn) + "\n\n" + summary + "\n\n" +
             f"{t(lang, 'recommendations')}:\n" +
             "\n".join(f"{i}. {r['title']} – {r['action']}" for i, r in enumerate(top, 1)) +
             "\n\n" + t(lang, "email_outro"))
    li = "".join(f'<li style="margin-bottom:8px"><b>{_esc(r["title"])}</b><br>{_esc(r["action"])}</li>' for r in top)
    html = f"""<div style="font-family:Arial,sans-serif;color:{INK};max-width:560px">
<h2 style="margin:0 0 4px"><span style="color:{PRIMARY}">data</span>Fast</h2>
<p style="color:{MUTED};margin:0 0 16px">{_esc(t(lang, 'report_title'))} · {_esc(mn)} · {_esc(business.get('name', ''))}</p>
<p>{_esc(summary)}</p>
<h3 style="margin-top:18px">{_esc(t(lang, 'recommendations'))}</h3><ol>{li}</ol>
<p style="color:{MUTED}">{_esc(t(lang, 'email_outro')).replace(chr(10), '<br>')}</p></div>"""
    return subject, plain, html
