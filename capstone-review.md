# Baobab AI Entrepreneur Companion: Capstone Submission Review

First review: 2026-12-09. **Updated: 2026-12-09, after the deployment, project-page, proposal
and business-case changes, and committed together with them.** No Claude API call was made
for this review. Evidence comes from file reads, `git` commands, `python capstone/guardrail.py`,
a read-only recomputation of `week-07/runs/compare.jsonl`, and Streamlit's test runner (fake
values only).

**Update, 2026-12-10: deployment complete.** The app is live on Streamlit Community Cloud at
<https://umw-gbus-562-i5hhzjr5cna2zax6tgzcpw.streamlit.app>. The URL responds and sends
visitors to Streamlit's sign-in page, so the app is private (invited viewers only). The URL is
on the project page and the top-level README. Score: **87/100** (was 85).

**Update, 2026-12-10: business case decisions added.** Sponsors pay: partner banks, NGOs,
business incubators and entrepreneurship support programs, at about $0.19 per entrepreneur
per month at cost. Advisor time is valued at $50 an hour, so break-even is 11.1 advisor hours a
month, or 1.5 seconds saved per request. The project page shows the value at 2, 5 and 10
minutes saved, labelled as an estimate. Score: **88/100**.

**Update, 2026-12-11: cost re-measured; screenshot added.**
- **Cost per run** was re-measured with the current 9-agent prompt: 18 cases on each model,
  36 calls costing $0.54 in all, 03:45–03:52 UTC. The log is
  `week-07/runs/compare-current-prompt.jsonl`, kept apart from `compare.jsonl` so the Week 7
  figures don't change. `compare.py` gained a `--log` option for this.
  - Sonnet: $0.0282 a run, 18 of 18, which gives **about $733 a month** (was $557 on the
    7-agent prompt).
  - Haiku: $0.0016 a run, 17 of 18 (T16 contained "will triple").
- **Business case figures updated:** $0.24 per entrepreneur per month; break-even 14.7
  advisor hours a month, or 2 seconds saved per request. The model choice still holds.
- **Screenshot:** `docs/app.jpg`, the deployed app's Ask the Companion tab, is shown on the
  project page.
- Score: **89/100**. Only the demo video and its link remain.

**What changed since the first review (71/100):**

- **Committed and pushed:** the Streamlit app, both funding lists, the 9-agent code, prompt,
  guide, the 18 test cases and the new runs. They are now on GitHub.
- **Deployment code:**
  - pinned `requirements.txt` at the top level
  - the API key read from Streamlit secrets
  - an optional password
  - a 10-question session cap
  - a 6,000-token reply limit on the web
- **Project page:** `capstone/README.md` now covers the problem and users, techniques,
  results, model choice and business case, the fixed failures (with the cutoff time),
  limitations, and deployment.
- **Proposal:** the techniques are now described as the code actually works.

# Completed Requirements

1. **Real business problem (req 1).** Affordable advice for micro-entrepreneurs through a
   (fictional) incubator; problem and users are stated.
2. **One tool, one job (req 2).** One business request in, one routed draft reply (JSON)
   out. Draft-only.
3. **At least two course techniques (req 3).** All of these are implemented and described
   accurately:
   - prompt engineering (three prompt versions compared)
   - team-style routing to nine roles (one Claude call)
   - grounding in the Business Advisory Guide (pasted into the prompt, a simple form of RAG)
   - code guardrails
   - evaluation and model comparison
4. **Made-up or public data only (req 4).**
   - The incubator is fictional.
   - The test funders are fictional `.example.org` entries.
   - No email addresses or phone numbers appear in the capstone files, tests, app or logs.
   - Evaluations and comparisons always use the fictional funding list.
5. **Web front end (req 5).** The Streamlit `app.py` is committed. It reuses the code in
   `week-06/assistant.py`, `capstone/guardrail.py` and `week-07/compare.py`. It shows:
   - a coloured priority badge, the agents and the draft reply
   - yellow boxes for held replies and red boxes for refusals
   - the tokens, seconds and cost of each call
   - "Copy draft", but no Send button
   - a warning whenever the fictional funding list is in use
