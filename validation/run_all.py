"""Run the four dashboard validation skills and consolidate their results.

This is the coordinating agent's tool. It runs each member's validator on the
same dashboard and workbook, converts every result to the team format
(Check performed -> Expected result -> Actual result -> Pass/Fail -> Evidence),
independently re-checks every FAIL, and writes one consolidated report.

Run from the repository root:
    python validation/run_all.py
    python validation/run_all.py --skills score table          # recheck only some skills
    python validation/run_all.py --browser                        # skill 3 browser checks (needs Playwright)
    python validation/run_all.py --csv export.csv --occupation 15-1232 --occupation 43-9021

Exit codes: 0 = no dashboard failure, 1 = confirmed or unadjudicated failure,
2 = invalid or missing inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"
DEFAULT_HTML = ROOT / "app" / "AI_Workforce_Investment_Planner.html"
DEFAULT_SOURCE = ROOT / "data_pipeline" / "outputs" / "final_cleaned_core.xlsx"
TIMEOUT_SECONDS = 600

SKILL_INFO = {
    "score": ("validate-score-composition", "01 Scope & coverage + 02 Priority score", "validate-score-composition"),
    "distribution": ("validate-distribution-and-decline", "03 Distribution + job decline ranking", "validate-distribution-and-decline"),
    "regional": ("validate-regional-map", "04 Explore California areas", "validate-regional-map"),
    "table": ("validate-table-and-export", "05 Occupation × area records", "validate-table-and-export"),
}
SOURCE_FIELDS = [
    "release", "area_class", "AREA", "AREA_TITLE", "OCC_CODE", "OCC_TITLE",
    "job_exposure", "claude_usage_pct", "TOT_EMP", "A_MEAN", "employment_change_pct",
]
KEY = ["release", "AREA", "OCC_CODE"]
APPROVED_TITLES = {("15-2051", "Data Scientists"): "Data Scientist"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def embedded_data(html: Path) -> dict:
    text = html.read_text(encoding="utf-8")
    match = re.search(r'<script id="embedded-data" type="application/json">(.*?)</script>', text, re.S)
    if not match:
        raise ValueError(f"No #embedded-data block in {html}")
    return json.loads(match.group(1))


def git_state() -> dict:
    def git(*args: str) -> str:
        try:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    return {"commit": git("rev-parse", "--short", "HEAD") or "unknown",
            "dirty_files": len([line for line in git("status", "--porcelain").splitlines() if line])}


def run(name: str, command: list[str], cwd: Path, log_dir: Path) -> dict:
    """Run one validator, keeping its exit code and console output as evidence."""
    try:
        proc = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS)
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        code, out, err = None, "", f"Timed out after {TIMEOUT_SECONDS} s"
    (log_dir / f"{name}.log").write_text(
        f"$ {' '.join(command)}\nexit={code}\n--- stdout ---\n{out}\n--- stderr ---\n{err}\n", encoding="utf-8")
    return {"exit_code": code, "stdout": out, "stderr": err}


def status_of(raw: str | None) -> str:
    value = (raw or "").strip().upper()
    if value == "PASS":
        return "PASS"
    if value == "FAIL":
        return "FAIL"
    return "NOT VERIFIED"  # NOT VERIFIED / NOT RUN / Not tested: never a pass


def compact(value, limit: int = 220) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def row(skill: str, check: str, expected, actual, status: str, evidence: str) -> dict:
    return {"skill": skill, "check": check, "expected": compact(expected), "actual": compact(actual),
            "status": status, "evidence": evidence}


# ---------------------------------------------------------------- skill runners

def run_score(html: Path, source: Path | None, out: Path, logs: Path) -> tuple[list, dict]:
    folder = SKILLS / SKILL_INFO["score"][2]
    result_file = out / "score" / "source-checks.json"
    result_file.parent.mkdir(parents=True, exist_ok=True)
    self_test = run("score-self-test", [sys.executable, "validate.py", "--self-test"], folder, logs)
    command = [sys.executable, "validate.py", "--html", str(html), "--out", str(result_file)]
    if source:
        command += ["--source", str(source)]
    proc = run("score", command, folder, logs)
    rows = [row("score", "Validator self-test", "Self-test passes", (self_test["stdout"] or self_test["stderr"]).strip(),
                "PASS" if self_test["exit_code"] == 0 else "FAIL", "logs/score-self-test.log")]
    if not result_file.exists():
        rows.append(row("score", "Validator run", "Result JSON written", proc["stderr"].strip(), "NOT VERIFIED", "logs/score.log"))
        return rows, proc
    for check in json.loads(result_file.read_text(encoding="utf-8"))["checks"]:
        rows.append(row("score", check["check"], "Meets SKILL.md rule for this check ID", check.get("detail"),
                        status_of(check["status"]), "score/source-checks.json"))
    return rows, proc


def run_distribution(html: Path, out: Path, logs: Path, data: dict) -> tuple[list, dict]:
    folder = SKILLS / SKILL_INFO["distribution"][2] / "scripts"
    tests = run("distribution-tests", [sys.executable, "test_reference_checks.py"], folder, logs)
    proc = run("distribution", [sys.executable, "reference_checks.py", "--html", str(html), "--bin-width", "2.5"], folder, logs)
    rows = [row("distribution", "Helper regression tests", "All unit tests pass",
                (tests["stderr"] or tests["stdout"]).strip().splitlines()[-1:] or "",
                "PASS" if tests["exit_code"] == 0 else "FAIL", "logs/distribution-tests.log")]
    try:
        ref = json.loads(proc["stdout"])
    except ValueError:
        rows.append(row("distribution", "Reference helper run", "Reference JSON produced", proc["stderr"].strip(),
                        "NOT VERIFIED", "logs/distribution.log"))
        return rows, proc
    target = out / "distribution" / "reference.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(ref, ensure_ascii=False, indent=2), encoding="utf-8")
    dist, decline = ref["distribution"], ref["decline"]
    config_count = data["config"].get("reference_count")
    rows.append(row("distribution", "DIST-01 Histogram reference population",
                    f"Scored records = dashboard reference_count ({config_count})",
                    f"{dist['scored_record_count']} scored of {dist['source_record_count']}; {dist['unscored_record_count']} unscored",
                    "PASS" if dist["scored_record_count"] == config_count else "FAIL", "distribution/reference.json"))
    rows.append(row("distribution", "DIST-02 Unscored records not plotted as zero",
                    "Unscored records have no score; bin counts sum to scored records",
                    f"valid zero scores = {dist['valid_zero_scores']}; bin total = {sum(b['count'] for b in dist['bins'])}",
                    "PASS" if sum(b["count"] for b in dist["bins"]) == dist["scored_record_count"] else "FAIL",
                    "distribution/reference.json (reference only; rendered bins need a browser)"))

    page = html.read_text(encoding="utf-8")
    has_section = 'id="decline-section"' in page and 'id="job-decline"' in page
    options = re.findall(r'<select id="decline-limit">(.*?)</select>', page, re.S)
    values = re.findall(r'value="([^"]+)"', options[0]) if options else []
    rows.append(row("distribution", "DECLINE-01 Decline chart present", "Section #decline-section with chart #job-decline",
                    "present" if has_section else "missing", "PASS" if has_section else "FAIL", "app HTML markup"))
    rows.append(row("distribution", "DECLINE-04 Top 20 / Top 50 / All options", ["20", "50", "all"], values,
                    "PASS" if values == ["20", "50", "all"] else "FAIL", "app HTML <select id=decline-limit>"))
    n = decline["distinct_declining_occupations"]
    rows.append(row("distribution", "DECLINE-02 One entry per declining occupation",
                    "Distinct SOC codes with negative change, no conflicting area values",
                    f"{n} declining occupations; {len(decline['occupations_with_partial_missing_change'])} with partial missing values",
                    "PASS" if not decline["occupations_with_partial_missing_change"] else "FAIL", "distribution/reference.json"))
    # Tie rule: the helper breaks ties by OCC_CODE; the dashboard documents "job title, then
    # occupation code". validate-distribution-and-decline rule 4 uses code only when the chart documents no rule, so the
    # orders may differ inside a tie group but must agree on every change value by position.
    items = decline["all"]
    documented = sorted(items, key=lambda i: (i["employment_change_pct"], i["display_title"].casefold(), i["OCC_CODE"]))
    value_mismatch = [p for p, (a, b) in enumerate(zip(items, documented)) if a["employment_change_pct"] != b["employment_change_pct"]]
    within_ties = sum(a["OCC_CODE"] != b["OCC_CODE"] for a, b in zip(items, documented))
    caption_rule = "Ties are ordered by job title, then occupation code" in page
    rows.append(row("distribution", "DECLINE-03 Values and order under the documented tie rule",
                    "Most negative change first; ties ordered by job title, then code (dashboard caption)",
                    f"{n} entries; change values agree at every position; {within_ties} positions reorder only inside tie groups"
                    if not value_mismatch else f"change values differ at positions {value_mismatch[:5]}",
                    "PASS" if not value_mismatch and caption_rule else "FAIL",
                    "distribution/reference.json; rendered order still needs a browser"))
    for name in ref.get("not_verified_by_this_helper", []):
        rows.append(row("distribution", name, "Observed in a browser", "Helper does not render or click the chart",
                        "NOT VERIFIED", "distribution SKILL.md: browser step"))
    return rows, proc


def run_regional(html: Path, out: Path, logs: Path, browser: bool, live: str | None) -> tuple[list, dict]:
    folder = SKILLS / SKILL_INFO["regional"][2]
    result_file = out / "regional" / "validation_results.json"
    result_file.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "validate.py", str(html), "--out", str(result_file)]
    if browser:
        command.append("--browser")
    if live:
        command += ["--live", live]
    proc = run("regional", command, folder, logs)
    if not result_file.exists():
        return [row("regional", "Validator run", "Result JSON written", proc["stderr"].strip(), "NOT VERIFIED", "logs/regional.log")], proc
    rows = []
    for check in json.loads(result_file.read_text(encoding="utf-8"))["checks"]:
        rows.append(row("regional", check["check_performed"], check.get("expected_result"), check.get("actual_result"),
                        status_of(check["status"]), compact(check.get("evidence"), 120)))
    return rows, proc


def run_table(html: Path, source: Path | None, out: Path, logs: Path, args) -> tuple[list, dict]:
    folder = SKILLS / SKILL_INFO["table"][2]
    self_test = run("table-self-test", [sys.executable, "validate.py", "--self-test"], folder, logs)
    rows = [row("table", "Validator self-test", "Self-test passes", (self_test["stdout"] or self_test["stderr"]).strip(),
                "PASS" if self_test["exit_code"] == 0 else "FAIL", "logs/table-self-test.log")]
    if source is None:
        rows.append(row("table", "Workbook reconciliation", "Workbook supplied", "No workbook", "NOT VERIFIED", "--source"))
        return rows, {"exit_code": None}
    result_file = out / "table" / ("export-checks.json" if args.csv else "source-checks.json")
    result_file.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "validate.py", "--source", str(source), "--html", str(html), "--out", str(result_file)]
    if args.csv:
        command += ["--csv", str(args.csv)]
        for code in args.occupation:
            command += ["--occupation", code]
        for area in args.area:
            command += ["--area", area]
        if args.employment_min is not None:
            command += ["--employment-min", str(args.employment_min)]
        if args.employment_max is not None:
            command += ["--employment-max", str(args.employment_max)]
    proc = run("table", command, folder, logs)
    if not result_file.exists():
        rows.append(row("table", "Validator run", "Result JSON written", proc["stderr"].strip(), "NOT VERIFIED", "logs/table.log"))
        return rows, proc
    for check in json.loads(result_file.read_text(encoding="utf-8"))["checks"]:
        rows.append(row("table", check["check"], "Meets SKILL.md rule for this check", check.get("detail"),
                        status_of(check["status"]), f"table/{result_file.name}"))
    return rows, proc


# ---------------------------------------------------------------- adjudication

def is_missing(value) -> bool:
    return value is None or value == "" or (isinstance(value, float) and math.isnan(value))


def reconcile_workbook(source: Path, data: dict) -> dict:
    """Coordinator's own workbook-vs-dashboard comparison; blank cells count as missing."""
    from openpyxl import load_workbook  # local import: only needed when a workbook is supplied

    sheet = load_workbook(source, read_only=True, data_only=True)["cleaned_data"]
    rows_iter = sheet.iter_rows(values_only=True)
    header = list(next(rows_iter))
    workbook = {}
    for values in rows_iter:
        record = dict(zip(header, values))
        if all(is_missing(v) for v in record.values()):
            continue
        record = {k: (str(record[k]) if k in KEY + ["area_class", "AREA_TITLE", "OCC_TITLE"] and not is_missing(record[k]) else record[k]) for k in SOURCE_FIELDS}
        workbook[tuple(record[k] for k in KEY)] = record
    embedded = {}
    for values in data["rows"]:
        record = dict(zip(data["columns"], values))
        embedded[tuple(record[k] for k in KEY)] = record
    mismatches = {field: 0 for field in SOURCE_FIELDS}
    for key in workbook.keys() & embedded.keys():
        src, emb = workbook[key], embedded[key]
        for field in SOURCE_FIELDS:
            a, b = src[field], emb[field]
            if field == "OCC_TITLE":
                a = APPROVED_TITLES.get((src["OCC_CODE"], a), a)
            if is_missing(a) and is_missing(b):
                continue
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                if not math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12):
                    mismatches[field] += 1
            elif a != b:
                mismatches[field] += 1
    return {"workbook_rows": len(workbook), "embedded_rows": len(embedded),
            "workbook_only": len(workbook.keys() - embedded.keys()),
            "embedded_only": len(embedded.keys() - workbook.keys()),
            "mismatches_by_field": mismatches}


