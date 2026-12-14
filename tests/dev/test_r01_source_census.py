"""Pure static source-census regression fixtures; no producer execution."""
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[2] / "scripts/dev/lite/r01_source_census.py"
SPEC = importlib.util.spec_from_file_location("r01_source_census", PATH)
census = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(census)


class SourceCensusTests(unittest.TestCase):
    def test_duplicate_json_and_identity_fail_closed(self):
        with self.assertRaises(census.CensusError):
            census.decode_json('{"a": 1, "a": 2}')
        errors = []
        census.unique([{"id": "a"}, {"id": "a"}], lambda r: r["id"], "node", errors)
        self.assertEqual(errors, ["duplicate node: a"])

    def test_missing_and_stale_rows_are_distinct(self):
        errors = []
        census.reconcile_set({"one", "two"}, {"two", "three"}, "producer", errors)
        self.assertEqual(errors, ["missing producer: one", "stale producer: three"])

    def test_lexical_paths_and_complete_ranges(self):
        for path in ("../outside", "/absolute", "a/../b", "a//b", "a\\b", ".git/config"):
            with self.subTest(path=path), self.assertRaises(census.CensusError):
                census.safe_path(path)
        self.assertTrue(census.ranges_cover([(1, 3), (4, 9)], 9))
        self.assertFalse(census.ranges_cover([(1, 3), (5, 9)], 9))
        self.assertFalse(census.ranges_cover([(1, 10)], 9))

    def test_static_selector_extraction_does_not_execute_source(self):
        source = 'raise RuntimeError("must not execute")\nNAMESPACES = {\n "alpha": (other.VALUE, "x", ""),\n}\n'
        self.assertEqual(census.selector_lines(source), {"alpha": 3})
        with self.assertRaises(census.CensusError):
            census.selector_lines("NAMESPACES = dict(alpha=1)")

    def test_nested_symbols_and_call_candidates(self):
        source = "class Outer:\n    def method(self):\n        def nested():\n            return module.action()\n        return nested()\n"
        result = census.metadata(source, "sample.py")
        self.assertEqual([x["name"] for x in result["symbols"]],
                         ["Outer", "Outer.method", "Outer.method.nested"])
        self.assertIn("module.action", [x["target"] for x in result["call_candidates"]])
        self.assertTrue(all(x["status"] == "pending" for x in result["symbols"]))

    def test_pending_and_unjustified_exclusions_do_not_close(self):
        errors, pending = [], []
        census.check_status({"status": "pending"}, "source", errors, pending)
        census.check_status({"status": "excluded_with_evidence"}, "exclusion", errors, pending)
        census.check_status({"status": "source_boundary_external"}, "external", errors, pending)
        self.assertEqual(pending, ["source"])
        self.assertEqual(errors, ["unjustified exclusion: exclusion",
                                  "incomplete external interface: external"])

    def test_minimum_discovery_never_counts_census_as_runtime_source(self):
        entry = ("100644", "blob", "a" * 40)
        tree = {"scripts/dev/lite/dev_storage_new.py": entry,
                census.AUDIT + "ledger.json": entry,
                "tests/dev/test_new.py": entry}
        self.assertEqual(census.baseline_candidates(tree, {"extra.py"}),
                         {"scripts/dev/lite/dev_storage_new.py", "tests/dev/test_new.py", "extra.py"})
