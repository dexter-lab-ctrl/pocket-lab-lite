"""R01 result contract regression; never runs benchmark workloads."""
import pytest

from dev_storage_r01_benchmark import SCALES, TARGETS, VERSION
from test_dev_storage_p5_orchestration import p


def test_r01_benchmark_result_contract_unsupported_is_not_passed():
    row = {"schema_version": VERSION, "run_id": "a" * 32,
           "source": {"head": "b" * 40, "tree": "c" * 40},
           "fixture": "synthetic-coordinator-single-file-v1",
           "environment": {"python": "3.12", "sqlite": "3.45", "platform": "wsl2", "filesystem": "overlay"},
           "scale": SCALES[0], "targets": TARGETS, "workload": "stable",
           "disposition": "unsupported", "failure_reasons": ["R01_REQUIRES_LOCAL_EXT4_AND_512_MIB_FREE"]}
    p.validate_schema("p5-r01-benchmark-result", row)
    with pytest.raises(p.PolicyError):
        p.validate_schema("p5-r01-benchmark-result", {**row, "disposition": "passed"})
    with pytest.raises(p.PolicyError):
        p.validate_schema("p5-r01-benchmark-result", {**row, "scale": 999999})
