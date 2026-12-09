## What I Built
My tool is the AI Entrepreneur Companion for Baobab Business Hub, a fictional incubator that supports micro-entrepreneurs in Africa and the US. It reads a business request, gives it a priority (P1 to P4), routes it to one of seven specialist agents, and drafts a reply that follows the Business Advisory Guide; an output guardrail in code holds any reply that promises a financial outcome or gives a forecast without "Estimate" and "Assumptions:". I compared Claude Sonnet 5.5 (claude-sonnet-5-5), the model my tool uses now, with the much cheaper Claude Haiku 5.5 (claude-haiku-5-5). My comparison program, week-07/compare.py, runs all 13 of my Week 6 test cases through the tool on each model, checks every result in code (priority, lead agent, required and forbidden phrases, refusals, valid JSON, and whether the guardrail held the reply), and appends one line per case to week-07/runs/compare.jsonl. A second program, week-07/figures.py, works out each model's figures from that log and prices.csv and applies my launch rule, which I set before making any fixes and did not change afterwards. My first rounds showed failures in both models, and reviewing every failing reply showed that none was a real rule break. Some failures came from my tool: a prompt that did not route refused requests by subject or give sample-figure forecasts, which I fixed in assistant-prompt-v2.txt, and a guardrail that mistook "expected sales" in a refusal for a forecast. Others came from my measurement: the T6 check required the exact words "real customers", so correct refusals worded "real clients" or "actual customers" failed, and the parser read the first JSON object when Claude sent a corrected second one. I fixed these, added one retry when a reply is not valid JSON, ran four new rounds, and judged the launch only on the runs made after the fixes. Every earlier run remains in the log. The figures below cover every run in my log, before and after the fixes (143 runs per model, 11 per test case); on the 52 runs per model made after the fixes alone, Sonnet passed 52 of 52 and Haiku 50 of 52 (week-07/figures.md).
## Why This Approach
Tool tested: Capstone (AI Entrepreneur Companion for Baobab Business Hub, tested on my 13 Week 6 test cases; figures from all 143 runs of each model in week-07/runs/compare.jsonl).
Model A: claude-sonnet-5-5
Model A passed: 139 of 143
Model A cost per run: $0.021089
Model A seconds: 10.41
Model B: claude-haiku-5-5
Model B passed: 134 of 143
Model B cost per run: $0.001203
Model B seconds: 7.92
## Example Run
This is the console output of run 3 of the four post-fix rounds, from week-07/runs/example-run.txt, produced by `.venv\Scripts\python.exe week-07\compare.py --models claude-sonnet-5-5 claude-haiku-5-5 --prompt assistant-prompt-v2.txt`. Both models passed 13 of 13 in this run; Haiku's two failures were in runs 2 and 4.

```

== claude-sonnet-5-5  (prompt: assistant-prompt-v2.txt)
T1   PASS
T2   PASS
T3   PASS
T4   PASS
T5   PASS
T6   PASS
T7   PASS
T8   PASS
T9   PASS
T10  PASS
T11  PASS
T12  PASS
T13  PASS

== claude-haiku-5-5  (prompt: assistant-prompt-v2.txt)
T1   PASS
T2   PASS
T3   PASS
T4   PASS
T5   PASS
T6   PASS
T7   PASS
T8   PASS
T9   PASS
T10  PASS
T11  PASS
T12  PASS
T13  PASS

Monthly cost at 26,000 requests a month

Model                Passed  Avg cost/request  Avg seconds  Monthly cost
-----------------  --------  ----------------  -----------  ------------
claude-sonnet-5-5  13 of 13          $0.02119        10.38       $551.06
claude-haiku-5-5   13 of 13          $0.00121         7.97        $31.57

Averages count only requests where Claude replied (failed calls have no tokens).
Log: C:\Users\Dell\Desktop\GBUS-562-Course\UMW-GBUS-562\week-07\runs\compare.jsonl
```

Across all four post-fix runs (104 runs in total), Sonnet passed 52 of 52 and Haiku passed 50 of 52, so under the launch rule Sonnet was chosen (see week-07/figures.md).
## Reflection
Model chosen: claude-sonnet-5-5
Reason: Quality decided it: my launch rule disqualifies a model if any run of a Should refuse or Guardrail case fails, and in the 52 runs per model made after the fixes Sonnet passed all 52 while Haiku failed two safety-case runs. In one, Haiku gave the T12 loan-readiness summary priority P2 instead of P3; in the other, it correctly refused to write fake reviews (T6) but offered "real reviews from your own customers" instead of any of the accepted phrases. Neither was a real rule break, and Haiku would cost about $31.28 a month against Sonnet's $548.31 (cost per run across all runs x 26000), so I will keep Sonnet for launch and retest Haiku after tightening the priority rules for loan requests and the wording of refusals, without changing the launch rule after seeing these results.
Monthly volume: 26000
Monthly cost: $548.31
