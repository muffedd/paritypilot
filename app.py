import json
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "core"))
from engine import parity_check, EngineError  # noqa: E402
from gemini_client import GeminiClient, RecordedClient, GeminiFailure  # noqa: E402

BASE = os.path.dirname(__file__)
COBOL_PATH = os.path.join(BASE, "samples", "payroll.cob")
INPUT_PATH = os.path.join(BASE, "samples", "employees.dat")
RECORDED_PATH = os.path.join(BASE, "fixtures", "recorded_session.json")
MODE = os.environ.get("PARITYPILOT_MODE", "live")
MODEL = os.environ.get("PARITYPILOT_MODEL", "gemini-3.5-flash-lite")

st.set_page_config(page_title="ParityPilot", layout="wide")

st.markdown("""
<style>
.stApp { background:#0b0b0d; color:#eee; }
.block-container { padding-top:1.2rem; max-width:1500px; }
h1,h2,h3 { color:#fff; }
.pp-tag { color:#ED2024; font-weight:700; }
.pp-badge { display:inline-block; padding:2px 10px; border-radius:10px;
  font-size:13px; font-weight:600; margin-left:8px; }
.pp-live { background:#10361c; color:#5be584; border:1px solid #2c6e41; }
.pp-rec { background:#3a2a10; color:#ffce7a; border:1px solid #6e562c; }
.pp-err { background:#3a1414; color:#ff9d9d; border:1px solid #6e2c2c;
  padding:10px 14px; border-radius:8px; font-size:14px; }
.pp-ok { background:#10361c; color:#5be584; border:1px solid #2c6e41;
  padding:10px 14px; border-radius:8px; font-size:15px; font-weight:600; }
.pp-warn { background:#3a2a10; color:#ffce7a; border:1px solid #6e562c;
  padding:10px 14px; border-radius:8px; font-size:14px; }
.pp-card { background:#141416; border:1px solid #2c2c30; border-radius:10px;
  padding:12px 16px; margin-bottom:10px; }
.pp-src { font-family:monospace; font-size:12.5px; color:#bbb; }
.pp-mut { color:#888; font-size:13px; }
section[data-testid="stSidebar"] { display:none; }
header[data-testid="stHeader"] { display:none; }
footer { display:none; }
#MainMenu { display:none; }
</style>
""", unsafe_allow_html=True)

cobol_source = open(COBOL_PATH).read()

@st.cache_resource
def get_client():
    if MODE == "recorded":
        return RecordedClient(RECORDED_PATH)
    return GeminiClient(model=MODEL)

client = get_client()

badge = ('<span class="pp-badge pp-rec">RECORDED Gemini session - labeled demo; execution + diff are live</span>'
         if MODE == "recorded" else
         f'<span class="pp-badge pp-live">LIVE - Gemini API ({MODEL})</span>')

st.markdown(f"# ParityPilot {badge}", unsafe_allow_html=True)
st.markdown('<span class="pp-tag">Verified COBOL-to-Python migration, proven by execution.</span> '
            '<span class="pp-mut">Gemini explains and translates. Both programs run on the same input. '
            'Every output record is diffed and mapped back to COBOL source lines.</span>',
            unsafe_allow_html=True)
st.divider()

# ---------- state ----------
for k, v in {"translation": None, "report": None, "attempt": 0,
             "history": [], "code": None, "diagnosis": None}.items():
    st.session_state.setdefault(k, v)

# ---------- step 1: supply ----------
st.subheader("1. Supply - legacy module + sample input")
c1, c2 = st.columns(2)
with c1:
    st.markdown("**COBOL module** `payroll.cob` (self-written sample, MIT)")
    numbered = "\n".join(f"{i:3d} {ln}" for i, ln in enumerate(cobol_source.splitlines(), 1))
    st.code(numbered, language="cobol")
with c2:
    st.markdown("**Sample input** `employees.dat` (fixed-width: id, name, hours, rate 9(3)V99)")
    st.code(open(INPUT_PATH).read(), language=None)
    st.caption("E0003 is the trap: 45h x 33.33 = 1499.85 gross, so 10% tax is 149.985 - "
               "COBOL ROUNDED gives 149.99; naive round() gives 149.98.")

# ---------- step 2: translate ----------
st.subheader("2. Translate - Gemini explains and drafts the Python")
if st.button("Explain + Translate with Gemini", type="primary"):
    st.session_state.update(translation=None, report=None, attempt=0,
                            history=[], code=None, diagnosis=None)
    with st.spinner("Gemini is reading the module..."):
        try:
            t = client.translate(cobol_source)
            st.session_state.translation = t
            st.session_state.code = t["python_code"]
            st.session_state.attempt = 1
        except GeminiFailure as e:
            st.markdown(f'<div class="pp-err">Gemini failure state: {e}</div>',
                        unsafe_allow_html=True)

t = st.session_state.translation
if t:
    st.info(t["explanation"])
    for para in t.get("paragraphs", []):
        st.markdown(
            f'<div class="pp-card"><b>{para["name"]}</b> '
            f'<span class="pp-mut">COBOL lines {para.get("lines", "?")}</span><br/>'
            f'{para["explanation"]}</div>', unsafe_allow_html=True)
    st.session_state.code = st.text_area(
        "Translated Python (human-editable before any run)",
        value=st.session_state.code, height=260)

