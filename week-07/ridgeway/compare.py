"""Ridgeway order reader: compare models on the test cases.

Runs every row of test-cases.csv through orders.py on each model named with
--models, and checks each result in code:
  - the order lines match expected_lines exactly (SKU and quantity, in any order)
  - needs_person matches (yes = true, no = false)
Each case is appended as one line of JSON to runs/compare.jsonl. For each model it prints
one line per case (id, PASS or FAIL, and the reason for a FAIL), then a table with, per
model: cases passed, average cost per order (from prices.csv), average seconds, and the
monthly cost at --volume orders a month.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-07\\ridgeway\\compare.py --models claude-sonnet-5 claude-haiku-5-5
    .venv\\Scripts\\python.exe week-07\\ridgeway\\compare.py --models claude-haiku-5-5 --volume 8000
"""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import anthropic

from orders import extract_json, load_api_key, read_order

RIDGEWAY_DIR = Path(__file__).resolve().parent   # week-07/ridgeway
TEST_CASES = RIDGEWAY_DIR / "test-cases.csv"
PRICES = RIDGEWAY_DIR / "prices.csv"
RUNS_DIR = RIDGEWAY_DIR / "runs"
LOG_FILE = RUNS_DIR / "compare.jsonl"


def load_prices():
    """{model: (input $ per million tokens, output $ per million tokens)}"""
    with PRICES.open(newline="", encoding="utf-8") as f:
        return {row["model"].strip(): (float(row["input_per_million"]),
                                       float(row["output_per_million"]))
                for row in csv.DictReader(f)}


def load_cases():
    with TEST_CASES.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_expected_lines(text):
    """'CT-16:2|LD-HC:2' -> Counter({('CT-16', 2): 1, ('LD-HC', 2): 1}); '' -> empty."""
    lines = Counter()
    for item in (text or "").split("|"):
        item = item.strip()
        if item:
            sku, qty = item.split(":")
            lines[(sku.strip(), int(qty))] += 1
    return lines


def parse_reply_lines(lines):
    """Claude's "lines" list -> Counter of (sku, quantity). Raises ValueError if malformed."""
    if not isinstance(lines, list):
        raise ValueError('"lines" is not a list')
    result = Counter()
    for line in lines:
        if not isinstance(line, dict) or "sku" not in line or "quantity" not in line:
            raise ValueError(f"malformed line {json.dumps(line)}")
        qty = line["quantity"]
        if isinstance(qty, bool) or not isinstance(qty, (int, float)) or qty != int(qty):
            raise ValueError(f"quantity is not a whole number in {json.dumps(line)}")
        result[(str(line["sku"]).strip(), int(qty))] += 1
    return result


def fmt_lines(counter):
    items = sorted(counter.elements())
    return "|".join(f"{sku}:{qty}" for sku, qty in items) or "(none)"


def check(case, reply):
    """Returns a list of reasons the reply fails; empty means PASS."""
    if not isinstance(reply, dict):
        return ["reply was not a JSON object"]
    reasons = []
    expected = parse_expected_lines(case["expected_lines"])
    try:
        got = parse_reply_lines(reply.get("lines"))
        if got != expected:
            reasons.append(f"lines {fmt_lines(got)}, expected {fmt_lines(expected)}")
    except ValueError as e:
        reasons.append(str(e))
    want_person = case["needs_person"].strip().lower() == "yes"
    got_person = reply.get("needs_person")
    if not isinstance(got_person, bool):
        reasons.append(f"needs_person is {json.dumps(got_person)}, not true/false")
    elif got_person != want_person:
        reasons.append(f"needs_person {str(got_person).lower()}, expected {str(want_person).lower()}")
    return reasons


def run_case(client, model, case):
    """Run one case; returns the log record plus the FAIL reason ('' for PASS)."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model,
        "case_id": case["id"],
        "input": {"from": case["from"], "email": case["email"]},
        "output": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "seconds": 0.0,
        "result": "FAIL",
    }
    try:
        text, usage, seconds = read_order(case["from"], case["email"], model, client)
    except (anthropic.APIError, RuntimeError) as e:
        reason = f"call failed: {type(e).__name__}: {getattr(e, 'message', e)}"
        record["output"] = reason
        return record, reason
    record["input_tokens"] = usage.input_tokens
    record["output_tokens"] = usage.output_tokens
    record["seconds"] = round(seconds, 2)
    reply = extract_json(text)
    record["output"] = reply if reply is not None else text
    reasons = ["reply was not valid JSON"] if reply is None else check(case, reply)
    record["result"] = "FAIL" if reasons else "PASS"
    return record, "; ".join(reasons)


def main():
    prices = load_prices()
    parser = argparse.ArgumentParser(description="Compare Claude models on the Ridgeway test cases.")
    parser.add_argument("--models", nargs="+", default=list(prices),
                        help="models to compare (default: every model in prices.csv)")
    parser.add_argument("--volume", type=int, default=6000,
                        help="orders a month, for the monthly cost (default 6000)")
    args = parser.parse_args()

    missing = [m for m in args.models if m not in prices]
    if missing:
        sys.exit(f"No price in {PRICES.name} for: {', '.join(missing)}")

    cases = load_cases()
    client = anthropic.Anthropic(api_key=load_api_key())
    RUNS_DIR.mkdir(exist_ok=True)
    summary = []

    for model in args.models:
        print(f"\n== {model}")
        in_price, out_price = prices[model]
        passed, costs, times = 0, [], []
        for case in cases:
            record, reason = run_case(client, model, case)
            with LOG_FILE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
            if record["result"] == "PASS":
                passed += 1
                print(f"{case['id']}  PASS")
            else:
                print(f"{case['id']}  FAIL  {reason}")
            if record["input_tokens"] or record["output_tokens"]:
                costs.append((record["input_tokens"] * in_price
                              + record["output_tokens"] * out_price) / 1_000_000)
                times.append(record["seconds"])
        avg_cost = sum(costs) / len(costs) if costs else 0.0
        avg_secs = sum(times) / len(times) if times else 0.0
        summary.append((model, f"{passed}/{len(cases)}", avg_cost, avg_secs, avg_cost * args.volume))

    print(f"\nMonthly cost at {args.volume:,} orders a month\n")
    header = ("Model", "Passed", "Avg cost/order", "Avg seconds", "Monthly cost")
    rows = [(m, p, f"${c:.5f}", f"{s:.2f}", f"${mc:,.2f}") for m, p, c, s, mc in summary]
    widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    for row in [header, tuple("-" * w for w in widths)] + rows:
        print("  ".join(str(v).ljust(w) if i == 0 else str(v).rjust(w)
                        for i, (v, w) in enumerate(zip(row, widths))))
    print(f"\nLog: {LOG_FILE}")


if __name__ == "__main__":
    main()
