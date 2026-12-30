<div align="center">

# 🎯 Wholesale Lead Discovery Engine

**Find, verify and score wholesale retail accounts.**
Search a cached boutique database instantly, run a live discovery pass for new candidates, review a full dossier per store and export everything as CSV or a styled PDF report.

[![Python]#https://img.shields.io/badge/Python_3-3776AB?style=for-the-badge&logo=python&logoColor=white)]#https://www.python.org/)
[![FastAPI]#https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)]#https://fastapi.tiangolo.com/)
[![SQLite]#https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)]#https://www.sqlite.org/)
[![JavaScript]#https://img.shields.io/badge/Vanilla_JS-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)]#https://developer.mozilla.org/docs/Web/JavaScript)
[![License: MIT]#https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge&logo=opensourceinitiative&logoColor=white)]#LICENSE)

[What it does]##-what-it-does) · [Features]##-features) · [Quick start]##-quick-start) · [Your own data]##-using-your-own-data) · [API]##-api) · [Contact]##-connect-with-me)

</div>

---

> 🧪 The repository ships with **3 fictional demo stores** so you can run it immediately. It contains **no real business or personal contact data**. Bring your own dataset #see [Using your own data]##-using-your-own-data)).

## 🧠 What it does

Instead of a hard-coded list of brands, each retailer is evaluated on first-principles fit for a contemporary women's ready-to-wear line:

1. 🏷️ Multi-brand curation #independent / emerging designers)
2. 💵 Price-point sweet spot #about $100-$300, up to $400)
3. 👗 Women's RTW focus #dresses, tailoring, knitwear)
4. 📦 Capacity to carry several brands
5. 📇 A contactable buyer or owner and a verifiable physical presence

## ✨ Features

| | Feature | Details |
|---|---|---|
| ⚡ | **Two search modes** | *Cache*: instant SQLite lookups. *Live Verify*: crawls store sites and scores new candidates |
| 🔎 | **Autocomplete** | Suggestions for neighborhoods, peer brands, categories and price brackets |
| 🕘 | **Search history** | Every query, filter and result count is logged and re-runnable in one click |
| 🔢 | **Result limits** | 5, 10, 20, 50 or all |
| 📋 | **Dossier modal** | Contacts, social links, price range, categories, positioning, fit reasoning and brand-compatibility notes |
| 🧮 | **Honest scoring** | Live leads are scored only from facts confirmed on the page and capped at 75. Missing facts stay blank, never guessed |
| 📤 | **Export** | One-click CSV #CRM-ready) and a PDF dossier built with ReportLab |
| 🆓 | **No paid services needed** | Works with no API keys. Yelp and Google Places keys are optional extras |

---

## 🚀 Quick start

**Requirements:** Python 3.9+

```bash
git clone https://github.com/Shubh2-0/wholesale-lead-discovery-engine.git
cd wholesale-lead-discovery-engine

python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate

pip install -r requirements.txt
python run.py
```

Open **http://localhost:8000**. On first start the SQLite database is created and filled from `data/sample_retailers.json`.

### 🔑 Optional API keys

Copy `.env.example` to `.env` and fill in what you have.

| Variable | Purpose |
|---|---|
| `YELP_API_KEY` | Free. Enables broad searches like "boutiques in SoHo" in Live Verify mode |
| `GOOGLE_PLACES_API_KEY` | Fallback when Yelp has no match #paid beyond Google's free monthly credit) |

Without either key, Live Verify still works for looking up one specific store by name or domain.

---

## 🗂️ Using your own data

Create `data/retailers.json` #git-ignored) with the same fields as `data/sample_retailers.json`. If it exists it takes priority over the sample file. Delete `data/wholesale_leads.db` and restart to re-seed.

Supported fields: `store_name`, `website`, social links, `phone`, `address`, `neighborhood`, `owner_name`, `owner_title`, contact / wholesale / support / press emails, `brands_carried`, `estimated_price_range`, `price_min`, `price_max`, `womens_categories`, `store_positioning`, `aesthetic`, `why_it_fits`, `potential_brand_compatibility`, `fit_score`, `priority_tier`, `multi_brand_capacity`, `source_evidence`, `date_verified`. Missing fields default to empty.

> 🔒 If your dataset contains personal contact details, keep it private and out of version control.

---

## 🔌 API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/search` | `q`, `neighborhood`, `city`, `state`, `price_tier`, `use_cache`, `limit`, `min_score` |
| `GET` | `/api/suggestions` | Autocomplete suggestions |
| `GET` | `/api/history` | Recent searches |
| `GET` | `/api/retailers/{id}` | Full dossier for one retailer |
| `GET` | `/api/export/csv` | CSV export |
| `GET` | `/api/export/pdf` | PDF report |

Interactive docs: **`/docs`** #FastAPI Swagger UI).

## 📁 Project structure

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

## 🌐 Optional: headless browser fallback

Some sites block plain HTTP requests. If you place a compatible headless-browser binary at `bin/obscura/obscura.exe`, the crawler uses it as a fallback fetch method. It is optional and not included in this repository.

## ⚖️ Responsible use

Only collect publicly published business contact information, respect each site's terms and `robots.txt`, and follow anti-spam and privacy laws #CAN-SPAM, GDPR, etc.) when contacting leads.

---

## 📬 Connect with me

<div align="center">

**Shubham Bhati** · Java Engineer

<a href="https://shubhambhati.is-a.dev/"><img src="https://img.shields.io/badge/Portfolio-shubhambhati.is--a.dev-111827?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Portfolio"></a>
<a href="https://www.linkedin.com/in/bhatishubham/"><img src="https://img.shields.io/badge/LinkedIn-bhatishubham-0A66C2?style=for-the-badge&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0yMC40NDcgMjAuNDUyaC0zLjU1NHYtNS41NjljMC0xLjMyOC0uMDI3LTMuMDM3LTEuODUyLTMuMDM3LTEuODUzIDAtMi4xMzYgMS40NDUtMi4xMzYgMi45Mzl2NS42NjdIOS4zNTFWOWgzLjQxNHYxLjU2MWguMDQ2Yy40NzctLjkgMS42MzctMS44NSAzLjM3LTEuODUgMy42MDEgMCA0LjI2NyAyLjM3IDQuMjY3IDUuNDU1djYuMjg2ek01LjMzNyA3LjQzM2EyLjA2MiAyLjA2MiAwIDAxLTIuMDYzLTIuMDY1IDIuMDY0IDIuMDY0IDAgMTEyLjA2MyAyLjA2NXptMS43ODIgMTMuMDE5SDMuNTU1VjloMy41NjR2MTEuNDUyek0yMi4yMjUgMEgxLjc3MUMuNzkyIDAgMCAuNzc0IDAgMS43Mjl2MjAuNTQyQzAgMjMuMjI3Ljc5MiAyNCAxLjc3MSAyNGgyMC40NTFDMjMuMiAyNCAyNCAyMy4yMjcgMjQgMjIuMjcxVjEuNzI5QzI0IC43NzQgMjMuMiAwIDIyLjIyMiAwaC4wMDN6Ii8%2BPC9zdmc%2B" alt="LinkedIn"></a>
<a href="https://wa.me/916232133187"><img src="https://img.shields.io/badge/WhatsApp-%2B91_62321_33187-25D366?style=for-the-badge&logo=whatsapp&logoColor=white" alt="WhatsApp"></a>
<a href="mailto:shubhambhati226@gmail.com"><img src="https://img.shields.io/badge/Email-shubhambhati226@gmail.com-EA4335?style=for-the-badge&logo=gmail&logoColor=white" alt="Email"></a>
<a href="https://github.com/Shubh2-0"><img src="https://img.shields.io/badge/GitHub-Shubh2--0-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub"></a>
<a href="https://dev.to/shubham_bhati"><img src="https://img.shields.io/badge/dev.to-shubham__bhati-0A0A0A?style=for-the-badge&logo=devdotto&logoColor=white" alt="dev.to"></a>

⭐ If this project helped you, consider giving it a star.

</div>

## 📄 License

[MIT]#LICENSE) © Shubham Bhati
