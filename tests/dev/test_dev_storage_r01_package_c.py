"""R01-001-C producer/coordinator integration regression source.

IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING.

The tests bind to the actual admission, profile, component, real-case and
reservation interfaces. The producer workloads, external tools and isolated
qualification checkout are prerequisites of the future Package Q command.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_admission as admission
import dev_storage_policy as policy
import dev_storage_profiles as profiles
import dev_storage_real_case as real_case
import dev_storage_reservation as reservation
import r01_package_c_integration as coverage


def test_all_nine_real_routes_bind_actual_interfaces():
    registry = json.loads((ROOT / "contracts/dev-storage/producer-registry.json").read_text())
    registered = {row["producer_id"] for row in registry["producers"]}
    assert len(coverage.REAL_ROUTES) == 10
    assert {row["producer_id"] for row in coverage.REAL_ROUTES} <= registered
    assert {row["producer_id"] for row in coverage.REAL_ROUTES} == set(real_case.LANES.values())
    assert all(":" in row["entrypoint"] and row["interfaces"] for row in coverage.REAL_ROUTES)


@pytest.mark.parametrize("route", coverage.REAL_ROUTES, ids=lambda row: row["id"])
def test_route_profile_is_selected_by_actual_profile_authority(route):
    assert profiles.profile_for_class(route["producer_id"], route["artifact_class"]) == route["profile_id"]
    assert route["artifact_class"] in profiles.classes_for(route["producer_id"])


def test_real_case_lane_identity_cannot_be_substituted():
    assert real_case.LANES["docs"] != real_case.LANES["browser"]
    assert real_case.LANES["cache-github"] == real_case.LANES["cache-pypi"]
    assert coverage.REAL_ROUTES[-2]["future_case"] != coverage.REAL_ROUTES[-1]["future_case"]
    assert coverage.REAL_ROUTES[-2]["entrypoint"] != coverage.REAL_ROUTES[-1]["entrypoint"]


def test_synthetic_profiles_are_not_real_authority():
    assert profiles.owner_profile("p3-qualification-fixture", {
        "kind": "profile-tree", "profile": profiles.TREE}) == profiles.TREE
    assert profiles.classes_for("p3-qualification-fixture") == set()
    with pytest.raises(policy.PolicyError):
        profiles.profile_for_class("p3-qualification-fixture", "sanitized-test-report-tree")


def test_synthetic_fixture_admission_is_explicitly_non_repository(tmp_path, monkeypatch):
    monkeypatch.delenv("POCKETLAB_P5_PRODUCER_ADMISSION", raising=False)
    result = admission.require_if_selected(tmp_path, "docs", [tmp_path / "fixture"])
    assert result["status"] == "unsupported"
    assert result["reservation_id"] is None
    assert result["execution_authorization"] is False


@pytest.fixture
def reservation_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(reservation, "LocalObservation", lambda *args: None)
    monkeypatch.setattr(reservation, "workspace_identity", lambda *args: "a" * 64)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *args: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *args: None)
    monkeypatch.setattr(reservation, "git", lambda *args: "b" * 40)
    monkeypatch.setattr(reservation, "now_utc", lambda: "2026-12-05T10:00:00Z")
    monkeypatch.setattr(reservation, "observations", lambda *args: ("linux", [{
        "filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
        "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    return tmp_path


def test_reservation_persists_canonical_owner_and_settles_only_exact_route(reservation_workspace):
    root = reservation_workspace
    paths = [root / "scratch"]
    value = reservation.reserve(root, "docs", paths, scope="run-a")
    assert value["reservation_created"] is True
    assert reservation.status(root)["producer_id"] == "pocketlab-lite.docs-playwright"
    with reservation.gate(root, shared=True) as (fd, workspace):
        current = reservation.current(fd, workspace)
    assert current["producer"] == "docs"
    assert current["producer_id"] == "pocketlab-lite.docs-playwright"
    with pytest.raises(policy.PolicyError, match="P5_RESERVATION_BINDING_INVALID"):
        reservation.exact(current, "browser", value["reservation_id"], "run-a")
    with pytest.raises(policy.PolicyError, match="P5_RESERVATION_TERMINAL_RUN_CHANGED"):
        reservation.complete(root, "docs", value["reservation_id"], {"run_id": "wrong"}, scope="run-a")
    reservation.complete(root, "docs", value["reservation_id"], {"run_id": "run-a"}, scope="run-a")
    assert reservation.status(root)["state"] == "completed"


def test_legacy_reservation_without_canonical_owner_fails_closed(reservation_workspace):
    root = reservation_workspace
    paths = [root / "scratch"]
    reservation.reserve(root, "browser", paths, scope="run-b")
    with reservation.gate(root) as (fd, workspace):
        value = reservation.current(fd, workspace)
        value.pop("producer_id")
        # Reproduce a legacy durable record without using atomic_record to
        # clobber an existing slot: the production publisher is no-clobber.
        reservation.atomic_record(fd, ".legacy-reservation", value)
        os.replace(".legacy-reservation", reservation.SLOT, src_dir_fd=fd, dst_dir_fd=fd)
    # The schema fence rejects a record missing the newly mandatory field
    # before the semantic canonical-owner comparison; both are fail-closed.
    with pytest.raises(policy.PolicyError, match="SCHEMA_INVALID_P5_PRODUCER_RESERVATION"):
        reservation.status(root)


@pytest.mark.parametrize("peak_bytes", [0, 1, 200 * 1024**3])
def test_coordinator_admission_denial_is_non_authorizing(peak_bytes):
    boundary = {"filesystem_identity": "d" * 64, "free_bytes": 100, "free_inodes": 100}
    result = admission.boundary_decision(
        boundary, peak_bytes=peak_bytes, peak_inodes=1, reserve_bytes=40,
        reserve_inodes=5, outstanding_bytes=0, outstanding_inodes=0)
    assert result["execution_authorization"] is False
    if peak_bytes == 0 or peak_bytes > 100:
        assert result["status"] == "blocked"


@pytest.mark.parametrize("negative", coverage.NEGATIVE_CASES)
def test_integration_negative_case_binds_an_actual_source_guard(negative):
    assert negative in coverage.NEGATIVE_SOURCE
    for reference in coverage.NEGATIVE_SOURCE[negative]:
        path_text, separator, symbol = reference.partition(":")
        path = ROOT / path_text
        assert separator and path.is_file()
        assert coverage._symbol_exists(path, symbol)


def test_recognition_only_producers_have_no_real_profile():
    for producer in coverage.RECOGNITION_ONLY:
        assert profiles.classes_for(producer) == set()
