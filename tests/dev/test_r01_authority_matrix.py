"""Pure regression fixtures for the R01-001-B matrix checker."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/dev/lite/r01_authority_matrix.py"
MATRIX = ROOT / "contracts/dev-storage/audit/r01-001-b/authority-matrix.json"
SPEC = importlib.util.spec_from_file_location("r01_authority_matrix", SCRIPT)
matrix_checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(matrix_checker)


class AuthorityMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = json.loads(MATRIX.read_text(encoding="utf-8"))
        cls.producers = [
            "pocketlab-lite.docs-playwright", "qualification-controller",
            "coordinated-runtime", "browser-tests", "source-packaging",
            "production-release", "release-evidence", "security-assurance",
            "developer-tool-cache", "historical-archive", "p3-lifecycle-evidence",
            "p3-qualification-fixture", "developer-storage-maintenance", "unknown",
        ]

    def assert_valid(self, document=None):
        errors = matrix_checker.validate_structure(document or self.document, self.producers)
        self.assertEqual(errors, [])

    def test_committed_matrix_is_closed_for_source_axes(self):
        self.assert_valid()

    def test_missing_producer_is_not_hidden_by_denominator_change(self):
        document = copy.deepcopy(self.document)
        document["producer_dispositions"].pop()
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("producer disposition denominator" in error for error in errors))

    def test_source_profile_mismatch_is_not_real_authority(self):
        document = copy.deepcopy(self.document)
        document["real_combinations"][0]["profile_id"] = "p4-generated-tree/v1"
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("real combination denominator" in error for error in errors))

    def test_synthetic_promotion_fails_closed(self):
        document = copy.deepcopy(self.document)
        document["synthetic_combinations"][0]["real_authority"] = True
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("synthetic combination is not isolated" in error for error in errors))

    def test_authority_grant_on_accounting_path_fails_closed(self):
        document = copy.deepcopy(self.document)
        document["negative_cases"][0]["authority_grant"] = "deletion"
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("negative case grants authority" in error for error in errors))

    def test_missing_binding_axis_and_evidence_fail_closed(self):
        document = copy.deepcopy(self.document)
        document["binding_axes"] = document["binding_axes"][:-1]
        document["real_combinations"][0]["source_evidence"] = []
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("binding axis denominator" in error for error in errors))
        self.assertTrue(any("real combination real:docs:summary has no source evidence" in error for error in errors))

    def test_unsupported_denominator_cannot_be_reduced(self):
        document = copy.deepcopy(self.document)
        document["unsupported_matrix"]["unsupported_real_count"] -= 1
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("unsupported real count" in error for error in errors))

    def test_false_completion_and_missing_finding_are_rejected(self):
        document = copy.deepcopy(self.document)
        document["matrix_complete"] = False
        document["findings"] = document["findings"][:-1]
        errors = matrix_checker.validate_structure(document, self.producers)
        self.assertTrue(any("F001-F005" in error for error in errors))
        self.assertTrue(any("matrix completion flag" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
