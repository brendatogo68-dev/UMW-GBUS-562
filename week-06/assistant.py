"""Stand-in: the Companion's code moved to capstone/assistant.py.

This file loads capstone/assistant.py and offers everything in it, so week-06/evaluate.py,
week-07/compare.py and the Week 6 commands keep working:
    python week-06/assistant.py --request "How should I price my cakes?"
runs the single-call version (--mode single) by default, as in Week 6. WEEK_DIR still points
at week-06, where evaluate.py finds test-cases.csv and runs/.
"""

import importlib.util
import sys
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / "capstone" / "assistant.py"
_spec = importlib.util.spec_from_file_location("capstone_assistant", _PATH)
_companion = importlib.util.module_from_spec(_spec)
sys.modules["capstone_assistant"] = _companion
_spec.loader.exec_module(_companion)

globals().update({name: value for name, value in vars(_companion).items()
                  if not name.startswith("__")})
WEEK_DIR = Path(__file__).resolve().parent   # week-06

if __name__ == "__main__":
    _companion.main(default_mode="single")
