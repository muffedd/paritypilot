#!/usr/bin/env python3
"""Gemini client for ParityPilot: explanation, translation and repair.

Live mode calls the Gemini API (AI Studio). Recorded mode replays a saved
session for deterministic demos and is always labeled in the UI.

Failures: HTTP 429 / temporary errors get bounded retries with backoff,
then a clear failure state. Never a silent wrong answer.
"""
import json
import os
import re
import time

KEY_PATH = "/home/sandbox/.vault/gemini-api-key-ai-studio-46d701/password"
DEFAULT_MODEL = os.environ.get("PARITYPILOT_MODEL", "gemini-3.5-flash")
MAX_RETRIES = 3


class GeminiFailure(Exception):
    """Clear failure state for the UI."""


def load_key():
    with open(KEY_PATH) as f:
        return f.read().strip()


TRANSLATE_PROMPT = """You are the translation engine inside ParityPilot, a verified
COBOL-modernization tool.

Translate this COBOL batch program to Python 3. Rules:
- The Python program must read "employees.dat" and write "report_python.txt"
  in its working directory, then print a summary like the COBOL DISPLAYs.
- Output report lines MUST be byte-identical in layout to the COBOL report:
  id (5), space, name (20), space, gross Z(5).99 style (width 8, 2 decimals),
  space, tax (width 8), space, net (width 8).
- Money arithmetic must match COBOL semantics: COMPUTE ... ROUNDED is
  round-half-up; use decimal.Decimal with ROUND_HALF_UP. Never use float
  for money.
- Explain each procedure paragraph in one sentence.

Return ONLY a JSON object:
{{"explanation": "<2-3 sentence plain explanation of the whole program>",
 "paragraphs": [{{"name": "<PARAGRAPH>", "lines": "<start-end>",
   "explanation": "<one sentence>"}}],
 "python_code": "<the full python program>"}}

COBOL source, with line numbers:
{numbered_source}
"""

REPAIR_PROMPT = """You are the repair engine inside ParityPilot.

A previous COBOL-to-Python translation FAILED the behavioural parity check:
both programs were run on the same input and their output records were diffed.

COBOL source:
{numbered_source}

Current Python translation:
{python_code}

Parity check result: {identical}/{total} records identical ({parity}%).
Mismatched records (COBOL is ground truth):
{mismatches}

These mismatches map to COBOL paragraph lines: {suspect}

Fix ONLY the behaviour that caused the mismatches. Keep the report layout
byte-identical. Money arithmetic must match COBOL ROUNDED (round-half-up);
use decimal.Decimal. Return ONLY a JSON object:
{{"diagnosis": "<one sentence: what was wrong>",
 "python_code": "<the full corrected python program>"}}
"""


def _extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise GeminiFailure("Gemini returned no JSON object - flagged for human review.")
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as e:
        raise GeminiFailure(f"Gemini returned malformed JSON ({e}) - flagged for human review.")


def _numbered(source):
    return "\n".join(f"{i:4d}  {ln}" for i, ln in enumerate(source.splitlines(), 1))


class GeminiClient:
    def __init__(self, model=DEFAULT_MODEL):
        from google import genai
        self.model = model
        self.client = genai.Client(api_key=load_key())

    def _call(self, prompt):
        last = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                r = self.client.models.generate_content(
                    model=self.model, contents=prompt)
                return r.text
            except Exception as e:
                msg = str(e)
                last = e
                transient = ("429" in msg or "RESOURCE_EXHAUSTED" in msg
                             or "503" in msg or "UNAVAILABLE" in msg
                             or "500" in msg or "INTERNAL" in msg)
                if not transient or attempt == MAX_RETRIES:
                    break
                wait = 2 ** attempt
                time.sleep(wait)
        raise GeminiFailure(
            f"Gemini API failed after {MAX_RETRIES} bounded retries "
            f"(rate limit or temporary error). Last error: {last}. "
            "No output was accepted - try again later.")

    def translate(self, cobol_source):
        text = self._call(TRANSLATE_PROMPT.format(
            numbered_source=_numbered(cobol_source)))
        return _extract_json(text)

    def repair(self, cobol_source, python_code, report):
        mism = [r for r in report["records"] if not r["match"]]
        mism_txt = "\n".join(
            f'  record {m["record"]} (line {m["line"]}):\n'
            f'    COBOL : {m["cobol"]}\n    PYTHON: {m["python"]}'
            for m in mism[:8])
        suspect = "; ".join(
            f'{s["paragraph"]} lines {s["lines"]}'
            for m in mism for s in m.get("suspect_lines", []))
        text = self._call(REPAIR_PROMPT.format(
            numbered_source=_numbered(cobol_source),
            python_code=python_code,
            identical=report["records_identical"],
            total=report["records_total"],
            parity=report["parity_pct"],
            mismatches=mism_txt, suspect=suspect or "unknown"))
        return _extract_json(text)


class RecordedClient:
    """Replays a recorded Gemini session for deterministic, labeled demos."""

    def __init__(self, session_path):
        with open(session_path) as f:
            self.session = json.load(f)

    def translate(self, cobol_source):
        time.sleep(1.2)
        return self.session["translate"]

    def repair(self, cobol_source, python_code, report):
        time.sleep(1.2)
        return self.session["repair"]
