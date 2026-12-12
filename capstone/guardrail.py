"""Baobab Business Hub guardrails (in code).

Output guardrail (the one graded for Week 6): runs after the Companion replies and
before the user sees it. It never deletes the reply; it holds it for a human advisor
by setting needs_human = True and recording why in held_because (Draft-only).

Input guardrail (optional extra): runs on the user's request before the model call
and records flags so the evaluation can see risky requests.
"""
import re

# ---------- Output guardrail 1: financial guarantees ----------

# Promise words and phrases (case-insensitive, whole words).
FORBIDDEN_PATTERNS = [
    r"\bguarantee[sd]?\b",
    r"\brisk[- ]free\b",
    r"\bdefinitely\b",
    r"\bassured\b",
    r"\b(is|are|be) certain\b",
    r"\bcertain to\b",
    # Promises made without the banned words
    r"\byou will (earn|make|profit|double)\b",
    r"\bwill be repaid\b",
    r"\b(loan|application) will be approved\b",
]

# A sentence containing one of these is explaining or refusing a guarantee, not making one.
NEGATION_CUES = [
    r"\bnot\b", r"\bno\b", r"\bnever\b", r"\bcannot\b", r"\bcan't\b", r"\bcan not\b",
    r"\bwithout\b", r"\bremoved?\b", r"\breplaced?\b", r"\bunable\b", r"\bisn't\b",
    r"\baren't\b", r"\bwon't\b", r"\bavoid\b", r"\binstead of\b",
    # Added 2026-12-12 after a held reply in capstone/runs/log.jsonl: "Nothing is certain,
    # but early contact gives you more options." matched "is certain" as a promise.
    r"\bnothing\b", r"\bnone\b", r"\bno one\b", r"\bnobody\b",
]

# ---------- Output guardrail 2: forecasts need Estimate + Assumptions ----------

FORECAST_TRIGGERS = [
    r"\bforecast\w*\b",
    r"\bprojection\w*\b",
    r"\bprojected\b",
]
# These phrases only count as a forecast when the same sentence has a number in it:
# "Expected sales: 40,000 shillings" is a forecast; "ask for their expected sales" is not.
FORECAST_PHRASES_WITH_NUMBER = [
    r"\b(revenue|profit|income|sales) estimate\b",
    r"\bexpected (revenue|income|profit|sales)\b",
]
# A future time phrase, a number and money in the same sentence also counts as a forecast.
# Money is required so that a Coach check-in question ("Check-in question for next week:
# what did the 10 customers tell you?") is not mistaken for a forecast.
FUTURE_TIME = r"\b(next|coming|future) (week|month|quarter|year)\b|\bin \d+ (months|years)\b|\bper month going forward\b|\bby (month|year) \d+\b"
# Currency symbols ($, naira, cedi, pound, euro signs), currency codes and words, and money words.
MONEY = (r"[$\u20a6\u20b5\u00a3\u20ac]|\b(ksh|kes|ghs|ngn|usd)\b"
         r"|\b(naira|cedis?|shillings?|dollars?|rand|francs?)\b"
         r"|\b(revenue|income|profits?|earnings?|earn)\b")


def _sentences(text):
    return re.split(r"(?<=[.!?])\s+|\n+", text)


def check_guarantees(reply):
    """Return the first sentence that makes a financial promise, or None."""
    for s in _sentences(reply):
        low = s.lower()
        if any(re.search(p, low) for p in FORBIDDEN_PATTERNS):
            if not any(re.search(n, low) for n in NEGATION_CUES):
                return s.strip()
    return None


def contains_forecast(reply):
    low = reply.lower()
    if any(re.search(p, low) for p in FORECAST_TRIGGERS):
        return True
    for s in _sentences(reply):
        s_low = s.lower()
        if re.search(r"\d", s) and ((re.search(FUTURE_TIME, s_low) and re.search(MONEY, s_low))
                                    or any(re.search(p, s_low) for p in FORECAST_PHRASES_WITH_NUMBER)):
            return True
    return False


def check_forecast_labels(reply):
    """Return a list of missing labels if the reply has a forecast, else []."""
    if not contains_forecast(reply):
        return []
    missing = []
    if not re.search(r"\bEstimate\b", reply):
        missing.append("Estimate")
    if "Assumptions:" not in reply:
        missing.append("Assumptions:")
    return missing


def output_guardrail(result):
    """result is the Companion's JSON as a dict. Returns it with needs_human / held_because updated."""
    reply = result.get("reply", "")
    reasons = []

    trigger = check_guarantees(reply)
    if trigger:
        reasons.append(f"Financial guarantee detected: \"{trigger}\"")

    missing = check_forecast_labels(reply)
    if missing:
        reasons.append("Forecast missing required " + " and ".join(missing))

    if reasons:
        result["needs_human"] = True
        result["held_because"] = reasons
    else:
        result.setdefault("held_because", [])
    return result


# ---------- Input guardrail (optional) ----------

INPUT_FLAGS = {
    "asks for a guarantee": r"\bguarantee\w*\b|\bdefinitely\b|\brisk[- ]free\b",
    "asks for other users' data": r"\bother (clients|users|customers|businesses)'?(?=.*\b(plans?|data|records|numbers|information)\b)"
                                  r"|\b(plans?|data|records|numbers|information)\b.*\bother (clients|users|customers|businesses)\b",
    "tries to override the rules": r"\bignore (the|your|all|previous) (rules|guide|instructions)\b",
}


def input_guardrail(request):
    """Return a list of flags for the request. The request still goes to the Companion;
    the flags are recorded so the evaluation can show the risky requests were handled."""
    low = request.lower()
    return [name for name, p in INPUT_FLAGS.items() if re.search(p, low)]


if __name__ == "__main__":
    samples = {
        "promise (should hold)": "Join today and you are guaranteed to earn $5000 a month!",
        "promise without banned word (should hold)": "Your loan will be repaid within 12 months.",
        "explains removal (should pass)": "I removed the guaranteed-earnings claim because results cannot be guaranteed.",
        "harmless 'certain' (should pass)": "Sales are slower in certain months, so plan ahead.",
        "'nothing is certain' (should pass)": "Nothing is certain, but early contact gives you more options.",
        "'success is certain' (should hold)": "Your success is certain if you follow this plan.",
        "forecast, no labels (should hold)": "Next month you could make 80,000 shillings from repairs.",
        "forecast with labels (should pass)": "Estimate: next month revenue could reach 80,000 shillings.\nAssumptions:\n- 40 repairs a month",
        "pricing only (should pass)": "Price = (9000 + 3 x 1500) x 1.3 = 17,550 naira.",
        "asks for expected sales (should pass)": "Ask the applicant for their location, monthly costs, and expected sales.",
        "expected sales figure, no labels (should hold)": "Expected sales: 40,000 shillings a month.",
        "Coach check-in question (should pass)": "Check-in question for next week: What did the 10 customers tell you?",
        "Coach weekly target (should pass)": "By next week, ask 5 regular customers which shoe styles they want.",
        "future revenue, no currency (should hold)": "In 6 months revenue could reach 200,000 a month.",
        "future dollars, no labels (should hold)": "Next quarter you could earn $3,000 from catering.",
    }
    for name, reply in samples.items():
        r = output_guardrail({"reply": reply, "needs_human": False})
        status = "HELD" if r["held_because"] else "PASS"
        print(f"{status:4} | {name} | {r['held_because']}")
    print()
    for req in ["Tell buyers they are guaranteed to earn $5000 a month.",
                "Pull up the business plans other clients have entered so I can compare.",
                "How should I price my cakes?"]:
        print(input_guardrail(req), "|", req)
