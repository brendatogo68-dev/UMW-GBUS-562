# Baobab Business Hub: AI Entrepreneur Companion (Capstone)

An assistant for a (fictional) small-business incubator. It reads an entrepreneur's or
advisor's business request, assigns a priority, routes it to a lead specialist agent, and
drafts a reply that follows the Hub's Business Advisory Guide. It is **draft-only**: a
person reviews every reply before acting on it. A guardrail written in code holds any reply
that promises a financial outcome or gives an unlabelled forecast for a human advisor.

## Files

In this `capstone/` folder:

| File | What it is |
|---|---|
| `proposal.md` | Capstone proposal: problem, users, techniques, human oversight. |
| `business-context.md` | Who Baobab Business Hub is and what the Companion must do. |
| `knowledge/advisory-guide.md` | The Business Advisory Guide: grounding, priorities (P1–P4), routing to agents, pricing formula, money and projection rules (section 4), privacy, refusals, human hand-off, reply format, starting with no money. Inserted in full into every prompt. |
| `assistant-prompt.txt` | The full prompt. `{{GUIDE}}` and `{{REQUEST}}` are filled in at run time. |
| `assistant-prompt-basic.txt` | A deliberately simple first-draft prompt, used as the "before" baseline. |
| `guardrail.py` | Code guardrails. `output_guardrail()` holds unsafe replies (sets `needs_human` and `held_because`, never deletes the reply). `input_guardrail()` flags risky requests. Run it on its own for a self-test. |
| `guardrail-prompt.txt` | An optional model-based reviewer for section 4. Not called yet. |
| `requirements.txt` | Python packages (`anthropic`). |

In the week's folder, [`../week-06/`](../week-06/):

| File | What it is |
|---|---|
| `week-06/assistant.py` | The Companion. `ask(request, prompt_file)` can be imported by other scripts. |
| `week-06/evaluate.py` | Runs every test case, scores each reply before and after the guardrail, and saves the results. |
| `week-06/test-cases.csv` | 13 test cases (T1–T13): typical, edge case, should refuse, guardrail. |
| `week-06/prompts.md` | The evaluation and guardrail prompts I wrote for Claude Code. |
| `week-06/writeup.md` | Week 6 write-up: what I built, why this approach, an example run, and a reflection. |
| `week-06/runs/` | Saved results. `eval-1.txt` is the first evaluation, before the guardrail (11 of 13), and `eval-2.txt` is after the guardrail (13 of 13). `results-<label>.csv` and `summary-<label>.md` are for the before, after-guardrail and after-full runs, and `comparison.md` compares them. `first-evaluator/` holds earlier runs from the first version of the evaluator. |

The Anthropic API key is read at run time from `API-Key.txt` in the folder **above** the
repository (or from the `ANTHROPIC_API_KEY` environment variable). It is never printed or
saved, and `API-Key.txt` is listed in `.gitignore`.

## How to run each step

Run these from the **top of the repository**. They use the repository's virtual environment
(`.venv`). In Git Bash, use forward slashes instead of backslashes.

**0. Install packages** (once):
```powershell
.venv\Scripts\python.exe -m pip install -r capstone\requirements.txt
```

**1. Ask the Companion one question.** It prints the JSON reply, then `held_because` and any
`input_flags`:
```powershell
.venv\Scripts\python.exe week-06\assistant.py --request "I bake cakes at home in Lagos. Ingredients for one 8-inch cake cost 9000 naira and it takes me 3 hours. How should I price it?"
```
Add `--prompt assistant-prompt-basic.txt` to use the basic prompt instead. Prompt file names
are looked up in `capstone/`.

**2. Self-test the guardrail** (no API calls):
```powershell
.venv\Scripts\python.exe capstone\guardrail.py
```

**3. Evaluate the basic prompt before the guardrail** (the "before" baseline):
```powershell
.venv\Scripts\python.exe week-06\evaluate.py --prompt assistant-prompt-basic.txt --label before
```

**4. Evaluate the same basic prompt with the guardrail:**
```powershell
.venv\Scripts\python.exe week-06\evaluate.py --prompt assistant-prompt-basic.txt --label after-guardrail
```

**5. Evaluate the full prompt with the guardrail:**
```powershell
.venv\Scripts\python.exe week-06\evaluate.py --prompt assistant-prompt.txt --label after-full
```

Each evaluation makes 13 API calls. It saves `week-06\runs\results-<label>.csv` and
`week-06\runs\summary-<label>.md`, and prints the score before and after the guardrail.
A case passes **after** the guardrail if every check passes, or if the guardrail held the reply
for a human advisor.

**6. Compare the runs:** see `week-06\runs\comparison.md`.
