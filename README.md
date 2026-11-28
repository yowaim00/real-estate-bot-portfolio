# Real Estate MIS Automation Bot

![Type](https://img.shields.io/badge/Classification-Production%20Automation%20(BivocalBirds)-10b981?style=flat-square)
![Python](https://img.shields.io/badge/Python-Playwright%20%2B%20Pandas%20%2B%20OpenPyXL-0ea5e9?style=flat-square)
![Distribution](https://img.shields.io/badge/Delivery-HTML%20Dashboards%20%2B%20WhatsApp%20Web-6366f1?style=flat-square)

A production Python automation pipeline built during Sales Operations & Automation work at BivocalBirds to eliminate manual CRM extraction, build Excel MIS reports & HTML/CSS executive dashboard screenshots, optionally summarize KPIs with Gemini, and broadcast updates via WhatsApp Web (~3 hours/day saved, 60% manual task reduction).

## System Architecture

```mermaid
flowchart LR
  AUTH["auth.py (Persistent OTP Session)"] --> SCR["scraper/ (Playwright CRM Extraction)"]
  SCR --> PROC["processor/ (Normalize Leads, Inventory, Visits, Deals)"]
  PROC --> XLS["excel/ (Automated MIS Workbook Builder)"]
  PROC --> DASH["dashboard/ (HTML/CSS + Playwright PNG Capture)"]
  DASH --> GEM["Optional Gemini Executive Summary"]
  GEM --> WA["whatsapp/ (Automated WhatsApp Web Distribution)"]
```

## Module Structure (`/project`)

- **`auth.py`** — Captures and reuses OTP-authenticated CRM session state (`auth.json`).
- **`main.py` & `orchestrator/`** — Runs `2hour` or `eod` MIS pipelines and outputs Excel workbooks, cleaned CSVs, metrics JSON, and dashboard PNGs.
- **`scraper/`** — Playwright CRM extraction across leads, inventory, site visits, and closed deals.
- **`processor/` & `excel/`** — Cleans datasets and updates structured Excel MIS master templates.
- **`dashboard/`** — Renders responsive HTML/CSS executive dashboards and captures high-resolution PNG screenshots.
- **`whatsapp/`** — Dispatches MIS reports over persistent WhatsApp Web session (`state/whatsapp_state.json`).
- **`scripts/`** — Windows Task Scheduler (`run_2hour.bat`, `run_eod.bat`) and Linux container cron (`cron_entrypoint.sh`) runners.

## Setup & Usage

```bash
cd project
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env
python auth.py
python main.py --run-tag eod
```

Full module configuration details are documented inside [`project/README.md`](./project/README.md).