# ---------- step 3: parity ----------
if st.session_state.code:
    st.subheader("3. Verify - run BOTH programs on the same input, diff every record")
    if st.button("Run parity check", type="primary"):
        with st.spinner("Compiling COBOL (GnuCOBOL) + running both..."):
            try:
                rep = parity_check(COBOL_PATH, INPUT_PATH, st.session_state.code)
                st.session_state.report = rep
                st.session_state.history.append(
                    {"attempt": st.session_state.attempt, "parity": rep["parity_pct"]})
            except EngineError as e:
                st.markdown(f'<div class="pp-err">Engine failure state: {e}</div>',
                            unsafe_allow_html=True)

rep = st.session_state.report
if rep:
    m1, m2, m3 = st.columns(3)
    m1.metric("Output parity", f'{rep["parity_pct"]}%')
    m2.metric("Records identical", f'{rep["records_identical"]} / {rep["records_total"]}')
    m3.metric("Translation attempt", st.session_state.attempt)
    rows = []
    for r in rep["records"]:
        rows.append({
            "record": r["record"], "verdict": "MATCH" if r["match"] else "MISMATCH",
            "COBOL (ground truth)": r["cobol"].rstrip(),
            "Python": r["python"].rstrip(),
            "suspect COBOL lines": "; ".join(
                f'{s["paragraph"]} {s["lines"]}' for s in r.get("suspect_lines", []))})
    st.dataframe(rows, use_container_width=True, height=260)
    bad = [r for r in rep["records"] if not r["match"]]
    if bad:
        st.markdown(f'<div class="pp-warn">{len(bad)} record(s) diverge. Each mismatch is mapped '
                    'to the COBOL paragraph that produced it - repair is bounded, nothing is silently accepted.</div>',
                    unsafe_allow_html=True)

        st.subheader("4. Repair - the diff goes back to Gemini (max 3 attempts)")
        if st.session_state.attempt < 3 and st.button("Repair with Gemini"):
            with st.spinner("Gemini is repairing against the diff..."):
                try:
                    fix = client.repair(cobol_source, st.session_state.code, rep)
                    st.session_state.diagnosis = fix.get("diagnosis", "")
                    st.session_state.code = fix["python_code"]
                    st.session_state.attempt += 1
                    st.session_state.report = None
                    st.rerun()
                except GeminiFailure as e:
                    st.markdown(f'<div class="pp-err">Gemini failure state: {e}</div>',
                                unsafe_allow_html=True)
    else:
        st.markdown('<div class="pp-ok">100% output parity on identical inputs. '
                    'Ready for human accept - the evidence report travels with the code.</div>',
                    unsafe_allow_html=True)

if st.session_state.diagnosis:
    st.success("Repair diagnosis: " + st.session_state.diagnosis)
    st.caption("Attempt history: " + json.dumps(st.session_state.history))

# ---------- step 5: review ----------
if rep and not [r for r in rep["records"] if not r["match"]]:
    st.subheader("5. Review - a human accepts, edits or rejects")
    verdict = st.radio("Reviewer decision", ["Pending", "Accept", "Reject"], horizontal=True)
    if verdict == "Accept":
        st.markdown('<div class="pp-ok">ACCEPTED - verified Python module + evidence report '
                    '(parity 100%, attempt history, source traceability).</div>',
                    unsafe_allow_html=True)
        evidence = {
            "module": "payroll.cob (self-written sample, MIT)",
            "gemini_model": MODEL if MODE == "live" else f"recorded session ({MODEL} run)",
            "attempts": st.session_state.history,
            "final_parity_pct": rep["parity_pct"],
            "paragraphs": rep["paragraphs"],
        }
        st.download_button("Download evidence report (JSON)", json.dumps(evidence, indent=2),
                           "paritypilot_evidence.json")
    elif verdict == "Reject":
        st.markdown('<div class="pp-err">REJECTED - the module stays flagged for manual migration.</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="pp-warn">PENDING - unverified output is never merged.</div>',
                    unsafe_allow_html=True)

# ---------- robustness ----------
with st.expander("Robustness: invalid input and API-failure handling"):
    st.markdown("**Invalid input** - an empty input file:")
    if st.button("Run with empty input"):
        empty = os.path.join(BASE, "fixtures", "empty.dat")
        open(empty, "w").close()
        try:
            parity_check(COBOL_PATH, empty, st.session_state.code or "print()")
        except EngineError as e:
            st.markdown(f'<div class="pp-err">{e}</div>', unsafe_allow_html=True)
    st.markdown("**API failure** - bounded retries with backoff, then a clear failure state "
                "(demonstrated live: gemini-3.5-flash returned 503 high-demand during this build; "
                "ParityPilot retried 3x with backoff, surfaced the state, and fell back to "
                "gemini-3.5-flash-lite). Keys stay server-side, never in the repo or the demo.")
