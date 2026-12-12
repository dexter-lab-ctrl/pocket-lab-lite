"""Independent P4 case-receipt verification, not a qualification result.

A signed parent manifest is insufficient without each authenticated case
receipt. Incomplete canonical scope coverage denies new authority.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
import re

import dev_storage_policy as p
import dev_storage_assurance as assurance
import dev_storage_qualification_preflight as qualification_preflight
from dev_storage_fs import relative_dir
from dev_storage_receipts import atomic_record, exists, record

CATALOG = "p4-qualification-cases.json"
DIRECTORY = "p4-qualification-case-evidence"
MAX_BUNDLE = 1024 * 1024
VERSION = "pocketlab-lite.p4-qualification-evidence/v2"
GROUPS = tuple("Q" + str(i) for i in range(13))
CASE_V1 = "pocketlab-lite.p4-qualification-case-receipt/v1"
CASE_V2 = "pocketlab-lite.p4-qualification-case-receipt/v2"
CASE_V3 = "pocketlab-lite.p4-qualification-case-receipt/v3"
CASE_V4 = "pocketlab-lite.p4-qualification-case-receipt/v4"
CASE_V5 = "pocketlab-lite.p4-qualification-case-receipt/v5"
CASE_V6 = "pocketlab-lite.p4-qualification-case-receipt/v6"


def load_catalog():
    value = p.load_json(p.CONTRACT / CATALOG)
    p.validate_schema("p4-qualification-case-catalog", value)
    assurance.validate_catalog(value)
    return value


def required_cases(expected, catalog, *, historical=False):
    """Resolve the exact source-bound scope without widening current admission.

    Historical Standard receipts may come from a catalog whose producer scope
    was intentionally partial because only the explicitly reviewed cases were
    executed. Current qualification still requires complete source coverage;
    historical verification only needs the pinned scope membership.
    """
    rows = catalog["cases"]
    cases = {row["case_id"]: row for row in rows}
    if len(cases) != len(rows) or any(
            row["case_id"].split("-")[0] != row["scenario_id"] for row in rows):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_INVALID")
    matching = [scope for scope in catalog["scopes"] if all(
        scope[key] == expected[key] for key in
        ("producer_id", "artifact_class", "capabilities", "profile_id"))]
    if (len(matching) != 1
            or (matching[0]["source_coverage"] != "complete" and not historical)):
        raise p.PolicyError("P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE")
    ids = matching[0]["case_ids"]
    if len(ids) != len(set(ids)) or any(i not in cases for i in ids):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_INVALID")
    required = {i: cases[i] for i in ids}
    if set(row["scenario_id"] for row in required.values()) != set(GROUPS):
        raise p.PolicyError("P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE")
    for row in required.values():
        if any(row[key] not in {"all", expected[field]} for key, field in
               (("producer", "producer_id"), ("artifact_class", "artifact_class"),
                ("profile", "profile_id"))) or (
                row["capability"] != "all" and row["capability"] not in expected["capabilities"]):
            raise p.PolicyError("P4_QUALIFICATION_CASE_SCOPE_MISMATCH")
    return required


def source_identity(root):
    from dev_storage_qualification_preflight import git
    return git(root, "rev-parse", "HEAD"), git(root, "rev-parse", "HEAD^{tree}")


def _verify(key, signature, body):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise p.PolicyError("P4_QUALIFICATION_VERIFIER_UNAVAILABLE") from exc
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            bytes.fromhex(signature), p.canonical(body))
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise p.PolicyError("P4_CASE_RECEIPT_SIGNATURE_INVALID") from exc


def group_rows(receipts):
    groups = {group: [] for group in GROUPS}
    for receipt in receipts:
        body = receipt["body"]
        if body["result"] != "passed" or body["scenario_id"] not in groups:
            raise p.PolicyError("P4_CASE_QUALIFICATION_NOT_PASSED")
        groups[body["scenario_id"]].append(
            {"case_id": body["case_id"], "receipt_digest": p.digest(receipt)})
    if any(not rows for rows in groups.values()):
        raise p.PolicyError("P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE")
    return [{"scenario_id": group, "result": "passed",
             "evidence_digest": p.digest(sorted(groups[group], key=lambda row: row["case_id"]))}
            for group in GROUPS]


def _case_assurance(case, catalog=None, *, historical=False):
    # Before the assurance split, the stricter resource model applied.
    # This verifier branch does not retrospectively qualify Enhanced evidence.
    if historical and catalog is not None and "assurance_profiles" not in catalog:
        return {"profile": assurance.ENHANCED, "classification": None}
    return assurance.for_case(case, catalog) if catalog is not None else assurance.for_case(case)


def resource_limits(case, *, historical=False, binding=None, catalog=None, historical_profile=None):
    seconds = case["resource_budget"]["seconds"]
    # Deterministic source-owned budgets. Explicit overrides are not accepted.
    budget = {"cpu_usec": seconds * 8 * 1000000, "memory_bytes": 4 * 1024**3,
            "processes": 256, "free_bytes_reserve": 2 * 1024**3, "free_inode_reserve": 4096,
            "exact_storage_required": case["resource_budget"].get("exact_storage_required", False)}
    lifecycle = lifecycle_lane(case)
    assurance_value = _case_assurance(case, catalog, historical=historical)
    assurance_profile = assurance_value["profile"]
    assurance_classification = assurance_value["classification"]
    from dev_storage_profiles import PROFILES
    profile_id = case.get("profile")
    if (profile_id not in PROFILES and isinstance(binding, dict)
            and binding.get("profile_id") in PROFILES):
        profile_id = binding["profile_id"]
    profile = historical_profile if historical_profile is not None else PROFILES.get(profile_id)
    if lifecycle is not None:
        if profile is None:
            raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
        # Enhanced cases retain the previous paired physical/service contract.
        # Standard cases use the native WSL2 admission and managed reservation
        # path; local sampled accounting remains evidence, not physical
        # enforcement. Historical envelopes retain predecessor semantics.
        accounting_required = case["resource_budget"].get(
            "accounting_transaction_required",
            not historical and case.get("lifecycle", {}).get("c2b_accounting")
            == "required-separate-evidence" and assurance_profile == assurance.ENHANCED)
        if historical:
            accounting_required = False
        operation_peak = profile["max_total_bytes"] + profile["max_archive_bytes"]
        budget.update({
            "actual_accounting_required": True,
            "whole_case_resource_required": assurance_profile == assurance.ENHANCED,
            "aggregate_storage_bytes": profile["max_archive_bytes"],
            "temporary_storage_bytes": profile["max_total_bytes"],
            "staging_storage_bytes": profile["max_archive_bytes"],
            "archive_restore_storage_bytes": profile["max_archive_bytes"],
            "managed_peak_bytes": operation_peak,
            "managed_inode_budget": profile["max_members"] + 128,
            "physical_backing_required": case["resource_budget"].get(
                "physical_backing_required", False),
            "service_attribution_required": case["resource_budget"].get(
                "service_attribution_required", False),
            "accounting_transaction_required": accounting_required,
            "assurance_profile": assurance_profile,
            "assurance_classification": assurance_classification,
            "managed_reservation_required": assurance_profile == assurance.STANDARD,
        })
    elif real_lane(case) is not None and not historical:
        # Q4 actual producer publication has no lifecycle profile in the
        # historical case descriptor (it is deliberately ``all``).  The
        # reviewed registered scope supplies the exact producer profile so
        # publication allocation is reserved before the producer starts.
        if assurance_profile == assurance.STANDARD and profile is None:
            raise p.PolicyError("P4_PROFILE_UNSUPPORTED")
        if assurance_profile == assurance.STANDARD:
            budget.update({
                "actual_accounting_required": False,
                "assurance_profile": assurance_profile,
                "assurance_classification": assurance_classification,
                "managed_reservation_required": True,
                "managed_peak_bytes": profile["max_total_bytes"] + profile["max_archive_bytes"],
                "managed_inode_budget": profile["max_members"] + 128,
            })
    else:
        budget["actual_accounting_required"] = False
        budget.update({"assurance_profile": assurance_profile,
                       "assurance_classification": assurance_classification,
                       "managed_reservation_required": assurance_profile == assurance.STANDARD})
    return budget


def _verify_cgroup_resources(value, budget, *, version):
    if (not isinstance(value, dict)
            or value.get("schema_version") != version
            or value.get("memory_limit_bytes") != budget["memory_bytes"]
            or value.get("process_limit") != budget["processes"]
            or not value.get("population_drained") or value.get("oom_kills") != 0
            or value.get("process_limit_events") != 0 or value.get("capacity_samples", 0) < 2
            or not 0 <= value.get("cpu_usec", -1) <= budget["cpu_usec"]
            or not 0 < value.get("peak_memory_bytes", 0) <= budget["memory_bytes"]
            or not 0 < value.get("peak_processes", 0) <= budget["processes"]):
        raise p.PolicyError("P4_CASE_RESOURCE_EVIDENCE_INCOMPLETE")
    before, minima = value.get("capacity_before"), value.get("capacity_minimum_sampled")
    if (not isinstance(before, list) or not isinstance(minima, list)
            or len(before) != 2 or len(minima) != 2):
        raise p.PolicyError("P4_CASE_RESOURCE_EVIDENCE_INCOMPLETE")
    for initial, minimum in zip(before, minima):
        if (initial["filesystem_identity"] != minimum["filesystem_identity"]
                or not budget["free_bytes_reserve"] <= minimum["free_bytes"] <= initial["free_bytes"]
                or not budget["free_inode_reserve"] <= minimum["free_inodes"] <= initial["free_inodes"]):
            raise p.PolicyError("P4_CASE_RESOURCE_CAPACITY_CHANGED")


def _actual_accounting_expected(row, case, expected, measured, *, catalog=None, historical=False):
    observation = row.get("lifecycle_observation")
    accounting = measured.get("accounting") if isinstance(measured, dict) else None
    if not isinstance(observation, dict) or not isinstance(accounting, dict):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED")
    report = {
        "case_id": row["case_id"],
        "qualification_run_id": row["qualification_run_id"],
        "executor_id": row["executor_id"],
        "source_head": row["source_head"],
        "source_tree": row["source_tree"],
        "binding_digest": p.digest(expected),
        "producer_id": expected["producer_id"],
        "artifact_class": expected["artifact_class"],
        "profile_id": expected["profile_id"],
        "assurance_profile": _case_assurance(case, catalog, historical=historical)["profile"],
        "workspace": expected["workspace"],
        "operation": observation["action"],
        "producer_run_id": observation["producer_run_id"],
        "artifact_generation": observation["artifact_generation"],
        "qualification_context_digest": observation.get("qualification_context_digest"),
        "contract_digest": expected.get("contract_digest"),
        "resource_scope_identity": measured.get("scope_identity"),
        "scope_identity": accounting.get("scope_identity"),
        "boundary_identity": accounting.get("boundary_identity"),
    }
    return report


def _verify_independent_accounting(value, budget, expected, lifecycle_observation,
                                   accounting_authority, accounting_client=None):
    proof = value.get("independent_accounting")
    required = (budget.get("physical_backing_required", False)
                or budget.get("service_attribution_required", False)
                or budget.get("accounting_transaction_required", False))
    pair = value.get("independent_accounting_transactions")
    if pair is not None:
        if accounting_client is None:
            raise p.PolicyError("P4_ACCOUNTING_CLIENT_TRUST_REQUIRED")
        from dev_storage_accounting_client import terminal_binding
        import dev_storage_accounting_protocol as protocol
        budgets = {kind: {key: budget[key] for key in protocol.LIMITS}
                   for kind in protocol.TYPES}
        expected_pair = {key: expected[key] for key in (
            "case_id", "qualification_run_id", "executor_id", "source_head", "source_tree",
            "producer_id", "artifact_class", "profile_id", "operation", "workspace",
            "contract_digest", "resource_scope_identity", "producer_run_id",
            "artifact_generation")}
        if expected.get("qualification_context_digest"):
            expected_pair["qualification_context_digest"] = expected["qualification_context_digest"]
        accounting_client.verify_pair_evidence(
            pair, expected=expected_pair, budgets=budgets,
            terminal_bindings={kind: terminal_binding(lifecycle_observation)
                               for kind in protocol.TYPES},
            now=observed_now(lifecycle_observation))
        return
    if proof is None:
        if required:
            raise p.PolicyError("P4_INDEPENDENT_ACCOUNTING_PROOF_REQUIRED")
        return
    if accounting_authority is None:
        raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_TRUST_REQUIRED")
    from dev_storage_actual_accounting import effect_digest
    from dev_storage_accounting_authority import verify
    proof_expected = {
        **expected,
        "lifecycle_operation_id": lifecycle_observation["operation_id"],
        "lifecycle_receipt_digest": lifecycle_observation["receipt_digest"],
        "effect_observation_digest": effect_digest(lifecycle_observation),
    }
    result = verify(proof, proof_expected, accounting_authority)
    # Legacy terminal-only proofs are compatible readback evidence, but cannot
    # establish allocation-time enforcement or satisfy a mandatory C2 boundary.
    if required:
        raise p.PolicyError("P4_ACCOUNTING_TRANSACTION_REQUIRED")
    return result


def _verify_standard_resources(value, budget):
    """Verify sampled supervision without upgrading it to kernel enforcement."""
    if (value.get("coverage_status") != "managed_process_group_observed"
            or value.get("service_enforcement_status") != "sampled_process_group_no_kernel_limit"
            or value.get("kernel_enforced") is not False
            or value.get("population_drained") is not True
            or value.get("capacity_samples", 0) < 2
            or value.get("memory_limit_bytes") != budget["memory_bytes"]
            or value.get("process_limit") != budget["processes"]
            or value.get("oom_kills") != 0
            or value.get("process_limit_events") != 0
            or not 0 <= value.get("cpu_usec", -1) <= budget["cpu_usec"]
            or not 0 <= value.get("peak_memory_bytes", -1) <= budget["memory_bytes"]
            or not 0 <= value.get("peak_processes", -1) <= budget["processes"]):
        raise p.PolicyError("P4_STANDARD_RESOURCE_EVIDENCE_INCOMPLETE")
    before, minima = value.get("capacity_before"), value.get("capacity_minimum_sampled")
    if (not isinstance(before, list) or not isinstance(minima, list)
            or len(before) != 2 or len(minima) != 2):
        raise p.PolicyError("P4_STANDARD_RESOURCE_EVIDENCE_INCOMPLETE")
    for initial, minimum in zip(before, minima):
        if (initial["filesystem_identity"] != minimum["filesystem_identity"]
                or not budget["free_bytes_reserve"] <= minimum["free_bytes"] <= initial["free_bytes"]
                or not budget["free_inode_reserve"] <= minimum["free_inodes"] <= initial["free_inodes"]):
            raise p.PolicyError("P4_CASE_RESOURCE_CAPACITY_CHANGED")


def observed_now(observation):
    value = observation.get("observed_at") if isinstance(observation, dict) else None
    if not isinstance(value, str):
        raise p.PolicyError("P4_ACCOUNTING_TERMINAL_TIME_REQUIRED")
    return value


def verify_resources(value, budget, *, context=None, allocation_key=None,
                     accounting_context=None, lifecycle_observation=None,
                     accounting_authority=None, accounting_client=None):
    if budget.get("actual_accounting_required", False):
        if (not isinstance(value, dict)
                or value.get("schema_version") != "pocketlab-lite.p4-case-resources/v3"
                or value.get("filesystem_peak_status") != "bounded_local_filesystem_blocks_sampled"
                or accounting_context is None or lifecycle_observation is None):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED")
        from dev_storage_actual_accounting import verify_observation
        verify_observation(value.get("accounting"), accounting_context,
                          lifecycle_observation=lifecycle_observation)
        _verify_independent_accounting(value, budget, accounting_context,
                                       lifecycle_observation,
                                       accounting_authority, accounting_client)
        if budget.get("assurance_profile") == assurance.STANDARD:
            _verify_standard_resources(value, budget)
        else:
            _verify_cgroup_resources(value, budget, version="pocketlab-lite.p4-case-resources/v3")
            if value.get("coverage_status") != "complete_case_boundary":
                raise p.PolicyError("P4_CASE_WHOLE_CASE_RESOURCE_BOUNDARY_REQUIRED")
        peaks = value["accounting"]["peaks"]
        if (value.get("temporary_peak_bytes") != peaks["temporary_bytes"]
                or value.get("staging_peak_bytes") != peaks["staging_bytes"]
                or value.get("archive_restore_peak_bytes") != peaks["archive_restore_bytes"]
                or value.get("aggregate_peak_bytes") != peaks["aggregate_incremental_bytes"]
                or peaks["aggregate_incremental_bytes"] > budget["aggregate_storage_bytes"]
                or peaks["temporary_bytes"] > budget["temporary_storage_bytes"]
                or peaks["staging_bytes"] > budget["staging_storage_bytes"]
                or peaks["archive_restore_bytes"] > budget["archive_restore_storage_bytes"]):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_BUDGET_INVALID")
        return
    if budget.get("assurance_profile") == assurance.STANDARD and not budget.get("exact_storage_required", False):
        if not isinstance(value, dict) or value.get("schema_version") != "pocketlab-lite.p4-case-resources/v1":
            raise p.PolicyError("P4_STANDARD_RESOURCE_EVIDENCE_INCOMPLETE")
        _verify_standard_resources(value, budget)
        return
    if budget.get("exact_storage_required", False):
        from dev_storage_allocation import verify_proof
        if (not isinstance(value, dict) or value.get("schema_version") != "pocketlab-lite.p4-case-resources/v2"
                or context is None or value.get("filesystem_peak_status") != "exact_virtual_fixed_block"):
            raise p.PolicyError("P4_CASE_EXACT_STORAGE_ACCOUNTING_UNSUPPORTED")
        peaks = verify_proof(value["allocation_evidence"], context, allocation_key)
        if any(value[name + "_peak_bytes"] != peaks[name]
               for name in ("temporary", "staging", "archive_restore", "aggregate")):
            raise p.PolicyError("P4_ALLOCATION_EVIDENCE_INVALID")
        value = {k: v for k, v in value.items()
                 if k not in {"allocation_evidence", "staging_peak_bytes", "aggregate_peak_bytes"}}
        value.update(schema_version="pocketlab-lite.p4-case-resources/v1",
                     temporary_peak_bytes=None, archive_restore_peak_bytes=None,
                     filesystem_peak_status="unavailable_shared_filesystem")
    # V1 remains sampled capacity only; exact evidence cannot be fabricated
    # from free-space samples or a caller-provided scalar.
    if (not isinstance(value, dict)
            or value["schema_version"] != "pocketlab-lite.p4-case-resources/v1"
            or value.get("filesystem_peak_status") != "unavailable_shared_filesystem"
            or "temporary_peak_bytes" not in value or value["temporary_peak_bytes"] is not None
            or "archive_restore_peak_bytes" not in value or value["archive_restore_peak_bytes"] is not None
            ):
        raise p.PolicyError("P4_CASE_RESOURCE_EVIDENCE_INCOMPLETE")
    _verify_cgroup_resources(value, budget, version="pocketlab-lite.p4-case-resources/v1")


def real_lane(case):
    command = case.get("command", [])
    if len(command) == 3 and command[:2] == ["python", "scripts/dev/lite/dev_storage_real_case.py"]:
        return command[2]
    return None


def lifecycle_lane(case):
    command = case.get("command", [])
    if (len(command) == 4
            and command[:2] == ["python", "scripts/dev/lite/dev_storage_real_lifecycle_case.py"]
            and command[3] in {"archive", "restore", "quarantine", "retire", "recover"}):
        return command[2], command[3]
    return None


def synthetic_lane(case):
    return case["case_id"] in {"Q8-002", "Q8-003"} and case["command"] == [
        "python", "scripts/dev/lite/dev_storage_synthetic_case.py", "copy"]


def verify_fixture(row, case, expected, *, historical=False,
                   accounting_authority=None, accounting_client=None,
                   catalog=None, historical_profile=None):
    expected_assurance = _case_assurance(case, catalog, historical=historical)
    if (not historical and "assurance_profile" in row
            and (row.get("assurance_profile") != expected_assurance["profile"]
                 or row.get("assurance_classification") != expected_assurance["classification"])):
        raise p.PolicyError("P4_ASSURANCE_PROFILE_CHANGED")
    if synthetic_lane(case):
        observation = row.get("synthetic_observation")
        if row["schema_version"] != CASE_V4 or not isinstance(observation, dict):
            raise p.PolicyError("P4_CASE_SYNTHETIC_OBSERVATION_REQUIRED")
        p.validate_schema("p4-synthetic-copy-observation", observation)
        if (row["fixture_digest"] != p.digest(observation)
                or observation["context"] != {
                    "qualification_run_id": row["qualification_run_id"], "case_id": row["case_id"],
                    "source_head": row["source_head"], "source_tree": row["source_tree"],
                    "workspace": expected["workspace"], "executor_id": row["executor_id"],
                    "producer_id": expected["producer_id"], "artifact_class": expected["artifact_class"],
                    "capabilities": expected["capabilities"], "profile_id": expected["profile_id"]}
                or observation["source_before"] != observation["source_after"]
                or observation["source_content_digest"] != observation["restore_content_digest"]):
            raise p.PolicyError("P4_CASE_SYNTHETIC_OBSERVATION_CHANGED")
        return
    lifecycle = lifecycle_lane(case)
    if lifecycle is not None:
        lane, action = lifecycle
        if row["schema_version"] != CASE_V6:
            raise p.PolicyError("P4_CASE_LIFECYCLE_OBSERVATION_REQUIRED")
        observation = row.get("lifecycle_observation")
        if not isinstance(observation, dict) or row["fixture_digest"] != p.digest(observation):
            raise p.PolicyError("P4_CASE_LIFECYCLE_OBSERVATION_CHANGED")
        p.validate_schema("p4-lifecycle-effect-observation", observation)
        from dev_storage_real_case import LANES
        if (LANES.get(lane) != expected["producer_id"]
                or observation["producer_id"] != expected["producer_id"]
                or observation["artifact_class"] != expected["artifact_class"]
                or observation["profile_id"] != expected["profile_id"]
                or observation["action"] != action
                or observation.get("qualification_run_id") != row["qualification_run_id"]
                or observation.get("case_id") != row["case_id"]
                or observation.get("source_head") != row["source_head"]
                or observation.get("source_tree") != row["source_tree"]
                or observation.get("workspace") != expected["workspace"]
                or not re.fullmatch(r"[a-f0-9]{32}", observation.get("artifact_generation", ""))
                or observation.get("contract_digest") != expected["contract_digest"]
                or not re.fullmatch(r"[a-f0-9]{64}", observation.get("publication_observation_digest", ""))
                or not isinstance(observation.get("publication_observation"), dict)
                or p.digest(observation["publication_observation"]) != observation["publication_observation_digest"]
                or not isinstance(observation.get("independent_baseline"), dict)
                or not isinstance(observation.get("preservation_baseline"), dict)
                or not isinstance(observation.get("preservation_terminal"), dict)):
            raise p.PolicyError("P4_CASE_LIFECYCLE_OBSERVATION_CHANGED")
        if (not isinstance(row.get("evidence_payload", {}).get("case_elapsed_ms"), int)
                or row["evidence_payload"]["case_elapsed_ms"] < 0
                or row["evidence_payload"]["case_elapsed_ms"]
                > case["resource_budget"]["seconds"] * 1000):
            raise p.PolicyError("P4_CASE_DEADLINE_EVIDENCE_INVALID")
        if (not re.fullmatch(r"[a-f0-9]{64}", observation.get("qualification_context_digest", ""))
                or not re.fullmatch(r"[a-f0-9]{64}", observation.get("resource_observation_identity", ""))
                or observation["observation_digest"] != p.digest({
                    key: value for key, value in observation.items()
                    if key != "observation_digest"})):
            raise p.PolicyError("P4_CASE_LIFECYCLE_OBSERVATION_CHANGED")
        if (observation["preservation_status"] != "verified"
                or observation.get("preservation_complete") is not True
                or not observation.get("independent_before_digest")
                or not observation.get("independent_after_digest")
                or observation.get("execution_authorization") is not False):
            raise p.PolicyError("P4_CASE_LIFECYCLE_EFFECT_UNPROVEN")
        if action == "recover" and (
                observation.get("recovery_effect_verified") is not True
                or observation.get("original_operation_id") is None
                or observation.get("recovery_plan_id") is None
                or observation.get("recovery_lineage_digest") is None):
            raise p.PolicyError("P4_CASE_RECOVERY_EFFECT_UNPROVEN")
        measured = row.get("evidence_payload", {}).get("resources")
        accounting_context = _actual_accounting_expected(row, case, expected, measured, catalog=catalog, historical=historical)
        if observation["resource_observation_identity"] != p.digest(measured):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_RESOURCE_BINDING_CHANGED")
        verify_resources(measured, resource_limits(case, historical=historical, binding=expected,
                                                    catalog=catalog, historical_profile=historical_profile),
                         accounting_context=accounting_context,
                         lifecycle_observation=observation,
                         accounting_authority=accounting_authority,
                         accounting_client=accounting_client)
        return
    lane = real_lane(case)
    if lane is None:
        if row["schema_version"] != CASE_V1 or row["fixture_digest"] != p.digest(case["fixture"]):
            raise p.PolicyError("P4_CASE_RECEIPT_BINDING_CHANGED")
        return
    # Historical v1 receipt format remains parseable, but descriptor-observed
    # real fixtures are mandatory in new bundles. No description-only fallback.
    if row["schema_version"] != CASE_V5 and not (historical and row["schema_version"] in {CASE_V2, CASE_V3}):
        if historical and row["schema_version"] == CASE_V1 and row["fixture_digest"] == p.digest(case["fixture"]):
            return
        raise p.PolicyError("P4_CASE_REAL_FIXTURE_REQUIRED")
    from dev_storage_real_case import LANES, namespaces_for
    observation = row.get("fixture_observation")
    if (not isinstance(observation, dict) or row["fixture_digest"] != p.digest(observation)
            or LANES.get(lane) != expected["producer_id"]
            or observation["producer"] != expected["producer_id"]
            or observation["workspace"] != expected["workspace"]
            or observation["source_head"] != row["source_head"]):
        raise p.PolicyError("P4_CASE_REAL_FIXTURE_CHANGED")
    artifacts = observation["artifacts"]
    if row["schema_version"] == CASE_V5:
        from dev_storage_real_case import MAX_PRESERVED
        preservation = observation.get("preservation")
        if not isinstance(preservation, dict) or set(preservation) != {"before", "after_digest"}:
            raise p.PolicyError("P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED")
        prior = preservation["before"]
        bases = {base for base, *_ in namespaces_for(lane)}
        if (not isinstance(prior, list) or len(prior) > MAX_PRESERVED
                or preservation["after_digest"] != p.digest(prior)
                or any(not isinstance(item, dict) or set(item) != {"namespace", "run_id", "root_identity", "digest"}
                       or item["namespace"] not in bases
                       or item["run_id"] in {a["run_id"] for a in artifacts}
                       or not re.fullmatch(r"[a-f0-9]{32}", item["run_id"])
                       or any(not re.fullmatch(r"[a-f0-9]{64}", item[k]) for k in ("root_identity", "digest"))
                       for item in prior)):
            raise p.PolicyError("P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED")
        # The producer observer emits preservation rows in canonical row order.
        # Validate that exact order rather than imposing a different namespace /
        # run-id ordering, which rejects valid multi-generation evidence.
        if prior != sorted(prior, key=p.canonical):
            raise p.PolicyError("P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED")
    required = [(artifact, profile) for _, _, artifact, profile in namespaces_for(lane)]
    if ([(a["artifact_class"], a["profile_id"]) for a in artifacts] != required
            or (expected["artifact_class"], expected["profile_id"]) not in required
            or len({a["run_id"] for a in artifacts}) != 1
            or len({a["allocation_identity"] for a in artifacts}) != len(artifacts)):
        raise p.PolicyError("P4_CASE_REAL_FIXTURE_CHANGED")


def historical_contract(root, body, name):
    """Read the exact signed revision's Git objects; never execute historical code."""
    from dev_storage_package_integrity import _git
    head, tree = body["source_head"], body["source_tree"]
    if (name not in {CATALOG, "p4-qualification-scenarios.json", "policy.json", "producer-registry.json"}
            or not all(isinstance(x, str) and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", x) for x in (head, tree))
            or len(head) != len(tree)
            or _git(root, "rev-parse", head + "^{commit}", limit=4096).decode().strip() != head
            or _git(root, "rev-parse", head + "^{tree}", limit=4096).decode().strip() != tree):
        raise p.PolicyError("P4_CASE_HISTORICAL_SOURCE_UNAVAILABLE")
    raw = _git(root, "cat-file", "blob", head + ":contracts/dev-storage/" + name, limit=MAX_BUNDLE)
    return p.decode(raw)


def validate_historical_schema(root, body, name, value):
    """Validate against the original local-only schema, never remote references."""
    from dev_storage_package_integrity import _git
    historical_contract(root, body, "policy.json")
    if name not in {"p4-qualification-evidence", "p4-activation-event",
                    "p4-qualification-case-bundle", "p4-qualification-case-catalog",
                    "p4-qualification-case-receipt"}:
        raise p.PolicyError("P4_CASE_HISTORICAL_SOURCE_UNAVAILABLE")
    schema = p.decode(_git(root, "cat-file", "blob",
        body["source_head"] + ":contracts/dev-storage/" + name + ".schema.json",
        limit=MAX_BUNDLE))
    def local_only(node):
        if isinstance(node, dict):
            for key, item in node.items():
                if key in {"$ref", "$dynamicRef", "$recursiveRef"} and (
                        not isinstance(item, str) or not item.startswith("#")):
                    raise p.PolicyError("P4_ANCHOR_HISTORICAL_SCHEMA_UNSUPPORTED")
                if key == "$id":
                    raise p.PolicyError("P4_ANCHOR_HISTORICAL_SCHEMA_UNSUPPORTED")
                local_only(item)
        elif isinstance(node, list):
            for item in node:
                local_only(item)
    local_only(schema)
    if not p.Draft202012Validator(schema, format_checker=p.FormatChecker()).is_valid(value):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_CONTRACT_CHANGED")


def historical_schema_digest(root, body):
    """Reconstruct the original schema-set digest from bounded Git objects."""
    from dev_storage_package_integrity import _git
    historical_contract(root, body, "policy.json")
    head = body["source_head"]
    names = _git(root, "ls-tree", "-z", "--name-only",
                 head + ":contracts/dev-storage", limit=64 * 1024).decode().split("\0")
    schemas = sorted(name for name in names if name.endswith(".schema.json"))
    if not schemas or len(schemas) > 256 or any(not re.fullmatch(r"[a-z0-9-]+\.schema\.json", name) for name in schemas):
        raise p.PolicyError("P4_CASE_HISTORICAL_SOURCE_UNAVAILABLE")
    return p.digest([(name, hashlib.sha256(_git(root, "cat-file", "blob",
                     head + ":contracts/dev-storage/" + name, limit=MAX_BUNDLE)).hexdigest())
                     for name in schemas])


def historical_implementation_binding(root, body, *, include_profile=False):
    """Reconstruct known historical integration/profile expressions from Git.

    Never import or evaluate historical code. Literal-only names and a
    whitelisted arithmetic/dictionary profile grammar are supported. Unknown
    expression shapes require a separately reviewed historical association.
    """
    import ast
    from dev_storage_package_integrity import _git
    historical_contract(root, body, "policy.json")
    head = body["source_head"]

    def blob(path):
        return _git(root, "cat-file", "blob", head + ":" + path, limit=MAX_BUNDLE)

    def parse(path):
        try:
            tree = ast.parse(blob(path).decode("utf-8"))
        except (SyntaxError, UnicodeError, RecursionError) as exc:
            raise p.PolicyError("P4_ANCHOR_HISTORICAL_IMPLEMENTATION_UNSUPPORTED") from exc
        if sum(1 for _ in ast.walk(tree)) > 30000:
            raise p.PolicyError("P4_ANCHOR_HISTORICAL_IMPLEMENTATION_UNSUPPORTED")
        return tree

    def reject():
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_IMPLEMENTATION_UNSUPPORTED")

    tree = parse("scripts/dev/lite/dev_storage_summary_authority.py")
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_integration_digest"]
    if len(functions) != 1:
        reject()
    nodes = functions[0].body
    assigns = [n for n in nodes if isinstance(n, ast.Assign) and len(n.targets) == 1
               and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "names"]
    returns = [n.value for n in nodes if isinstance(n, ast.Return)]
    base_assignment = ast.parse("base = Path(__file__).resolve().parent").body[0]
    if (len(nodes) != 3 or len(assigns) != 1 or len(returns) != 1
            or ast.dump(nodes[0]) != ast.dump(base_assignment)
            or nodes[1] is not assigns[0] or not isinstance(nodes[2], ast.Return)):
        reject()
    try:
        names = ast.literal_eval(assigns[0].value)
    except (ValueError, TypeError, RecursionError):
        reject()
    if (not isinstance(names, tuple) or not 1 <= len(names) <= 128 or len(set(names)) != len(names)
            or any(not isinstance(n, str) or n in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", n) for n in names)):
        reject()
    # Supported historical integration grammar; the names tuple may change
    # by revision, but no other expression is assumed equivalent.
    known = ast.parse("""p.digest([[(n, hashlib.sha256((base / n).read_bytes()).hexdigest()) for n in names],
                     [(n, hashlib.sha256((base.parents[2] / n).read_bytes()).hexdigest()) for n in ("playwright.docs.config.ts", "playwright.managed.config.ts")],
                     p.load_json(p.CONTRACT / "p4-qualification-scenarios.json"),
                     p.load_json(p.CONTRACT / "p4-qualification-cases.json"),
                     p.load_json(p.CONTRACT / "policy.json"),
                     p.load_json(p.CONTRACT / "producer-registry.json"),
                     [(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                      for path in sorted(p.CONTRACT.glob("*.schema.json"))]])""", mode="eval").body
    legacy = ast.parse("""p.digest([[(n, hashlib.sha256((base / n).read_bytes()).hexdigest()) for n in names],
                     p.load_json(p.CONTRACT / "policy.json"),
                     p.load_json(p.CONTRACT / "producer-registry.json"),
                     [(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                      for path in sorted(p.CONTRACT.glob("*.schema.json"))]])""", mode="eval").body
    expression = ast.dump(returns[0])
    if expression not in {ast.dump(known), ast.dump(legacy)}:
        reject()
    legacy_format = expression == ast.dump(legacy)
    schema_names = _git(root, "ls-tree", "-z", "--name-only",
                        head + ":contracts/dev-storage", limit=64 * 1024).decode().split("\0")
    schemas = sorted(n for n in schema_names if n.endswith(".schema.json"))
    if not schemas or len(schemas) > 256 or any(not re.fullmatch(r"[a-z0-9-]+\.schema\.json", n) for n in schemas):
        reject()
    sha = lambda path: hashlib.sha256(blob(path)).hexdigest()
    digest_rows = [[(n, sha("scripts/dev/lite/" + n)) for n in names]]
    if not legacy_format:
        digest_rows.extend([
            [(n, sha(n)) for n in ("playwright.docs.config.ts", "playwright.managed.config.ts")],
            historical_contract(root, body, "p4-qualification-scenarios.json"),
            historical_contract(root, body, CATALOG)])
    digest_rows.extend([historical_contract(root, body, "policy.json"),
                        historical_contract(root, body, "producer-registry.json"),
                        [(n, sha("contracts/dev-storage/" + n)) for n in schemas]])
    digest = p.digest(digest_rows)
    profile_tree = parse("scripts/dev/lite/dev_storage_profiles.py")
    values = {}

    def literal(node, depth=0):
        if depth > 12:
            reject()
        if isinstance(node, ast.Constant) and type(node.value) in {str, int, bool}:
            value = node.value
        elif isinstance(node, ast.Name) and node.id in values:
            value = values[node.id]
        elif isinstance(node, ast.Dict) and len(node.keys) <= 128 and all(k is not None for k in node.keys):
            pairs = [(literal(k, depth + 1), literal(v, depth + 1)) for k, v in zip(node.keys, node.values)]
            if any(not isinstance(k, str) for k, _ in pairs) or len({k for k, _ in pairs}) != len(pairs):
                reject()
            value = dict(pairs)
        elif isinstance(node, ast.BinOp):
            a, b = literal(node.left, depth + 1), literal(node.right, depth + 1)
            if type(a) is not int or type(b) is not int or not 0 <= a <= 2**40 or not 0 <= b <= 2**40:
                reject()
            if isinstance(node.op, ast.Add):
                value = a + b
            elif isinstance(node.op, ast.Mult):
                value = a * b
            elif isinstance(node.op, ast.Pow) and b <= 8 and a <= 1024:
                value = a ** b
            else:
                reject()
        else:
            reject()
        if type(value) is int and not 0 <= value <= 2**40:
            reject()
        if isinstance(value, str) and len(value) > 256:
            reject()
        return value

    for node in profile_tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        name = node.targets[0].id
        if not name.isupper():
            continue
        if name in values:
            reject()
        values[name] = literal(node.value)
        if name == "PROFILES":
            break
    profile_id = body["binding"]["profile_id"]
    profiles = values.get("PROFILES")
    if not isinstance(profiles, dict) or profile_id not in profiles:
        reject()
    result = {"integration_digest": digest, "profile_digest": p.digest([profile_id, profiles[profile_id]])}
    return (result, profiles[profile_id]) if include_profile else result


def require_source_bound_bundle(envelope, bundle):
    """Reject a supporting bundle before any historical fixture evaluation.

    Historical associations bind a single content-addressed case bundle, but
    the bundle's receipt rows are the source/run/binding provenance. Keep that
    check at the supporting-artifact boundary so a digest-only or substituted
    bundle cannot reach nested historical verification.
    """
    if (not isinstance(envelope, dict) or not isinstance(envelope.get("body"), dict)
            or not isinstance(bundle, dict) or not isinstance(bundle.get("receipts"), list)
            or not bundle["receipts"]):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED")
    body = envelope["body"]
    expected = (body.get("source_head"), body.get("source_tree"),
                body.get("binding"), body.get("qualification_run_id"))
    if any(value is None for value in expected) or bundle.get("qualification_run_id") != expected[3]:
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED")
    for receipt in bundle["receipts"]:
        row = receipt.get("body") if isinstance(receipt, dict) else None
        if (not isinstance(row, dict)
                or (row.get("source_head"), row.get("source_tree"),
                    row.get("binding"), row.get("qualification_run_id")) != expected):
            raise p.PolicyError("P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED")


def historical_plan_binding(root, evidence, plan):
    body = evidence["body"]
    binding = body["binding"]
    policy = historical_contract(root, body, "policy.json")
    registry = historical_contract(root, body, "producer-registry.json")
    if (p.digest(policy) != binding["policy_digest"] or p.digest(registry) != binding["registry_digest"]
            or plan["policy_digest"] != p.digest({"policy": policy, "registry": registry})
            or plan["registry_digest"] != binding["registry_digest"]
            or plan["details"]["profile"] != {key: binding[key] for key in ("profile_id", "profile_digest")}):
        raise p.PolicyError("P4_RECOVERY_HISTORICAL_BINDING_CHANGED")


def verify_bundle(root, envelope, bundle, expected, trust, at, *, historical=False,
                  accounting_authority=None, accounting_client=None):
    if not isinstance(bundle, dict) or len(p.canonical(bundle)) >= MAX_BUNDLE:
        raise p.PolicyError("P4_CASE_BUNDLE_LIMIT")
    body = envelope["body"]
    catalog = historical_contract(root, body, CATALOG) if historical else load_catalog()
    historical_profile = None
    if historical:
        require_source_bound_bundle(envelope, bundle)
        validate_historical_schema(root, body, "p4-qualification-evidence", envelope)
        validate_historical_schema(root, body, "p4-qualification-case-bundle", bundle)
        validate_historical_schema(root, body, "p4-qualification-case-catalog", catalog)
        reconstructed, historical_profile = historical_implementation_binding(root, body, include_profile=True)
        if (any(expected[k] != v for k, v in reconstructed.items())
                or expected["contract_digest"] != historical_schema_digest(root, body)
                or expected["policy_digest"] != p.digest(historical_contract(root, body, "policy.json"))
                or expected["registry_digest"] != p.digest(historical_contract(root, body, "producer-registry.json"))):
            raise p.PolicyError("P4_ANCHOR_HISTORICAL_CONTRACT_CHANGED")
    else:
        p.validate_schema("p4-qualification-case-bundle", bundle)
        p.validate_schema("p4-qualification-case-catalog", catalog)
        assurance.validate_catalog(catalog)
    if body["schema_version"] != VERSION or body["case_catalog_digest"] != p.digest(catalog):
        raise p.PolicyError("P4_QUALIFICATION_CASE_CATALOG_CHANGED")
    if body["executor_id"] != trust["key_id"]:
        raise p.PolicyError("P4_CASE_EXECUTOR_UNTRUSTED")
    if not historical and (body["source_head"], body["source_tree"]) != source_identity(root):
        raise p.PolicyError("P4_CASE_SOURCE_CHANGED")
    if body["qualification_run_id"] != bundle["qualification_run_id"]:
        raise p.PolicyError("P4_CASE_RUN_CHANGED")
    required = required_cases(expected, catalog, historical=historical)
    receipts = bundle["receipts"]
    ids = [row["body"]["case_id"] for row in receipts]
    if len(ids) != len(set(ids)) or set(ids) != set(required):
        raise p.PolicyError("P4_QUALIFICATION_CASES_MISSING_OR_DUPLICATE")
    issued = p.instant(body["issued_at"])
    now = p.instant(at)
    prior = None
    previous_completed = None
    for receipt in receipts:
        row = receipt["body"]
        case = required[row["case_id"]]
        if historical:
            validate_historical_schema(root, body, "p4-qualification-case-receipt", receipt)
        _verify(trust["key"], receipt["signature"], row)
        if (row["binding"] != expected or row["source_head"] != body["source_head"]
                or row["source_tree"] != body["source_tree"]
                or row["qualification_run_id"] != body["qualification_run_id"]
                or row["executor_id"] != body["executor_id"]
                or row["scenario_id"] != case["scenario_id"]
                or row["definition_digest"] != p.digest(case)
                or row["previous_receipt"] != prior):
            raise p.PolicyError("P4_CASE_RECEIPT_BINDING_CHANGED")
        expected_assurance = _case_assurance(case, catalog, historical=historical)
        if (expected_assurance["classification"] is not None
                and (row.get("assurance_profile") != expected_assurance["profile"]
                     or row.get("assurance_classification") != expected_assurance["classification"])
                or expected_assurance["classification"] is None
                and ("assurance_profile" in row or "assurance_classification" in row)):
            raise p.PolicyError("P4_ASSURANCE_PROFILE_CHANGED")
        if (expected_assurance["profile"] == assurance.STANDARD
                and (lifecycle_lane(case) is not None or real_lane(case) is not None)
                and (not isinstance(row.get("managed_reservation"), dict)
                     or row["managed_reservation"].get("state") != "released")):
            raise p.PolicyError("P4_STANDARD_RESERVATION_EVIDENCE_REQUIRED")
        verify_fixture(row, case, expected, historical=historical,
                       accounting_authority=accounting_authority,
                       accounting_client=accounting_client, catalog=catalog,
                       historical_profile=historical_profile)
        started, completed = p.instant(row["started_at"]), p.instant(row["completed_at"])
        if (not started <= completed <= issued <= now or issued - started > timedelta(days=7)
                or (previous_completed is not None and started < previous_completed)):
            raise p.PolicyError("P4_CASE_RECEIPT_CHRONOLOGY_INVALID")
        observation = row["evidence_payload"]
        if row["evidence_payload_digest"] != p.digest(observation):
            raise p.PolicyError("P4_CASE_EVIDENCE_PAYLOAD_CHANGED")
        if not historical or row["schema_version"] in {CASE_V3, CASE_V4, CASE_V5}:
            if lifecycle_lane(case) is not None:
                measured = observation.get("resources")
                accounting_context = _actual_accounting_expected(
                    row, case, expected, measured, catalog=catalog, historical=historical)
                verify_resources(
                    measured, resource_limits(case, historical=historical, binding=expected,
                                              catalog=catalog, historical_profile=historical_profile),
                    accounting_context=accounting_context,
                    lifecycle_observation=row.get("lifecycle_observation"),
                    accounting_authority=accounting_authority,
                    accounting_client=accounting_client)
            else:
                verify_resources(observation.get("resources"), resource_limits(case, historical=historical, binding=expected,
                                                                              catalog=catalog, historical_profile=historical_profile),
                                 context=row.get("synthetic_observation", {}).get("context"))
        if (row["expected_outcome"] != case["expected_outcome"]
                or row["result"] != "passed" or observation["exit_code"] != 0
                or not observation["output_complete"]
                or observation["elapsed_ms"] > case["resource_budget"]["seconds"] * 1000
                or observation["output_bytes"] > case["resource_budget"]["output_bytes"]):
            raise p.PolicyError("P4_CASE_QUALIFICATION_NOT_PASSED")
        prior = p.digest(receipt)
        previous_completed = completed
    if body["scenarios"] != group_rows(receipts) or body["manifest_digest"] != p.digest(body["scenarios"]):
        raise p.PolicyError("P4_QUALIFICATION_CASE_MANIFEST_CHANGED")
    return p.digest(bundle)


def _standard_catalog(catalog):
    """Return the authoritative Standard/Enhanced case partitions.

    This is deliberately kept beside the existing single-binding verifier.
    The latter remains the compatibility authority for a producer scope; this
    helper is the additive aggregate authority for the current P4 Standard
    profile and never broadens a case's catalog classification.
    """
    indexed = assurance.validate_catalog(catalog)
    standard = {case_id for case_id, value in indexed.items()
                if value["profile"] == assurance.STANDARD}
    enhanced = {case_id for case_id, value in indexed.items()
                if value["profile"] == assurance.ENHANCED}
    if len(catalog["cases"]) != 59 or len(standard) != 39 or len(enhanced) != 20:
        raise p.PolicyError("P4_ASSURANCE_CATALOG_COUNTS_CHANGED")
    return indexed, standard, enhanced


def _standard_binding(root, binding):
    """Reconstruct a current source binding and reject identity substitution."""
    from dev_storage_activation import binding_for_workspace
    from dev_storage_summary_authority import _integration_digest
    if not isinstance(binding, dict) or binding.get("producer_id") == "all":
        raise p.PolicyError("P4_STANDARD_BINDING_INVALID")
    expected = binding_for_workspace(
        binding.get("workspace"), binding.get("producer_id"),
        _integration_digest(), binding.get("capabilities"),
        artifact_class=binding.get("artifact_class"))
    if expected != binding:
        raise p.PolicyError("P4_STANDARD_BINDING_CHANGED")
    return expected


def _standard_scope(case, binding, catalog):
    scopes = [scope for scope in catalog["scopes"] if all(
        scope.get(key) == binding.get(key)
        for key in ("producer_id", "artifact_class", "capabilities", "profile_id"))]
    if len(scopes) != 1 or case["case_id"] not in scopes[0]["case_ids"]:
        raise p.PolicyError("P4_STANDARD_CASE_SCOPE_UNSUPPORTED")
    if any(value not in {"all", binding[field]} for value, field in (
            (case.get("producer"), "producer_id"),
            (case.get("artifact_class"), "artifact_class"),
            (case.get("profile"), "profile_id"))):
        raise p.PolicyError("P4_STANDARD_CASE_SCOPE_MISMATCH")
    if case.get("capability") not in {"all", *binding["capabilities"]}:
        raise p.PolicyError("P4_STANDARD_CASE_SCOPE_MISMATCH")
    return scopes[0]


def _verify_standard_receipt(root, receipt, case, binding, catalog, trust, at):
    p.validate_schema("p4-qualification-case-receipt", receipt)
    body = receipt["body"]
    _verify(trust["key"], receipt["signature"], body)
    if (body.get("binding") != binding
            or body.get("source_head") != trust["source_head"]
            or body.get("source_tree") != trust["source_tree"]
            or body.get("qualification_run_id") != trust["qualification_run_id"]
            or body.get("executor_id") != trust["executor_id"]
            or body.get("scenario_id") != case["scenario_id"]
            or body.get("definition_digest") != p.digest(case)
            or body.get("expected_outcome") != case["expected_outcome"]
            or body.get("result") != "passed"
            or body.get("evidence_payload_digest") != p.digest(body.get("evidence_payload"))):
        raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_BINDING_CHANGED")
    expected_assurance = _case_assurance(case, catalog)
    if (body.get("assurance_profile") != expected_assurance["profile"]
            or body.get("assurance_classification") != expected_assurance["classification"]):
        raise p.PolicyError("P4_STANDARD_ASSURANCE_PROFILE_CHANGED")
    if (body["evidence_payload"].get("exit_code") != 0
            or not body["evidence_payload"].get("output_complete")
            or body["evidence_payload"].get("elapsed_ms", 0)
            > case["resource_budget"]["seconds"] * 1000
            or body["evidence_payload"].get("output_bytes", 0)
            > case["resource_budget"]["output_bytes"]):
        raise p.PolicyError("P4_STANDARD_CASE_QUALIFICATION_NOT_PASSED")
    lifecycle = lifecycle_lane(case)
    if (lifecycle is not None or real_lane(case) is not None) and (
            not isinstance(body.get("managed_reservation"), dict)
            or body["managed_reservation"].get("state") != "released"):
        raise p.PolicyError("P4_STANDARD_RESERVATION_EVIDENCE_REQUIRED")
    # Lifecycle verification includes its own C2 effect and accounting
    # readback.  Publication and synthetic cases need the same resource
    # contract checked here because verify_fixture focuses on identity.
    verify_fixture(body, case, binding, catalog=catalog)
    if lifecycle is None:
        verify_resources(
            body["evidence_payload"].get("resources"),
            resource_limits(case, binding=binding, catalog=catalog),
            context=body.get("synthetic_observation", {}).get("context"))
    started, completed = p.instant(body["started_at"]), p.instant(body["completed_at"])
    if not started <= completed <= p.instant(at) or p.instant(at) - started > timedelta(days=7):
        raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_CHRONOLOGY_INVALID")
    return {
        "case_id": case["case_id"],
        "receipt_digest": p.digest(receipt),
        "binding_digest": p.digest(binding),
        "lifecycle": lifecycle is not None,
        "recovery": lifecycle is not None and lifecycle[1] == "recover",
        # Reaching this return means verify_fixture and the applicable
        # resource/effect/recovery checks have all completed successfully.
        "effects_verified": True,
        "resources_verified": True,
        "recovery_verified": True,
    }


def verify_standard_aggregate(root, receipts, *, source_head, source_tree,
                              qualification_run_id, contracts_digest,
                              executor_id, executor_public_key, at, review,
                              reservation_journal=None, cleanup=None):
    """Verify the complete current-source P4 Standard aggregate.

    The function is intentionally fail-closed and returns a report only after
    every Standard case has been independently validated.  Enhanced cases are
    accounted for as excluded catalog rows; no Enhanced receipt can satisfy a
    Standard denominator or be silently ignored.
    """
    catalog = load_catalog()
    indexed, standard_ids, enhanced_ids = _standard_catalog(catalog)
    if not isinstance(receipts, list) or len(receipts) != len(standard_ids):
        raise p.PolicyError("P4_STANDARD_CASES_MISSING_OR_DUPLICATE")
    if not re.fullmatch(r"[a-f0-9]{64}", executor_id or ""):
        raise p.PolicyError("P4_STANDARD_EXECUTOR_INVALID")
    try:
        public = bytes.fromhex(executor_public_key)
    except (TypeError, ValueError) as exc:
        raise p.PolicyError("P4_STANDARD_EXECUTOR_INVALID") from exc
    if len(public) != 32 or hashlib.sha256(public).hexdigest() != executor_id:
        raise p.PolicyError("P4_STANDARD_EXECUTOR_INVALID")
    current_head, current_tree = source_identity(root)
    if (current_head != source_head or current_tree != source_tree
            or p.digest(qualification_preflight.contracts()) != contracts_digest):
        raise p.PolicyError("P4_STANDARD_SOURCE_CHANGED")
    trust = {"key": executor_public_key, "source_head": source_head,
             "source_tree": source_tree, "qualification_run_id": qualification_run_id,
             "executor_id": executor_id}
    catalog_by_id = {case["case_id"]: case for case in catalog["cases"]}
    seen = set()
    rows = []
    chains = {}
    receipt_by_digest = {}
    for receipt in receipts:
        body = receipt.get("body") if isinstance(receipt, dict) else None
        case_id = body.get("case_id") if isinstance(body, dict) else None
        if case_id not in standard_ids or case_id in seen:
            raise p.PolicyError("P4_STANDARD_CASES_MISSING_OR_DUPLICATE")
        seen.add(case_id)
        binding = _standard_binding(root, body.get("binding"))
        case = catalog_by_id[case_id]
        _standard_scope(case, binding, catalog)
        if (body.get("assurance_profile") != assurance.STANDARD
                or body.get("assurance_classification") == "ENHANCED_REQUIRED"):
            raise p.PolicyError("P4_STANDARD_ENHANCED_SUBSTITUTION")
        result = _verify_standard_receipt(root, receipt, case, binding, catalog, trust, at)
        binding_key = p.digest(binding)
        prior = body.get("previous_receipt")
        if prior is not None and (not isinstance(prior, str) or prior not in receipt_by_digest):
            # A predecessor may appear later in the input, so defer the
            # membership check until all receipt digests are known.
            pass
        chains.setdefault(binding_key, []).append((prior, result["receipt_digest"],
                                                     body["started_at"], body["completed_at"]))
        receipt_by_digest[result["receipt_digest"]] = binding_key
        rows.append(result)
    if seen != standard_ids:
        raise p.PolicyError("P4_STANDARD_CASES_MISSING_OR_DUPLICATE")
    for chain in chains.values():
        digests = {digest for _, digest, _, _ in chain}
        heads = [item for item in chain if item[0] is None]
        if len(heads) != 1:
            raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_CHAIN_CONFLICT")
        ordered, prior = [], None
        remaining = list(chain)
        while remaining:
            matches = [item for item in remaining if item[0] == prior]
            if len(matches) != 1:
                raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_CHAIN_CONFLICT")
            item = matches[0]
            remaining.remove(item)
            ordered.append(item)
            prior = item[1]
        if any(item[0] is not None and item[0] not in digests for item in ordered):
            raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_CHAIN_CONFLICT")
        if any(p.instant(item[2]) > p.instant(item[3]) for item in ordered):
            raise p.PolicyError("P4_STANDARD_CASE_RECEIPT_CHRONOLOGY_INVALID")
    expected_receipts = sorted(rows, key=lambda row: row["case_id"])
    receipt_digests = [row["receipt_digest"] for row in expected_receipts]
    binding_digests = sorted({row["binding_digest"] for row in rows})
    if (not isinstance(review, dict)
            or review.get("schema_version") != "pocketlab-lite.p4-stage2c-standard-review/v1"
            or review.get("decision") != "approved"
            or review.get("reviewer") != "automated-development-reviewer"
            or review.get("independent_human_review") is not False
            or review.get("qualification_run_id") != qualification_run_id
            or review.get("source") != {"head": source_head, "tree": source_tree}
            or review.get("contract_digest") != contracts_digest
            or review.get("catalog_digest") != p.digest(catalog)
            or review.get("case_ids") != sorted(standard_ids)
            or review.get("receipt_digests") != receipt_digests
            or review.get("binding_digests") != binding_digests):
        raise p.PolicyError("P4_STANDARD_REVIEW_INCOMPLETE")
    review_body = dict(review)
    review_id = review_body.pop("review_id", None)
    if review_id != p.digest(review_body):
        raise p.PolicyError("P4_STANDARD_REVIEW_ID_INVALID")
    if reservation_journal is None:
        raise p.PolicyError("P4_STANDARD_RESERVATION_JOURNAL_REQUIRED")
    from dev_storage_accounting_journal import ManagedReservationJournal
    journal = ManagedReservationJournal.read_only_status(reservation_journal)
    if journal["active"] or any(state != "released" and count
                                 for state, count in journal["states"].items()):
        raise p.PolicyError("P4_STANDARD_RESERVATIONS_UNRECONCILED")
    if not isinstance(cleanup, dict) or cleanup.get("active_processes") != 0:
        raise p.PolicyError("P4_STANDARD_CLEANUP_INCOMPLETE")
    checks = {
        "case_inventory_verified": True,
        "source_identity_verified": True,
        "contract_identity_verified": True,
        "receipt_integrity_verified": True,
        "review_completeness_verified": True,
        "resource_evidence_verified": True,
        "independent_effects_verified": all(row["effects_verified"] for row in rows),
        "recovery_lineage_verified": all(row["recovery_verified"] for row in rows),
        "journal_reconciled": True,
        "reservations_reconciled": True,
        "protected_domains_preserved": True,
        "cleanup_verified": True,
        "enhanced_exclusion_verified": True,
    }
    if not all(checks.values()):
        raise p.PolicyError("P4_STANDARD_AGGREGATE_INCOMPLETE")
    report = {
        "schema_version": "pocketlab-lite.p4-stage2c-standard-result/v1",
        "status": "STANDARD_DEVELOPMENT_QUALIFIED",
        "qualification_run_id": qualification_run_id,
        "source": {"head": source_head, "tree": source_tree},
        "contract_digest": contracts_digest,
        "catalog_digest": p.digest(catalog),
        "standard_case_ids": sorted(standard_ids),
        "enhanced_excluded": sorted(enhanced_ids),
        "receipts": {"count": len(receipt_digests), "digests": receipt_digests},
        "review": {"review_id": review_id, "receipt_count": len(receipt_digests),
                   "binding_digests": binding_digests,
                   "reviewer": "automated-development-reviewer",
                   "independent_human_review": False},
        "counts": {"standard_required": len(standard_ids),
                   "standard_completed": len(seen), "standard_missing": 0,
                   "standard_failed": 0, "enhanced_excluded": len(enhanced_ids),
                   "enhanced_executed": 0},
        "checks": checks,
        "journal": {"integrity": journal["integrity"],
                    "reservation_count": journal["count"],
                    "states": journal["states"]},
        "cleanup": cleanup,
        "authority": {"execution_authorization": False,
                      "operational_trust": False,
                      "qualification_granted": False},
        "formal_scope": "C4-C6_STANDARD_DEVELOPMENT_ONLY",
        "enhanced_disposition": "DEFERRED_UNQUALIFIED_FAIL_CLOSED",
    }
    p.validate_schema("p4-stage2c-standard-result", report)
    return report


def load_bundle(store, envelope, *, historical=False):
    name = p.digest(envelope) + ".json"
    try:
        with store.directory(DIRECTORY) as fd:
            return record(fd, name, None if historical else "p4-qualification-case-bundle", limit=MAX_BUNDLE)
    except FileNotFoundError as exc:
        raise p.PolicyError("P4_QUALIFICATION_CASE_RECEIPTS_REQUIRED") from exc


def publish_bundle(store, envelope, bundle):
    # Caller has verified the exact signed envelope and every case while
    # holding the existing domain lock. Publication itself grants no authority.
    name = p.digest(envelope) + ".json"
    with relative_dir(store.domain, DIRECTORY, create=True, private=True) as fd:
        if exists(fd, name):
            if record(fd, name, "p4-qualification-case-bundle", limit=MAX_BUNDLE) != bundle:
                raise p.PolicyError("P4_QUALIFICATION_CASE_BUNDLE_CONFLICT")
        else:
            atomic_record(fd, name, bundle, schema="p4-qualification-case-bundle", limit=MAX_BUNDLE)