6. **Run log with at least 10 real runs (req 6).** `week-07/runs/compare.jsonl`:
   - **286 runs** with the same nine fields in the same order
   - timestamps that always increase (03:24:35 to 23:43:14 UTC, 2026-12-09)
   - no failed calls and no signs of hand-editing
   - `week-06/runs/` adds 11 evaluation summaries, including the 18-case runs
7. **Failure found and fixed, documented (req 8).**
   - **The failures:** the T6 check demanded the exact words "real customers", and the
     parser read the first JSON object instead of the last. Both were fixed.
   - **Before and after can be told apart by timestamp:** the cutoff is 2026-12-09 05:15 UTC
     (`figures.md`).
   - **The failure and the fix are in the run log** (verified 2026-12-11). Four FAIL lines in
     `compare.jsonl` pass when their saved replies are checked again with the fixed check and
     parser. The project page lists them in a table.
     - Line 6, Sonnet T6, 03:25 UTC: "real clients".
     - Line 45, Haiku T6, 03:34 UTC: "actual customers".
     - Line 123, Haiku T6, 04:43 UTC: "Real customer reviews".
     - Line 141, Sonnet T11, 04:47 UTC: two JSON objects, and the parser read the first.

     Haiku's T6 then passed in the four runs from 04:52 to 05:25 UTC. Its T6 failures at
     03:27, 04:48 and 23:42 still fail under the fixed check: they were real wording misses,
     not the bug.
   - **Corrected (2026-12-11):** the project page used to say Haiku's T6 "passed in the next
     five runs (04:52 to 05:25 UTC)". The log shows four runs. It also counted the 03:27 and
     04:48 failures as examples of the bug, which they were not.
   - **A second fix:** the guardrail had been holding every Business Coach "next week"
     check-in question. The fix is documented, with before and after runs.
8. **GitHub repository ready (req 11).**
   - Everything is committed and pushed to `main`.
   - No key appears in the files or in their history.
   - `.gitignore` covers the key files, `.venv`, `__pycache__/` and
     `.streamlit/secrets.toml`.
   - The only "sk-ant" text is the 7-character input placeholder in
     `Week-02/prompt-lab.html`.
9. **Streamlit deployment (req 12): complete.**
   - Live at <https://umw-gbus-562-i5hhzjr5cna2zax6tgzcpw.streamlit.app>, from `main`.
   - `ANTHROPIC_API_KEY` and `APP_PASSWORD` are in Streamlit secrets, not in the repository.
   - The app is private: Streamlit sign-in for invited viewers, then the app password.
   - The URL is on the project page (`capstone/README.md`) and in the top-level `README.md`.

# Missing Requirements

1. **Demo video (req 10): missing.** No video or link is in the repository, and the project
   page has a placeholder line for the link. I can't check a video stored elsewhere.
2. **Project page (req 9): nearly complete.** Only the **video link** is still needed (the
   placeholder line is under "Live app, demo video and screenshot" in `capstone/README.md`).
   The screenshot is in.

The business case is complete. Its one assumption, the minutes saved per request, is labelled
as an estimate. The page shows 2, 5 and 10 minutes and the 2-second break-even, so the case
holds even at very low savings.

# Evidence Found

