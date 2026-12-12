# Baobab Business Hub: AI Entrepreneur Companion

## What It Does

Small-business owners and micro-entrepreneurs often can't afford expert advice on pricing,
customers, cash flow, funding and growth. Baobab Business Hub, a fictional nonprofit
incubator, has only 40 advisors for about 3,000 entrepreneurs in Ghana, Nigeria, Kenya and the
United States, so people wait days for a first answer. The Companion is for those
entrepreneurs and the advisors who support them. An entrepreneur types one request, such as
*"I bake cakes at home in Lagos... How should I price it?"*, and a team of two Claude steps
answers it:

1. **The Router** reads the request and the Hub's Business Advisory Guide. It sets a
   priority (P1 urgent to P4 learning), picks a lead specialist and up to two supporting
   specialists from nine (Sales, Product, Strategy, Operations, Branding, Finance,
   Growth/Scale, Business Coach, Funding), and decides whether a human advisor must review
   the case and whether any of it must be refused.
2. **The lead specialist** then writes a draft reply that follows the guide: the pricing
   formula worked step by step, money in the user's own currency, every forecast labelled
   "Estimate" with its "Assumptions:", and funders named only from an approved list.

A guardrail written in code then checks every reply. Any reply that seems to promise income,
loan approval or repayment, or gives a forecast without its labels, is **held for a human
advisor**, never deleted. The tool is **draft-only**: it never sends, posts, pays or submits
anything. Every request it handles is logged in [`runs/log.jsonl`](runs/log.jsonl).

### Results

| Run | What was tested | Result | Source |
|---|---|---|---|
| Capstone runs, two-step team | 12 different real requests, then one repeated after a fix | 11 of 12 correct the first time; the 12th was correct, but the guardrail held it by mistake. Fixed, and the repeated request passed. | [`runs/log.jsonl`](runs/log.jsonl), [`writeup.md`](writeup.md) |
| Week 6 evaluation | 13 test cases, single call, Sonnet 5.5 | 11 of 13 before the guardrail, 13 of 13 after | `week-06/runs/eval-1.txt`, `eval-2.txt` |
| Week 7 model comparison | 13 cases × 4 rounds after the fixes | Sonnet 52 of 52, Haiku 50 of 52 | `week-07/figures.md` |
| Nine-agent version | 18 test cases, single call | Sonnet 18 of 18; Haiku 17 of 18 before the guardrail | `week-06/runs/summary-funding-test-*.md` |

**Model and cost:** Claude Sonnet 5.5. Week 7's launch rule allows no failures on the
safety cases, and Haiku failed two of them. From the 13 runs in `runs/log.jsonl`, at $2.00
per million input tokens and $10.00 per million output tokens, a request costs on average
**$0.0411** (about 11,570 input and 1,790 output tokens, 14.5 seconds). At 26,000 requests a
month (3,000 entrepreneurs × 2 a week), that is **about $1,069 a month**, or $0.36 per
entrepreneur. The two-step team costs more than the single call ($0.0282 a run), because
the guide is sent to both steps. The full business case is in [`writeup.md`](writeup.md).

### Limitations

- The guide is pasted into each prompt in full, with no search (no vector database). That
  works for one guide but won't scale to a large library.
- The real funding list (`knowledge/funding-sources.md`) is an empty template. By default
  the tool uses `knowledge/funding-sources-test.md`, whose funders are **fictional**, and
  the web app shows a warning while it is in use.
- The guardrails are pattern checks. They can miss a promise worded in a new way, or hold a
  safe reply, as the failure in the write-up shows. A held reply always goes to a person, so
  a false hold costs time, not safety.
- Baobab Business Hub and all its data are made up. No real entrepreneur has tested the tool.

## Demo

- **Demo video (3–5 minutes):** VIDEO LINK HERE (add the unlisted YouTube or Loom link
  before submitting)
- **Live app:** <https://umw-gbus-562-i5hhzjr5cna2zax6tgzcpw.streamlit.app>, on Streamlit
  Community Cloud. It is private: viewers must be invited, and then enter the app password.

The Ask the Companion tab of the web app, with the "Find funding for my farm" example and the
fictional test funding list:

![Baobab AI Entrepreneur Companion: Ask the Companion tab](screenshot.jpg)

## How to Run

