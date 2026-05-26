# Breathe ESG — Emissions Data Ingestion Platform

A Django REST + React prototype that ingests emissions data from three enterprise sources, normalizes it to CO₂e, and surfaces an analyst review dashboard.

## Live Demo

🌐 **Deployed URL:** https://breatheesg-r44w.onrender.com

**Demo credentials:**
- Username: `analyst` | Password: `breathe2024`
- Django Admin: `/admin/` | Username: `admin` | Password: `breatheadmin`

---

## What This Does

| Source | Format | Scope | Method |
|---|---|---|---|
| SAP Fuel | Semicolon-delimited flat file (MB51 export) | Scope 1 | File upload |
| Utility Electricity | Monthly bill summary CSV | Scope 2 | File upload |
| Corporate Travel | Concur expense CSV | Scope 3 | File upload |

After upload, each row is parsed, normalized to kg CO₂e, and queued for analyst review. Analysts can approve, flag, or lock records before they go to auditors.

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Node 18+
- PostgreSQL (optional — SQLite works for local dev)

### Backend
```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py create_demo   # Creates analyst user + loads sample data
python manage.py runserver
```

### Frontend
```bash
cd frontend
npm install
npm run dev    # Starts on http://localhost:5173, proxies /api to :8000
```

Visit `http://localhost:5173` and log in with `analyst / breathe2024`.

---

## Sample Data

Upload these files from `sample_data/` to see the system in action:

| File | Source | Rows | Notes |
|---|---|---|---|
| `sample_sap_fuel_mb51.csv` | SAP (MB51) | 30 | EU decimal format, 2 plants, movement types 201/261 |
| `sample_utility_bills.csv` | Utility | 12 | 3 meters, billing periods misaligned to calendar months, 1 estimated read |
| `sample_travel_concur.csv` | Concur | 20 | Long/short haul flights, hotels in 5 countries, car/rail |

---

## Architecture

```
backend/
├── breatheesg/      Django project settings, URLs
├── core/            Organization, CustomUser, DataSource models
├── emissions/       RawRecord, EmissionRecord, AuditEvent models
├── ingestion/       Parsers for SAP, utility, travel + emission factors
└── api/             DRF serializers, views, URLs

frontend/
└── src/
    ├── pages/       Dashboard, Upload, Review, IngestionLog, AuditLog
    ├── components/  Layout, StatusBadge
    └── api/         Fetch-based API client
```

---

## Key Documents

- **[MODEL.md](MODEL.md)** — Data model design and rationale
- **[DECISIONS.md](DECISIONS.md)** — Every design decision explained
- **[TRADEOFFS.md](TRADEOFFS.md)** — Three deliberate omissions
- **[SOURCES.md](SOURCES.md)** — Research basis for each data source

---

## Emission Factors Used

| Source | Factor | Reference |
|---|---|---|
| Diesel | 2.68443 kg CO₂e/L | DEFRA 2024 |
| Petrol | 2.30942 kg CO₂e/L | DEFRA 2024 |
| LPG | 1.55535 kg CO₂e/L | DEFRA 2024 |
| Natural Gas | 2.02249 kg CO₂e/m³ | DEFRA 2024 |
| Electricity (US avg) | 0.3894 kg CO₂e/kWh | eGRID 2023 |
| Flight (long-haul economy, with RF) | 0.20011 kg CO₂e/passenger-km | DEFRA 2024 |
| Flight (long-haul business, with RF) | 0.58028 kg CO₂e/passenger-km | DEFRA 2024 |
| Hotel (US avg) | 16.2 kg CO₂e/room-night | Cornell CHSB 2023 |

---

## Deployment (Render)

1. Push to GitHub
2. Connect repo to Render
3. Render uses `render.yaml` — creates web service + PostgreSQL automatically
4. Set `SECRET_KEY` environment variable if not auto-generated
5. Build runs `build.sh` which: installs deps → builds React → collectstatic → migrate → create_demo

First deploy takes ~5 minutes. Subsequent deploys take ~2 minutes.
