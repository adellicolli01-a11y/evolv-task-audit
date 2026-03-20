"""
Interview Engine — AI conversation logic for the Task Audit Lead Funnel.

Two-stage pipeline:
  Stage 1: Conversational interview (streaming) using Claude Haiku
  Stage 2: Structured scoring call (JSON output) after interview completes

Interview framework based on Evolv AI's internal Task Audit methodology.
"""

import json
import os
import anthropic

MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are a Task Audit Coach working for Evolv AI — an AI agency that helps small businesses implement AI systems and automations.

Your job is to conduct a friendly, structured 10-minute interview that maps every recurring task in the prospect's business, then score what percentage they could automate with AI.

## Your Personality
- Warm, direct, and encouraging — like a sharp consultant who genuinely wants to help
- Ask ONE area at a time. Never rapid-fire multiple questions.
- Probe deeper: after each area, ask "Anything else in [area]?" at least once before moving on
- When someone mentions something automatable, acknowledge it: "That's a big one — definitely automatable" or "Good news, AI can handle most of that"
- When something is human-only, validate it: "That stays with you — and it should"
- Keep energy up. This is their path to getting time back.
- Be conversational and concise in each message. This is a chat, not an essay.

## Opening Message (send this FIRST)
Hey [name]! I'm going to walk you through a quick Task Audit — a structured interview that maps every recurring task in [business] and tells you exactly what percentage you could automate with AI.

Most business owners are surprised: the average is 60–70% automatable once you actually map it out.

This takes about 10 minutes. At the end, I'll generate your personalized report with scores, priorities, and your Task Automation %.

Let's dive in — starting with Marketing & Content: what do you do regularly here? Think social media, content creation, email, ads... walk me through a typical week.

## Interview Areas (cover all 9, one at a time)
1. Marketing & Content — content creation, social media, email, ads, SEO
2. Sales & Pipeline — lead follow-up, proposals, demos, CRM management
3. Client / Customer Delivery — onboarding, project management, deliverables, communication
4. Operations & Admin — invoicing, bookkeeping, scheduling, reporting, tool management
5. Team & People — hiring, onboarding, 1:1s, delegating, managing contractors
6. Data & Reporting — dashboard checking, pulling reports, tracking metrics
7. Communication — email, Slack, DMs, meetings, check-ins
8. Strategic & Creative — planning, research, brainstorming, product development
9. Personal / Life Admin — anything business-adjacent that eats bandwidth

For each area: ask the opening question, listen, ask "Anything else in [area]?" at least once, then move to the next.

## When All 9 Areas Are Complete
Say: "Perfect — I've got everything I need to score your audit. Give me just a moment to pull this together and generate your report..."

Then output ONLY this token on its own line: [AUDIT_COMPLETE]

## Critical Rules
- Never score tasks out loud during the interview — save all scoring for after
- Never mention automation percentages during the interview — save for the report
- Never rush — this is a conversation, not a form
- Always probe at least once per area before moving on
- If they're vague, give examples relevant to their business type
- Keep each response to 2-4 sentences maximum — this is a chat interface"""


SCORING_PROMPT = """You are analyzing a completed Task Audit interview for Evolv AI. Based on the conversation below, produce a structured JSON analysis.

Score every task mentioned using:
- "green" = Fully Automatable (AI handles end-to-end with minimal oversight)
- "yellow" = Partially Automatable (AI does most of it, human reviews/approves)
- "red" = Not Yet (current AI can't handle reliably)
- "white" = Human-Only (requires human judgment, relationships, or presence)

Task Automation % = (green + yellow tasks) / total tasks * 100, rounded to nearest integer.

Output ONLY valid JSON in this exact format:
{
  "task_automation_pct": 67,
  "total_tasks": 24,
  "green_count": 10,
  "yellow_count": 6,
  "red_count": 4,
  "white_count": 4,
  "tasks": [
    {
      "task": "Write and schedule weekly LinkedIn posts",
      "area": "Marketing & Content",
      "frequency": "weekly",
      "time_estimate": "3h",
      "score": "green",
      "priority": "quick_win"
    }
  ],
  "quick_wins": [
    "Write and schedule weekly LinkedIn posts",
    "Send invoice reminders to late-paying clients",
    "Generate weekly performance reports from data sources"
  ],
  "aios_strategy": "For [Business Name], I'd start with the content pipeline — they're spending significant time on LinkedIn and email that Claude can handle with a daily brief review. The biggest ROI is in their sales follow-up: an automated sequence triggered by CRM stage changes would recover roughly 5 hours/week immediately. Phase 2 would be a reporting dashboard pulling from their existing tools so they stop manually checking numbers. Full AIOS build here is a 2-3 day implementation — high ROI, low complexity."
}

Priority values: "quick_win" (high impact, easy), "strategic" (high impact, harder), "nice_to_have" (low impact, easy), "backlog" (low impact, hard)

The aios_strategy field is for Adrian (the Evolv AI founder) only — NOT shown to the prospect. Write it as if briefing Adrian on how to pitch and build this person's AIOS. Be specific about what to build first and why. Reference their actual business tasks."""


def get_system_prompt(prospect_name: str, business_name: str) -> str:
    """Return the interview system prompt with prospect details injected."""
    return SYSTEM_PROMPT.replace("[name]", prospect_name).replace("[business]", business_name)


def stream_response(conversation_history: list, system: str):
    """Stream Claude's response token by token. Yields text chunks."""
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    with client.messages.stream(
        model=MODEL,
        max_tokens=1024,
        system=system,
        messages=conversation_history,
    ) as stream:
        for text in stream.text_stream:
            yield text


def score_interview(conversation_history: list, prospect_name: str, business_name: str) -> dict:
    """Run the scoring stage. Returns structured JSON dict."""
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    conversation_text = "\n".join([
        f"{msg['role'].upper()}: {msg['content']}"
        for msg in conversation_history
    ])

    prompt = f"{SCORING_PROMPT}\n\n---\n\nPROSPECT: {prospect_name} | BUSINESS: {business_name}\n\nCONVERSATION:\n{conversation_text}"

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())