def adjudicate(rows: list, source: Path | None, data: dict) -> list:
    """Independently re-check each FAIL before it is reported as a dashboard defect."""
    verdicts, recheck = [], None
    for r in rows:
        if r["status"] != "FAIL":
            continue
        verdict = {"skill": r["skill"], "check": r["check"], "original": r["actual"]}
        field = r["check"].split(": ", 1)[1] if r["check"].startswith("Workbook to embedded records: ") else None
        if source and ("Workbook to embedded source reconciliation" in r["check"] or field in SOURCE_FIELDS):
            recheck = recheck or reconcile_workbook(source, data)
            keys_ok = not recheck["workbook_only"] and not recheck["embedded_only"]
            clean = keys_ok and (recheck["mismatches_by_field"][field] == 0 if field
                                 else not any(recheck["mismatches_by_field"].values()))
            if clean:
                verdict.update(
                    independent_result=recheck, classification="VALIDATOR DEFECT",
                    reason=("The coordinator's own comparison (blank workbook cells and null dashboard values both "
                            "count as missing) finds 0 mismatches for this check, so the skill's FAIL comes from how it "
                            "reads or compares values, not from the dashboard. Known cause in validate-score-composition: its workbook "
                            "reader returns '' for blank cells while the dashboard stores null."),
                    handoff=f"Return to the {r['skill']} owner: normalize missing values before comparing; rerun the check.")
            else:
                verdict.update(
                    independent_result=recheck, classification="DASHBOARD DEFECT (confirmed)",
                    reason="The coordinator's independent comparison reproduces the mismatch.",
                    handoff="Fix the dashboard data or pipeline, then rerun validate-score-composition, validate-table-and-export and this recheck.")
        else:
            verdict.update(classification="UNADJUDICATED",
                           reason="No independent recheck implemented; reproduce manually before treating as a dashboard defect.",
                           handoff=f"Ask the {r['skill']} owner for exact reproduction steps.")
        verdicts.append(verdict)
    return verdicts


