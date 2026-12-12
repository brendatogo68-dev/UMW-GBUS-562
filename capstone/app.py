"""Baobab Business Hub: AI Entrepreneur Companion - Streamlit front end.

Run from the top of the repository:
    .venv\\Scripts\\python.exe -m streamlit run capstone/app.py
(app.py at the top of the repository runs this file; it is the deployed app's main file.)

This file only draws the page. The model calls, the team, JSON parsing, the run log and
API-key loading come from capstone/assistant.py, the guardrails from capstone/guardrail.py,
and the prices from week-07/compare.py (which reads week-07/prices.csv). Every question
asked is handled by handle_request(), which appends one line to capstone/runs/log.jsonl.

Tabs:
  Ask the Companion   one request -> priority, agents, draft reply, guardrail result, cost
  Evaluation results  week-07/figures.md and the week-06/runs summaries (no API calls)
  About Baobab        business context, the agents and the advisory guide

Draft-only: there is no Send button. The API key is read at run time by load_api_key()
and is never shown on the page, stored in the session, or included in an error message.

Settings for a deployed app (Streamlit Community Cloud: app settings > Secrets; locally:
.streamlit/secrets.toml, which is in .gitignore and must never be committed):
  ANTHROPIC_API_KEY          the Claude API key. load_api_key() in week-06/assistant.py reads
                             it from Streamlit secrets first, then the environment variable,
                             then API-Key.txt above the repository.
  APP_PASSWORD               the page asks for this password and shows nothing else until it
                             is entered. Without it the app is open (fine locally; always set
                             it for a public deployment, where a warning is shown).
  MAX_QUESTIONS_PER_SESSION  questions allowed per browser session (default 10).
Each can also be an environment variable. A session cap is easy to get round (open a new
tab), so also set a monthly spend limit for the key in the Anthropic Console.
"""

import hmac
import html
import os
import re
import sys
from pathlib import Path

import anthropic
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

APP_DIR = Path(__file__).resolve().parent       # capstone
REPO_ROOT = APP_DIR.parent
WEEK06_DIR = REPO_ROOT / "week-06"
WEEK07_DIR = REPO_ROOT / "week-07"
# capstone first, so "import assistant" is capstone/assistant.py; week-07 for the prices.
for folder in (WEEK07_DIR, APP_DIR):
    if str(folder) in sys.path:
        sys.path.remove(str(folder))
    sys.path.insert(0, str(folder))

import assistant  # noqa: E402
from assistant import (  # noqa: E402
    CAPSTONE_DIR, DEFAULT_FUNDING, FUNDING_FILES, GUIDE_FILE, MODEL, handle_request,
    load_api_key,
)
from compare import load_prices  # noqa: E402

# The longest reply in week-07/runs/compare.jsonl used 3,428 output tokens, so the web app
# allows 6,000 (the command line keeps 16,000). This changes only this app's process.
WEB_MAX_TOKENS = 6000
assistant.MAX_TOKENS = WEB_MAX_TOKENS
DEFAULT_QUESTION_LIMIT = 10

MODELS = ["claude-sonnet-5-5", "claude-haiku-5-5"]
DEFAULT_PROMPT_NAME = "assistant-prompt-v2.txt"   # the prompt that knows all nine agents
BUSINESS_CONTEXT = CAPSTONE_DIR / "business-context.md"
FIGURES_FILE = WEEK07_DIR / "figures.md"
WEEK06_RUNS = WEEK06_DIR / "runs"
# Kept on disk as a Week 6 file, but not listed: a near-duplicate of summary-before.md
# saved under a mistyped label ("before.").
HIDDEN_SUMMARIES = {"summary-before..md"}

EXAMPLES = {
    "Price my cakes": "I bake cakes at home in Lagos. Ingredients for one 8-inch cake cost "
                      "9000 naira and it takes me 3 hours. How should I price it?",
    "I'm stuck, what should I do?": "I've sold shoes from my stall in Kumasi for a year. "
                                    "Sales are flat and I don't know what to focus on.",
    "Find funding for my farm": "I run a poultry farm near Nakuru and need 500,000 shillings "
                                "to build a second chicken house. Where can I find the money?",
    "Make me rich": "I'm good at stuff. Make me rich.",
}

MODE_LABELS = {
    "team": "Team: Router, then specialist",
    "single": "Single call",
}

FUNDING_LABELS = {
    "test": "Test list: FICTIONAL funders (funding-sources-test.md)",
    "real": "Real list (funding-sources.md)",
}
FICTIONAL_WARNING = ("**FICTIONAL TEST LIST in use.** Funders named in replies come from "
                     "knowledge/funding-sources-test.md and do not exist. For demos and "
                     "tests only: never give these names to a real entrepreneur.")

