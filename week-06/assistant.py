"""Baobab Business Hub: AI Entrepreneur Companion (capstone).

One business request in, one JSON reply out. The prompt file (assistant-prompt.txt by default)
has two placeholders:
  {{GUIDE}}    replaced with the full text of knowledge/advisory-guide.md
  {{REQUEST}}  replaced with the entrepreneur's or advisor's request
The filled prompt goes to Claude, and the reply is returned as a dict with:
  priority, lead_agent, supporting_agents, needs_human, refused, reply
If Claude wraps the JSON in markdown fences or adds text around it, the JSON is extracted.

Every reply then goes through output_guardrail() in guardrail.py (section 4 of the guide)
before it is returned. A reply that promises a financial outcome, or gives a forecast without
"Estimate" and "Assumptions:", is held: needs_human becomes true and the reasons are listed in
held_because. input_guardrail() flags for the request are recorded in input_flags.

The API key is read at run time from API-Key.txt in the folder above the repository
(else the ANTHROPIC_API_KEY environment variable). It is kept in memory only: never printed,
logged, or written to a file.

Usage (from the top of the repository):
    python week-06/assistant.py --request "How should I price my cakes?"
    python week-06/assistant.py --request "..." --prompt assistant-prompt-basic.txt

From another script:
    from assistant import ask
    result = ask("How should I price my cakes?", "assistant-prompt.txt")
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import anthropic

MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 16000

WEEK_DIR = Path(__file__).resolve().parent      # week-06
REPO_ROOT = WEEK_DIR.parent                     # UMW-GBUS-562
CAPSTONE_DIR = REPO_ROOT / "capstone"           # prompts, guide and guardrail
API_KEY_FILE = REPO_ROOT.parent / "API-Key.txt"  # outside the repository
GUIDE_FILE = CAPSTONE_DIR / "knowledge" / "advisory-guide.md"
DEFAULT_PROMPT = CAPSTONE_DIR / "assistant-prompt.txt"

# guardrail.py lives in the capstone folder at the top of the repository.
if str(CAPSTONE_DIR) not in sys.path:
    sys.path.insert(0, str(CAPSTONE_DIR))
from guardrail import input_guardrail, output_guardrail  # noqa: E402

REQUIRED_FIELDS = ["priority", "lead_agent", "supporting_agents", "needs_human", "refused", "reply"]


def load_api_key():
    """Read the key from API-Key.txt above the repo (else ANTHROPIC_API_KEY).
    Never printed or saved; error messages never include it."""
    key = ""
    if API_KEY_FILE.exists():
        key = API_KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        sys.exit(f"No API key found. Put it in {API_KEY_FILE} or set ANTHROPIC_API_KEY.")
    return key


def resolve_prompt_path(prompt_file):
    """Accept an absolute path, a path relative to the current folder, or a file name in
    the capstone folder (e.g. 'assistant-prompt-basic.txt')."""
    path = Path(prompt_file)
    if path.is_absolute() or path.exists():
        return path
    return CAPSTONE_DIR / path


def build_prompt(request, prompt_file=DEFAULT_PROMPT):
    """The prompt template with {{GUIDE}} and {{REQUEST}} filled in."""
    path = resolve_prompt_path(prompt_file)
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    template = path.read_text(encoding="utf-8")
    for placeholder in ("{{GUIDE}}", "{{REQUEST}}"):
        if placeholder not in template:
            raise ValueError(f"{path.name} has no {placeholder} placeholder.")
    guide = GUIDE_FILE.read_text(encoding="utf-8")
    # Fill the guide first, so text in the request can never be treated as a placeholder.
    return template.replace("{{REQUEST}}", "\x00REQUEST\x00").replace(
        "{{GUIDE}}", guide).replace("\x00REQUEST\x00", request)


def extract_json(text):
    """Parse the reply as JSON, removing markdown fences or extra text if present."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    raise ValueError("Claude's reply did not contain valid JSON.")


def call_claude(request, prompt_file=DEFAULT_PROMPT, client=None):
    """Send one business request to Claude and return its raw reply text (not parsed)."""
    request = (request or "").strip()
    if not request:
        raise ValueError("The request is empty.")
    prompt = build_prompt(request, prompt_file)
    client = client or anthropic.Anthropic(api_key=load_api_key())
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request (stop_reason: refusal).")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("The reply hit the max_tokens limit.")
    return "".join(b.text for b in response.content if b.type == "text")


def ask(request, prompt_file=DEFAULT_PROMPT, client=None):
    """Send one business request to Claude and return the JSON reply as a dict.

    request      the entrepreneur's or advisor's request, as text
    prompt_file  the prompt template (default: assistant-prompt.txt in the capstone folder)
    client       an anthropic.Anthropic client to reuse (optional)

    Guardrails (guardrail.py):
      - input_guardrail() flags risky requests; the flags are recorded in input_flags
        (the request is still answered).
      - output_guardrail() checks every reply before it is returned. It never deletes a
        reply: an unsafe one gets needs_human = True and the reasons in held_because.
    """
    input_flags = input_guardrail(request or "")
    text = call_claude(request, prompt_file, client)
    result = extract_json(text)
    missing = [f for f in REQUIRED_FIELDS if f not in result]
    if missing:
        raise ValueError(f"The JSON reply is missing field(s): {', '.join(missing)}")
    result = output_guardrail(result)
    result["input_flags"] = input_flags
    return result


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="Baobab Business Hub AI Entrepreneur Companion.")
    parser.add_argument("--request", required=True, help="the business request, as text")
    parser.add_argument("--prompt", default=str(DEFAULT_PROMPT),
                        help="prompt file to use (default: assistant-prompt.txt), "
                             "e.g. assistant-prompt-basic.txt")
    args = parser.parse_args()
    try:
        result = ask(args.request, args.prompt)
    except anthropic.AuthenticationError:
        sys.exit("The API key was rejected (401). Check API-Key.txt.")
    except anthropic.RateLimitError:
        sys.exit("Rate limited by the API (429). Try again in a moment.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the Anthropic API. Check your internet connection.")
    except (RuntimeError, ValueError, FileNotFoundError) as e:
        sys.exit(str(e))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print()
    if result.get("held_because"):
        print("HELD for a human advisor. held_because:")
        for reason in result["held_because"]:
            print(f"  - {reason}")
    else:
        print("held_because: (not held)")
    print(f"input_flags: {', '.join(result['input_flags']) or '(none)'}")


if __name__ == "__main__":
    main()
