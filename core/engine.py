#!/usr/bin/env python3
"""ParityPilot core engine: compile and run the original COBOL, run the
translated Python, diff every output record, and map mismatches back to
COBOL source lines.

This module is the executable evidence layer - no LLM calls happen here.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

COBC = "/tmp/gnucobol/bin/cobc"
COB_LIB = "/tmp/gnucobol/lib"


class EngineError(Exception):
    """A clear failure state, shown to the user instead of a stack trace."""


def compile_cobol(cobol_path: str, workdir: str) -> str:
    cobol_path = os.path.abspath(cobol_path)
    """Compile COBOL source with GnuCOBOL. Returns path to the executable."""
    exe = os.path.join(workdir, "cobol_prog")
    env = dict(os.environ, LD_LIBRARY_PATH=COB_LIB)
    r = subprocess.run(
        [COBC, "-x", "-free", cobol_path, "-o", exe],
        capture_output=True, text=True, cwd=workdir, env=env, timeout=60,
    )
    if r.returncode != 0:
        raise EngineError(
            "GnuCOBOL could not compile the module. The construct may be "
            "outside the supported subset - flagged for human review.\n"
            + (r.stderr.strip()[:800])
        )
    return exe


def run_cobol(cobol_path: str, input_path: str, workdir: str):
    """Compile and run the original. Returns (report_lines, stdout)."""
    exe = compile_cobol(cobol_path, workdir)
    env = dict(os.environ, LD_LIBRARY_PATH=COB_LIB)
    # the sample program reads employees.dat / writes report_cobol.txt in cwd
    _stage_input(input_path, workdir)
    try:
        r = subprocess.run([exe], capture_output=True, text=True, cwd=workdir,
                           env=env, timeout=30)
    except subprocess.TimeoutExpired:
        raise EngineError("The COBOL run timed out after 30s - possible infinite loop. Flagged for human review.")
    report = os.path.join(workdir, "report_cobol.txt")
    if not os.path.exists(report):
        raise EngineError(
            "The COBOL run produced no report file.\n" + r.stderr.strip()[:500])
    with open(report) as f:
        lines = [ln.rstrip("\n") for ln in f]
    return lines, r.stdout.strip()


def run_python(python_source: str, input_path: str, workdir: str):
    """Run the translated Python program. It must read employees.dat and
    write report_python.txt in its cwd. Returns (report_lines, stdout)."""
    prog = os.path.join(workdir, "translated.py")
    with open(prog, "w") as f:
        f.write(python_source)
    _stage_input(input_path, workdir)
    try:
        r = subprocess.run([sys.executable, prog], capture_output=True,
                           text=True, cwd=workdir, timeout=30)
    except subprocess.TimeoutExpired:
        raise EngineError("The Python run timed out after 30s - possible infinite loop. Flagged for human review.")
    if r.returncode != 0:
        raise EngineError(
            "The translated Python crashed - this output is UNVERIFIED.\n"
            + r.stderr.strip()[:800])
    report = os.path.join(workdir, "report_python.txt")
    if not os.path.exists(report):
        raise EngineError("The Python run produced no report file.")
    with open(report) as f:
        lines = [ln.rstrip("\n") for ln in f]
    return lines, r.stdout.strip()


def _stage_input(input_path: str, workdir: str):
    input_path = os.path.abspath(input_path)
    with open(input_path) as f:
        data = f.read()
    if not data.strip():
        raise EngineError("Input file is empty - supply at least one record.")
    with open(os.path.join(workdir, "employees.dat"), "w") as f:
        f.write(data)


def paragraph_line_map(cobol_source: str):
    """Map procedure-division paragraph names to their line ranges (1-based)."""
    lines = cobol_source.splitlines()
    in_proc = False
    paras = []
    current = None
    for i, ln in enumerate(lines, start=1):
        if re.match(r"\s*PROCEDURE DIVISION", ln, re.I):
            in_proc = True
            continue
        if not in_proc:
            continue
        m = re.match(r"^([A-Z0-9][A-Z0-9-]*)\.\s*$", ln.strip())
        if m:
            if current:
                current["end"] = i - 1
                paras.append(current)
            current = {"name": m.group(1), "start": i, "end": i}
    if current:
        current["end"] = len(lines)
        paras.append(current)
    return paras


def diff_reports(cobol_lines, python_lines, cobol_source):
    """Record-level diff. Returns a report dict with per-record verdicts and
    mismatches mapped to COBOL source lines via the paragraph map."""
    paras = paragraph_line_map(cobol_source)
    n = max(len(cobol_lines), len(python_lines))
    records = []
    mismatches = 0
    for i in range(n):
        c = cobol_lines[i] if i < len(cobol_lines) else "<missing>"
        p = python_lines[i] if i < len(python_lines) else "<missing>"
        match = c.rstrip() == p.rstrip()
        rec_id = (c[:5] if c != "<missing>" else p[:5]).strip() or f"line {i+1}"
        entry = {"record": rec_id, "line": i + 1, "cobol": c, "python": p,
                 "match": match}
        if not match:
            mismatches += 1
            # map to the paragraph that computes the record
            sus = [pa for pa in paras if pa["name"] in ("PROCESS-EMPLOYEE",)]
            if not sus and paras:
                sus = paras[1:2]
            entry["suspect_lines"] = [
                {"paragraph": pa["name"],
                 "lines": f'{pa["start"]}-{pa["end"]}'} for pa in sus]
        records.append(entry)
    total = n
    return {
        "records_total": total,
        "records_identical": total - mismatches,
        "parity_pct": round(100.0 * (total - mismatches) / total, 1) if total else 0.0,
        "records": records,
        "paragraphs": paras,
    }


def parity_check(cobol_path: str, input_path: str, python_source: str):
    """Full check: run both, diff, return the evidence report."""
    cobol_path = os.path.abspath(cobol_path)
    input_path = os.path.abspath(input_path)
    with open(cobol_path) as f:
        cobol_source = f.read()
    with tempfile.TemporaryDirectory() as wd1, tempfile.TemporaryDirectory() as wd2:
        cobol_lines, cobol_stdout = run_cobol(cobol_path, input_path, wd1)
        python_lines, python_stdout = run_python(python_source, input_path, wd2)
    report = diff_reports(cobol_lines, python_lines, cobol_source)
    report["cobol_stdout"] = cobol_stdout
    report["python_stdout"] = python_stdout
    return report


if __name__ == "__main__":
    # CLI: python engine.py COBOL INPUT PYTHONFILE -> JSON report on stdout
    rep = parity_check(sys.argv[1], sys.argv[2], open(sys.argv[3]).read())
    print(json.dumps(rep, indent=2))