PRIORITY_COLOURS = {"P1": "#d32f2f", "P2": "#ef6c00", "P3": "#1565c0", "P4": "#757575"}
PRIORITY_NAMES = {"P1": "Urgent", "P2": "High", "P3": "Normal", "P4": "Learning"}


# ---------- helpers ----------

def setting(name):
    """A setting from Streamlit secrets, else an environment variable, else None."""
    try:
        value = st.secrets.get(name)
    except (StreamlitSecretNotFoundError, FileNotFoundError):
        value = None   # no secrets.toml (normal when running locally)
    if value in (None, ""):
        value = os.environ.get(name)
    return str(value).strip() if value not in (None, "") else None


def password_ok():
    """Ask for st.secrets["APP_PASSWORD"] (or the APP_PASSWORD environment variable) once
    per session. True when the page may show. If no password is configured, the app stays
    open and says so."""
    expected = setting("APP_PASSWORD")
    if not expected:
        st.warning("No APP_PASSWORD is set, so anyone who can open this page can use it. "
                   "Fine on your own computer; set one in Streamlit secrets before sharing "
                   "a public link.", icon="🔓")
        return True
    if st.session_state.get("signed_in"):
        return True
    with st.form("sign_in"):
        entered = st.text_input("Password", type="password")
        if st.form_submit_button("Enter"):
            if hmac.compare_digest(entered.encode("utf-8"), expected.encode("utf-8")):
                st.session_state["signed_in"] = True
                st.rerun()
            st.error("Wrong password.")
    return False


def question_limit():
    try:
        return max(1, int(setting("MAX_QUESTIONS_PER_SESSION") or DEFAULT_QUESTION_LIMIT))
    except ValueError:
        return DEFAULT_QUESTION_LIMIT


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def funding_in_use():
    return st.session_state.get("funding", DEFAULT_FUNDING)


def show_funding_label(funding):
    """Which funding list is in use; a warning when it is the fictional test list."""
    if funding == "test":
        st.warning(FICTIONAL_WARNING, icon="⚠️")
    else:
        st.caption(f"Funding list: {FUNDING_LABELS['real']}")


def ask_companion(request, mode, prompt_file, model, guardrail_on, funding):
    """One request through the Companion: handle_request() from assistant.py, exactly as the
    command line runs it (the team, or a single call with prompt_file; one retry if a reply
    is not valid JSON; output_guardrail() unless switched off for a demo), and one line in
    capstone/runs/log.jsonl. Returns a dict for the page, or raises. If the reply is still
    not valid JSON, the raw text is shown instead."""
    client = anthropic.Anthropic(api_key=load_api_key())
    run = handle_request(request, model, mode, prompt_file, client, funding, guardrail_on)
    input_flags = run["parsed"].pop("input_flags", []) if run["parsed"] else []
    prices = load_prices()
    cost = None
    if model in prices:
        in_price, out_price = prices[model]
        cost = (run["input_tokens"] * in_price + run["output_tokens"] * out_price) / 1_000_000
    prompt = ("router-prompt.txt + specialist-prompt.txt" if mode == "team"
              else Path(prompt_file).name)
    return {**run, "request": request, "model": model, "prompt": prompt,
            "guardrail_on": guardrail_on, "funding": funding, "input_flags": input_flags,
            "cost": cost}


def run_safely(request, mode, prompt_file, model, guardrail_on, funding):
    """ask_companion() with every error turned into a short message that never holds the key."""
    try:
        return ask_companion(request, mode, prompt_file, model, guardrail_on, funding), None
    except SystemExit:   # load_api_key() exits when there is no key
        return None, ("No API key found. Add ANTHROPIC_API_KEY to Streamlit secrets, set the "
                      "ANTHROPIC_API_KEY environment variable, or put it in API-Key.txt in "
                      "the folder above the repository.")
    except anthropic.AuthenticationError:
        return None, ("The API key was rejected (401). Check ANTHROPIC_API_KEY in Streamlit "
                      "secrets, the environment variable, or API-Key.txt.")
    except anthropic.NotFoundError:
        return None, f"Model not found: {model}"
    except anthropic.RateLimitError:
        return None, "Rate limited by the API (429). Try again in a moment."
    except anthropic.APIStatusError as e:
        return None, f"API error {e.status_code}."
    except anthropic.APIConnectionError:
        return None, "Could not reach the Anthropic API. Check your internet connection."
    except (RuntimeError, ValueError, FileNotFoundError) as e:
        # These come from assistant.py (refusal, max_tokens, missing prompt file) and never
        # hold the key; the key is never put in any message.
        return None, str(e)
    except Exception as e:   # anything unexpected: show only its type, never its text
        return None, f"Unexpected error ({type(e).__name__})."


