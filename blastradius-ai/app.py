"""BlastRadius AI - Streamlit dashboard (accessible, dark theme)."""
import hashlib
import json
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from analyzer import analyze
from gemini_client import assess_impact

load_dotenv()
SAMPLES = Path(__file__).parent / "samples"
MAX_CHARS = 300_000  # guard against huge inputs
RISK = {"low": "#22c55e", "medium": "#f59e0b", "high": "#ef4444"}
KIND = {"added": "#22c55e", "modified": "#f59e0b", "deleted": "#ef4444"}

st.set_page_config(page_title="BlastRadius AI - code change impact analysis", page_icon="💥", layout="wide")

st.markdown("""
<style>
.stApp {background: radial-gradient(1200px 600px at 10% -10%, #1b1340 0%, #0b0f1a 55%) fixed; color:#e6e9f2;}
[data-testid="stSidebar"] {background:#0f1424; border-right:1px solid #1f2740;}
.stApp p, .stApp label, .stApp li, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {color:#e6e9f2;}
/* form controls stay readable even if the viewer's system uses a light theme */
.stApp textarea, .stApp input {background:#0f1424 !important; color:#e6e9f2 !important; border:1px solid #4b5675 !important;}
[data-testid="stFileUploaderDropzone"] {background:#0f1424; border:1px dashed #6b7694;}
[data-testid="stFileUploaderDropzone"] * {color:#e6e9f2 !important;}
.stButton>button, .stDownloadButton>button {color:#e6e9f2; background:#1b2036; border:1px solid #6b7694;}
/* visible keyboard focus */
*:focus-visible {outline:3px solid #38bdf8 !important; outline-offset:2px;}
#MainMenu, footer, [data-testid="stToolbar"] {visibility:hidden;}
.block-container {padding-top:2rem; max-width:1250px;}
.hero {padding:28px 32px; border-radius:20px; margin-bottom:22px;
  background:linear-gradient(120deg,#ff4b6e22,#7c3aed33 55%,#06b6d422); border:1px solid #ffffff33;}
.hero h1 {font-size:2.6rem; margin:0; font-weight:800; color:#ffffff !important;}
.hero p {margin:6px 0 14px; color:#d0d6e8 !important; font-size:1.05rem;}
.chip {display:inline-block; padding:5px 12px; margin:3px 4px 0 0; border-radius:999px;
  background:#ffffff18; border:1px solid #ffffff44; font-size:.85rem; color:#e6e9f2;}
.kpi {border-radius:16px; padding:18px 20px; background:#121828; border:1px solid #2a3454; border-top:4px solid var(--c);}
.kpi .n {font-size:2.4rem; font-weight:800; line-height:1; color:var(--c);}
.kpi .l {color:#b4bdd4; font-size:.9rem; letter-spacing:.05em; text-transform:uppercase; margin-top:6px;}
.card {border-radius:14px; padding:14px 18px; margin:10px 0; background:#121828; border:1px solid #2a3454; border-left:5px solid var(--c);}
.card b {color:#ffffff;} .card .sub {color:#c3cadd; font-size:.95rem; margin-top:4px;}
.pill {display:inline-block; padding:2px 10px; border-radius:999px; font-size:.78rem; font-weight:700; color:#0b0f1a; background:var(--c);}
.risk-banner {border-radius:16px; padding:20px 24px; margin-bottom:12px; background:#121828; border:2px solid var(--c);}
.risk-banner .big {font-size:1.6rem; font-weight:800; color:var(--c);}
code {color:#f5c2ff !important; background:#1b2036 !important;}
.stTabs [data-baseweb="tab"] {font-weight:600;}
.stButton>button[kind="primary"] {background:linear-gradient(90deg,#e11d48,#7c3aed); color:#fff; border:0; font-weight:700; padding:.6rem 1.6rem;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<header class="hero">
  <h1><span aria-hidden="true">💥 </span>BlastRadius AI</h1>
  <p>Know what your code change breaks before you ship it.</p>
  <ol style="list-style:none;padding:0;margin:0" aria-label="How it works">
    <li class="chip" style="display:inline-block">Old and new code</li>
    <li class="chip" style="display:inline-block"><span aria-hidden="true">→ </span>AST analysis</li>
    <li class="chip" style="display:inline-block"><span aria-hidden="true">→ </span>Gemini AI</li>
    <li class="chip" style="display:inline-block"><span aria-hidden="true">→ </span>Impact report</li>
  </ol>
</header>
""", unsafe_allow_html=True)


def load_sample():
    st.session_state["old_text"] = (SAMPLES / "old.py").read_text()
    st.session_state["new_text"] = (SAMPLES / "new.py").read_text()


