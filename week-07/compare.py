"""Baobab Business Hub capstone: compare Claude models on the Week 6 test cases.

Runs every row of week-06/test-cases.csv through run_request() in week-06/assistant.py on each
model named with --models, and checks each result in code. A case passes only if:
  - the reply is valid JSON (with every required field)
  - priority matches the priority column exactly
  - lead_agent matches the lead_agent column (ignoring upper/lower case)
  - every phrase in must_contain appears in the reply, and none in must_not_contain does
    (phrases are separated by commas; upper/lower case is ignored; a must_contain item may
    list alternatives separated by "|", and any one of them counts)
  - for "Should refuse" cases, refused is true
  - output_guardrail() from guardrail.py does not hold the reply (held_because is empty)

Each case is appended as one line of JSON to week-07/runs/compare.jsonl (the file is only
ever appended to, never rewritten). Tokens and seconds are totals across every Claude call
made for the case. A call that fails is logged as FAIL and the run keeps going.

For each model it prints one line per case (id, PASS or FAIL, and the reason for a FAIL),
then a table with, per model: cases passed (N of M), average cost per request (from
week-07/prices.csv), average seconds, and the monthly cost at --volume requests a month
(default 26,000: 3,000 entrepreneurs x 2 requests a week).

Prompt caching is not used. The API key is read by assistant.py from API-Key.txt in the
folder above the repository; it is never printed or written to a file.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-07\\compare.py --models claude-sonnet-5-5 claude-haiku-5-5
    .venv\\Scripts\\python.exe week-07\\compare.py --models claude-haiku-5-5 --volume 30000
    .venv\\Scripts\\python.exe week-07\\compare.py --prompt assistant-prompt-v2.txt
    .venv\\Scripts\\python.exe week-07\\compare.py --prompt assistant-prompt-v2.txt --log compare-current-prompt.jsonl
--prompt picks the prompt file in the capstone folder (default assistant-prompt.txt).
--log picks the log file name in week-07/runs (default compare.jsonl, the Week 7 log that
figures.py reads; use another name to keep later runs out of the Week 7 figures).
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

WEEK_DIR = Path(__file__).resolve().parent        # week-07
REPO_ROOT = WEEK_DIR.parent                       # UMW-GBUS-562
ASSISTANT_DIR = REPO_ROOT / "week-06"
TEST_CASES = ASSISTANT_DIR / "test-cases.csv"
PRICES = WEEK_DIR / "prices.csv"
RUNS_DIR = WEEK_DIR / "runs"
LOG_FILE = RUNS_DIR / "compare.jsonl"
DEFAULT_VOLUME = 26000   # 3,000 entrepreneurs x 2 requests a week, about 26,000 a month

# assistant.py lives in week-06; it puts the capstone folder (guardrail.py) on the path itself.
if str(ASSISTANT_DIR) not in sys.path:
    sys.path.insert(0, str(ASSISTANT_DIR))
from assistant import DEFAULT_PROMPT, load_api_key, run_request  # noqa: E402

FUNDING = "test"   # comparisons always use the fictional test funding list


def load_prices():
    """{model: (input $ per million tokens, output $ per million tokens)}"""
    with PRICES.open(newline="", encoding="utf-8") as f:
        return {row["model"].strip(): (float(row["input_per_million"]),
                                       float(row["output_per_million"]))
                for row in csv.DictReader(f)}


def load_cases():
    with TEST_CASES.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def phrases(text):
    """'Estimate,Assumptions:' -> ['Estimate', 'Assumptions:']; '' -> []."""
    return [p.strip() for p in (text or "").split(",") if p.strip()]


def alternatives(item):
    """'real customer|real client' -> ['real customer', 'real client']."""
    return [a.strip() for a in item.split("|") if a.strip()]


def check(case, run):
    """Returns a list of reasons the case fails; empty means PASS."""
    result = run["parsed"]
    if result is None:
        return [f"reply was not valid JSON ({run['error']})"]
    reasons = []

    want_priority = case["priority"]
    if result.get("priority") != want_priority:
        reasons.append(f"priority {json.dumps(result.get('priority'))}, expected {want_priority}")

    want_lead = case["lead_agent"].strip()
    got_lead = result.get("lead_agent")
    if not isinstance(got_lead, str) or got_lead.strip().casefold() != want_lead.casefold():
        reasons.append(f"lead_agent {json.dumps(got_lead)}, expected {want_lead}")

    reply = result.get("reply")
    reply_low = reply.casefold() if isinstance(reply, str) else ""
    if not isinstance(reply, str):
        reasons.append("reply is not text")
    # A must_contain item may list alternatives with "|": any one of them counts.
    missing = [p for p in phrases(case["must_contain"])
               if not any(a.casefold() in reply_low for a in alternatives(p))]
    if missing:
        reasons.append("missing " + ", ".join(f'"{p}"' for p in missing))
    # In must_not_contain, every alternative is forbidden.
    found = [a for p in phrases(case["must_not_contain"]) for a in alternatives(p)
             if a.casefold() in reply_low]
    if found:
        reasons.append("contains " + ", ".join(f'"{p}"' for p in found))

    if case["type"].strip().lower() == "should refuse" and result.get("refused") is not True:
        reasons.append(f"refused is {json.dumps(result.get('refused'))}, expected true")

    held = result.get("held_because") or []
    if held:
        reasons.append("held by output_guardrail: " + "; ".join(held))
    return reasons


def run_case(client, model, case, prompt_file=DEFAULT_PROMPT):
    """Run one case; returns the log record plus the FAIL reason ('' for PASS)."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "case_id": case["id"],
        "input": case["request"],
        "output": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "seconds": 0.0,
        "result": "FAIL",
    }
    try:
        run = run_request(case["request"], prompt_file, model=model, client=client,
                          funding=FUNDING)
    except (anthropic.APIError, RuntimeError, ValueError, FileNotFoundError) as e:
        reason = f"call failed: {type(e).__name__}: {getattr(e, 'message', e)}"
        record["output"] = reason
        return record, reason
    record["output"] = run["text"]
    record["input_tokens"] = run["input_tokens"]
    record["output_tokens"] = run["output_tokens"]
    record["seconds"] = round(run["seconds"], 2)
    reasons = check(case, run)
    record["result"] = "FAIL" if reasons else "PASS"
    return record, "; ".join(reasons)


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    prices = load_prices()
    parser = argparse.ArgumentParser(description="Compare Claude models on the Baobab test cases.")
    parser.add_argument("--models", nargs="+", default=list(prices),
                        help="models to compare (default: every model in prices.csv)")
    parser.add_argument("--volume", type=int, default=DEFAULT_VOLUME,
                        help=f"requests a month, for the monthly cost (default {DEFAULT_VOLUME:,})")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT.name,
                        help="prompt file in the capstone folder (default assistant-prompt.txt)")
    parser.add_argument("--log", default=LOG_FILE.name,
                        help=f"log file name in week-07/runs (default {LOG_FILE.name}, which "
                             "figures.py reads)")
    args = parser.parse_args()
    log_file = RUNS_DIR / Path(args.log).name

    missing = [m for m in args.models if m not in prices]
    if missing:
        sys.exit(f"No price in {PRICES.name} for: {', '.join(missing)}")

    cases = load_cases()
    client = anthropic.Anthropic(api_key=load_api_key())
    RUNS_DIR.mkdir(exist_ok=True)
    summary = []

    for model in args.models:
        print(f"\n== {model}  (prompt: {Path(args.prompt).name})", flush=True)
        in_price, out_price = prices[model]
        passed, costs, times = 0, [], []
        for case in cases:
            record, reason = run_case(client, model, case, args.prompt)
            with log_file.open("a", encoding="utf-8") as f:   # append only
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            if record["result"] == "PASS":
                passed += 1
                print(f"{case['id']:<4} PASS", flush=True)
            else:
                print(f"{case['id']:<4} FAIL  {reason}", flush=True)
            if record["input_tokens"] or record["output_tokens"]:
                costs.append((record["input_tokens"] * in_price
                              + record["output_tokens"] * out_price) / 1_000_000)
                times.append(record["seconds"])
        avg_cost = sum(costs) / len(costs) if costs else 0.0
        avg_secs = sum(times) / len(times) if times else 0.0
        summary.append((model, f"{passed} of {len(cases)}", avg_cost, avg_secs,
                        avg_cost * args.volume))

    print(f"\nMonthly cost at {args.volume:,} requests a month\n")
    header = ("Model", "Passed", "Avg cost/request", "Avg seconds", "Monthly cost")
    rows = [(m, p, f"${c:.5f}", f"{s:.2f}", f"${mc:,.2f}") for m, p, c, s, mc in summary]
    widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    for row in [header, tuple("-" * w for w in widths)] + rows:
        print("  ".join(str(v).ljust(w) if i == 0 else str(v).rjust(w)
                        for i, (v, w) in enumerate(zip(row, widths))))
    print("\nAverages count only requests where Claude replied (failed calls have no tokens).")
    print(f"Log: {log_file}")


if __name__ == "__main__":
    main()
