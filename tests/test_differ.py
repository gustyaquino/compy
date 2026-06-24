"""Tests for compy.differ — multi-way line alignment and diff summary."""
from __future__ import annotations

import unittest

from compy.differ import build_aligned_rows, compute_diff_summary


class TestComputeDiffSummary(unittest.TestCase):

    def test_identical(self):
        lines = ["a\n", "b\n"]
        added, removed = compute_diff_summary(lines, lines)
        self.assertEqual(added, 0)
        self.assertEqual(removed, 0)

    def test_added_lines(self):
        ref    = ["a\n"]
        target = ["a\n", "b\n", "c\n"]
        added, removed = compute_diff_summary(ref, target)
        self.assertEqual(added, 2)
        self.assertEqual(removed, 0)

    def test_removed_lines(self):
        ref    = ["a\n", "b\n", "c\n"]
        target = ["a\n"]
        added, removed = compute_diff_summary(ref, target)
        self.assertEqual(added, 0)
        self.assertEqual(removed, 2)

    def test_replaced_lines(self):
        ref    = ["a\n", "b\n"]
        target = ["a\n", "x\n"]
        added, removed = compute_diff_summary(ref, target)
        self.assertEqual(added, 1)
        self.assertEqual(removed, 1)

    def test_empty_files(self):
        added, removed = compute_diff_summary([], [])
        self.assertEqual(added, 0)
        self.assertEqual(removed, 0)


class TestBuildAlignedRows(unittest.TestCase):

    def _make_infos(self, mapping: dict[str, list[str]]) -> dict:
        return {p: {"lines": lines} for p, lines in mapping.items()}

    def test_empty_projects(self):
        rows = build_aligned_rows({}, [])
        self.assertEqual(rows, [])

    def test_single_project(self):
        infos = self._make_infos({"A": ["x\n", "y\n"]})
        rows  = build_aligned_rows(infos, ["A"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["A"], "x\n")
        self.assertEqual(rows[1]["A"], "y\n")

    def test_two_identical_projects(self):
        lines = ["a\n", "b\n", "c\n"]
        infos = self._make_infos({"A": lines, "B": lines})
        rows  = build_aligned_rows(infos, ["A", "B"])
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(row["A"], row["B"])

    def test_simple_replace(self):
        infos = self._make_infos({"A": ["a\n", "b\n"], "B": ["a\n", "x\n"]})
        rows  = build_aligned_rows(infos, ["A", "B"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["A"], "a\n")
        self.assertEqual(rows[0]["B"], "a\n")
        self.assertEqual(rows[1]["A"], "b\n")
        self.assertEqual(rows[1]["B"], "x\n")

    def test_one_sided_insert_mid_file(self):
        infos = self._make_infos({"A": ["a\n", "b\n"], "B": ["a\n", "x\n", "b\n"]})
        rows  = build_aligned_rows(infos, ["A", "B"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["A"], "a\n")
        self.assertEqual(rows[0]["B"], "a\n")
        self.assertIsNone(rows[1]["A"])
        self.assertEqual(rows[1]["B"], "x\n")
        self.assertEqual(rows[2]["A"], "b\n")
        self.assertEqual(rows[2]["B"], "b\n")

    def test_one_sided_insert_post_anchor(self):
        infos = self._make_infos({"A": ["a\n"], "B": ["a\n", "x\n", "y\n"]})
        rows  = build_aligned_rows(infos, ["A", "B"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["A"], "a\n")
        self.assertEqual(rows[0]["B"], "a\n")
        self.assertIsNone(rows[1]["A"])
        self.assertEqual(rows[1]["B"], "x\n")
        self.assertIsNone(rows[2]["A"])
        self.assertEqual(rows[2]["B"], "y\n")

    def test_deleted_lines(self):
        infos = self._make_infos({"A": ["a\n", "b\n", "c\n"], "B": ["a\n", "c\n"]})
        rows  = build_aligned_rows(infos, ["A", "B"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["A"], "a\n")
        self.assertEqual(rows[0]["B"], "a\n")
        self.assertEqual(rows[1]["A"], "b\n")
        self.assertIsNone(rows[1]["B"])
        self.assertEqual(rows[2]["A"], "c\n")
        self.assertEqual(rows[2]["B"], "c\n")

    # ── Staircase regression tests ────────────────────────────────────────

    def test_staircase_regression_post_anchor(self):
        """Multiple projects inserting the same lines post-anchor must share rows, not staircase."""
        infos = self._make_infos({
            "A": ["{\n"],
            "B": ["{\n", "  x = 1\n", "  y = 2\n"],
            "C": ["{\n", "  x = 1\n", "  y = 2\n"],
            "D": ["{\n", "  x = 1\n", "  y = 2\n"],
        })
        rows = build_aligned_rows(infos, ["A", "B", "C", "D"])

        self.assertEqual(len(rows), 3, f"Expected 3 rows, got {len(rows)} (staircase bug?)")

        self.assertEqual(rows[0]["A"], "{\n")
        self.assertEqual(rows[0]["B"], "{\n")
        self.assertEqual(rows[0]["C"], "{\n")
        self.assertEqual(rows[0]["D"], "{\n")

        self.assertIsNone(rows[1]["A"])
        self.assertEqual(rows[1]["B"], "  x = 1\n")
        self.assertEqual(rows[1]["C"], "  x = 1\n")
        self.assertEqual(rows[1]["D"], "  x = 1\n")

        self.assertIsNone(rows[2]["A"])
        self.assertEqual(rows[2]["B"], "  y = 2\n")
        self.assertEqual(rows[2]["C"], "  y = 2\n")
        self.assertEqual(rows[2]["D"], "  y = 2\n")

    def test_staircase_regression_mid_file(self):
        """Multiple projects inserting the same line mid-file must share a single row."""
        infos = self._make_infos({
            "A": ["a\n", "b\n"],
            "B": ["a\n", "x\n", "b\n"],
            "C": ["a\n", "x\n", "b\n"],
            "D": ["a\n", "x\n", "b\n"],
        })
        rows = build_aligned_rows(infos, ["A", "B", "C", "D"])

        self.assertEqual(len(rows), 3, f"Expected 3 rows, got {len(rows)} (staircase bug?)")

        self.assertEqual(rows[0]["A"], "a\n")

        self.assertIsNone(rows[1]["A"])
        self.assertEqual(rows[1]["B"], "x\n")
        self.assertEqual(rows[1]["C"], "x\n")
        self.assertEqual(rows[1]["D"], "x\n")

        self.assertEqual(rows[2]["A"], "b\n")
        self.assertEqual(rows[2]["B"], "b\n")
        self.assertEqual(rows[2]["C"], "b\n")
        self.assertEqual(rows[2]["D"], "b\n")

    def test_different_insertions_share_row(self):
        """Projects inserting *different* lines at the same anchor position share one row.

        B inserts "p" and C inserts "q" both after "a" — they're at the same relative
        position, so they land in the same output row with differing cell values.
        """
        infos = self._make_infos({
            "A": ["a\n"],
            "B": ["a\n", "p\n"],
            "C": ["a\n", "q\n"],
        })
        rows = build_aligned_rows(infos, ["A", "B", "C"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["A"], "a\n")
        self.assertEqual(rows[0]["B"], "a\n")
        self.assertEqual(rows[0]["C"], "a\n")
        self.assertIsNone(rows[1]["A"])
        self.assertEqual(rows[1]["B"], "p\n")
        self.assertEqual(rows[1]["C"], "q\n")


if __name__ == "__main__":
    unittest.main()
