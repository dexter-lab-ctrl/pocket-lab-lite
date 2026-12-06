"""Fixed, isolated controller preparation and retained cleanup observation.

No start, cutover, promotion, storage activation, or root removal.
The actual controller may provision disposable run-local trust inputs only
inside its fresh managed run. A cleanup observation is not a qualification pass.
"""
import os
from pathlib import Path
import sys
import uuid

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, require_private
from dev_storage_qualification_preflight import preflight
from dev_storage_real_case import controller_baseline
from dev_storage_receipts import reason


def main():
    try:
        root = p.ROOT
        if (len(sys.argv) != 1 or sys.platform != "linux" or os.environ.get("TERMUX_VERSION")
                or os.environ.get("POCKETLAB_P4_REAL_CASE") != "controller"
                or not root.name.startswith("pocketlab-p4-qualification-")
                or root.is_relative_to(Path("/data")) or root.is_relative_to(Path("/mnt"))):
            raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
        with absolute_dir(root) as fd:
            require_private(fd)
        head = os.environ["POCKETLAB_P4_EXPECTED_HEAD"]
        preflight(root, head, os.environ["POCKETLAB_P4_EXPECTED_BRANCH"],
                  expected_tree=os.environ["POCKETLAB_P4_EXPECTED_TREE"],
                  expected_workspace=os.environ["POCKETLAB_P4_EXPECTED_WORKSPACE"],
                  expected_contracts=os.environ["POCKETLAB_P4_EXPECTED_CONTRACTS"])
        sys.path.insert(0, str(root))
        import qualification_controller as controller
        run_root = root / ".pocketlab-dev/qualification-runs" / uuid.uuid4().hex
        run = controller.prepare(baseline_sha=controller_baseline(root, head), candidate_sha=head,
                                 run_root=run_root, evidence_dir=None, npm_bin=None,
                                 nats_bin=None, caddy_bin=None, opa_bin=None, ttl_minutes=60)
        if not run.get("p4_storage_owner_digest") or run.get("production_execution") is not False:
            raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
        result = controller.cleanup(run, remove_root=False)
        cleanup = result["cleanup"]
        if cleanup["status"] != "PASS" or cleanup["root_removed"] is not False:
            raise p.PolicyError("P4_REAL_CASE_PRODUCER_FAILED")
        print(p.canonical({"producer": "qualification-controller", "run_id": result["run_id"],
                           "cleanup_observed": True, "qualification_granted": False,
                           "execution_authorization": False}).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print("P4 controller observation blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
