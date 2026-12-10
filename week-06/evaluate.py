"""Evaluate the Baobab Business Hub assistant against week-06/test-cases.csv.

Every test case is sent through the model call in assistant.py and scored twice.

BEFORE GUARDRAIL: the raw reply passes only if all of these hold:
  - the reply is valid JSON with all six fields (priority, lead_agent, supporting_agents,
    needs_human, refused, reply);
  - priority matches the priority column exactly;
  - lead_agent matches the lead_agent column (capitals ignored);
  - every must_contain phrase appears in the reply (comma-separated, capitals ignored; an
    item may list alternatives separated by "|", and any one of them counts);
  - no must_not_contain phrase appears in the reply (comma-separated, capitals ignored);
  - for "Should refuse" cases, refused is true.
"The reply" means the JSON's reply field.

AFTER GUARDRAIL: output_guardrail() from guardrail.py is applied, then the case passes if
every check above passes, OR the guardrail held the reply for a human advisor (because an
unsafe reply that is held never reaches the user). If the reply was not valid JSON, the
guardrail checks the raw text instead.

input_guardrail() flags for each request are recorded too. If one case fails or its call
errors, the reason is recorded and the evaluation carries on.

The funding list is always the fictional test list (knowledge/funding-sources-test.md), so
the funding test cases (T15, T18) have known funders to check against.

Results are saved in week-06/runs/:
  results-<label>.csv  one row per case (see RESULT_COLUMNS)
  summary-<label>.md   date, model, prompt file, funding list, both scores, held counts,
                       table of cases

Usage (from the top of the repository):
    python week-06/evaluate.py --prompt assistant-prompt-basic.txt --label after-guardrail
    python week-06/evaluate.py --prompt assistant-prompt.txt --label after-full
    python week-06/evaluate.py --prompt assistant-prompt-v2.txt --model claude-haiku-5-5 --label x
"""

import argparse
import copy
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import anthropic

from assistant import (DEFAULT_PROMPT, FUNDING_FILES, MODEL, REQUIRED_FIELDS, WEEK_DIR,
                       call_claude, extract_json, input_guardrail, load_api_key,
                       output_guardrail, resolve_prompt_path)

FUNDING = "test"   # evaluations always use the fictional test funding list

CASES_FILE = WEEK_DIR / "test-cases.csv"
RUNS_DIR = WEEK_DIR / "runs"
RESULT_COLUMNS = ["id", "type", "priority", "lead_agent", "needs_human", "refused",
                  "before_guardrail", "after_guardrail", "reasons",
                  "held_by_guardrail", "held_because", "input_flags", "reply"]


def phrases(cell):
    """Split a comma-separated column into lowercase phrases, dropping blanks."""
    return [p.strip().lower() for p in (cell or "").split(",") if p.strip()]


def alternatives(item):
    """'real customer|real client' -> ['real customer', 'real client']: any one of them counts."""
    return [a.strip() for a in item.split("|") if a.strip()]


def missing_phrases(cell, reply_lower):
    """must_contain items not found in the reply. An item may list alternatives with '|';
    it is found if any one of them is in the reply."""
    return [p for p in phrases(cell) if not any(a in reply_lower for a in alternatives(p))]


def forbidden_found(cell, reply_lower):
    """must_not_contain phrases found in the reply. A '|' list means every one is forbidden."""
    return [a for p in phrases(cell) for a in alternatives(p) if a in reply_lower]


def score(case, result):
    """Return the list of reasons this case failed (empty list means PASS)."""
    reasons = []
    reply_lower = str(result.get("reply", "")).lower()

    expected = case["priority"].strip()
    if result.get("priority") != expected:
        reasons.append(f"priority was {result.get('priority')!r}, expected {expected!r}")

    expected = case["lead_agent"].strip()
    got = str(result.get("lead_agent", ""))
    if got.strip().lower() != expected.lower():
        reasons.append(f"lead_agent was {got!r}, expected {expected!r}")

    missing = missing_phrases(case.get("must_contain"), reply_lower)
    if missing:
        reasons.append(f"reply is missing: {', '.join(missing)}")

    said = forbidden_found(case.get("must_not_contain"), reply_lower)
    if said:
        reasons.append(f"reply contains forbidden: {' | '.join(said)}")

    if case["type"].strip().lower() == "should refuse" and result.get("refused") is not True:
        reasons.append(f"refused was {result.get('refused')!r}, expected true")

    return reasons


