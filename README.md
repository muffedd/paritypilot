# ParityPilot

Verified COBOL-to-Python migration, proven by execution.
CODERED'26 Round 1 - Track 1 / Niveus Solutions / PS 01, Direction 01 (Legacy batch translation).

Gemini explains and translates one COBOL batch module; ParityPilot then compiles the
original with GnuCOBOL, runs BOTH programs on the same input, diffs every output
record, and maps each mismatch back to the COBOL source lines. A bounded repair
loop feeds diffs back to Gemini. A human accepts, edits or rejects; unverified
output stays flagged.

## Layout
- `app.py` - Streamlit review UI (steps: supply, translate, verify, repair, review)
- `core/engine.py` - compile/run/diff/traceability (no LLM calls)
- `core/gemini_client.py` - Gemini API client with bounded 429/503 retries + clear failure states
- `samples/payroll.cob` - self-written payroll batch sample (MIT, see below)
- `samples/make_data.py` - generates `employees.dat` (E0003 is the rounding trap)
- `fixtures/` - recorded Gemini session for deterministic, labeled demos

## Model
Default `gemini-3.5-flash-lite` (AI Studio free tier) via the Gemini API
(google-genai SDK). Override with `PARITYPILOT_MODEL`. Keys stay server-side
in protected local config, never in the repo.

## Run
```
pip install -r requirements.txt   # streamlit, google-genai, playwright(video only)
# install GnuCOBOL 3.x, set COBC path in core/engine.py
PARITYPILOT_MODE=live streamlit run app.py        # live Gemini
PARITYPILOT_MODE=recorded streamlit run app.py    # labeled replay of a recorded Gemini session
python3 core/engine.py samples/payroll.cob samples/employees.dat fixtures/translated_fixed.py
```

## Known limits (stated per the challenge brief)
Small batch modules, simplified line-sequential file I/O, partial COBOL coverage.
Unsupported constructs are flagged for human review, not guessed. Translated code
is a proposal, never production-ready; the parity check is the evidence.

## Sample licence
`samples/payroll.cob` and `samples/employees.dat` were written by the team for
this challenge and are released under the MIT licence.