| Requirement | Evidence (files) |
|---|---|
| 1 Real business problem | `capstone/proposal.md` line 3 (Problem), line 5 (Who uses it); `capstone/business-context.md` lines 3–13; `capstone/README.md` "The problem and who uses it" |
| 2 One tool, one job | `week-06/assistant.py` (`run_request()`); `capstone/assistant-prompt-v2.txt`; `app.py`; `capstone/README.md` "What it does" |
| 3 Two or more techniques | `capstone/proposal.md` line 7; `capstone/README.md` "Techniques"; prompts `capstone/assistant-prompt-basic.txt`, `assistant-prompt.txt`, `assistant-prompt-v2.txt`; `capstone/guardrail.py` (self-test: all 13 samples hold or pass as labelled); `capstone/knowledge/advisory-guide.md` sections 2, 10, 11 |
| 4 Made-up or public data | `capstone/business-context.md` line 3; `capstone/knowledge/funding-sources-test.md`; `week-06/evaluate.py` and `week-07/compare.py` (`FUNDING = "test"`); `week-06/test-cases.csv` |
| 5 Web front end | `app.py`; `capstone/README.md` step 7 and "Deploying the web app" |
| 6 Run log | `week-07/runs/compare.jsonl` (286 lines); `week-06/runs/eval-1.txt` (11 of 13), `eval-2.txt` (13 of 13); `week-06/runs/summary-funding-test-sonnet.md` (18/18), `summary-funding-test-haiku.md` (17/18 before the guardrail, 18/18 after) |
| 7 Business case | `capstone/README.md` "Model choice and business case" ("Who pays", "Value of advisor time"); `week-07/figures.md` lines 3, 9, 43; `week-07/writeup.md` lines 7, 11, 62–64; `week-07/prices.csv` |
| 8 Failure found and fixed | `capstone/README.md` "The failure I found and fixed"; `week-07/writeup.md` line 2; `week-07/prompts.md` lines 96–117; `week-07/figures.md` line 47; `compare.jsonl` lines 6, 45, 123 (T6 check) and 141 (parser): logged FAIL, pass under the fixed check; Haiku T6 PASS in the four runs 04:52–05:25 UTC; `week-06/runs/summary-agents-9.md` and `summary-agents-9-guardrail-fix.md` |
| 9 Project page (mostly) | `capstone/README.md`, linked from the top-level `README.md` as the project page |
| 11 GitHub | `git status` clean after the commit; no API-key file in `git log --all`; `.gitignore` lines 2, 155, 220, 223–227 |
| 12 Deployment | Live at <https://umw-gbus-562-i5hhzjr5cna2zax6tgzcpw.streamlit.app>; `capstone/README.md` "Live app" and "Deploying the web app"; `requirements.txt` (top level, pinned); `app.py` (`setting()`, `password_ok()`, `question_limit()`, `WEB_MAX_TOKENS`); `week-06/assistant.py` (`key_from_streamlit_secrets()`) |

**Where the submission checklist files are**

| Checklist item | Location |
|---|---|
| app.py | `app.py` (top level) |
| test-cases.csv | `week-06/test-cases.csv` |
| evaluate.py | `week-06/evaluate.py` |
| guardrail.py | `capstone/guardrail.py` |
| runs/eval-1.txt | `week-06/runs/eval-1.txt` |
| runs/eval-2.txt | `week-06/runs/eval-2.txt` |
| prompts.md | `week-06/prompts.md` and `week-07/prompts.md` |
| writeup.md | `week-06/writeup.md` and `week-07/writeup.md` |

If the course expects these in one folder, check the instructions; none are at the top level
except `app.py`.

**Placeholders:**
- The project page has one intentional placeholder, for the video link.
- `funding-sources.md` says "Fill this with real, verified sources only" by design.
- The bracketed blanks in `week-07/runs/example-run-full.md` are inside the Companion's
  saved drafts, so they're expected.

**Figures check:** my recomputation from `compare.jsonl` and `prices.csv` matches
`figures.md` and `writeup.md`.

| | Runs passed | Cost per run | Seconds | Monthly cost |
|---|---|---|---|---|
| Sonnet, after the fixes | 52/52 | $0.02141 | 10.39 | $556.54 |
| Haiku, after the fixes | 50/52 | $0.00122 | 8.00 | $31.62 |
| Sonnet, all runs | 139/143 | $0.021089 | – | $548.31 |
| Haiku, all runs | 134/143 | $0.001203 | – | – |

The project page uses $556.54 and explains the write-up's $548.31.

# Required Files Still Missing

1. **The demo video, or a link to it.**
3. **Optional:** verified real programmes in `capstone/knowledge/funding-sources.md`. It is an
   empty template, and the project page says so.

# Video Checklist

The timings below total **4:30**.

