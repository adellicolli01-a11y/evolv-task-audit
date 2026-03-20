"""
Sheets Writer — Appends new Task Audit leads to the Evolv AI pipeline Google Sheet.

Uses WRITE scope (spreadsheets) — separate from collect_pipeline.py which is read-only.
The service account must have Editor access to the sheet (not just Viewer).
"""

import json
import os
from datetime import date

WRITE_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def _get_service():
    from google.oauth2.service_account import Credentials
    from googleapiclient.discovery import build

    creds_path = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    creds_content = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON_CONTENT", "").strip()

    if creds_content:
        # Railway: JSON content stored as env var
        info = json.loads(creds_content)
        creds = Credentials.from_service_account_info(info, scopes=WRITE_SCOPES)
    elif creds_path:
        creds = Credentials.from_service_account_file(creds_path, scopes=WRITE_SCOPES)
    else:
        raise ValueError("No Google service account credentials configured.")

    return build("sheets", "v4", credentials=creds)


def append_lead(prospect: dict, scores: dict) -> bool:
    """
    Append a new lead row to the pipeline Google Sheet.

    Row format matches existing pipeline columns:
    Date Added | Name | Company | Stage | Deal Size | Type | Source | Notes | Last Updated
    """
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not sheet_id:
        print("GOOGLE_SHEET_ID not set — skipping sheet write")
        return False

    tab = os.environ.get("GOOGLE_SHEET_TAB", "Pipeline").strip()
    today = date.today().isoformat()
    pct = scores.get("task_automation_pct", 0)
    quick_wins = scores.get("quick_wins", [])
    top_win = quick_wins[0] if quick_wins else ""

    row = [
        today,                                                                              # Date Added
        prospect.get("name", ""),                                                          # Name
        prospect.get("business_name", ""),                                                 # Company
        "Lead",                                                                            # Stage
        "3000",                                                                            # Deal Size
        "Outreach",                                                                        # Type
        "Task Audit",                                                                      # Source
        f"Task Automation: {pct}%. Top win: {top_win}. Email: {prospect.get('email', '')}",  # Notes
        today,                                                                             # Last Updated
    ]

    try:
        service = _get_service()
        service.spreadsheets().values().append(
            spreadsheetId=sheet_id,
            range=f"{tab}!A:I",
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": [row]},
        ).execute()
        return True
    except Exception as e:
        print(f"Sheets write failed: {e}")
        return False
