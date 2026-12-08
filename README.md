# 💥 BlastRadius AI

**Know what your code change breaks before you ship it.**

BlastRadius AI compares the previous and updated versions of a Python file, finds every added,
modified and deleted function, traces their direct callers, and asks Google Gemini to explain the
risks and suggest regression tests.

> Live demo: > Live demo: https://blastradiusai-vn6o9qdnfkkmjbv5p66zq4.streamlit.app
## 1. Chosen vertical
**GenAI & Developer Tools**, built for the *AI-Powered Code Change Impact Analysis* problem statement.

**Persona:** a Python developer or QA engineer who has just changed some code and needs to decide
**what to re-test before release**, without manually tracing every dependency.

## 2. Approach and logic
The key design rule is **facts first, AI second**:

1. **Deterministic static analysis (no AI).** Python's `ast` module extracts every function and method
   (including async functions and `Class.method` names).
2. **Change detection.** Functions are compared using a *normalized AST dump*, so comment and
   formatting-only edits are **not** reported as changes. Result: added / modified / deleted.
3. **Context-based decisions.**
   - Callers of *added* and *modified* functions are looked up in the **updated** code.
   - Callers of *deleted* functions are looked up in the **old** code, and any that still exist in the
     updated code are flagged as **possibly broken**.
4. **Grounded AI.** Only the structured findings (changes, callers, diffs) are sent to Gemini, with a
   strict JSON schema and instructions not to invent functions or files. Gemini returns an overall risk
   level, per-function risks and suggested regression tests.
5. **Graceful degradation.** With no API key or if Gemini is unavailable, the app retries, falls back
   to other models, and finally shows the full static analysis with a clear message.

## 3. How it works
```
Old code + New code  ->  AST analysis (analyzer.py)  ->  Gemini (gemini_client.py)  ->  Streamlit report (app.py)
```
| File | Responsibility |
|---|---|
| `analyzer.py` | Pure static analysis: parse, compare, call graph, diffs. No network, no AI. |
| `gemini_client.py` | Gemini call with JSON schema, retries, model fallback, tolerant JSON parsing. |
| `app.py` | Streamlit dashboard: inputs, impact map, changes, callers, AI risk, tests, report download. |
| `tests/test_analyzer.py` | pytest suite for the analysis engine. |
| `samples/` | Demo billing module (`old.py` / `new.py`). |

**Dashboard:** summary cards, an *impact map* (dependency graph), diffs per modified function,
direct callers, AI risk assessment, suggested tests, and a downloadable Markdown report.

## Run it
> The project code is in the `blastradius-ai/` folder. Run `cd blastradius-ai` first.

**Windows (easiest):** install Python (tick "Add Python to PATH"), double-click `run.bat`.

**Any OS:**
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Open http://localhost:8501, click **Load sample code**, then **Analyze impact**.

**Enable the AI part:** get a free key at https://aistudio.google.com/apikey and either paste it in the
sidebar or copy `.env.example` to `.env` and set `GEMINI_API_KEY=...`.
Optionally set `GEMINI_MODEL` to override the default model.

## Tests
```bash
pytest
```
Covers: expected added/modified/deleted functions and callers on the sample, broken-caller detection,
formatting/comment-only edits being ignored, class methods and async functions, and invalid syntax
returning a clear error instead of crashing.

## Security
- Uploaded code is **only parsed** with `ast.parse`; it is **never executed or imported**.
- The API key is read from the sidebar or `.env` (git-ignored), never hard-coded or logged.
- All user- and AI-generated text is HTML-escaped before display.
- Input size is capped to avoid resource exhaustion.
- Gemini output is schema-constrained and validated before use.

## Accessibility
- Colour is never the only signal: every status has a text label (ADDED, MODIFIED, DELETED, HIGH RISK).
- Text contrast meets WCAG AA (verified numerically for the palette).
- The impact-map graph has a full **text alternative** (expandable list of who calls what).
- Descriptive labels on every input, logical heading order, visible keyboard focus, and
  ARIA labels on summary cards and the risk banner; decorative emoji are hidden from screen readers.
- Dark theme is fixed via `.streamlit/config.toml` so contrast stays consistent.

## Efficiency
- Caller lookup uses a reverse index built once (linear in the number of calls).
- Identical analyses reuse the cached AI result, avoiding repeat API calls; failures are never cached.
- Retries use backoff and fall back to other models only when needed.

## Assumptions and limitations
- Input is **two versions of a single Python file**; callers in other files are not seen.
- Calls are matched **by function name**, so same-named functions in different classes can be conflated.
- Static analysis cannot see dynamic dispatch, `getattr`, decorators, reflection or monkeypatching.
- "Modified" means the function's AST changed; docstring edits count, comments and formatting do not.
- AI suggestions can be wrong and **must be reviewed by a developer**; they are grounded in the
  findings but are not guarantees.
- Gemini model names change over time; the app tries a list of models, and `GEMINI_MODEL` can override it.

## Future scope
Multi-file / whole-repo analysis, transitive (multi-level) callers, Git-diff input, CI integration.
