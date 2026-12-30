# dataFast

**Your data analyst, every month on the 5th.**
dataFast imports a small business's sales data, analyses the last month, builds a dashboard and a PDF report,
writes clear recommendations (season, market and current news included) and emails it to the owner.

## What it does

| Step | What happens |
|---|---|
| 1. Import | CSV / Excel, Google Sheet link, Shopify, WooCommerce, Stripe, SQL database (PostgreSQL, MySQL, SQLite), POS exports (SumUp, ready2order, Square) |
| 2. Clean | Finds the date, revenue, product, channel and customer columns by itself (German + English names, German number format) |
| 3. Analyse | Revenue, orders, avg. order value, new/returning customers, vs. last month and vs. the same month last year; top and falling products; channels; weekdays; unusual days; forecast with a range |
| 4. Context | Next month's shopping dates and holidays for AT, DE, CH, UK, US, FR, season notes per business type, current headlines |
| 5. Recommend | Rules on the numbers (always) + AI layer (optional) that only receives monthly totals, never customer rows |
| 6. Deliver | Dashboard in the app, PDF report, email with the PDF on the 5th of each month (GitHub Actions) |

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
pytest -q
```

## Monthly emails (the 5th)

1. Copy `clients.example.toml`, fill in your clients, paste the whole text into the GitHub secret `CLIENTS_TOML`.
2. Add the secrets `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, and optionally
   `ANTHROPIC_API_KEY` and `SHOPIFY_TOKEN` (repo > Settings > Secrets and variables > Actions).
3. Test: Actions > *dataFast monthly reports* > Run workflow (dry run on). The PDFs appear under *Artifacts*.
4. From then on it runs by itself on the 5th at 06:00 UTC.

Local test without sending: `python -m datafast.run_monthly --config clients.toml --dry-run`

## Project layout

```
app.py                     Streamlit app (upload, dashboard, PDF, test email, schedule block)
datafast/loaders.py        CSV/Excel/URL/Shopify -> one standard table
datafast/analysis.py       KPIs, comparisons, products, channels, unusual days, forecast
datafast/context.py        calendar per market, season notes, news headlines
datafast/recommend.py      rule recommendations + AI layer
datafast/report.py         charts, PDF, email text
datafast/mailer.py         SMTP sending
datafast/pipeline.py       one call for the whole month
datafast/run_monthly.py    the job that runs on the 5th
sample_data/               invented demo shop (make_demo.py)
```

## Privacy

| Measure | How |
|---|---|
| Data minimisation | Only 8 columns are kept; addresses, phones etc. are dropped on load |
| Pseudonymisation | Customer names/emails become `K-xxxxxxxxxx` codes (SHA-256 + `DATAFAST_SALT`) on load |
| No storage | Data lives in session memory only; "Delete my data now" clears it |
| Read-only access | Shopify `read_orders`, WooCommerce Read key, Stripe restricted key, read-only DB user; SQL is SELECT-only |
| AI | Receives monthly totals only |
| Contracts | `docs/AVV_Vorlage_DE.md` (data processing agreement) and `docs/Datenschutzerklaerung_DE.md` (privacy policy draft) |

© Abdelhamid Moltazim
