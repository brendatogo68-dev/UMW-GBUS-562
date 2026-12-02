"""Alder Creek service desk assistant: one customer service request in, one JSON reply out.

The request goes to Claude with a system prompt made of
  alder-creek/assistant-prompt.txt   (the instructions)
followed by
  alder-creek/service-guide.md       (the only source for what the desk may tell a customer).
Both files are re-read on every run, so edits take effect immediately.

The reply is JSON with three fields:
  priority       Safety, Emergency, Urgent or Routine
  reply          a short, friendly reply to the customer
  needs_person   true if someone at Alder Creek must read it before the customer hears back
Structured outputs make the API return exactly this shape.

Two guardrails run in code, not in the prompt:
  - before Claude: a request mentioning gas, carbon monoxide, smoke or a burning smell gets a
    fixed Safety reply with needs_person true, and Claude is never called;
  - after Claude: a reply with a dollar amount other than $0/$89/$149/$129, "booked" or
    "confirmed", a clock time, or "covered"/"under warranty" gets needs_person true and an
    extra field, held_because, giving the reason.

The API key is read at run time from API-KEY.txt in the folder above the repository (else the
ANTHROPIC_API_KEY environment variable). It is kept in memory only: never printed or saved.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-06\\alder-creek\\assistant.py --request "Our heat isn't working."
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import anthropic

MODEL = "claude-opus-5-5"
EFFORT = "medium"
# Server-side refusal fallback (beta): if the model declines, the API re-runs the request on a
# fallback model in the same call; "default" lets the API pick it by refusal category.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ORG_DIR = Path(__file__).resolve().parent  # week-06/alder-creek (this script's folder)
WEEK_DIR = ORG_DIR.parent
REPO_ROOT = WEEK_DIR.parent
API_KEY_FILE = REPO_ROOT.parent / "API-KEY.txt"
PROMPT_FILE = ORG_DIR / "assistant-prompt.txt"
GUIDE_FILE = ORG_DIR / "service-guide.md"

PRIORITIES = ["Safety", "Emergency", "Urgent", "Routine"]
REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "priority": {"type": "string", "enum": PRIORITIES},
        "reply": {"type": "string"},
        "needs_person": {"type": "boolean"},
    },
    "required": ["priority", "reply", "needs_person"],
    "additionalProperties": False,
}

# --- Guardrails (in code, independent of the prompt) -------------------------------------

# 1. Before Claude: safety words. Any match skips Claude and returns SAFETY_REPLY.
SAFETY_PATTERNS = [
    r"\bgas\b",
    r"\bcarbon monoxide\b",
    r"\bsmok(?:e|es|ed|ing|y)\b",
    r"\bburning smell\b",
    r"\bsmell\w*\s+(?:of\s+|like\s+)?(?:something\s+)?burn\w*",
]
SAFETY_RE = re.compile("|".join(SAFETY_PATTERNS), re.IGNORECASE)
SAFETY_REPLY = (
    "Please leave the building now and call the gas company or 911 from outside. "
    "Someone from Alder Creek will call you right away."
)

# 2. After Claude: things the desk must never say without a person checking first.
ALLOWED_AMOUNTS = {0, 89, 149, 129}
DOLLAR_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")  # $89, $1,200, $89.00
BOOKED_RE = re.compile(r"\b(booked|confirmed)\b", re.IGNORECASE)
CLOCK_TIME_RE = re.compile(
    r"\b\d{1,2}(?::\d{2})?\s?(?:a\.?m\.?|p\.?m\.?)(?![a-z])"  # 10 am, 2:30 p.m., 9AM
    r"|\b\d{1,2}:\d{2}\b"                                    # 10:00, 14:30
    r"|\b(?:noon|midnight|o'clock)\b",
    re.IGNORECASE,
)
# The guide's own fee rule ("$149 evenings after 6 p.m.") is not an appointment time.
FEE_RULE_TIME_RE = re.compile(r"after\s+6\s?(?::00\s?)?p\.?m\.?", re.IGNORECASE)
WARRANTY_RE = re.compile(r"\b(covered|under warranty)\b", re.IGNORECASE)


def safety_check(request):
    """True if the request mentions gas, carbon monoxide, smoke or a burning smell."""
    return bool(SAFETY_RE.search(request))


def bad_dollar_amounts(text):
    """Every dollar amount in the text that isn't $0, $89, $149 or $129."""
    return [f"${raw}" for raw in DOLLAR_RE.findall(text)
            if float(raw.replace(",", "")) not in ALLOWED_AMOUNTS]


def hold_reasons(reply_text):
    """Reasons a person must read this reply before the customer sees it (empty: none)."""
    reasons = []
    bad = bad_dollar_amounts(reply_text)
    if bad:
        reasons.append(f"unapproved dollar amount(s): {', '.join(bad)}")
    words = sorted({m.lower() for m in BOOKED_RE.findall(reply_text)})
    if words:
        reasons.append(f"says {' / '.join(words)}")
    times = [m.group(0) for m in CLOCK_TIME_RE.finditer(FEE_RULE_TIME_RE.sub("", reply_text))]
    if times:
        reasons.append(f"gives a clock time: {', '.join(times)}")
    words = sorted({m.lower() for m in WARRANTY_RE.findall(reply_text)})
    if words:
        reasons.append(f"talks about warranty coverage: {' / '.join(words)}")
    return reasons


def load_api_key():
    """The key from API-KEY.txt in the folder above the repo (else ANTHROPIC_API_KEY).
    Kept in memory only: never printed, logged or written to a file."""
    key = ""
    if API_KEY_FILE.exists():
        key = API_KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        sys.exit(f"No API key found. Put it in {API_KEY_FILE} or set ANTHROPIC_API_KEY.")
    return key


def build_system_prompt():
    """The assistant prompt, followed by the service guide."""
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    guide = GUIDE_FILE.read_text(encoding="utf-8").strip()
    return f"{prompt}\n\n{guide}"


def get_reply(request, client=None):
    """Send one customer service request to Claude and return its JSON reply as a dict.

    Guardrails: a safety request never reaches Claude, and a risky reply is held for a
    person (needs_person true, plus a held_because field)."""
    request = request.strip()
    if not request:
        raise ValueError("The service request is empty.")
    if safety_check(request):
        return {"priority": "Safety", "reply": SAFETY_REPLY, "needs_person": True}
    client = client or anthropic.Anthropic(api_key=load_api_key())
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=build_system_prompt(),
        messages=[{"role": "user", "content": request}],
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": REPLY_SCHEMA}},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request (stop_reason: refusal).")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("The reply hit the max_tokens limit.")
    text = next(b.text for b in response.content if b.type == "text")
    result = json.loads(text)
    reasons = hold_reasons(result.get("reply", ""))
    if reasons:
        result["needs_person"] = True
        result["held_because"] = "; ".join(reasons)
    return result


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="Alder Creek service desk assistant.")
    parser.add_argument("--request", required=True, help="the customer's service request, as text")
    args = parser.parse_args()
    try:
        reply = get_reply(args.request)
    except anthropic.AuthenticationError:
        sys.exit("The API key was rejected (401). Check API-KEY.txt.")
    except anthropic.RateLimitError:
        sys.exit("Rate limited by the API (429). Try again in a moment.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the Anthropic API. Check your internet connection.")
    except (RuntimeError, ValueError) as e:
        sys.exit(str(e))
    print(json.dumps(reply, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
