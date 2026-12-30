# Wholesale Lead Discovery Engine

Find, verify and score **wholesale retail accounts** for a fashion showroom or brand. Search a cached database of boutiques instantly, run a live discovery pass for new candidates, review a full dossier for each store, and export the results as CSV or a styled PDF report.

**Stack:** Python 3 · FastAPI · SQLite · httpx + BeautifulSoup · ReportLab · vanilla JS frontend

> The repository ships with **3 fictional demo stores** so you can run it immediately. It contains no real business or personal contact data. Bring your own dataset (see [Using your own data](#using-your-own-data)).

---

## What it does

Instead of a hard-coded list of brands, each retailer is evaluated on first-principles fit for a contemporary women's ready-to-wear line:

1. Multi-brand curation (independent / emerging designers)
2. Price-point sweet spot (about $100-$300, up to $400)
3. Women's RTW focus (dresses, tailoring, knitwear)
4. Capacity to carry several brands
5. A contactable buyer or owner and a verifiable physical presence

### Features

| Feature | Details |
|---|---|
| **Two search modes** | *Cache* mode: instant lookups in SQLite. *Live Verify* mode: crawls store sites and scores new candidates |
| **Autocomplete** | Suggestions for neighborhoods, peer brands, categories and price brackets |
| **Search history** | Every query, filter and result count is logged and can be re-run in one click |
| **Result limits** | 5, 10, 20, 50 or all |
| **Dossier modal** | Full per-store breakdown: contacts, social links, price range, categories, positioning, fit reasoning and brand-compatibility notes |
| **Honest scoring** | Live-discovered leads are scored only from facts actually confirmed on the page and are capped (max 75) below fully vetted accounts. Missing facts stay blank, never guessed |
| **Export** | One-click CSV (CRM-ready) and PDF dossier (ReportLab) |
| **No paid services required** | Works with no API keys. Yelp and Google Places keys are optional extras for broad area searches |

---

## Quick start

**Requirements:** Python 3.9+

```bash
git clone https://github.com/Shubh2-0/wholesale-lead-discovery-engine.git
cd wholesale-lead-discovery-engine

python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate

pip install -r requirements.txt
python run.py
```

Open **http://localhost:8000**.

On first start the SQLite database is created and filled from `data/sample_retailers.json`.

### Optional: API keys

Copy `.env.example` to `.env` and fill in what you have.

| Variable | Purpose |
|---|---|
| `YELP_API_KEY` | Free. Enables broad searches like "boutiques in SoHo" in Live Verify mode |
| `GOOGLE_PLACES_API_KEY` | Fallback when Yelp has no match (paid beyond Google's free monthly credit) |

Without either key, Live Verify still works for looking up one specific store by name or domain.

---

## Using your own data

Create `data/retailers.json` (git-ignored) with the same fields as `data/sample_retailers.json`. If it exists it takes priority over the sample file. Delete `data/wholesale_leads.db` and restart to re-seed.

Each record supports: `store_name`, `website`, social links, `phone`, `address`, `neighborhood`, `owner_name`, `owner_title`, contact / wholesale / support / press emails, `brands_carried`, `estimated_price_range`, `price_min`, `price_max`, `womens_categories`, `store_positioning`, `aesthetic`, `why_it_fits`, `potential_brand_compatibility`, `fit_score`, `priority_tier`, `multi_brand_capacity`, `source_evidence`, `date_verified`. Missing fields default to empty.

> If your dataset contains personal contact details, keep it private and out of version control.

---

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/search` | `q`, `neighborhood`, `city`, `state`, `price_tier`, `use_cache`, `limit`, `min_score` |
| GET | `/api/suggestions` | Autocomplete suggestions |
| GET | `/api/history` | Recent searches |
| GET | `/api/retailers/{id}` | Full dossier for one retailer |
| GET | `/api/export/csv` | CSV export |
| GET | `/api/export/pdf` | PDF report |

Interactive docs are available at `/docs` (FastAPI).

## Project structure

```
wholesale-lead-discovery-engine/
├── backend/
│   ├── main.py              # FastAPI app and routes
│   ├── database.py          # SQLite schema, seeding, search
│   ├── discovery_engine.py  # Live crawling and discovery
│   ├── qualification.py     # Fit scoring for live leads
│   ├── export_service.py    # CSV and PDF generation
│   └── config.py            # Environment / key handling
├── frontend/                # index.html, app.js, styles.css
├── data/sample_retailers.json
├── run.py                   # Launcher
└── requirements.txt
```

## Optional: headless browser fallback

Some sites block plain HTTP requests. If you place a compatible headless-browser binary at `bin/obscura/obscura.exe`, the crawler will use it as a fallback fetch method. It is entirely optional and not included in this repository.

## Responsible use

Only collect publicly published business contact information, respect each site's terms and `robots.txt`, and follow anti-spam and privacy laws (CAN-SPAM, GDPR, etc.) when contacting leads.

## License

[MIT](LICENSE) © Shubham Bhati
