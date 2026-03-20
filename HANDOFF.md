# Task Audit App — Session Handoff
_Last updated: 2026-03-19_

## What Was Built
A public-facing AI task audit web app for Evolv AI. Prospects fill out a form, do a 10-minute AI interview, get a personalized PDF report, and are captured as a lead. Adrian gets notified via Telegram + email.

## App Location
`/Users/whataconcept/Desktop/First AI OS/apps/task-audit/`

## Run Locally
```bash
cd "/Users/whataconcept/Desktop/First AI OS/apps/task-audit"
venv/bin/uvicorn main:app --reload --port 8000
```
Then open http://localhost:8000

## Current Status
- ✅ App fully built and running locally (dark theme, evolv.one branding)
- ✅ AI interview engine (Claude Haiku, 9-area framework)
- ✅ PDF generation (branded, personalized)
- ✅ Google Sheet lead capture (sheets_writer.py)
- ✅ Telegram + email notifications (notifier.py)
- ⏳ **NOT YET DEPLOYED** — needs hosting to be a shareable link

## Next Step: Deploy to Replit (Free, No CLI)
1. Go to replit.com → create account
2. New Repl → Import from GitHub or upload the `apps/task-audit/` folder
3. Add env vars in Secrets tab (see `.env.example` for the full list)
4. Hit Run → get permanent public URL

## Two Manual Steps Still Needed Before Full Test
1. **Google Sheets**: Open Pipeline sheet → Share → find `client_email` from service account JSON → change from Viewer to Editor
2. **Gmail App Password**: myaccount.google.com → Security → App Passwords → create one → add `GMAIL_APP_PASSWORD=xxxx` to `.env`

## Key Files
| File | Purpose |
|------|---------|
| `main.py` | FastAPI routes (/api/start, /api/message, /api/complete, /api/pdf) |
| `interview_engine.py` | Claude conversation logic + scoring |
| `pdf_generator.py` | reportlab PDF generation |
| `sheets_writer.py` | Google Sheets lead append |
| `notifier.py` | Telegram + Gmail notifications |
| `static/style.css` | Dark theme, evolv.one branding (#00c69d) |
| `static/index.html` | Landing page |
| `static/chat.html` | Chat interface |
| `static/results.html` | Results + PDF download |
| `.env.example` | All required env vars |
| `Procfile` | Railway deploy config |
| `railway.toml` | Railway deploy config |

## Env Vars Required
- `ANTHROPIC_API_KEY`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `GOOGLE_SHEET_ID`
- `GOOGLE_SERVICE_ACCOUNT_JSON_CONTENT` (full JSON as one line, for hosted envs)
- `GMAIL_ADDRESS`
- `GMAIL_APP_PASSWORD`
- `APP_BASE_URL` (set after deploy)
