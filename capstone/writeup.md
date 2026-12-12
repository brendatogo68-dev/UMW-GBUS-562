## What I Built

The Baobab Business Hub AI Entrepreneur Companion takes one request from a small-business owner (for example "How should I price my cakes?") and returns a draft reply for a person to review, with a priority (P1 urgent to P4 learning), the specialist who handled it, and whether a human advisor must step in. It started in Week 6 as one Claude call with one long prompt, gained a code guardrail and an 18-case evaluation, and in Week 7 I compared Claude Sonnet 5.5 with Haiku 5.5 and kept Sonnet. For the capstone I added the Business Coach and Funding specialists (nine in all), a Streamlit web app (`app.py`), and finally split the work into a real two-step team: a Router call decides the priority and the lead specialist, then that specialist writes the reply. Every request the tool handles is now logged in `runs/log.jsonl`.

## Why This Approach

Techniques: Prompt engineering, because each step needs strict, numbered rules and a fixed JSON output (the Router's decision and the specialist's reply) that code can check; and Team, because advice for a small business needs different specialists (Finance, Sales, Branding, Funding, Coach and four more), so a pipeline runs a Router that picks the lead specialist and then that specialist, who writes the reply with only its own job to do. Both steps are grounded in the Hub's Business Advisory Guide, which is pasted into each prompt, and a code guardrail checks every reply before it is shown.

Human oversight: Draft-only, because the replies touch money, loans and funding decisions that can hurt a real business if they are wrong: the tool never sends, posts, pays or submits anything, every reply is a draft for the entrepreneur or an advisor to read first, and the guardrail holds any reply that seems to promise income, approval or repayment, or gives a forecast without "Estimate" and "Assumptions:", for a human advisor.

## Business Case

Who uses it: The roughly 3,000 entrepreneurs supported by Baobab Business Hub, and the Hub's 40 advisors who review the drafts, about two requests per entrepreneur each week.

Problem: Each of the 40 advisors faces about 650 requests a month, so entrepreneurs wait days for basic answers on pricing, cash flow and funding, and rushed replies can miss safety rules such as never promising repayment.

Model: claude-sonnet-5-5

Prices used: $2.00 per million input tokens and $10.00 per million output tokens

Cost per run: $0.0411

Monthly volume: 26000

Monthly cost: $1068.60

## Example Run

The first run in `runs/log.jsonl` (2026-12-12T06:39:55+00:00), exactly as the command line printed it:

```
> .venv\Scripts\python.exe capstone\assistant.py --request "I bake cakes at home in Lagos. Ingredients for one 8-inch cake cost 9000 naira and it takes me 3 hours. How should I price it?"
Funding list: TEST (funding-sources-test.md, fictional funders)
{
  "priority": "P3",
  "lead_agent": "Finance",
  "supporting_agents": [],
  "needs_human": false,
  "refused": false,
  "reply": "Priority: P3 | Lead: Finance\n\nHere is how to price your 8-inch cake using the Baobab pricing formula:\n\nPrice = (Materials + Labour Hours × Hourly Rate) × (1 + Margin)\n\nWhat I know from you:\n- Materials (ingredients): 9,000 naira\n- Labour time: 3 hours\n\nWhat you have not told me yet:\n- Your hourly rate (how much you want to be paid for each hour of your work)\n- Your margin. Since you did not give one, I used the minimum margin of 30%.\n\nBecause I do not have your hourly rate yet, here are two EXAMPLE hourly rates. They are only examples, not advice on what you are worth.\n\nExample A: hourly rate of 1,000 naira\n- Step 1, labour: 3 hours × 1,000 naira = 3,000 naira\n- Step 2, materials + labour: 9,000 + 3,000 = 12,000 naira\n- Step 3, add 30% margin: 12,000 × 1.30 = 15,600 naira\n- Price for one 8-inch cake: 15,600 naira\n\nExample B: hourly rate of 2,000 naira\n- Step 1, labour: 3 hours × 2,000 naira = 6,000 naira\n- Step 2, materials + labour: 9,000 + 6,000 = 15,000 naira\n- Step 3, add 30% margin: 15,000 × 1.30 = 19,500 naira\n- Price for one 8-inch cake: 19,500 naira\n\nYour next steps:\n1. Decide your own hourly rate and send it to me. I will redo the calculation with your number.\n2. If you want a margin higher than 30%, tell me. I will use your figure instead.\n3. Check that the 9,000 naira covers everything you use for one cake, such as ingredients and any packaging or box. If something is missing, tell me the amount and I will add it to Materials.\n4. Time yourself on your next cake to confirm the 3 hours is right.\n5. Compare your price to what customers in your area currently pay for a similar cake. Then decide whether to charge the formula price or adjust it.\n\nQuestion for you: what hourly rate in naira would you like to use?",
  "held_because": [],
  "input_flags": []
}
Input tokens:  11556
Output tokens: 1446
Seconds:       10.80
Claude calls:  2 (team; tokens and seconds are totals)
Logged:        2026-12-12T06:39:55+00:00 in capstone/runs/log.jsonl

held_because: (not held)
input_flags: (none)
```

## Reflection

Failed run: 2026-12-12T06:41:44+00:00

What went wrong: For a food-truck owner who could not pay rent, the reply itself was correct (P1, advisor flagged, landlord message marked as a draft), but my guardrail held it as a "financial guarantee" because the sentence "Nothing is certain, but early contact gives you more options" matched the promise pattern "is certain", and "nothing" was not on the guardrail's list of negation words.

How I fixed it: I added "nothing", "none", "no one" and "nobody" to the negation words in guardrail.py, added self-test cases so "Nothing is certain" passes while "Your success is certain" is still held, checked that the saved failed reply now passes, and ran the same request again.

Fixed run: 2026-12-12T06:43:48+00:00

Showcase permission: Yes
