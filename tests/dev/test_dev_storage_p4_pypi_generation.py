"""Managed wheelhouse exact identity/closure tests; authored, not executed."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_pypi_generation as generation


def test_offline_distribution_set_exact():
    rows = [{"name": "example-tool", "version": "1.0"}, {"name": "dependency", "version": "2.0"}]
    baseline = [{"name": "pip", "version": "24.0"}]
    actual = baseline + [{"name": "Example_Tool", "version": "1.0"}, {"name": "dependency", "version": "2.0"}]
    assert generation.verify_installed(rows, baseline, actual)
    for other in (actual[:-1], actual + [{"name": "unexpected", "version": "1.0"}],
                  baseline + [{"name": "example-tool", "version": "1.0"}, {"name": "dependency", "version": "3.0"}]):
        with pytest.raises(p.PolicyError, match="P4_PYPI_INSTALLED_SET_CHANGED"):
            generation.verify_installed(rows, baseline, other)


def test_exact_lock_contains_every_dependency():
    rows = [{"name": "tool", "version": "1.0", "sha256": "a" * 64},
            {"name": "dependency", "version": "2.0", "sha256": "b" * 64}]
    assert generation.lock_bytes(rows) == ("tool==1.0 --hash=sha256:" + "a" * 64 + "\n"
                                           + "dependency==2.0 --hash=sha256:" + "b" * 64 + "\n").encode()


def test_wheelhouse_rejects_unexpected_nonwheel(tmp_path):
    tmp_path.chmod(0o700)
    (tmp_path / "partial.download").write_bytes(b"partial")
    with pytest.raises(p.PolicyError, match="P4_PYPI_WHEELHOUSE_MEMBER_INVALID"):
        generation.wheel_rows(tmp_path)
