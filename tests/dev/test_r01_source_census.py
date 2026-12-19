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

    def test_normalized_source_identity_and_range_drift_fail_closed(self):
        files = {"source.py": {"blob": "b" * 40, "commit": "c" * 40, "line_count": 4}}
        errors = []
        census._source_range({"path": "source.py", "blob": "d" * 40,
                              "commit": "c" * 40, "start": 1, "end": 5},
                             files, "source", errors)
        self.assertIn("stale source blob: source", errors)
        self.assertIn("invalid source range: source", errors)

    def test_bidirectional_graph_requires_valid_endpoints_and_reverse_edges(self):
        files = {"source.py": {"blob": "b" * 40, "commit": "c" * 40, "line_count": 2}}
        graph = {
            "nodes": [{"id": "node:a", "path": "source.py", "blob": "b" * 40,
                       "commit": "c" * 40, "start": 1, "end": 1,
                       "producer_ids": ["unknown"], "status": "source_reconciled"}],
            "forward_edges": [{"id": "edge:a", "source": "node:a", "destination": "node:missing",
                                "source_path": "source.py", "source_blob": "b" * 40,
                                "source_line": 1, "edge_type": "call", "call_mechanism": "static",
                                "read_write": "call/access", "failure_propagation": "conservative",
                                "status": "source_reconciled", "evidence": {}}],
            "reverse_edges": [], "dynamic_dispatch": [], "coverage": {"unresolved_internal_edges": 0},
        }
        errors, pending = [], []
        census._validate_graph_records(graph, files, errors, pending)
        self.assertTrue(any("broken forward graph endpoint" in x for x in errors))
        self.assertTrue(any("reverse edge" in x for x in errors))

    def test_dynamic_pending_and_producer_association_do_not_close(self):
        files = {"source.py": {"blob": "b" * 40, "commit": "c" * 40, "line_count": 2}}
        graph = {
            "nodes": [{"id": "node:a", "path": "source.py", "blob": "b" * 40,
                       "commit": "c" * 40, "start": 1, "end": 1,
                       "producer_ids": [], "status": "source_reconciled"}],
            "forward_edges": [], "reverse_edges": [],
            "dynamic_dispatch": [{"id": "dynamic:a", "path": "source.py", "blob": "b" * 40,
                                   "commit": "c" * 40, "start": 1, "end": 1,
                                   "resolution": "unresolved internal candidate", "status": "source_reconciled"}],
            "coverage": {"unresolved_internal_edges": 0},
        }
        errors, pending = [], []
        census._validate_graph_records(graph, files, errors, pending)
        self.assertTrue(any("producer association" in x for x in errors))
        self.assertTrue(any("unresolved dynamic dispatch" in x for x in errors))

    def test_dynamic_reconciled_explanation_is_not_pending(self):
        files = {"source.py": {"blob": "b" * 40, "commit": "c" * 40, "line_count": 2}}
        graph = {
            "nodes": [], "forward_edges": [], "reverse_edges": [],
            "dynamic_dispatch": [{
                "id": "dynamic:source.py:1:1", "path": "source.py",
                "blob": "b" * 40, "commit": "c" * 40, "start": 1, "end": 1,
                "resolution": "Dynamic relationship retained with source declaration/candidate set; no unresolved internal edge was relabeled as external.",
                "status": "source_reconciled",
            }],
            "coverage": {"unresolved_internal_edges": 0},
        }
        errors, pending = [], []
        census._validate_graph_records(graph, files, errors, pending)
        self.assertFalse(any("unresolved dynamic dispatch" in x for x in errors))

    def test_profile_mismatch_and_synthetic_authority_promotion_fail_closed(self):
        errors, pending = [], []
        real, synthetic = census._validate_profile_sets(
            [{"producer": "real", "artifact_class": "class", "profile": "profile",
              "status": "source_reconciled"}],
            [{"id": "synthetic", "status": "source_reconciled", "isolation": "real authority"}],
            {("different", "class", "profile")}, {"other"}, errors, pending)
        self.assertEqual(real[('real', 'class', 'profile')]['producer'], 'real')
        self.assertTrue(any("missing real profile" in x for x in errors))
        self.assertTrue(any("synthetic profile is not isolated" in x for x in errors))

    def test_coverage_gates_publication_and_protected_evidence_are_fail_closed(self):
        errors = []
        census._validate_coverage({"records": {"reconciled": 1, "applicable": 2}},
                                  {"records": {"reconciled": 1, "applicable": 1}}, errors)
        self.assertIn("coverage mismatch: records", errors)
        errors, pending = [], []
        census._validate_gate_set({"closure_gates": []}, "/nonexistent", errors, pending)
        self.assertTrue(any("missing closure gate" in x for x in errors))
        evidence_errors = []
        census._validate_evidence_separation([{"id": "protected", "protected_original": True,
                                               "disposable_derivative": True}], evidence_errors)
        self.assertEqual(len(evidence_errors), 1)

    def test_publication_identity_rejects_self_referential_final_record(self):
        errors = []
        ledger = {"source_revision": {"commit": "a" * 40, "tree": "t"},
                  "publication_history": [{"commit": "a" * 40, "scope": "final publication identity"}]}
        census._validate_publication_identity(ledger, "a" * 40, "a" * 40, errors)
        self.assertEqual(errors, ["self-referential final publication identity"])
