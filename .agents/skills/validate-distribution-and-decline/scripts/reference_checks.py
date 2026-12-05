#!/usr/bin/env python3
"""Compute independent chart references; no app/browser tests are performed."""
import argparse
from collections import Counter, defaultdict
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import sys
from zipfile import ZipFile


class EmbeddedDataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.capture = False
        self.found = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "embedded-data":
            self.found += 1
            self.capture = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.parts.append(data)


def read_embedded(raw):
    parser = EmbeddedDataParser()
    parser.feed(raw.decode("utf-8-sig"))
    if parser.found != 1:
        raise ValueError("Expected exactly one embedded-data script; adapt explicitly to the actual schema")
    data = json.loads("".join(parser.parts))
    columns = data["columns"]
    required = {"release", "AREA", "OCC_CODE", "OCC_TITLE", "priority_score", "score_status", "employment_change_pct"}
    if len(columns) != len(set(columns)) or not required.issubset(columns):
        raise ValueError("Missing required or duplicate data columns")
    rows = []
    for values in data["rows"]:
        if not isinstance(values, list) or len(values) != len(columns):
            raise ValueError("Expected equal-width array rows; inspect the source schema")
        rows.append(dict(zip(columns, values)))
    return rows, data.get("config", {})


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def clean_title(title, code):
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Missing occupation title for " + code)
    title = " ".join(title.split())
    # Strip only this occupation's trailing code for a display reference.
    # Never change identifiers or singularize names.
    title = re.sub(r"[\s.\u00b7|,;:/()\[\]\u2013\u2014-]*" + re.escape(code) + r"[)\]\s]*$", "", title).strip()
    if not title:
        raise ValueError("Title contains only an occupation code: " + code)
    return title


def calculate(rows, config=None, release=None, bin_width=2.5):
    if not number(bin_width) or not 0 < bin_width <= 100:
        raise ValueError("bin-width must be finite and in (0, 100]")
    # Avoid accidentally allocating an unbounded bin array from a CLI typo.
    if math.ceil(100 / bin_width) > 10000:
        raise ValueError("More than 10000 bins requested; inspect the histogram definition")
    config = config or {}
    releases = sorted({str(r["release"]) for r in rows})
    if release is None:
        if len(releases) != 1:
            raise ValueError("Select --release explicitly for a multi-release or empty input")
        release = releases[0]
    selected = [r for r in rows if str(r["release"]) == release]
    if not selected:
        raise ValueError("Selected release has no records")
    keys = [(r["release"], str(r["AREA"]), str(r["OCC_CODE"])) for r in selected]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate release/area/occupation source keys; resolve before calculating")
    scores = []
    grouped = defaultdict(list)
    for r in selected:
        score = r["priority_score"]
        if r["score_status"] == "Scored":
            if not number(score) or not 0 <= score <= 100:
                raise ValueError("Invalid scored priority_score; do not silently omit it")
            scores.append(score)
        elif score is not None:
            raise ValueError("Unscored record has a numeric/non-null score; do not treat it as zero")
        code = r["OCC_CODE"]
        if not isinstance(code, str) or not code.strip():
            raise ValueError("Occupation codes must be nonempty source strings")
        change = r["employment_change_pct"]
        if change is not None and not number(change):
            raise ValueError("Invalid employment_change_pct for " + code)
        grouped[code].append(r)
    count = math.ceil(100 / bin_width)
    bins = [{"lower": i * bin_width, "upper": min(100, (i + 1) * bin_width), "count": 0} for i in range(count)]
    for score in scores:
        index = min(int(score // bin_width), count - 1)
        bins[index]["count"] += 1
    ranking = []
    missing_occupation_count = 0
    partial_missing = []
    for code, group in grouped.items():
        values = {r["employment_change_pct"] for r in group if r["employment_change_pct"] is not None}
        if len(values) > 1:
            raise ValueError("Conflicting employment changes across areas for " + code + "; do not average or select the first")
        titles = {clean_title(r["OCC_TITLE"], code) for r in group}
        if len(titles) != 1:
            raise ValueError("Conflicting source titles for " + code + "; inspect the intended display mapping")
        if not values:
            missing_occupation_count += 1
            continue
        if any(r["employment_change_pct"] is None for r in group):
            partial_missing.append(code)
        change = next(iter(values))
        if change < 0:
            ranking.append({"OCC_CODE": code, "display_title": next(iter(titles)), "employment_change_pct": change, "source_area_records": len(group)})
    ranking.sort(key=lambda r: (r["employment_change_pct"], r["OCC_CODE"]))
    source_missing = sum(r["employment_change_pct"] is None for r in selected)
    return {
        "kind": "independent_reference_only",
        "release": release,
        "score_version": config.get("score_version"),
        "config_reference_count_for_separate_comparison": config.get("reference_count"),
        "distribution": {"source_record_count": len(selected), "scored_record_count": len(scores), "unscored_record_count": len(selected) - len(scores), "valid_zero_scores": scores.count(0), "score_sum": math.fsum(scores), "score_min": min(scores) if scores else None, "score_max": max(scores) if scores else None, "bin_width": bin_width, "interval_rule": "[lower, upper), final upper bound 100 inclusive", "bins": bins},
        "decline": {"source_occupation_count": len(grouped), "distinct_declining_occupations": len(ranking), "missing_change_records": source_missing, "occupations_without_any_change": missing_occupation_count, "occupations_with_partial_missing_change": sorted(partial_missing), "sort_rule": "employment_change_pct ascending, OCC_CODE ascending", "top_20": ranking[:20], "top_50": ranking[:50], "all": ranking},
        "not_verified_by_this_helper": ["Rendered chart data and bin conventions", "Top 20 / Top 50 / All browser interactions", "Filter isolation and empty-state rendering", "Original dataset provenance and projection horizon", "Live app availability and version identity"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--html", type=Path)
    source.add_argument("--zip", type=Path)
    parser.add_argument("--member", help="Exact HTML member in the ZIP; required with --zip")
    parser.add_argument("--release")
    parser.add_argument("--bin-width", type=float, default=2.5)
    args = parser.parse_args()
    try:
        if args.zip:
            if not args.member:
                parser.error("--member is required with --zip")
            with ZipFile(args.zip) as archive:
                raw = archive.read(args.member)
            provenance = {"archive": str(args.zip.resolve()), "member": args.member}
        else:
            if args.member:
                parser.error("--member applies only to --zip")
            raw = args.html.read_bytes()
            provenance = {"html": str(args.html.resolve())}
        rows, config = read_embedded(raw)
        result = calculate(rows, config, args.release, args.bin_width)
        result["input"] = {**provenance, "html_sha256": hashlib.sha256(raw).hexdigest()}
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
