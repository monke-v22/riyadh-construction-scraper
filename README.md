# Riyadh Construction Companies — Google Maps Scraper

Extracts construction company data from Google Maps in Riyadh, Saudi Arabia. Supports both **Selenium browser automation** and **Google Places API** backends.

---

## Quick Start

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m src.scraper         # Selenium (requires Chrome)
```

---

## Scrapers

### Selenium (default) — `src/scraper.py`

Browser automation via Chrome/Chromium.

```bash
python -m src.scraper
```

Configure via `src/config.py`:

| Setting | Default | Description |
|---|---|---|
| `HEADLESS_MODE` | `True` | Run browser in background |
| `TARGET_RESULTS_PER_QUERY` | `100` | Min results to load per search |
| `SEARCH_QUERIES` | 4 queries | English + Arabic search terms |

### Google Places API — `src/places_api_scraper.py`

Uses the official Places API. Requires an API key.

```bash
export GOOGLE_PLACES_API_KEY='your-key'
python -m src.places_api_scraper
```

Create a `.env` file (see `.env.example`) for convenience.

---

## Dashboard

```bash
streamlit run dashboard.py
```

Opens at `http://localhost:8501`. Filter, search, and download scraped data.

---

## Output

Results saved to `data/riyadh_construction_companies.csv` (UTF-8 BOM encoding).

**Columns:** `company_name`, `phone`, `website`, `address`, `rating`, `reviews`, `latitude`, `longitude`, `business_status`, `opening_hours`, `types`, `url`, `place_id`, `extracted_at`

---

## Analysis

```bash
python -m src.analyze_results
```

Prints summary statistics and exports filtered CSVs.

---

## Project Structure

```
├── src/
│   ├── config.py                # Shared configuration
│   ├── scraper.py               # Selenium-based scraper
│   ├── places_api_scraper.py    # Places API scraper (needs API key)
│   └── analyze_results.py       # Results analysis tool
├── data/                        # Scraped CSV output
├── logs/                        # Log files
├── dashboard.py                 # Streamlit web dashboard
├── requirements.txt             # Python dependencies
└── .env.example                 # API key template
```
