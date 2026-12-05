#!/usr/bin/env python3
"""Regression fixtures for the independent oracle, not browser/app tests."""
import unittest
from reference_checks import calculate, clean_title, read_embedded


def row(code="15-2051", area="A", score=50, status="Scored", change=-10, title="Example occupation", release="May 2025"):
    return {"release": release, "AREA": area, "OCC_CODE": code, "OCC_TITLE": title, "priority_score": score, "score_status": status, "employment_change_pct": change}


class ReferenceRegressionTests(unittest.TestCase):
    def test_histogram_keeps_real_zero_excludes_unscored_and_counts_endpoints(self):
        records = [row(area=str(i), score=s) for i, s in enumerate([0, 2.5, 99.9, 100])]
        records.append(row(area="missing", score=None, status="Insufficient Data"))
        d = calculate(records)["distribution"]
        self.assertEqual((d["source_record_count"], d["scored_record_count"], d["valid_zero_scores"]), (5, 4, 1))
        self.assertEqual((d["bins"][0]["count"], d["bins"][1]["count"], d["bins"][-1]["count"]), (1, 1, 2))
        self.assertEqual(sum(b["count"] for b in d["bins"]), 4)

    def test_decline_deduplicates_areas_not_names_and_includes_unscored(self):
        records = [row(area="A"), row(area="B"), row(code="15-2052", score=None, status="Insufficient Data", change=-20), row(code="15-2053", change=10)]
        d = calculate(records)["decline"]
        self.assertEqual([r["OCC_CODE"] for r in d["all"]], ["15-2052", "15-2051"])
        self.assertEqual(d["all"][1]["source_area_records"], 2)
        self.assertEqual(d["all"][1]["employment_change_pct"], -10)

    def test_conflicting_values_fail_instead_of_arbitrary_aggregation(self):
        with self.assertRaisesRegex(ValueError, "Conflicting employment"):
            calculate([row(area="A", change=-10), row(area="B", change=-20)])

    def test_source_duplicate_and_invalid_scores_fail(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            calculate([row(), row()])
        for score, status in [(0, "Insufficient Data"), (None, "Scored"), (float("nan"), "Scored"), (True, "Scored"), (101, "Scored")]:
            with self.subTest(score=score, status=status):
                with self.assertRaises(ValueError):
                    calculate([row(score=score, status=status)])

    def test_top_options_and_ties_use_one_ranking(self):
        records = [row(code=f"15-{2000+i}", change=-10, title="Same display title") for i in reversed(range(65))]
        d = calculate(records)["decline"]
        self.assertEqual([len(d[k]) for k in ["top_20", "top_50", "all"]], [20, 50, 65])
        self.assertEqual(d["top_20"], d["all"][:20])
        self.assertEqual(d["top_50"], d["all"][:50])
        self.assertEqual(d["all"][0]["OCC_CODE"], "15-2000")

    def test_small_and_empty_decline_populations(self):
        for n in [0, 1, 19, 20, 21, 49, 50, 51]:
            records = [row(code=f"15-{2000+i}") for i in range(n)] or [row(change=0)]
            d = calculate(records)["decline"]
            self.assertEqual([len(d[k]) for k in ["top_20", "top_50", "all"]], [min(n, 20), min(n, 50), n])

    def test_missing_change_is_not_zero_and_does_not_hide_scored_records(self):
        d = calculate([row(change=None)])
        self.assertEqual(d["distribution"]["scored_record_count"], 1)
        self.assertEqual(d["decline"]["missing_change_records"], 1)
        self.assertEqual(d["decline"]["distinct_declining_occupations"], 0)
        d = calculate([row(area="A", change=None), row(area="B", change=-5)])["decline"]
        self.assertEqual(d["occupations_with_partial_missing_change"], ["15-2051"])

    def test_release_scope_and_clean_display_name(self):
        with self.assertRaisesRegex(ValueError, "multi-release"):
            calculate([row(), row(release="Other release")])
        self.assertEqual(calculate([row(), row(release="Other release")], release="May 2025")["distribution"]["source_record_count"], 1)
        self.assertEqual(clean_title("Data Scientists · 15-2051", "15-2051"), "Data Scientists")
        self.assertEqual(clean_title("A long occupation title, including other specialties", "15-2051"), "A long occupation title, including other specialties")

    def test_embedded_parser_checks_schema(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            read_embedded(b"<html></html>")
        with self.assertRaisesRegex(ValueError, "required"):
            read_embedded(b'<script id="embedded-data" type="application/json">{"columns":[],"rows":[]}</script>')


if __name__ == "__main__":
    unittest.main(verbosity=2)
