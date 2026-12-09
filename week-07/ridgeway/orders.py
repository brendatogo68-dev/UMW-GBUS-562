"""Ridgeway Restaurant Supply: order reader.

Takes a customer's email address and the text of their email and sends them to Claude.
The system prompt is order-prompt.txt, followed by catalog.csv and standing-orders.csv
(all in this ridgeway folder). Prints Claude's JSON reply, then the input tokens, the output
tokens, and how many seconds the call took.

The API key is read at run time from API-Key.txt in the folder above the repository
(else the ANTHROPIC_API_KEY environment variable). It is kept in memory only: never printed,
logged, or written to a file.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-07\\ridgeway\\orders.py --from orders@blueherondiner.example ^
        --email "Just send our usual order. Thanks!"
    .venv\\Scripts\\python.exe week-07\\ridgeway\\orders.py --from ... --email "..." --model claude-opus-5-5
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import anthropic

DEFAULT_MODEL = "claude-sonnet-5"
MAX_TOKENS = 16000

DATA_DIR = Path(__file__).resolve().parent       # week-07/ridgeway
REPO_ROOT = DATA_DIR.parent.parent               # UMW-GBUS-562
API_KEY_FILE = REPO_ROOT.parent / "API-Key.txt"  # outside the repository


def load_api_key():
    """Read the key from API-Key.txt above the repo (else ANTHROPIC_API_KEY).
    Never printed or saved; error messages never include it."""
    key = ""
    if API_KEY_FILE.exists():
        key = API_KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        sys.exit(f"No API key found. Put it in {API_KEY_FILE} or set ANTHROPIC_API_KEY.")
    return key


def build_system_prompt():
    """order-prompt.txt, then the catalog, then the standing orders."""
    def read(name):
        return (DATA_DIR / name).read_text(encoding="utf-8").strip()

    return (
        f"{read('order-prompt.txt')}\n\n"
        f"Catalog (catalog.csv):\n{read('catalog.csv')}\n\n"
        f"Standing orders (standing-orders.csv):\n{read('standing-orders.csv')}\n"
    )


def extract_json(text):
    """Parse the reply as JSON, removing markdown fences or extra text if present.
    Returns None if no JSON object is found."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
            return obj
        except json.JSONDecodeError:
            continue
    return None


def read_order(sender, email_text, model=DEFAULT_MODEL, client=None):
    """Send one order email to Claude. Returns (reply_text, usage, seconds)."""
    client = client or anthropic.Anthropic(api_key=load_api_key())
    user_message = f"From: {sender}\n\n{email_text}"
    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=build_system_prompt(),
        messages=[{"role": "user", "content": user_message}],
    )
    seconds = time.perf_counter() - start
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request (stop_reason: refusal).")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("The reply hit the max_tokens limit.")
    text = "".join(b.text for b in response.content if b.type == "text")
    return text, response.usage, seconds


def main():
    parser = argparse.ArgumentParser(description="Turn a Ridgeway customer email into order lines.")
    parser.add_argument("--from", dest="sender", required=True,
                        help="the customer's email address")
    parser.add_argument("--email", required=True, help="the text of the customer's email")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Claude model (default {DEFAULT_MODEL})")
    args = parser.parse_args()

    try:
        text, usage, seconds = read_order(args.sender, args.email, args.model)
    except anthropic.AuthenticationError:
        sys.exit("The API key was rejected (401).")
    except anthropic.NotFoundError:
        sys.exit(f"Model not found: {args.model}")
    except anthropic.RateLimitError:
        sys.exit("Rate limited (429). Try again shortly.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not connect to the Anthropic API.")
    except RuntimeError as e:
        sys.exit(str(e))

    reply = extract_json(text)
    if reply is None:
        print("Warning: the reply was not valid JSON. Raw reply:", file=sys.stderr)
        print(text)
    else:
        print(json.dumps(reply, indent=2))
    print(f"Input tokens:  {usage.input_tokens}")
    print(f"Output tokens: {usage.output_tokens}")
    print(f"Seconds:       {seconds:.2f}")


if __name__ == "__main__":
    main()
