"""
Task Audit Lead Funnel — FastAPI Application

Routes:
  GET  /                     -> Landing page
  GET  /chat                 -> Chat interface
  GET  /results              -> Results page
  POST /api/start            -> Create session, return initial greeting
  POST /api/message          -> Send message, stream AI response
  POST /api/complete         -> Score, generate PDF, notify Adrian, write sheet
  GET  /api/pdf/{session_id} -> Download PDF
  GET  /health               -> Health check
"""

import os
import uuid
from pathlib import Path
from datetime import datetime, timedelta
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load env — check workspace root first (local dev), then app dir (Railway)
_here = Path(__file__).resolve().parent
_workspace = _here.parent.parent
if (_workspace / ".env").exists():
    load_dotenv(_workspace / ".env")
load_dotenv(_here / ".env")

import interview_engine
import pdf_generator
import notifier
import sheets_writer

app = FastAPI(title="Evolv AI Task Audit")

STATIC_DIR = _here / "static"
PDF_DIR = _here / "pdfs"
PDF_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# In-memory session store
# {session_id: {prospect, history, system, created_at, scores, pdf_path}}
SESSIONS: dict = {}


def _cleanup_old_sessions():
    """Remove sessions older than 2 hours and delete their PDF files."""
    cutoff = datetime.utcnow() - timedelta(hours=2)
    to_delete = [
        sid for sid, s in SESSIONS.items()
        if s.get("created_at", datetime.utcnow()) < cutoff
    ]
    for sid in to_delete:
        pdf = SESSIONS[sid].get("pdf_path")
        if pdf and Path(pdf).exists():
            Path(pdf).unlink(missing_ok=True)
        del SESSIONS[sid]


# ── Request models ────────────────────────────────────────────────────────────

class StartRequest(BaseModel):
    name: str
    business_name: str
    email: str


class MessageRequest(BaseModel):
    session_id: str
    message: str


class CompleteRequest(BaseModel):
    session_id: str


# ── Page routes ───────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def landing():
    return (STATIC_DIR / "index.html").read_text()


@app.get("/chat", response_class=HTMLResponse)
async def chat():
    return (STATIC_DIR / "chat.html").read_text()


@app.get("/results", response_class=HTMLResponse)
async def results():
    return (STATIC_DIR / "results.html").read_text()


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── API routes ────────────────────────────────────────────────────────────────

@app.post("/api/start")
async def start_session(req: StartRequest):
    """Create a new interview session and return the opening message."""
    _cleanup_old_sessions()

    session_id = str(uuid.uuid4())
    system = interview_engine.get_system_prompt(req.name, req.business_name)

    # Get Claude's opening message (non-streaming for reliability)
    opening_text = ""
    for chunk in interview_engine.stream_response(
        [{"role": "user", "content": "Start the interview."}], system
    ):
        opening_text += chunk

    history = [
        {"role": "user", "content": "Start the interview."},
        {"role": "assistant", "content": opening_text},
    ]

    SESSIONS[session_id] = {
        "prospect": {
            "name": req.name,
            "business_name": req.business_name,
            "email": req.email,
        },
        "history": history,
        "system": system,
        "created_at": datetime.utcnow(),
        "scores": None,
        "pdf_path": None,
    }

    return {"session_id": session_id, "message": opening_text}


@app.post("/api/message")
async def send_message(req: MessageRequest):
    """Send a prospect message and stream Claude's response."""
    session = SESSIONS.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session["history"].append({"role": "user", "content": req.message})

    async def generate() -> AsyncGenerator[str, None]:
        full_response = ""
        complete = False

        for chunk in interview_engine.stream_response(
            session["history"], session["system"]
        ):
            if "[AUDIT_COMPLETE]" in chunk:
                clean = chunk.replace("[AUDIT_COMPLETE]", "").strip()
                if clean:
                    full_response += clean
                    yield f"data: {clean}\n\n"
                complete = True
                break
            full_response += chunk
            yield f"data: {chunk}\n\n"

        session["history"].append({"role": "assistant", "content": full_response})

        if complete:
            yield "data: [AUDIT_COMPLETE]\n\n"

        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.post("/api/complete")
async def complete_interview(req: CompleteRequest):
    """
    Called when [AUDIT_COMPLETE] is detected.
    Scores the interview, generates PDF, writes to sheet, notifies Adrian.
    """
    session = SESSIONS.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    prospect = session["prospect"]

    # Stage 2: Score the full interview
    try:
        scores = interview_engine.score_interview(
            session["history"],
            prospect["name"],
            prospect["business_name"],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scoring failed: {e}")

    session["scores"] = scores

    # Generate PDF
    try:
        pdf_path = pdf_generator.generate_pdf(req.session_id, prospect, scores, PDF_DIR)
        session["pdf_path"] = str(pdf_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")

    base_url = os.environ.get("APP_BASE_URL", "http://localhost:8000")
    pdf_url = f"{base_url}/api/pdf/{req.session_id}"

    # Write to Google Sheets (non-fatal if it fails)
    try:
        sheets_writer.append_lead(prospect, scores)
    except Exception as e:
        print(f"Sheet write error (non-fatal): {e}")

    # Notify Adrian (non-fatal if it fails)
    try:
        notifier.notify_completion(prospect, scores, pdf_url)
    except Exception as e:
        print(f"Notification error (non-fatal): {e}")

    return {
        "task_automation_pct": scores.get("task_automation_pct", 0),
        "total_tasks": scores.get("total_tasks", 0),
        "quick_wins": scores.get("quick_wins", []),
        "pdf_url": pdf_url,
        "booking_url": "https://cal.com/evolv.one/ai-strategy-analysis-intro?overlayCalendar=true",
    }


@app.get("/api/pdf/{session_id}")
async def download_pdf(session_id: str):
    """Serve the generated PDF for download."""
    session = SESSIONS.get(session_id)
    if not session or not session.get("pdf_path"):
        raise HTTPException(status_code=404, detail="PDF not found")

    pdf_path = Path(session["pdf_path"])
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF file not found")

    prospect = session.get("prospect", {})
    biz = prospect.get("business_name", "Report").replace(" ", "-")
    filename = f"Evolv-AI-Task-Audit-{biz}.pdf"

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=filename,
    )
