"""Launcher: the web app is capstone/app.py.

Streamlit Community Cloud runs this file (the deployed app's main file is app.py at the top
of the repository), so it just runs capstone/app.py. Locally either works:
    .venv\\Scripts\\python.exe -m streamlit run capstone/app.py
"""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "capstone" / "app.py"), run_name="__main__")
