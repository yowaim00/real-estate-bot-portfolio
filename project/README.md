# Real Estate MIS Automation

Production-ready Python automation pipeline:

Scrape CRM -> Clean/process data -> Update MIS Excel -> Build dashboard -> Capture screenshot -> Send WhatsApp updates.

## 1) Setup

1. Create and activate virtual environment.
2. Install dependencies:
   - `pip install -r requirements.txt`
3. Install Playwright browser:
   - `python -m playwright install chromium`
4. Copy env template and fill values:
   - `copy .env.example .env` (Windows)
5. Place your MIS master template file and set `MIS_TEMPLATE_PATH` in `.env`.
6. For CRM accounts with OTP/manual verification, generate a reusable session once:
   - From repo root run: `python auth.py`
   - Login manually and complete OTP, then press Enter.
   - This creates `auth.json`, which the pipeline automatically reuses.

## 2) Run

- 2-hour run:
  - `python main.py --run-tag 2hour`
- End-of-day run:
  - `python main.py --run-tag eod`

Output is generated in:
- `data/raw`
- `data/processed`
- `data/output`
- `dashboard/build`
- `logs`

## 3) Windows Scheduling

Use Task Scheduler with these commands:

- Every 2 hours:
  - Program/script: `C:\Real_Estate_Bot\project\scripts\run_2hour.bat`
- End of day:
  - Program/script: `C:\Real_Estate_Bot\project\scripts\run_eod.bat`

Both scripts keep console visible and include "Press any key to exit."

## 4) Cloud Cron (Railway / Render style)

Use `scripts/cron_entrypoint.sh` as entry command.

Example cron commands:
- 2-hour cron: `0 */2 * * * RUN_TAG=2hour /app/project/scripts/cron_entrypoint.sh`
- EOD cron: `55 22 * * * RUN_TAG=eod /app/project/scripts/cron_entrypoint.sh`

Environment variables must be configured in cloud panel.

## 5) WhatsApp Web Session

- Set `WHATSAPP_ENABLED=true` to activate.
- First run should be non-headless for QR login.
- Session persists in `state/whatsapp_state.json`.

## 6) Gemini Optional Summary

- Set `GEMINI_ENABLED=true` and `GEMINI_API_KEY`.
- Pipeline appends AI summary to the WhatsApp message.
