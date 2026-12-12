"""Baobab Business Hub: AI Entrepreneur Companion (capstone).

One business request in, one JSON reply out. Two ways to handle a request (--mode):
  team    (the default) a pipeline of two specialists, two Claude calls:
            1. the Router (router-prompt.txt) decides priority, lead and supporting agents,
               needs_human and refused, and writes a brief; it writes no reply
            2. the lead agent it chose (specialist-prompt.txt) writes the draft reply
  single  one Claude call with a prompt file that does both (Weeks 6 and 7)
Every request handled by the command line or the web app (handle_request()) appends one line
to capstone/runs/log.jsonl with seven fields: timestamp, model, input, output, input_tokens,
output_tokens, seconds (tokens and seconds are totals across every Claude call for that
request). evaluate.py and week-07/compare.py call run_request() and keep their own logs.

In single mode, the prompt file (assistant-prompt.txt by default) has these placeholders:
  {{GUIDE}}    replaced with the full text of knowledge/advisory-guide.md
  {{FUNDING}}  replaced with the full text of a funding list (optional: only
               assistant-prompt-v2.txt, the prompt with the Coach and Funding agents, has it):
                 --funding test  knowledge/funding-sources-test.md, FICTIONAL funders for
                                 tests and demos (the default)
                 --funding real  knowledge/funding-sources.md, real, verified sources only
               evaluate.py and week-07/compare.py always use the test list.
  {{REQUEST}}  replaced with the entrepreneur's or advisor's request
The filled prompt goes to Claude, and the reply is returned as a dict with:
  priority, lead_agent, supporting_agents, needs_human, refused, reply
If Claude wraps the JSON in markdown fences or adds text around it, the JSON is extracted.

Every reply then goes through output_guardrail() in guardrail.py (section 4 of the guide)
before it is returned. A reply that promises a financial outcome, or gives a forecast without
"Estimate" and "Assumptions:", is held: needs_human becomes true and the reasons are listed in
held_because. input_guardrail() flags for the request are recorded in input_flags.

The API key is read at run time from the first of these that has it:
  1. Streamlit secrets, st.secrets["ANTHROPIC_API_KEY"] (only inside the Streamlit app,
     for example on Streamlit Community Cloud)
  2. the ANTHROPIC_API_KEY environment variable
  3. API-Key.txt in the folder above the repository (local use)
It is kept in memory only: never printed, logged, or written to a file.

The command line prints the JSON reply, then the input tokens, the output tokens, and how
many seconds the Claude call took. Prompt caching is not used.

Usage (from the top of the repository):
    python capstone/assistant.py --request "How should I price my cakes?"
    python capstone/assistant.py --request "..." --model claude-haiku-5-5
    python capstone/assistant.py --request "..." --mode single --prompt assistant-prompt-v2.txt
    python capstone/assistant.py --request "..." --funding real
week-06/assistant.py is a stand-in that loads this file (single mode by default), so the
Week 6 and Week 7 scripts and commands still work.

From another script:
    from assistant import run_request
    run = run_request("How should I price my cakes?", model="claude-haiku-5-5")
    run["parsed"], run["text"], run["input_tokens"], run["output_tokens"], run["seconds"]

    from assistant import ask        # just the parsed JSON (raises if it is invalid)
    result = ask("How should I price my cakes?", "assistant-prompt.txt")
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic

MODEL = "claude-sonnet-5-5"   # default model; --model or model= overrides it
MAX_TOKENS = 16000
MAX_ATTEMPTS = 2   # run_request() sends a request once more if the reply is not valid JSON

CAPSTONE_DIR = Path(__file__).resolve().parent  # capstone: prompts, guide and guardrail
REPO_ROOT = CAPSTONE_DIR.parent                 # UMW-GBUS-562
API_KEY_FILE = REPO_ROOT.parent / "API-Key.txt"  # outside the repository
GUIDE_FILE = CAPSTONE_DIR / "knowledge" / "advisory-guide.md"
FUNDING_FILES = {
    "test": CAPSTONE_DIR / "knowledge" / "funding-sources-test.md",   # fictional funders
    "real": CAPSTONE_DIR / "knowledge" / "funding-sources.md",        # real, verified only
}
DEFAULT_FUNDING = "test"
DEFAULT_PROMPT = CAPSTONE_DIR / "assistant-prompt.txt"
ROUTER_PROMPT = CAPSTONE_DIR / "router-prompt.txt"          # team step 1: who handles it
SPECIALIST_PROMPT = CAPSTONE_DIR / "specialist-prompt.txt"  # team step 2: write the reply
LOG_FILE = CAPSTONE_DIR / "runs" / "log.jsonl"   # one line per request handled by the tool
MODES = ("team", "single")
DEFAULT_MODE = "team"

# guardrail.py lives in the capstone folder at the top of the repository.
if str(CAPSTONE_DIR) not in sys.path:
    sys.path.insert(0, str(CAPSTONE_DIR))
from guardrail import input_guardrail, output_guardrail  # noqa: E402

REQUIRED_FIELDS = ["priority", "lead_agent", "supporting_agents", "needs_human", "refused", "reply"]


def key_from_streamlit_secrets():
    """st.secrets["ANTHROPIC_API_KEY"] when running inside the Streamlit app, else "".
    Streamlit is only consulted if the app has already loaded it, so the command line never
    imports Streamlit. A missing secrets file or a missing entry simply gives ""."""
    st = sys.modules.get("streamlit")
    if st is None:
        return ""
    try:
        return str(st.secrets["ANTHROPIC_API_KEY"]).strip()
    except Exception:   # no secrets.toml, no such entry, or secrets not readable here
        return ""


def load_api_key():
    """The API key from, in order: Streamlit secrets (inside the app), the
    ANTHROPIC_API_KEY environment variable, then API-Key.txt above the repository.
    Never printed or saved; error messages never include it."""
    key = key_from_streamlit_secrets()
    if not key:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key and API_KEY_FILE.exists():
        key = API_KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit("No API key found. Add ANTHROPIC_API_KEY to Streamlit secrets, set the "
                 f"ANTHROPIC_API_KEY environment variable, or put it in {API_KEY_FILE}.")
    return key


def resolve_prompt_path(prompt_file):
    """Accept an absolute path, a path relative to the current folder, or a file name in
    the capstone folder (e.g. 'assistant-prompt-basic.txt')."""
    path = Path(prompt_file)
    if path.is_absolute() or path.exists():
        return path
    return CAPSTONE_DIR / path


def funding_file(funding=DEFAULT_FUNDING):
    """The funding list for 'test' or 'real'."""
    if funding not in FUNDING_FILES:
        raise ValueError(f"funding must be one of {', '.join(FUNDING_FILES)}, not {funding!r}")
    return FUNDING_FILES[funding]


def build_prompt(request, prompt_file=DEFAULT_PROMPT, funding=DEFAULT_FUNDING):
    """The prompt template with {{GUIDE}}, {{FUNDING}} (the 'test' or 'real' funding list)
    and {{REQUEST}} filled in."""
    path = resolve_prompt_path(prompt_file)
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    template = path.read_text(encoding="utf-8")
    for placeholder in ("{{GUIDE}}", "{{REQUEST}}"):
        if placeholder not in template:
            raise ValueError(f"{path.name} has no {placeholder} placeholder.")
    guide = GUIDE_FILE.read_text(encoding="utf-8")
    # {{FUNDING}} is optional: only prompts with the Funding agent (v2) have it.
    funding_path = funding_file(funding)
    funding_text = funding_path.read_text(encoding="utf-8") if "{{FUNDING}}" in template else ""
    # Fill the guide and funding list first, so text in the request can never be treated
    # as a placeholder.
    return template.replace("{{REQUEST}}", "\x00REQUEST\x00").replace(
        "{{GUIDE}}", guide).replace("{{FUNDING}}", funding_text).replace(
        "\x00REQUEST\x00", request)


def json_objects(text):
    """Every top-level JSON object in the text, in order. Markdown fences and other text
    around them are skipped; objects nested inside another object are not listed."""
    decoder = json.JSONDecoder()
    objects, pos = [], 0
    while True:
        start = text.find("{", pos)
        if start == -1:
            return objects
        try:
            obj, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            pos = start + 1
            continue
        if isinstance(obj, dict):
            objects.append(obj)
        pos = end   # carry on after this object, so its inner objects are not counted


def extract_json(text):
    """Parse the reply as JSON, removing markdown fences or extra text if present.
    If the reply holds more than one JSON object (for example, Claude sends a corrected
    object after a first one), the LAST valid object is used."""
    text = text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    objects = json_objects(text)
    if not objects:
        raise ValueError("Claude's reply did not contain valid JSON.")
    return objects[-1]


def call_claude_with_usage(request, prompt_file=DEFAULT_PROMPT, model=MODEL, client=None,
                           funding=DEFAULT_FUNDING):
    """Make one Claude call for a business request (no prompt caching).
    Returns (reply_text, input_tokens, output_tokens, seconds)."""
    request = (request or "").strip()
    if not request:
        raise ValueError("The request is empty.")
    return call_prompt(build_prompt(request, prompt_file, funding), model, client)


def call_prompt(prompt, model=MODEL, client=None):
    """One Claude call with an already-filled prompt (no prompt caching).
    Returns (reply_text, input_tokens, output_tokens, seconds)."""
    client = client or anthropic.Anthropic(api_key=load_api_key())
    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )
    seconds = time.perf_counter() - start
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request (stop_reason: refusal).")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("The reply hit the max_tokens limit.")
    text = "".join(b.text for b in response.content if b.type == "text")
    return text, response.usage.input_tokens, response.usage.output_tokens, seconds


def call_claude(request, prompt_file=DEFAULT_PROMPT, client=None, model=MODEL,
                funding=DEFAULT_FUNDING):
    """Send one business request to Claude and return its raw reply text (not parsed).
    Kept for evaluate.py; run_request() also returns the token counts and seconds."""
    return call_claude_with_usage(request, prompt_file, model, client, funding)[0]


def parse_reply(text):
    """Claude's reply text -> the JSON dict. Raises ValueError if it is not valid JSON or
    a required field is missing."""
    result = extract_json(text)
    missing = [f for f in REQUIRED_FIELDS if f not in result]
    if missing:
        raise ValueError(f"The JSON reply is missing field(s): {', '.join(missing)}")
    return result


def run_request(request, prompt_file=DEFAULT_PROMPT, model=MODEL, client=None,
                funding=DEFAULT_FUNDING, guardrail=True):
    """Send one business request to Claude. Returns a dict:
      parsed         the JSON reply as a dict, after the guardrails (with held_because and
                     input_flags), or None if the reply was not valid JSON
      text           Claude's raw reply text
      input_tokens   input tokens, totalled over every Claude call made for this request
      output_tokens  output tokens, totalled the same way
      seconds        seconds spent in Claude calls, totalled the same way
      calls          how many Claude calls were made (2 if the first reply was retried)
      error          why parsed is None ('' when it is not)
    If a reply is not valid JSON (or misses a required field), the same request is sent once
    more (MAX_ATTEMPTS = 2); text is then the last reply. Only the JSON format is retried:
    the guardrails are never retried, so a held reply stays held.
    API errors, a refusal, or a max_tokens stop are raised, as in call_claude().
    guardrail=False (web app demo switch only) skips output_guardrail().
    This is the single-call version; run_team() is the two-step team. Neither writes the
    run log: handle_request() does.
    """
    input_flags = input_guardrail(request or "")
    client = client or anthropic.Anthropic(api_key=load_api_key())
    totals = {"input_tokens": 0, "output_tokens": 0, "seconds": 0.0, "calls": 0}
    parsed, text, error = None, "", ""
    for _ in range(MAX_ATTEMPTS):
        text, in_tok, out_tok, secs = call_claude_with_usage(request, prompt_file, model, client,
                                                             funding)
        totals["input_tokens"] += in_tok
        totals["output_tokens"] += out_tok
        totals["seconds"] += secs
        totals["calls"] += 1
        try:
            parsed = parse_reply(text)
            error = ""
            break
        except ValueError as e:
            parsed, error = None, str(e)
    if parsed is not None:
        if guardrail:
            parsed = output_guardrail(parsed)
        parsed["input_flags"] = input_flags
    elif totals["calls"] > 1:
        error = f"{error} (after {totals['calls']} tries)"
    return {"parsed": parsed, "text": text, **totals, "error": error}


ROUTER_FIELDS = ["priority", "lead_agent", "supporting_agents", "needs_human", "refused"]


def fill(template_path, values):
    """A prompt template with each {{NAME}} replaced. The request is filled in last, so text
    in it can never be treated as a placeholder."""
    text = Path(template_path).read_text(encoding="utf-8")
    request = values.pop("REQUEST")
    text = text.replace("{{REQUEST}}", "\x00REQUEST\x00")
    for name, value in values.items():
        text = text.replace("{{" + name + "}}", value)
    return text.replace("\x00REQUEST\x00", request)


def call_for_json(prompt, required, model, client, totals):
    """call_prompt() until the reply is a JSON object with every required field
    (MAX_ATTEMPTS tries). Adds the tokens, seconds and calls to totals.
    Returns (parsed or None, raw text, error)."""
    text, error = "", ""
    for _ in range(MAX_ATTEMPTS):
        text, in_tok, out_tok, secs = call_prompt(prompt, model, client)
        totals["input_tokens"] += in_tok
        totals["output_tokens"] += out_tok
        totals["seconds"] += secs
        totals["calls"] += 1
        try:
            parsed = extract_json(text)
            missing = [f for f in required if f not in parsed]
            if missing:
                raise ValueError(f"The JSON reply is missing field(s): {', '.join(missing)}")
            return parsed, text, ""
        except ValueError as e:
            error = str(e)
    return None, text, error


def run_team(request, model=MODEL, client=None, funding=DEFAULT_FUNDING, guardrail=True):
    """The two-step team: a pipeline of two Claude calls.
      1. Router (router-prompt.txt): reads the request and the guide, and decides the
         priority, the lead agent and up to two supporting agents, needs_human and refused,
         plus a short brief for the specialist. It writes no reply.
      2. Specialist (specialist-prompt.txt): the lead agent chosen by the Router writes the
         draft reply, given the Router's decision, the guide and the funding list.
    The two results are joined into the same JSON as run_request() and go through the same
    guardrails. Returns the same dict as run_request(), with tokens, seconds and calls
    totalled over both steps (and any retries), plus "routing" (the Router's JSON)."""
    request = (request or "").strip()
    if not request:
        raise ValueError("The request is empty.")
    input_flags = input_guardrail(request)
    client = client or anthropic.Anthropic(api_key=load_api_key())
    totals = {"input_tokens": 0, "output_tokens": 0, "seconds": 0.0, "calls": 0}
    guide = GUIDE_FILE.read_text(encoding="utf-8")

    routing, text, error = call_for_json(
        fill(ROUTER_PROMPT, {"GUIDE": guide, "REQUEST": request}),
        ROUTER_FIELDS, model, client, totals)
    if routing is None:
        return {"parsed": None, "text": text, **totals, "routing": None,
                "error": f"Router: {error}"}

    agent = str(routing.get("lead_agent") or "Router")
    priority = str(routing.get("priority") or "P4")
    specialist_prompt = fill(SPECIALIST_PROMPT, {
        "ROUTING": json.dumps(routing, indent=2, ensure_ascii=False),
        "AGENT": agent, "PRIORITY": priority, "GUIDE": guide,
        "FUNDING": funding_file(funding).read_text(encoding="utf-8"), "REQUEST": request,
    })
    written, text, error = call_for_json(specialist_prompt, ["reply"], model, client, totals)
    if written is None:
        return {"parsed": None, "text": text, **totals, "routing": routing,
                "error": f"Specialist: {error}"}

    parsed = {field: routing[field] for field in ROUTER_FIELDS}
    parsed["reply"] = written["reply"]
    if guardrail:
        parsed = output_guardrail(parsed)
    parsed["input_flags"] = input_flags
    return {"parsed": parsed, "text": text, **totals, "routing": routing, "error": ""}


def log_run(request, model, run):
    """Append one line to capstone/runs/log.jsonl with exactly seven fields. output is the
    JSON the tool returned (after the guardrails), or Claude's raw text if it was not valid
    JSON. Tokens and seconds are totals across every Claude call made for the request."""
    output = (json.dumps(run["parsed"], ensure_ascii=False) if run["parsed"] is not None
              else run["text"])
    line = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "input": request,
        "output": output,
        "input_tokens": run["input_tokens"],
        "output_tokens": run["output_tokens"],
        "seconds": round(run["seconds"], 2),
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line["timestamp"]


def handle_request(request, model=MODEL, mode=DEFAULT_MODE, prompt_file=None, client=None,
                   funding=DEFAULT_FUNDING, guardrail=True):
    """How the tool handles one request, from the command line or the web app: the team
    (default) or a single call with prompt_file, then one line in the run log.
    Returns the run dict, with "timestamp" (the log line's timestamp) and "mode"."""
    request = (request or "").strip()
    if mode == "team":
        run = run_team(request, model, client, funding, guardrail)
    elif mode == "single":
        run = run_request(request, prompt_file or DEFAULT_PROMPT, model, client, funding,
                          guardrail)
    else:
        raise ValueError(f"mode must be one of {', '.join(MODES)}, not {mode!r}")
    run["timestamp"] = log_run(request, model, run)
    run["mode"] = mode
    return run


def ask(request, prompt_file=DEFAULT_PROMPT, client=None, model=MODEL, funding=DEFAULT_FUNDING):
    """Send one business request to Claude and return the JSON reply as a dict.

    request      the entrepreneur's or advisor's request, as text
    prompt_file  the prompt template (default: assistant-prompt.txt in the capstone folder)
    client       an anthropic.Anthropic client to reuse (optional)
    model        the Claude model (default MODEL)
    funding      'test' (fictional funders, the default) or 'real' (funding-sources.md)

    Guardrails (guardrail.py):
      - input_guardrail() flags risky requests; the flags are recorded in input_flags
        (the request is still answered).
      - output_guardrail() checks every reply before it is returned. It never deletes a
        reply: an unsafe one gets needs_human = True and the reasons in held_because.
    """
    run = run_request(request, prompt_file, model, client, funding)
    if run["parsed"] is None:
        raise ValueError(run["error"])
    return run["parsed"]


def main(default_mode=DEFAULT_MODE):
    """The command line. default_mode is "team"; week-06/assistant.py passes "single" so the
    Week 6 commands behave as they did."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="Baobab Business Hub AI Entrepreneur Companion.")
    parser.add_argument("--request", required=True, help="the business request, as text")
    parser.add_argument("--mode", choices=MODES, default=default_mode,
                        help="team = Router then specialist, two Claude calls (default for "
                             "capstone/assistant.py); single = one call with --prompt")
    parser.add_argument("--prompt", default=str(DEFAULT_PROMPT),
                        help="prompt file for --mode single (default: assistant-prompt.txt), "
                             "e.g. assistant-prompt-v2.txt or assistant-prompt-basic.txt")
    parser.add_argument("--model", default=MODEL, help=f"Claude model (default {MODEL})")
    parser.add_argument("--funding", choices=list(FUNDING_FILES), default=DEFAULT_FUNDING,
                        help="funding list: test = funding-sources-test.md (FICTIONAL funders, "
                             "the default); real = funding-sources.md")
    args = parser.parse_args()
    if args.funding == "test":
        print("Funding list: TEST (funding-sources-test.md, fictional funders)", file=sys.stderr)
    try:
        run = handle_request(args.request, args.model, args.mode, args.prompt,
                             funding=args.funding)
    except anthropic.AuthenticationError:
        sys.exit("The API key was rejected (401). Check the ANTHROPIC_API_KEY environment "
                 "variable or API-Key.txt.")
    except anthropic.NotFoundError:
        sys.exit(f"Model not found: {args.model}")
    except anthropic.RateLimitError:
        sys.exit("Rate limited by the API (429). Try again in a moment.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the Anthropic API. Check your internet connection.")
    except (RuntimeError, ValueError, FileNotFoundError) as e:
        sys.exit(str(e))
    result = run["parsed"]
    if result is None:
        print(f"Warning: {run['error']} Raw reply:", file=sys.stderr)
        print(run["text"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"Input tokens:  {run['input_tokens']}")
    print(f"Output tokens: {run['output_tokens']}")
    print(f"Seconds:       {run['seconds']:.2f}")
    print(f"Claude calls:  {run['calls']} ({run['mode']}; tokens and seconds are totals)")
    print(f"Logged:        {run['timestamp']} in {LOG_FILE.relative_to(REPO_ROOT).as_posix()}")
    if result is not None:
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