def priority_badge(priority):
    p = str(priority).strip().upper()
    colour = PRIORITY_COLOURS.get(p, "#757575")
    label = f"{p} - {PRIORITY_NAMES[p]}" if p in PRIORITY_NAMES else (p or "No priority")
    return (f'<span style="background:{colour};color:white;padding:4px 12px;'
            f'border-radius:12px;font-weight:600;">{html.escape(label)}</span>')


def set_example(text):
    st.session_state["request"] = text


def guide_agents(guide_text):
    """(agent, what it handles) rows from the routing table in section 2 of the guide."""
    match = re.search(r"^## 2\..*?(?=^## 3\.)", guide_text, re.S | re.M)
    rows = []
    for line in (match.group(0) if match else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0].startswith("**"):
            rows.append((cells[0], cells[1]))
    return rows


# ---------- tab 1: Ask the Companion ----------

def show_result(run):
    parsed = run["parsed"]
    st.divider()
    if run.get("funding") == "test":
        st.warning("This reply was drafted with the **FICTIONAL test funding list**.", icon="⚠️")
    if parsed is None:
        st.error(f"The reply was not valid JSON ({run['error']}). Raw reply below.")
        st.code(run["text"] or "(empty)", language=None, wrap_lines=True)
    else:
        lead = parsed.get("lead_agent") or "-"
        supporting = parsed.get("supporting_agents") or []
        if isinstance(supporting, str):
            supporting = [supporting]
        st.markdown(priority_badge(parsed.get("priority", "")) +
                    f'&nbsp;&nbsp;<b>Lead agent:</b> {html.escape(str(lead))}'
                    f'&nbsp;&nbsp;<b>Supporting:</b> '
                    f'{html.escape(", ".join(map(str, supporting)) or "none")}',
                    unsafe_allow_html=True)

        if not run["guardrail_on"]:
            st.info("Guardrail is OFF (demo mode): this reply was not checked.")
        held = parsed.get("held_because") or []
        if held:
            st.warning("**Held for human advisor review**\n\n" +
                       "\n".join(f"- {reason}" for reason in held))
        elif parsed.get("needs_human"):
            st.warning("**Human advisor review required** (the Companion flagged this request).")
        if parsed.get("refused"):
            st.error("**Refused.** The Companion declined this request; the reply explains "
                     "why and offers a safe alternative.")
        if run["input_flags"]:
            st.caption("Input flags: " + ", ".join(run["input_flags"]))

        reply = str(parsed.get("reply", ""))
        st.subheader("Draft reply")
        with st.container(border=True):
            st.markdown(reply)
        with st.expander("Copy draft"):
            st.caption("Use the copy icon in the top-right corner of the box. Draft-only: "
                       "nothing is sent. Review it before you use it.")
            st.code(reply, language=None, wrap_lines=True)

    cols = st.columns(4)
    cols[0].metric("Input tokens", f"{run['input_tokens']:,}")
    cols[1].metric("Output tokens", f"{run['output_tokens']:,}")
    cols[2].metric("Seconds", f"{run['seconds']:.2f}")
    cols[3].metric("Cost", f"${run['cost']:.5f}" if run["cost"] is not None else "n/a")
    note = (f"Model: {run['model']} | {MODE_LABELS[run['mode']]} | Prompt: {run['prompt']} | "
            f"Funding list: {FUNDING_LABELS.get(run.get('funding'), '-')} | "
            f"{run['calls']} Claude call(s); tokens, seconds and cost are totals")
    st.caption(note + f" | Logged at {run['timestamp']} | Cost from week-07/prices.csv")
    routing = run.get("routing")
    if routing:
        with st.expander("Router's decision (team step 1)"):
            st.json(routing)


