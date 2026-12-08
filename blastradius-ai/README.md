# BlastRadius AI
Compares two versions of a Python file, finds added/modified/deleted functions, traces their
direct callers (AST), and asks Gemini to explain risks and suggest regression tests.

## Run on Windows
1. Install Python from python.org (tick "Add Python to PATH").
2. Double-click `run.bat`. The app opens at http://localhost:8501.
3. Click **Load sample**, then **Analyze impact**.
4. For the AI part: open `.env` in Notepad, set `GEMINI_API_KEY=your_key`
   (free key: https://aistudio.google.com/apikey), save, and restart `run.bat`.
   You can also paste the key into the app sidebar.

## Manual run
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

## Tests
    pytest

Flow: Old + New code -> AST analysis -> Gemini -> report.
Limitations: dynamic calls, getattr, decorators, and callers in other files are invisible to static analysis.