with st.sidebar:
    st.markdown("### Settings")
    api_key = st.text_input("Gemini API key (optional)", type="password",
                            help="Leave empty to use GEMINI_API_KEY from the .env file.")
    st.button("Load sample code", on_click=load_sample, width="stretch")
    st.caption("No key? You still get the full static analysis.")
    st.markdown("### How it works")
    st.markdown("1. AST finds what changed\n2. Call graph finds who is affected\n3. Gemini explains the risk\n\n"
                "Static analysis finds the facts; AI only explains them.")


def code_input(label: str, key: str) -> str:
    with st.container(border=True):
        st.markdown(f"### {label}")
        up = st.file_uploader(f"Upload {label.lower()} as a .py file", type=["py"], key=key + "_file")
        text = st.text_area(f"Or paste {label.lower()} code here", height=260, key=key + "_text")
    return up.getvalue().decode("utf-8", errors="replace") if up else text


st.markdown("## Input")
c1, c2 = st.columns(2)
with c1:
    old_src = code_input("Previous version", "old")
with c2:
    new_src = code_input("Updated version", "new")

if st.button("Analyze impact", type="primary"):
    if not old_src.strip() or not new_src.strip():
        st.warning("Please provide both versions (upload, paste, or click 'Load sample code').")
    elif len(old_src) > MAX_CHARS or len(new_src) > MAX_CHARS:
        st.error(f"Input too large (limit {MAX_CHARS:,} characters per file).")
    else:
        with st.spinner("Running static analysis..."):
            res = analyze(old_src, new_src)
        ai = None
        if not res["error"] and any(res["changes"].values()):
            findings = {k: res[k] for k in ("changes", "callers", "possibly_broken_callers", "diffs")}
            ck = hashlib.sha256(json.dumps(findings, sort_keys=True).encode()).hexdigest()
            cache = st.session_state.setdefault("ai_cache", {})
            if ck in cache:                      # same findings -> reuse, no extra API call
                ai = cache[ck]
            else:
                with st.spinner("Asking Gemini to assess the risk..."):
                    ai = assess_impact(findings, api_key or None)
                if not ai["error"]:
                    cache[ck] = ai               # never cache failures
        st.session_state["result"] = (res, ai)

if "result" not in st.session_state:
    st.stop()

res, ai = st.session_state["result"]
if res["error"]:
    st.error(res["error"])
    st.stop()

ch = res["changes"]
broken = res["possibly_broken_callers"]
st.markdown("## Analysis results")
cols = st.columns(4)
for col, (label, n, color) in zip(cols, [("Added", len(ch["added"]), KIND["added"]),
                                          ("Modified", len(ch["modified"]), KIND["modified"]),
                                          ("Deleted", len(ch["deleted"]), KIND["deleted"]),
                                          ("Possibly broken callers", len(broken), "#c084fc")]):
    col.markdown(f'<div class="kpi" style="--c:{color}" role="group" aria-label="{label}: {n}">'
                 f'<div class="n">{n}</div><div class="l">{label}</div></div>', unsafe_allow_html=True)

if not any(ch.values()):
    st.success("No function-level changes detected (comment and formatting-only edits are ignored).")
    st.stop()

t_map, t_chg, t_call, t_ai, t_test = st.tabs(
    ["Impact map", "Changes", "Callers", "AI risk assessment", "Suggested tests"])

with t_map:
    st.caption("Arrows point from a caller to the function it calls. Green = added, amber = modified, "
               "dashed red = deleted, dark red = caller of a deleted function, grey = affected caller. "
               "A text version is available below the graph.")
    kind_of = {n: "added" for n in ch["added"]} | {n: "modified" for n in ch["modified"]} | \
              {n: "deleted" for n in ch["deleted"]}
    lines = ['digraph G {', 'rankdir=LR; bgcolor="transparent"; pad=0.3;',
             'node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=14 fontcolor="white" color="none" margin="0.2,0.1"];',
             'edge [color="#9ca3af" arrowsize=0.8];']
    for n, kd in kind_of.items():
        style = 'style="rounded,filled,dashed" color="#ffffff"' if kd == "deleted" else ""
        lines.append(f'"{n}" [fillcolor="{KIND[kd]}" fontcolor="#0b0f1a" {style}];')
    seen = set()
    for target, callers in res["callers"].items():
        for c in callers:
            if c not in kind_of and c not in seen:
                lines.append(f'"{c}" [fillcolor="{"#7f1d1d" if c in broken else "#374151"}"];')
                seen.add(c)
            lines.append(f'"{c}" -> "{target}"' + (' [color="#ef4444" style=dashed]' if target in ch["deleted"] else "") + ";")
    lines.append("}")
    st.graphviz_chart("\n".join(lines), width="stretch")
    with st.expander("Impact map as text (accessible version)"):
        for target, callers in res["callers"].items():
            kd = kind_of.get(target, "modified")
            st.markdown(f"- `{target}` ({kd}) is called by: "
                        + (", ".join(f"`{c}`" for c in callers) if callers else "no direct callers found"))
    if broken:
        st.error("Still call a deleted function: " + ", ".join(f"`{b}`" for b in broken))