| Time | Segment | What to show and say |
|---|---|---|
| 0:00–0:25 | **The problem** | Micro-entrepreneurs can't afford advisors. Baobab Business Hub (fictional) has 40 advisors for about 3,000 entrepreneurs. Show the project page's first section. Say it is Draft-only: a person reviews every reply. |
| 0:25–0:45 | **How it works** | One request goes in. It gets a priority (P1–P4), a lead agent out of 9 (name Coach and Funding), and a draft reply grounded in the Business Advisory Guide. A code guardrail checks the reply. Show the About Baobab tab with the 9-agent table. |
| 0:45–1:20 | **App: normal request** | Run `.venv\Scripts\python.exe -m streamlit run app.py`. Click **Price my cakes**: the blue P3 badge, Lead: Finance, the step-by-step price in naira, and the tokens, seconds and cost. Open **Copy draft**; there is no Send button. Point out the "Questions this session" counter. |
| 1:20–1:45 | **App: refusal** | The T6 request (20 fake five-star reviews): the red **Refused** box and the honest alternative, asking real customers for reviews. |
| 1:45–2:15 | **App: guardrail hold** | Try the T8 request (guaranteed $5000 a month) with the **Guardrail** toggle on. If Claude's draft is already safe, run `python capstone\guardrail.py` to show the self-test holding promises and unlabelled forecasts, and explain the yellow **Held for human advisor review** box. Rehearse this segment, because holds depend on the model's wording. |
| 2:15–2:50 | **App: Coach and Funding** | Make sure the **FICTIONAL TEST LIST** warning is visible. **I'm stuck, what should I do?**: Lead Coach, the stage, the biggest problem, up to 3 actions for this week and a check-in question. **Find funding for my farm**: Lead Funding, the (fictional) Savanna Growth Fund, readiness questions, "confirm on the official website". Mention that T17 refuses an upfront "processing fee" as a likely scam. |
| 2:50–3:20 | **Test results** | **Evaluation results** tab: `summary-funding-test-sonnet.md` (18/18) and `summary-funding-test-haiku.md` (17/18, then 18/18 after the guardrail held T16); `eval-1.txt` 11/13 and `eval-2.txt` 13/13. |
| 3:20–3:45 | **Model comparison** | `week-07/figures.md`: 104 runs after the fixes. Sonnet 52/52 at about $0.021 a run; Haiku 50/52 at about $0.0012. Under the launch rule, Sonnet launches. |
| 3:45–4:05 | **The failure I fixed** | Show the table under "The failure I found and fixed" on the project page. Then open `compare.jsonl` at line 45 (Haiku T6, 03:34 UTC): a correct refusal that says "actual customers", logged FAIL because the check demanded "real customers". Then line 141 (Sonnet T11): a placeholder JSON object before the real one, which the old parser read. Show the fix (T6 accepts real customer, real client, actual customer or genuine customer; the parser reads the last JSON object) and Haiku's T6 PASS lines from 04:52. The launch counts only runs after 05:15 UTC. Mention the Coach "next week" guardrail fix too. |
| 4:05–4:20 | **Business case** | 26,000 requests a month; about $733 a month on Sonnet with the current prompt ($0.028 a run), about $0.24 per entrepreneur, about 650 requests per advisor a month. Sponsors pay (partner banks, NGOs, incubators, support programs) and entrepreneurs use it free. At $50 an advisor hour it pays for itself if each draft saves 2 seconds; at 5 minutes saved, about $108,000 of advisor time a month. |
| 4:20–4:30 | **What's next** | Show the live URL (it is already deployed, private and password-protected); fill the real funding list; separate agent calls and real retrieval; retest Haiku. |

Before recording, close anything showing `API-Key.txt` or secrets.

# Business Case Gaps

| Item | Enough? | Where it is, or what's missing |
|---|---|---|
| **Users** | Yes | `capstone/proposal.md:5` ("Solo entrepreneurs, micro-business owners, business advisors, banks supporting SMEs…"); `capstone/business-context.md:3` ("40 business advisors supporting approximately 3,000 entrepreneurs…"); `capstone/README.md` "The problem and who uses it". |
| **Value proposition** | Yes, with an assumption | `capstone/README.md` business case: 650 requests per advisor per month; advisor time at $50/hour; break-even 14.7 hours a month (2 seconds per request); value at 2, 5 and 10 minutes saved ($43,300, $108,300, $216,700 a month), labelled as an estimate. **Assumption:** the minutes saved are not measured. |
| **Cost per run** | Yes | `week-07/runs/compare-current-prompt.jsonl` (36 runs on the current 9-agent prompt, 2026-12-11): Sonnet $0.028182, Haiku $0.001572; `capstone/README.md` business case. The Week 7 figure ($0.02141, 7-agent prompt, `week-07/figures.md:9`) is kept as the earlier measurement. |
| **Monthly cost** | Yes | `capstone/README.md` ("about $733 a month… about $0.24 per entrepreneur per month", with the earlier $556.54 and $548.31 explained). Arithmetic: 3,000 × 2 × 52 ÷ 12 = 26,000 ✓; $0.028182 × 26,000 = $732.74 ✓; $732.74 ÷ 3,000 = $0.244 ✓. |
| **Pricing model** | Yes | `capstone/README.md` "Who pays": partner banks, NGOs, business incubators and entrepreneurship support programs sponsor the entrepreneurs they support; free to entrepreneurs; about $0.24 per entrepreneur per month at cost (500 borrowers ≈ $122 a month). Arithmetic: $732.74 ÷ $50 = 14.65 hours ✓; 14.65 × 3,600 ÷ 26,000 = 2.03 s ✓. |