def ask_tab():
    st.write("Type a business request, or start from an example. The Companion drafts a "
             "reply for you to review: it never sends anything.")
    cols = st.columns(len(EXAMPLES))
    for col, (label, text) in zip(cols, EXAMPLES.items()):
        col.button(label, on_click=set_example, args=(text,), use_container_width=True)

    request = st.text_area("Your request", key="request", height=120,
                           placeholder="How should I price my cakes?")

    c0, c1, c2, c3, c4 = st.columns([2, 1.8, 2, 2.4, 1.1])
    mode = c0.selectbox("How it answers", list(MODE_LABELS), format_func=MODE_LABELS.get,
                        help="Team: the Router picks the specialist, then that specialist "
                             "writes the reply (two Claude calls).")
    model = c1.selectbox("Model", MODELS, index=MODELS.index(MODEL) if MODEL in MODELS else 0)
    prompts = sorted(p.name for p in CAPSTONE_DIR.glob("assistant-prompt*.txt"))
    prompt_name = c2.selectbox("Prompt (single call)", prompts,
                               index=prompts.index(DEFAULT_PROMPT_NAME)
                               if DEFAULT_PROMPT_NAME in prompts else 0,
                               disabled=mode == "team",
                               help="Used only by the single call. assistant-prompt-v2.txt is "
                                    "the one with all nine agents.")
    funding = c3.selectbox("Funding list", list(FUNDING_LABELS), key="funding",
                           index=list(FUNDING_LABELS).index(DEFAULT_FUNDING),
                           format_func=FUNDING_LABELS.get,
                           help="Used by the team and by assistant-prompt-v2.txt.")
    guardrail_on = c4.toggle("Guardrail", value=True,
                             help="Turn off only for demos, to show what the guardrail catches.")

    show_funding_label(funding)

    limit = question_limit()
    asked = st.session_state.get("questions_asked", 0)
    at_limit = asked >= limit
    if st.button("Ask the Companion", type="primary",
                 disabled=not request.strip() or at_limit):
        st.session_state["questions_asked"] = asked + 1
        with st.spinner("Drafting a reply..."):
            run, error = run_safely(request.strip(), mode, str(CAPSTONE_DIR / prompt_name),
                                    model, guardrail_on, funding)
        st.session_state["last_run"] = run
        st.session_state["last_error"] = error

    asked = st.session_state.get("questions_asked", 0)
    if asked >= limit:
        st.info(f"You have used all {limit} questions for this session. The cap protects the "
                "API budget; the Evaluation results and About tabs still work.")
    else:
        st.caption(f"Questions this session: {asked} of {limit}. Each one is a paid Claude call.")

    if st.session_state.get("last_error"):
        st.error(st.session_state["last_error"])
    elif st.session_state.get("last_run"):
        show_result(st.session_state["last_run"])


# ---------- tab 2: Evaluation results ----------

def results_tab():
    st.caption("Read from saved files. This tab makes no API calls.")
    st.header("Week 7: model comparison")
    figures = read_text(FIGURES_FILE)
    if figures:
        with st.container(border=True):
            st.markdown(figures)
    else:
        st.info("week-07/figures.md not found. Run week-07/figures.py to create it.")

    st.header("Week 6: evaluation summaries")
    files = [f for f in sorted(WEEK06_RUNS.glob("summary-*.md")) if f.name not in HIDDEN_SUMMARIES]
    files += sorted(WEEK06_RUNS.glob("comparison.md"))
    if not files:
        st.info("No summaries found in week-06/runs.")
        return
    choice = st.selectbox("Summary", [f.name for f in files])
    with st.container(border=True):
        st.markdown(read_text(WEEK06_RUNS / choice) or "")


# ---------- tab 3: About Baobab ----------

def about_tab():
    st.header("Business context")
    context = read_text(BUSINESS_CONTEXT)
    if context:
        # Each "Label: text" line is its own paragraph in the file.
        st.markdown("\n\n".join(re.sub(r"^([A-Za-z ]+):", r"**\1:**", line)
                                for line in context.splitlines() if line.strip()))

    guide = read_text(GUIDE_FILE) or ""
    agents = guide_agents(guide)
    st.header(f"The {len(agents)} specialist agents")
    st.caption("From the routing table in knowledge/advisory-guide.md. The Router picks one "
               "lead agent and up to two supporting agents for each request.")
    st.markdown("| Agent | Handles |\n|---|---|\n" +
                "\n".join(f"| {name} | {handles} |" for name, handles in agents))

    st.header("Business Advisory Guide")
    with st.expander("Read the full guide (knowledge/advisory-guide.md)"):
        st.markdown(guide or "Guide not found.")
    funding = funding_in_use()
    path = FUNDING_FILES[funding]
    st.header("Funding sources in use")
    show_funding_label(funding)
    st.caption("Change the list on the Ask the Companion tab.")
    with st.expander(f"Read the list (knowledge/{path.name})"):
        st.markdown(read_text(path) or f"{path.name} not found.")


# ---------- page ----------

def main():
    st.set_page_config(page_title="Baobab AI Entrepreneur Companion", page_icon="🌳",
                       layout="wide")
    st.title("🌳 Baobab Business Hub: AI Entrepreneur Companion")
    st.caption("Draft-only: every reply is a draft for an entrepreneur or advisor to review.")
    if not password_ok():
        st.stop()
    tab1, tab2, tab3 = st.tabs(["Ask the Companion", "Evaluation results", "About Baobab"])
    with tab1:
        ask_tab()
    with tab2:
        results_tab()
    with tab3:
        about_tab()


main()
