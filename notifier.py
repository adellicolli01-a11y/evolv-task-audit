"""
Notifier — Sends Telegram + email to Adrian when a Task Audit is completed.

Telegram: direct message to TELEGRAM_CHAT_ID (Adrian's personal chat)
Email: SMTP via Gmail with app password (GMAIL_APP_PASSWORD)
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import httpx


def _send_telegram(message: str) -> bool:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not bot_token or not chat_id:
        print("Telegram not configured — skipping")
        return False
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        resp = httpx.post(url, json={
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"Telegram send failed: {e}")
        return False


def _send_email(subject: str, body: str) -> bool:
    gmail_address = os.environ.get("GMAIL_ADDRESS", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    if not gmail_address or not app_password:
        print("Gmail SMTP not configured — skipping email")
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Evolv AI AIOS <{gmail_address}>"
        msg["To"] = gmail_address
        msg.attach(MIMEText(body, "plain"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_address, app_password)
            server.sendmail(gmail_address, gmail_address, msg.as_string())
        return True
    except Exception as e:
        print(f"Email send failed: {e}")
        return False


def notify_completion(prospect: dict, scores: dict, pdf_url: str) -> None:
    """
    Notify Adrian that someone completed the Task Audit.

    Sends both Telegram and email with full breakdown + AIOS strategy brief.
    """
    name = prospect.get("name", "Unknown")
    biz = prospect.get("business_name", "Unknown")
    email = prospect.get("email", "")
    pct = scores.get("task_automation_pct", 0)
    quick_wins = scores.get("quick_wins", [])
    aios_strategy = scores.get("aios_strategy", "")
    total = scores.get("total_tasks", 0)
    green = scores.get("green_count", 0)
    yellow = scores.get("yellow_count", 0)

    wins_text = "\n".join([f"  - {w}" for w in quick_wins[:3]])

    # ── Telegram message ──────────────────────────────────────────────────────
    tg_msg = (
        f"<b>New Task Audit Completed</b>\n\n"
        f"<b>{name}</b> - {biz}\n"
        f"Email: {email}\n\n"
        f"<b>Task Automation %: {pct}%</b>\n"
        f"Tasks mapped: {total} | Green: {green} automatable | Yellow: {yellow} partial\n\n"
        f"<b>Top Quick Wins:</b>\n{wins_text}\n\n"
        f"PDF: {pdf_url}\n\n"
        f"<b>AIOS Strategy:</b>\n{aios_strategy}"
    )
    _send_telegram(tg_msg)

    # ── Email ─────────────────────────────────────────────────────────────────
    email_body = f"""New Task Audit Completed — {name} @ {biz}

CONTACT
Name: {name}
Business: {biz}
Email: {email}

RESULTS
Task Automation %: {pct}%
Total tasks mapped: {total}
Fully automatable: {green}
Partially automatable: {yellow}

TOP QUICK WINS
{chr(10).join([f"  - {w}" for w in quick_wins[:5]])}

PDF REPORT
{pdf_url}

AIOS STRATEGY BRIEF (for your use only)
{aios_strategy}

---
Evolv AI AIOS - Task Audit Lead Funnel
"""
    _send_email(
        subject=f"Task Audit: {name} @ {biz} — {pct}% automatable",
        body=email_body,
    )