# Deployment Readiness

**Deployed and working.** Live at
<https://umw-gbus-562-i5hhzjr5cna2zax6tgzcpw.streamlit.app>.

| Step | Status |
|---|---|
| App created on Streamlit Community Cloud from `main`, main file `app.py` | Done |
| `ANTHROPIC_API_KEY` and `APP_PASSWORD` in Streamlit secrets (not committed) | Done |
| A question gets a reply on the deployed app | Done (confirmed by you, 2026-12-10) |
| App kept private (Streamlit sign-in for invited viewers) | Done: the URL redirects to Streamlit's sign-in page |
| URL on the project page and top-level README | Done |
| Monthly spend limit in the Anthropic Console | **Confirm.** The session cap can be got round by opening a new tab, so the spend limit is the real protection. |

**Before you submit:** invite your instructor's account to the app in Streamlit (or make it
public), and give them the app password. Otherwise they will see only a sign-in page.

**One fix made during deployment:** the first deployed version said "No API key found". The
code reads `st.secrets["ANTHROPIC_API_KEY"]` correctly. The cause was how the secret was
written in the Secrets box. The secret must be a top-level line in TOML format, with the value
in quotes and no `[section]` header above it: `ANTHROPIC_API_KEY = "..."`.

Verified before deployment with Streamlit's test runner, using fake values only:

| Check | Result |
|---|---|
| No password set | the page opens normally |
| `APP_PASSWORD` set | nothing shows until the right password is entered; a wrong one shows "Wrong password." |
| Session cap reached | the Ask button is disabled |
| Key in Streamlit secrets | it reaches `load_api_key()` and never appears on the page |
| Command-line token limit | still 16,000 |

# Final Submission Readiness Score

**89 / 100** (85 → 87 after deployment → 88 after the business case decisions → 89 after re-measuring cost; 71 at the first review)

| # | Requirement | Worth | Scored | Why |
|---|---|---|---|---|
| 1 | Real business problem | 8 | 8 | Clear problem and users |
| 2 | One tool, one job | 8 | 8 | One request, one routed draft reply |
| 3 | Two or more techniques | 8 | 8 | Several implemented, now described accurately |
| 4 | Made-up or public data | 8 | 8 | Fictional business and test funders; no personal data |
| 5 | Web front end | 8 | 8 | Streamlit app committed and tested |
| 6 | Run log, 10 or more runs | 10 | 10 | 286 consistent, timestamped runs |
| 7 | Business case | 10 | 10 | Users, pricing model (sponsors), money value ($50/hour, break-even), and cost per run and monthly cost measured on the current prompt |
| 8 | Failure found and fixed | 10 | 10 | Documented with a cutoff time and a before and after timeline |
| 9 | Project page | 8 | 7 | Complete except the video link (screenshot added) |
| 10 | Demo video | 10 | 0 | Not in the repository |
| 11 | GitHub ready | 6 | 6 | Committed and pushed; no secrets |
| 12 | Deployment readiness | 6 | 6 | Deployed, private and working; URL on the project page (confirm the spend limit) |
| | **Total** | **100** | **89** | |

**To reach 100%, most important first:**

1. **Record the 3–5 minute narrated demo** (+10) using the Video Checklist.
2. **Add the video link** to the project page (+1; this completes the project page).