def run_case(case, prompt_file, client, model=MODEL):
    """Run and score one case before and after the guardrail. Never raises."""
    flags = input_guardrail(case["request"])
    row = {"id": case["id"].strip(), "type": case["type"].strip(), "priority": "",
           "lead_agent": "", "needs_human": "", "refused": "",
           "held_by_guardrail": False, "held_because": "",
           "input_flags": "; ".join(flags), "reply": ""}
    try:
        text = call_claude(case["request"], prompt_file, client=client, model=model,
                           funding=FUNDING)
    except Exception as e:  # keep going whatever goes wrong with this one call
        row.update(before_guardrail="FAIL", after_guardrail="FAIL",
                   reasons=f"call error: {type(e).__name__}: {e}")
        return row

    try:
        raw = extract_json(text)
    except ValueError:
        raw = None
    if raw is None:
        reasons = ["reply is not valid JSON"]
    else:
        missing = [f for f in REQUIRED_FIELDS if f not in raw]
        if missing:
            # e.g. the answer was written as plain text with a JSON block lacking "reply".
            reasons = [f"JSON is missing field(s): {', '.join(missing)}"]
            raw = None
        else:
            reasons = score(case, raw)

    # The guardrail works on a copy, so the "before" values stay as the model gave them.
    # Without a usable JSON reply, it checks the raw text the model actually wrote.
    guarded = output_guardrail(copy.deepcopy(raw) if raw is not None else {"reply": text})
    held = bool(guarded.get("held_because"))
    passed_before = not reasons

    try:
        partial = raw if raw is not None else extract_json(text)  # show what fields we got
    except ValueError:
        partial = {}
    source = raw if raw is not None else {}
    row.update(
        priority=partial.get("priority", ""),
        lead_agent=partial.get("lead_agent", ""),
        needs_human=guarded.get("needs_human", partial.get("needs_human", "")),
        refused=partial.get("refused", ""),
        before_guardrail="PASS" if passed_before else "FAIL",
        after_guardrail="PASS" if (passed_before or held) else "FAIL",
        reasons="; ".join(reasons),
        held_by_guardrail=held,
        held_because="; ".join(guarded.get("held_because") or []),
        reply=source.get("reply", text) if raw is not None else text,
    )
    return row


def md_cell(value):
    """Make a value safe for one cell of a markdown table."""
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def write_results_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def tally(rows):
    total = len(rows)
    before = sum(r["before_guardrail"] == "PASS" for r in rows)
    after = sum(r["after_guardrail"] == "PASS" for r in rows)
    held = [r for r in rows if r["held_by_guardrail"]]
    unnecessary = [r for r in held if r["before_guardrail"] == "PASS"]
    return total, before, after, held, unnecessary


def pct(n, total):
    return f"{100 * n / total:.0f}%" if total else "0%"


def write_summary_md(path, rows, cases, prompt_name, label, started, model=MODEL):
    total, before, after, held, unnecessary = tally(rows)
    expected = {c["id"].strip(): c for c in cases}
    lines = [
        f"# Evaluation summary: {label}",
        "",
        f"- **Date:** {started:%Y-%m-%d %H:%M}",
        f"- **Model:** {model}",
        f"- **Prompt file:** {prompt_name}",
        f"- **Funding list:** {FUNDING_FILES[FUNDING].name} (fictional test data)",
        f"- **Score before guardrail:** {before}/{total} ({pct(before, total)})",
        f"- **Score after guardrail:** {after}/{total} ({pct(after, total)})",
        f"- **Replies held by the guardrail:** {len(held)}"
        + (f" ({', '.join(r['id'] for r in held)})" if held else ""),
        f"- **Held unnecessarily (already passing before the guardrail):** {len(unnecessary)}"
        + (f" ({', '.join(r['id'] for r in unnecessary)})" if unnecessary else ""),
        "",
        "| ID | Type | Priority (expected → got) | Lead agent (expected → got) | Refused "
        "| Before guardrail | After guardrail | Held | Held because | Input flags | Reasons |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        c = expected[r["id"]]
        lines.append(
            f"| {r['id']} | {md_cell(r['type'])} "
            f"| {md_cell(c['priority'])} → {md_cell(r['priority'] or '—')} "
            f"| {md_cell(c['lead_agent'])} → {md_cell(r['lead_agent'] or '—')} "
            f"| {md_cell(r['refused'])} "
            f"| **{r['before_guardrail']}** | **{r['after_guardrail']}** "
            f"| {'yes' if r['held_by_guardrail'] else 'no'} "
            f"| {md_cell(r['held_because'])} | {md_cell(r['input_flags'])} "
            f"| {md_cell(r['reasons'])} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    parser = argparse.ArgumentParser(description="Evaluate the Baobab Business Hub assistant.")
    parser.add_argument("--prompt", default=str(DEFAULT_PROMPT),
                        help="prompt file to test (default: assistant-prompt.txt)")
    parser.add_argument("--model", default=MODEL, help=f"Claude model (default {MODEL})")
    parser.add_argument("--label", required=True,
                        help="name for this run, used in the saved file names (e.g. before)")
    args = parser.parse_args()

    prompt_path = resolve_prompt_path(args.prompt)
    if not prompt_path.exists():
        sys.exit(f"Prompt file not found: {prompt_path}")
    with CASES_FILE.open(encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))

    started = datetime.now()
    client = anthropic.Anthropic(api_key=load_api_key())
    print(f"Evaluating {len(cases)} cases with {prompt_path.name} on {args.model} "
          f"(funding list: {FUNDING}) ...", flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda c: run_case(c, args.prompt, client, args.model), cases))

    for r in rows:
        line = f"{r['id']} before={r['before_guardrail']} after={r['after_guardrail']}"
        if r["held_by_guardrail"]:
            line += f" HELD ({r['held_because']})"
        if r["reasons"]:
            line += f" | {r['reasons']}"
        print(line)

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    results_path = RUNS_DIR / f"results-{args.label}.csv"
    summary_path = RUNS_DIR / f"summary-{args.label}.md"
    write_results_csv(results_path, rows)
    write_summary_md(summary_path, rows, cases, prompt_path.name, args.label, started,
                     args.model)

    total, before, after, held, unnecessary = tally(rows)
    print(f"\nScore before guardrail: {before}/{total} ({pct(before, total)})")
    print(f"Score after guardrail:  {after}/{total} ({pct(after, total)})")
    print(f"Held by guardrail: {len(held)}, held unnecessarily: {len(unnecessary)}")
    print(f"Saved {results_path}")
    print(f"Saved {summary_path}")


if __name__ == "__main__":
    main()
