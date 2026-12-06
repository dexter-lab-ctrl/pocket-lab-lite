"""Future P4 bounded case collector tests; no actual real producer operations."""
from pathlib import Path
import hashlib
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_case_runner as runner


def test_capture_does_not_persist_raw_output(tmp_path):
    sentinel = b"password=private-fixture-sentinel\n"
    result, payload = runner.capture([sys.executable, "-c", "print('password=private-fixture-sentinel')"],
                                    cwd=tmp_path, env={}, seconds=5, output_limit=4096)
    assert result == "passed"
    assert payload["exit_code"] == 0
    assert payload["output_digest"] == hashlib.sha256(sentinel).hexdigest()
    assert payload["output_bytes"] == len(sentinel)
    assert "private-fixture-sentinel" not in str(payload)


def test_capture_output_budget_fails_closed(tmp_path):
    result, payload = runner.capture([sys.executable, "-c", "print('x' * 10000)"],
                                    cwd=tmp_path, env={}, seconds=5, output_limit=64)
    assert result != "passed"
    assert payload["output_complete"] is False
    assert payload["output_bytes"] == 64
