"""Standalone source-contract cases, also part of the focused edge route."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_performance as perf
from assurance_plan import schema


def test_unknown_future_measurement_never_becomes_a_zero():
    with pytest.raises(KeyError):
        perf.metric("unregistered", 1, 1)
    sample = perf.series("ui", "fixture", b"fixture", None, None, "mock-browser", "renderer")
    assert perf.compare(sample)["disposition"] == "INCOMPARABLE"
    for key, altered in (("execution_authorization", True), ("schema_version", "v9"), ("extra", True)):
        with pytest.raises(ValueError):
            schema(ROOT, "performance", {**sample, key: altered})