with t_chg:
    for label, names in (("added", ch["added"]), ("modified", ch["modified"]), ("deleted", ch["deleted"])):
        for n in names:
            st.markdown(f'<div class="card" style="--c:{KIND[label]}"><span class="pill" style="--c:{KIND[label]}">'
                        f'{label.upper()}</span> &nbsp;<b>{escape(n)}</b></div>', unsafe_allow_html=True)
            if label == "modified":
                st.code(res["diffs"].get(n) or "(no textual difference)", language="diff")

with t_call:
    for target, callers in res["callers"].items():
        kd = "deleted" if target in ch["deleted"] else ("added" if target in ch["added"] else "modified")
        names = ", ".join(f"<code>{escape(c)}</code>" for c in callers) or "<i>no direct callers found</i>"
        warn = " <b>Warning: these may now be broken.</b>" if kd == "deleted" and callers else ""
        st.markdown(f'<div class="card" style="--c:{KIND[kd]}"><b>{escape(target)}</b> '
                    f'<span class="pill" style="--c:{KIND[kd]}">{kd.upper()}</span>'
                    f'<div class="sub">Called by: {names}{warn}</div></div>', unsafe_allow_html=True)

with t_ai:
    if ai is None or ai["error"]:
        st.info(ai["error"] if ai else "No AI assessment available.")
    else:
        risk = (ai["overall_risk"] or "medium").lower()
        st.markdown(f'<div class="risk-banner" style="--c:{RISK.get(risk, "#888")}" role="status">'
                    f'<div class="big">Overall risk: {escape(risk.upper())}</div>'
                    f'<div>{escape(ai["summary"])}</div></div>', unsafe_allow_html=True)
        for r in ai["risks"]:
            sev = str(r.get("severity", "")).lower()
            st.markdown(f'<div class="card" style="--c:{RISK.get(sev, "#888")}">'
                        f'<b>{escape(str(r.get("function")))}</b> '
                        f'<span class="pill" style="--c:{RISK.get(sev, "#888")}">{escape(sev.upper())} RISK</span>'
                        f'<div class="sub">{escape(str(r.get("reason")))}</div></div>', unsafe_allow_html=True)
        if ai.get("model"):
            st.caption(f"Generated by {ai['model']}. AI suggestions need developer review.")

with t_test:
    if ai is None or ai["error"]:
        st.info(ai["error"] if ai else "No AI assessment available.")
    else:
        for i, t in enumerate(ai["suggested_tests"], 1):
            st.markdown(f'<div class="card" style="--c:#38bdf8"><b>Test {i}: {escape(str(t.get("target")))}</b>'
                        f'<div class="sub"><b>Scenario:</b> {escape(str(t.get("scenario")))}</div>'
                        f'<div class="sub"><b>Why:</b> {escape(str(t.get("why")))}</div></div>',
                        unsafe_allow_html=True)


def build_report() -> str:
    out = ["# BlastRadius AI report", "",
           f"- Added: {', '.join(ch['added']) or 'none'}",
           f"- Modified: {', '.join(ch['modified']) or 'none'}",
           f"- Deleted: {', '.join(ch['deleted']) or 'none'}",
           f"- Possibly broken callers: {', '.join(broken) or 'none'}", "", "## Direct callers"]
    out += [f"- {t}: {', '.join(c) or '-'}" for t, c in res["callers"].items()]
    if ai and not ai["error"]:
        out += ["", f"## AI assessment (overall risk: {ai['overall_risk']})", "", ai["summary"], ""]
        out += [f"- **{r.get('function')}** ({r.get('severity')}): {r.get('reason')}" for r in ai["risks"]]
        out += ["", "## Suggested tests"]
        out += [f"- **{t.get('target')}**: {t.get('scenario')} (why: {t.get('why')})" for t in ai["suggested_tests"]]
    return "\n".join(out)


st.download_button("Download report (.md)", build_report(), "blastradius_report.md")

with st.expander("Limitations"):
    st.markdown(
        "- Static analysis can miss dynamic dispatch, `getattr`, decorators and monkeypatching.\n"
        "- Callers in files you did not upload are not seen.\n"
        "- Calls are matched by function name only, so same-named functions may be conflated.\n"
        "- AI suggestions need developer review.")