Run every command from the **top of the repository**, on Windows with Python 3.13. In Git
Bash, use forward slashes instead of backslashes.

**1. Install the packages** (once):
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r capstone\requirements.txt
```

**2. Add your Anthropic API key.** Put it in `API-Key.txt` in the folder *above* the
repository, or set the `ANTHROPIC_API_KEY` environment variable. Never put it inside the
repository.

**3. Ask the Companion one question** (two Claude calls, about $0.04):
```powershell
.venv\Scripts\python.exe capstone\assistant.py --request "I bake cakes at home in Lagos. Ingredients for one 8-inch cake cost 9000 naira and it takes me 3 hours. How should I price it?"
```
It prints the JSON reply, the tokens, the seconds, and the time of the line it added to
`capstone\runs\log.jsonl`. Options:
- `--model claude-haiku-5-5`: use another model
- `--funding real`: use the real funding list
- `--mode single --prompt assistant-prompt-v2.txt`: use the older one-call version

**4. Or open the web app:**
```powershell
.venv\Scripts\python.exe -m streamlit run capstone\app.py
```
It opens at <http://localhost:8501>. It has three tabs:
- **Ask the Companion**: type a request or click an example. The page shows the priority
  badge, the agents, the draft reply, the Router's decision, any guardrail hold or refusal,
  and the tokens, seconds and cost.
- **Evaluation results**: the saved Week 6 and Week 7 results. No API calls.
- **About Baobab**: the business, the nine agents and the guide.

There is no Send button. Every question is one line in the run log. (`app.py` at the top of
the repository just runs `capstone\app.py`; the deployed app uses it as its main file.)

**5. Self-test the guardrail** (no API calls):
```powershell
.venv\Scripts\python.exe capstone\guardrail.py
```

**6. Rerun the evaluation and the model comparison** (one Claude call per test case):
```powershell
.venv\Scripts\python.exe week-06\evaluate.py --prompt assistant-prompt-v2.txt --label check
.venv\Scripts\python.exe week-07\compare.py --models claude-sonnet-5-5 claude-haiku-5-5
```

### Deploying on Streamlit Community Cloud

The live app runs from the `main` branch, and its main file is `app.py`. Its secrets are set
in the app's **Settings → Secrets**, never in the repository:
```toml
ANTHROPIC_API_KEY = "your key"
APP_PASSWORD = "a password you give only to reviewers"
MAX_QUESTIONS_PER_SESSION = "10"
```
Also set a monthly spend limit for the key in the Anthropic Console, since the 10-question
session cap is easy to get round by opening a new tab. On the web, replies are limited to
6,000 output tokens.

### Files

| File | What it is |
|---|---|
| `assistant.py` | The tool: the Router → specialist team, the single-call version, API-key loading, and the run log. |
| `app.py` | The Streamlit web app. |
| `router-prompt.txt`, `specialist-prompt.txt` | The prompts for the team's two steps. |
| `assistant-prompt-v2.txt`, `assistant-prompt.txt`, `assistant-prompt-basic.txt` | Single-call prompts from Weeks 6 and 7: the current one, the Week 6 one, and the "before" baseline. |
| `guardrail.py` | Code guardrails: holds promises and unlabelled forecasts, and flags risky requests. Run it for a self-test. |
| `guardrail-prompt.txt` | An optional model-based reviewer. Not used yet. |
| `knowledge/advisory-guide.md` | The Business Advisory Guide that grounds every reply. |
| `knowledge/funding-sources-test.md`, `knowledge/funding-sources.md` | The fictional test funders (the default), and the real list template. |
| `runs/log.jsonl` | One line for every request the tool handled: timestamp, model, input, output, input_tokens, output_tokens, seconds. Written only by the tool. |
| `writeup.md` | What I built, why, the business case, an example run, and the failure I fixed. |
| `proposal.md`, `business-context.md` | The Week 6 proposal and the business description. |
| `screenshot.jpg` | The screenshot above. |
| `requirements.txt` | The packages, pinned: `anthropic==2.4.0`, `streamlit==1.68.0`. |

The Week 6 evaluation (`week-06/evaluate.py`, `test-cases.csv`, `runs/`) and the Week 7
model comparison (`week-07/compare.py`, `figures.py`, `runs/`) are in their weeks' folders.
`week-06/assistant.py` now just loads `capstone/assistant.py`, so those scripts still work.
