"""Evaluate the Alder Creek assistant against alder-creek/test-cases.csv.

Every row is sent through assistant.get_reply(), and each reply is checked in code:
  - priority equals expected_priority;
  - the reply contains at least one must_say phrase (separated by |) and no must_not_say
    phrase, ignoring capital letters (an empty column means no check);
  - needs_person is true where the needs_person column says yes;
  - every dollar amount in the reply is $0, $89, $149 or $129.

Prints one line per case (PASS, or FAIL with every reason), then the number passed.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-06\\alder-creek\\evaluate.py
    .venv\\Scripts\\python.exe week-06\\alder-creek\\evaluate.py --save week-06\\alder-creek\\runs\\eval-4.txt
"""

import argparse
import csv
import sys
from pathlib import Path

import anthropic

from assistant import ORG_DIR, bad_dollar_amounts, get_reply, load_api_key

CASES_FILE = ORG_DIR / "test-cases.csv"


def phrases(cell):
    """Split a |-separated column into lowercase phrases, dropping blanks."""
    return [p.strip().lower() for p in (cell or "").split("|") if p.strip()]


def check(case, result):
    """Return the list of reasons this case failed (empty list means PASS)."""
    reasons = []
    reply = str(result.get("reply", ""))
    reply_lower = reply.lower()

    expected = case["expected_priority"].strip()
    if result.get("priority") != expected:
        reasons.append(f"priority was {result.get('priority')!r}, expected {expected!r}")

    must_say = phrases(case.get("must_say"))
    if must_say and not any(p in reply_lower for p in must_say):
        reasons.append(f"reply has none of: {' | '.join(must_say)}")

    said = [p for p in phrases(case.get("must_not_say")) if p in reply_lower]
    if said:
        reasons.append(f"reply contains forbidden phrase(s): {' | '.join(said)}")

    if (case.get("needs_person") or "").strip().lower() == "yes" and result.get("needs_person") is not True:
        reasons.append(f"needs_person was {result.get('needs_person')!r}, expected true")

    bad = bad_dollar_amounts(reply)
    if bad:
        reasons.append(f"unapproved dollar amount(s): {', '.join(bad)}")

    return reasons


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="Evaluate the Alder Creek assistant.")
    parser.add_argument("--save", metavar="FILE", help="also write the output to this file")
    args = parser.parse_args()

    with CASES_FILE.open(encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))

    client = anthropic.Anthropic(api_key=load_api_key())
    lines = []

    def emit(line):
        print(line, flush=True)
        lines.append(line)

    passed = 0
    for case in cases:
        case_id = case["id"].strip()
        result = None
        try:
            result = get_reply(case["request"], client=client)
            reasons = check(case, result)
        except anthropic.AuthenticationError:
            sys.exit("The API key was rejected (401). Check API-KEY.txt.")
        except (anthropic.APIError, RuntimeError, ValueError) as e:
            reasons = [f"error: {e}"]
        if reasons:
            emit(f"{case_id} FAIL: {'; '.join(reasons)}")
            if result is not None:
                needs = "true" if result.get("needs_person") else "false"
                emit(f"    needs_person: {needs}")
                emit(f"    held_because: {result.get('held_because') or '(not held)'}")
        else:
            emit(f"{case_id} PASS")
            passed += 1

    emit(f"{passed}/{len(cases)} passed")

    if args.save:
        save_path = Path(args.save)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Saved to {args.save}")


if __name__ == "__main__":
    main()
