"""Make a realistic fake online-shop order file (Jan 2025 - Dec 2026) for demos and tests.
All names and numbers are invented.  python sample_data/make_demo.py
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
PRODUCTS = [  # name, category, price, popularity
    ("Bio-Olivenöl 500 ml", "Feinkost", 14.9, 1.0), ("Gewürzset Orient", "Feinkost", 24.0, 0.7),
    ("Kaffeebohnen Wien 1 kg", "Kaffee", 21.5, 0.9), ("Espresso-Kanne", "Zubehör", 34.0, 0.35),
    ("Geschenkbox Genuss", "Geschenke", 49.0, 0.4), ("Honig Waldblüte", "Feinkost", 9.9, 0.8),
    ("Teeset Winter", "Tee", 19.9, 0.5), ("Keramiktasse", "Zubehör", 12.0, 0.6),
    ("Schokolade Edition", "Süßes", 6.5, 0.9), ("Adventkalender Genuss", "Geschenke", 39.0, 0.0),
]
CHANNELS = ["Online Store", "Instagram", "Google", "Newsletter"]
SEASON = {1: 0.75, 2: 0.7, 3: 0.85, 4: 0.95, 5: 1.0, 6: 0.9, 7: 0.8, 8: 0.75, 9: 0.95, 10: 1.05, 11: 1.6, 12: 1.9}

rows, customers, oid = [], [], 1000
day = date(2025, 1, 1)
while day <= date(2026, 12, 31):
    growth = 1 + 0.012 * ((day.year - 2025) * 12 + day.month - 1)   # slow growth
    base = 9 * SEASON[day.month] * growth * (1.25 if day.weekday() in (5, 6) else 1.0)
    if day.month == 11 and 27 <= day.day <= 30:
        base *= 2.5                                                  # Black Friday weekend
    if day == date(2026, 6, 12):
        base *= 0.05                                                 # shop offline (unusual day)
    if day.year == 2026 and day.month == 8:
        base *= 0.8                                                  # weak August 2026
    for _ in range(rng.poisson(base)):
        oid += 1
        if customers and rng.random() < 0.32:
            cust = customers[rng.integers(len(customers))]
        else:
            cust = f"kunde{len(customers) + 1:05d}@example.com"
            customers.append(cust)
        ch = rng.choice(CHANNELS, p=[0.45, 0.25, 0.2, 0.1] if day.year == 2025 else [0.42, 0.33, 0.15, 0.10])
        for _ in range(1 + rng.poisson(0.6)):
            w = np.array([p[3] if not (p[0].startswith("Advent") and day.month in (10, 11, 12)) else 1.2
                          for p in PRODUCTS])
            if day.month in (11, 12):
                w[4] *= 3  # gift box at Christmas
            prod = PRODUCTS[rng.choice(len(PRODUCTS), p=w / w.sum())]
            q = 1 + rng.poisson(0.3)
            rows.append({"Datum": day.strftime("%d.%m.%Y"), "Bestellnummer": f"#{oid}", "Artikel": prod[0],
                         "Kategorie": prod[1], "Menge": q,
                         "Umsatz": f"{prod[2] * q:.2f}".replace(".", ","), "Kanal": ch, "Kunde": cust})
    day += timedelta(days=1)

out = Path(__file__).with_name("demo_shop_orders.csv")
pd.DataFrame(rows).to_csv(out, sep=";", index=False)
print(f"{len(rows)} rows -> {out}")
