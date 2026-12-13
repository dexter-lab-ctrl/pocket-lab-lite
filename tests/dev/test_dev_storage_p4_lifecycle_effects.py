"""Independent lifecycle-effect readback regressions."""

import pytest

from p3_storage_fixture import create_workspace, operation
import dev_storage_lifecycle_effects as effects
import dev_storage_policy as p


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    return create_workspace(tmp_path, monkeypatch)


def test_archive_effect_requires_exact_source_and_destination(workspace):
    plan, receipt = operation(workspace, "archive")
    observation = effects.observe(workspace.root, plan, receipt,
                                  archive_root=workspace.archive, preserved=[])
    assert observation["effect"] == "archive_published"
    assert observation["source_state"] == "verified_present"
    assert observation["destination_state"] == "verified_present"
    assert observation["preservation_status"] == "unproven"
    assert observation["execution_authorization"] is False


def test_quarantine_and_restore_effects_are_independently_readable(workspace):
    quarantined, quarantine_receipt = operation(workspace, "quarantine")
    quarantine_observation = effects.observe(workspace.root, quarantined,
                                             quarantine_receipt, preserved=[])
    assert quarantine_observation["effect"] == "quarantine_published"
    assert quarantine_observation["source_state"] == "verified_absent"
    assert quarantine_observation["destination_state"] == "verified_present"
    assert quarantine_observation["preservation_status"] == "unproven"

    restored, restore_receipt = operation(workspace, "restore", quarantined["plan_id"])
    restore_observation = effects.observe(workspace.root, restored, restore_receipt,
                                           preserved=[])
    assert restore_observation["effect"] == "restore_published"
    assert restore_observation["destination_state"] == "verified_present"
    assert restore_observation["preservation_status"] == "unproven"


def test_missing_archive_or_unproven_preservation_cannot_be_called_complete(workspace):
    plan, receipt = operation(workspace, "archive")
    with pytest.raises(p.PolicyError, match="P4_EFFECT_ARCHIVE_OBSERVATION_UNAVAILABLE"):
        effects.observe(workspace.root, plan, receipt, preserved=[])

    observation = effects.observe(workspace.root, plan, receipt,
                                  archive_root=workspace.archive)
    assert observation["preservation_status"] == "unproven"


def test_receipt_tampering_is_rejected_before_filesystem_read(workspace):
    plan, receipt = operation(workspace, "archive")
    tampered = {**receipt, "source_after": "f" * 64}
    with pytest.raises(p.PolicyError, match="P4_EFFECT_OBSERVATION_RECEIPT_INVALID"):
        effects.observe(workspace.root, plan, tampered,
                        archive_root=workspace.archive, preserved=[])
