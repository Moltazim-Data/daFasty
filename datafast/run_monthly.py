"""Monthly job: for every client in clients.toml, load data, build the report, email it.

    python -m datafast.run_monthly --config clients.toml            # last full month, send emails
    python -m datafast.run_monthly --config clients.toml --dry-run  # only write PDFs to ./out
    python -m datafast.run_monthly --month 2026-11

Runs on the 5th of each month via .github/workflows/monthly.yml.
Secrets (Shopify tokens, SMTP, ANTHROPIC_API_KEY) come from environment variables, never from the file.
"""
from __future__ import annotations

import argparse
import os
import sys
import tomllib
from pathlib import Path

import pandas as pd

from .loaders import last_full_month, load_source
from .mailer import send_report
from .pipeline import run


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="clients.toml")
    p.add_argument("--month", help="YYYY-MM (default: last full month)")
    p.add_argument("--dry-run", action="store_true", help="write PDFs to ./out, send nothing")
    p.add_argument("--only", help="run one client by name")
    args = p.parse_args(argv)

    cfg = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))
    month = pd.Period(args.month, freq="M") if args.month else last_full_month()
    out = Path("out")
    out.mkdir(exist_ok=True)
    failures = 0
    for c in cfg.get("client", []):
        if args.only and c["name"] != args.only:
            continue
        if not c.get("active", True):
            continue
        try:
            data = load_source(c["source"])
            rep = run(data, c, month, use_ai=c.get("ai", True), use_news=c.get("news", True))
            (out / f"{c['name'].replace(' ', '_')}_{rep.filename}").write_bytes(rep.pdf)
            if args.dry_run:
                print(f"[dry-run] {c['name']}: {month} -> PDF written, AI={rep.used_ai}")
            else:
                send_report(c["email"], rep.subject, rep.plain, rep.html, rep.pdf, rep.filename)
                print(f"[sent] {c['name']} -> {c['email']} ({month})")
        except Exception as e:  # keep going for other clients
            failures += 1
            print(f"[error] {c.get('name')}: {e}", file=sys.stderr)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(f"dataFast {month}: {failures} failed\n")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