# ---------------------------------------------------------------- report

def md_cell(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def write_report(out: Path, provenance: dict, rows: list, verdicts: list, runs: dict) -> Path:
    lines = ["# Coordinated dashboard validation report", "",
             f"- Run: {provenance['run_time']}",
             f"- Git commit: `{provenance['git']['commit']}` ({provenance['git']['dirty_files']} uncommitted changes)",
             f"- Dashboard: `{provenance['html']}` · SHA-256 `{provenance['html_sha256']}`",
             f"- Score version {provenance['score_version']} · release {provenance['release']} · "
             f"{provenance['records']} records · {provenance['reference_count']} scored",
             f"- Workbook: {provenance['source_note']}",
             f"- Live URL: {provenance['live'] or 'not checked'}", "",
             "## Summary", "", "| Skill | Section | PASS | FAIL | NOT VERIFIED | Validator exit |", "| --- | --- | ---: | ---: | ---: | --- |"]
    for key, (label, section, _) in SKILL_INFO.items():
        mine = [r for r in rows if r["skill"] == key]
        if not mine:
            continue
        count = {s: sum(r["status"] == s for r in mine) for s in ("PASS", "FAIL", "NOT VERIFIED")}
        lines.append(f"| {label} | {section} | {count['PASS']} | {count['FAIL']} | {count['NOT VERIFIED']} | {runs.get(key, {}).get('exit_code')} |")
    lines += ["", "## Coordinator verdicts on failures", ""]
    if not verdicts:
        lines.append("No FAIL results.")
    for v in verdicts:
        lines += [f"### {v['skill']} · {v['check']}", "",
                  f"- Classification: **{v['classification']}**",
                  f"- Skill result: {md_cell(v['original'])}",
                  f"- Coordinator recheck: {md_cell(compact(v.get('independent_result', 'not available'), 400))}",
                  f"- Reason: {v['reason']}",
                  f"- Handoff: {v['handoff']}", ""]
    for key, (label, section, _) in SKILL_INFO.items():
        mine = [r for r in rows if r["skill"] == key]
        if not mine:
            continue
        lines += ["", f"## {label} — {section}", "",
                  "| Check performed | Expected result | Actual result | Pass/Fail | Evidence |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| {md_cell(r['check'])} | {md_cell(r['expected'])} | {md_cell(r['actual'])} | {r['status']} | {md_cell(r['evidence'])} |" for r in mine]
    blocked = [r for r in rows if r["status"] == "NOT VERIFIED"]
    lines += ["", "## Not verified (needs browser, live URL or downloaded CSV)", ""]
    lines += [f"- {r['skill']} · {md_cell(r['check'])}: {md_cell(r['actual'])}" for r in blocked] or ["None."]
    report = out / "COORDINATED_REPORT.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="final_cleaned_core.xlsx (kept out of Git)")
    parser.add_argument("--skills", nargs="+", choices=list(SKILL_INFO), default=list(SKILL_INFO))
    parser.add_argument("--out", type=Path, help="Report folder (default validation/reports/<timestamp>)")
    parser.add_argument("--browser", action="store_true", help="validate-regional-map browser checks (requires Playwright)")
    parser.add_argument("--live", help="Deployed app URL for validate-regional-map live checks")
    parser.add_argument("--csv", type=Path, help="CSV actually downloaded from the app, for validate-table-and-export")
    parser.add_argument("--occupation", action="append", default=[])
    parser.add_argument("--area", action="append", default=[])
    parser.add_argument("--employment-min", type=int)
    parser.add_argument("--employment-max", type=int)
    args = parser.parse_args()

    html = args.html.resolve()
    if not html.is_file():
        print(f"INPUT ERROR: dashboard not found: {html}", file=sys.stderr)
        return 2
    source = args.source.resolve() if args.source and args.source.is_file() else None
    data = embedded_data(html)
    config = data["config"]
    out = (args.out or ROOT / "validation" / "reports" / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    logs = out / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    source_note = "not supplied: workbook checks are NOT VERIFIED"
    if source:
        digest = sha256(source)
        match = "matches" if digest == config.get("source_sha256") else "DOES NOT MATCH"
        source_note = f"`{source.name}` · SHA-256 `{digest}` ({match} the dashboard's recorded source hash)"
    provenance = {"run_time": datetime.now().isoformat(timespec="seconds"), "git": git_state(),
                  "html": str(html.relative_to(ROOT)) if html.is_relative_to(ROOT) else str(html),
                  "html_sha256": sha256(html), "score_version": config.get("score_version"),
                  "release": config.get("release"), "records": len(data["rows"]),
                  "reference_count": config.get("reference_count"), "source_note": source_note, "live": args.live}

    rows, runs = [], {}
    if "score" in args.skills:
        new, runs["score"] = run_score(html, source, out, logs); rows += new
    if "distribution" in args.skills:
        new, runs["distribution"] = run_distribution(html, out, logs, data); rows += new
    if "regional" in args.skills:
        new, runs["regional"] = run_regional(html, out, logs, args.browser, args.live); rows += new
    if "table" in args.skills:
        new, runs["table"] = run_table(html, source, out, logs, args); rows += new

    verdicts = adjudicate(rows, source, data)
    (out / "results.json").write_text(json.dumps({"provenance": provenance, "rows": rows, "verdicts": verdicts},
                                                 ensure_ascii=False, indent=2), encoding="utf-8")
    report = write_report(out, provenance, rows, verdicts, runs)

    counts = {s: sum(r["status"] == s for r in rows) for s in ("PASS", "FAIL", "NOT VERIFIED")}
    open_failures = [v for v in verdicts if v["classification"] != "VALIDATOR DEFECT"]
    print(f"PASS {counts['PASS']} | FAIL {counts['FAIL']} | NOT VERIFIED {counts['NOT VERIFIED']}")
    for v in verdicts:
        print(f"  {v['classification']}: {v['skill']} | {v['check']}")
    print(f"Report: {report}")
    return 1 if open_failures else 0


if __name__ == "__main__":
    sys.exit(main())
