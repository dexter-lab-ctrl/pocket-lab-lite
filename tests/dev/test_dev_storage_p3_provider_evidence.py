"""Provider/capacity admission and scalable protected evidence, isolated fixtures."""
import copy
import json
import os

import pytest

from p3_storage_fixture import workspace, tree_workspace, approve, apply, operation, capacity as fake_capacity
import dev_storage_archive as archive
import dev_storage_capacity as capacity
import dev_storage_fs as fs
import dev_storage_policy as p
import dev_storage_provider as providers
import dev_storage_receipts as evidence


def test_mock_nas_qualification_activation_and_common_executor(tree_workspace, monkeypatch):
    w = tree_workspace
    mount = "b"*64
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem":"cifs", "mountpoint":w.archive, "mount_identity":mount})
    w.manager.provider = "nas"
    w.manager.expected_mount = mount
    with pytest.raises(p.PolicyError, match="P3_NAS_AUTHORIZATION_BLOCKED"):
        w.manager.plan(w.run, "archive")
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        assert providers.status(store, w.archive, w.root, mount)["activation_status"] == "disabled"
        with pytest.raises(p.PolicyError, match="P3_NAS_QUALIFICATION_UNPROVEN"):
            providers.authorize_nas(store,w.archive,w.root,mount,"a"*64,"authorize:nas:"+mount+":"+"a"*64,w.clock[0])
        q = providers.qualify_nas(store,w.archive,w.root,mount,"a"*64,"qualify:nas:"+mount+":"+"a"*64,w.clock[0])
        assert q["activation_status"] == "disabled"
        assert providers.status(store,w.archive,w.root,mount)["activation_status"] == "disabled"
        with pytest.raises(p.PolicyError, match="P3_NAS_EXPLICIT_ACTIVATION_REQUIRED"):
            providers.authorize_nas(store,w.archive,w.root,mount,q["qualification_id"],"yes",w.clock[0])
        providers.authorize_nas(store,w.archive,w.root,mount,q["qualification_id"],
                                "authorize:nas:"+mount+":"+q["qualification_id"],w.clock[0])
        status = providers.status(store,w.archive,w.root,mount)
        assert status["activation_status"] == "authorized"
        assert status["per_operation_authorization"] is False
    plan, receipt = operation(w, "archive")
    assert plan["destination"]["provider"] == "nas"
    assert receipt["outcome"] == "completed" and w.source.exists()
    operation(w, "restore", reference=plan["plan_id"])
    assert w.restore.is_dir()


@pytest.mark.parametrize("failure", ["wrong_mount", "local_filesystem", "readonly", "capacity", "durability", "publication"])
def test_nas_qualification_fails_closed_without_activation(workspace, monkeypatch, failure):
    w = workspace
    mount = "b"*64
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem":"ext4" if failure == "local_filesystem" else "cifs",
        "mountpoint":w.archive,"mount_identity":"c"*64 if failure == "wrong_mount" else mount})
    if failure in {"readonly","capacity"}:
        monkeypatch.setattr(archive.os, "fstatvfs", lambda fd: fake_capacity(
            available=0 if failure == "capacity" else 32*1024**3,
            flags=getattr(os,"ST_RDONLY",1) if failure == "readonly" else 0))
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        if failure == "durability":
            monkeypatch.setattr(providers.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("injected")))
        if failure == "publication":
            monkeypatch.setattr(providers, "rename_noreplace", lambda *args: (_ for _ in ()).throw(p.PolicyError("P3_NOREPLACE_UNSUPPORTED")))
        with pytest.raises((OSError, p.PolicyError)):
            providers.qualify_nas(store,w.archive,w.root,mount,"a"*64,"qualify:nas:"+mount+":"+"a"*64,w.clock[0])
        assert not evidence.exists(store.domain, providers.activation_name(mount))


def test_nas_mount_replacement_after_activation_blocks_apply(workspace, monkeypatch):
    w = workspace
    current = ["b"*64]
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem":"cifs", "mountpoint":w.archive,"mount_identity":current[0]})
    mount = current[0]
    w.manager.provider,w.manager.expected_mount = "nas",mount
    with evidence.open_store(w.root) as store,evidence.lock(store.domain):
        q = providers.qualify_nas(store,w.archive,w.root,mount,"a"*64,"qualify:nas:"+mount+":"+"a"*64,w.clock[0])
        providers.authorize_nas(store,w.archive,w.root,mount,q["qualification_id"],
                                "authorize:nas:"+mount+":"+q["qualification_id"],w.clock[0])
    plan = w.manager.plan(w.run,"archive")
    approval = approve(w,plan)
    current[0] = "c"*64
    result = apply(w,plan,approval)
    assert result["outcome"] == "blocked"
    assert not (w.archive / archive.bundle_name(plan["plan_id"])).exists()
    assert w.source.exists()


def activated_nas_fixture(w, monkeypatch):
    mount = "b" * 64
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem": "cifs", "mountpoint": w.archive, "mount_identity": mount})
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        qualified = providers.qualify_nas(
            store, w.archive, w.root, mount, "a" * 64,
            "qualify:nas:" + mount + ":" + "a" * 64, w.clock[0])
        activation = providers.authorize_nas(
            store, w.archive, w.root, mount, qualified["qualification_id"],
            "authorize:nas:" + mount + ":" + qualified["qualification_id"], w.clock[0])
    return mount, qualified, activation


def test_nas_provider_states_and_explicit_revocation_without_mount(workspace, monkeypatch):
    w = workspace
    mount = "b" * 64
    with evidence.open_store(w.root) as store:
        assert providers.status(store, None, w.root, None)["provider_state"] == "unconfigured"
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem": "cifs", "mountpoint": w.archive, "mount_identity": mount})
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        assert providers.status(store, w.archive, w.root, mount)["provider_state"] == "qualification_required"
        qualified = providers.qualify_nas(
            store, w.archive, w.root, mount, "a" * 64,
            "qualify:nas:" + mount + ":" + "a" * 64, w.clock[0])
        assert providers.status(store, w.archive, w.root, mount)["provider_state"] == "qualified"
        activation = providers.authorize_nas(
            store, w.archive, w.root, mount, qualified["qualification_id"],
            "authorize:nas:" + mount + ":" + qualified["qualification_id"], w.clock[0])
        assert activation["generation"] == 1
        assert providers.status(store, w.archive, w.root, mount)["provider_state"] == "activated"
    # Revocation is an evidence-only operation and does not require the mount
    # to remain reachable.
    monkeypatch.setattr(archive, "mount_details", lambda fd: (_ for _ in ()).throw(OSError("unavailable")))
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        revoked = providers.revoke_nas(
            store, mount, activation["activation_id"],
            "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])
        repeated = providers.revoke_nas(
            store, mount, activation["activation_id"],
            "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])
        assert revoked["generation"] == repeated["generation"] == 1
        assert repeated["already_revoked"] is True
        with pytest.raises(p.PolicyError, match="P3_NAS_ACTIVATION_REVOKED"):
            providers.activated(store, mount, activation["destination_identity"])
        assert evidence.exists(store.domain, providers.activation_name(mount))
        assert evidence.exists(store.domain, providers.revocation_name(activation["activation_id"]))


def test_nas_revocation_blocks_new_admission_without_local_fallback(tree_workspace, monkeypatch):
    w = tree_workspace
    mount, _, activation = activated_nas_fixture(w, monkeypatch)
    before = sorted(path.name for path in w.archive.iterdir())
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        providers.revoke_nas(store, mount, activation["activation_id"],
                              "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])
        with pytest.raises(p.PolicyError, match="P3_NAS_ACTIVATION_REVOKED"):
            with providers.provider(store, w.archive, w.root, "nas", mount):
                pass
    assert sorted(path.name for path in w.archive.iterdir()) == before
    assert w.source.exists()


def test_nas_explicit_renewal_preserves_revoked_generation(workspace, monkeypatch):
    w = workspace
    mount, qualified, activation = activated_nas_fixture(w, monkeypatch)
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        providers.revoke_nas(store, mount, activation["activation_id"],
                              "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])
        renewed = providers.renew_nas(
            store, w.archive, w.root, mount, activation["activation_id"],
            qualified["qualification_id"],
            "renew:nas:" + mount + ":" + activation["activation_id"] + ":" + qualified["qualification_id"],
            w.clock[0])
        assert renewed["generation"] == 2
        assert renewed["activation_id"] != activation["activation_id"]
        assert evidence.exists(store.domain, providers.activation_history_name(activation["activation_id"]))
        assert evidence.exists(store.domain, providers.revocation_name(activation["activation_id"]))
        assert providers.activated(store, mount, renewed["destination_identity"])["activation_id"] == renewed["activation_id"]
        with pytest.raises(p.PolicyError, match="P3_NAS_ACTIVATION_NOT_CURRENT"):
            providers.revoke_nas(store, mount, activation["activation_id"],
                                  "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])


def test_nas_renewal_requires_revocation_and_fresh_exact_qualification(workspace, monkeypatch):
    w = workspace
    mount, qualified, activation = activated_nas_fixture(w, monkeypatch)
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        with pytest.raises(p.PolicyError, match="P3_NAS_RENEWAL_REQUIRES_REVOCATION"):
            providers.renew_nas(
                store, w.archive, w.root, mount, activation["activation_id"],
                qualified["qualification_id"],
                "renew:nas:" + mount + ":" + activation["activation_id"] + ":" + qualified["qualification_id"],
                w.clock[0])
        with pytest.raises(p.PolicyError, match="P3_NAS_EXPLICIT_REVOCATION_REQUIRED"):
            providers.revoke_nas(store, mount, activation["activation_id"], "replay", w.clock[0])
    current = [mount]
    monkeypatch.setattr(archive, "mount_details", lambda fd: {
        "filesystem": "cifs", "mountpoint": w.archive, "mount_identity": current[0]})
    with evidence.open_store(w.root) as store, evidence.lock(store.domain):
        providers.revoke_nas(store, mount, activation["activation_id"],
                              "revoke:nas:" + mount + ":" + activation["activation_id"], w.clock[0])
        current[0] = "c" * 64
        with pytest.raises(p.PolicyError, match="P3_NAS_MOUNT_UNPROVEN"):
            providers.renew_nas(
                store, w.archive, w.root, mount, activation["activation_id"],
                qualified["qualification_id"],
                "renew:nas:" + mount + ":" + activation["activation_id"] + ":" + qualified["qualification_id"],
                w.clock[0])


@pytest.mark.parametrize("destination", ["missing", "source", "domain", "workspace"])
def test_local_provider_overlap_or_missing_is_rejected(workspace, destination):
    w = workspace
    w.manager.archive_root = {"missing":w.archive.with_name("missing"),"source":w.source,
                              "domain":w.domain,"workspace":w.root}[destination]
    with pytest.raises((OSError,p.PolicyError)):
        w.manager.plan(w.run,"archive")


def test_capacity_platform_applicability_and_reserves(workspace, monkeypatch):
    w = workspace
    config = p.load_json(p.CONTRACT/"policy.json")
    b = config["budgets"]
    with fs.absolute_dir(w.root) as source, fs.absolute_dir(w.archive) as destination:
        monkeypatch.setattr(capacity,"platform_kind",lambda:"linux")
        req = capacity.requirements(config,"archive",1024,False)
        assert req["destination_required_bytes"] == b["routine_reserve_bytes"]
        observed = capacity.observe(source,destination,w.clock[0],req,provider="local")
        assert observed["physical_host"] is None and observed["physical_host_status"] == "not_applicable"
        assert observed["same_filesystem"]
        capacity.admit(observed)
        large = capacity.requirements(config,"archive",b["routine_reserve_bytes"]+1,False)
        assert large["destination_required_bytes"] == b["large_reserve_bytes"]
        monkeypatch.setattr(capacity,"platform_kind",lambda:"wsl2")
        req = capacity.requirements(config,"archive",1024,False)
        observed = capacity.observe(source,destination,w.clock[0],req,provider="local",
                                    host_observer=lambda *args, **kwargs: (_ for _ in ()).throw(
                                        p.PolicyError("P3_PHYSICAL_HOST_CAPACITY_UNPROVEN")))
        assert observed["guest"] is not None and observed["physical_host"] is None
        with pytest.raises(p.PolicyError,match="P3_PHYSICAL_HOST_CAPACITY_UNPROVEN"):
            capacity.admit(observed)
        synthetic = capacity.requirements(config,"archive",1024,True)
        observed = capacity.observe(source,destination,w.clock[0],synthetic,provider="local")
        assert observed["physical_host_status"] == "synthetic_only_not_asserted"
        capacity.admit(observed)
        monkeypatch.setattr(capacity.os,"fstatvfs",lambda fd:fake_capacity(available=0))
        with pytest.raises(p.PolicyError,match="P3_CAPACITY_INSUFFICIENT"):
            capacity.admit(capacity.observe(source,destination,w.clock[0],synthetic,provider="local"))


def test_capacity_assumptions_and_post_effect_observation(tree_workspace):
    w = tree_workspace
    plan = w.manager.plan(w.run,"archive")
    explained = w.manager.capacity_explanation(w.run,"archive")
    assert explained["plan_id"] == plan["plan_id"]
    assert plan["details"]["capacity"]["peak_bytes"] >= sum(m["size"] for m in plan["details"]["members"])
    receipt = apply(w,plan)
    with evidence.open_store(w.root) as store,store.operation(plan["plan_id"]) as fd:
        before = evidence.record(fd,"capacity.json","p3-capacity-observation")
        after = store.unseal(evidence.record(fd,"checkpoint-capacity_after.json"))["data"]
        assert before["requirements"] == after["requirements"] == plan["details"]["capacity"]
        assert receipt["actual_reclaimed_bytes"] is None


def write_private(path,value):
    path.write_bytes(p.canonical(value)+b"\n")
    path.chmod(0o600)


def test_history_beyond_old_lifetime_bound(workspace):
    """Compact synthetic historical metadata, no thousand archive operations."""
    w = workspace
    template = w.manager.plan(w.run,"archive")
    with evidence.open_store(w.root) as store:
        for i in range(1025):
            plan = copy.deepcopy(template)
            plan["observation_id"] = p.digest(["historical-fixture",i])
            plan.pop("plan_id")
            plan["plan_id"] = p.digest(plan)
            oid = plan["plan_id"]
            approval = {"schema_version":evidence.APPROVAL_VERSION,"plan_id":oid,
                        "artifact_id":plan["artifact_id"],"action":"archive","destination":plan["destination"],
                        "operator_uid":os.geteuid(),"approved_at":plan["created_at"],
                        "expires_at":plan["expires_at"],"intent":"explicit-exact-plan"}
            approval["approval_id"] = p.digest(approval)
            write_private(w.domain/"approvals"/(oid+".json"),{"approval":approval,"plan":plan,"mac":store._mac(approval,plan)})
            root = w.domain/"operations"/("p-"+oid[:2])
            root.mkdir(mode=0o700,exist_ok=True)
            op = root/oid
            op.mkdir(mode=0o700)
            index = {"version":evidence.INDEX_VERSION,"domain":p.digest(fs.identity(store.domain)),
                     "operation_id":oid,"run":w.run,"approval_id":approval["approval_id"]}
            write_private(op/"index.json",store.seal(index))
            # Small fixture metadata uses the actual exact lookup and HMAC
            # contract, not a mocked history implementation.
            run_index = w.domain/"by-artifact"/w.run
            run_index.mkdir(mode=0o700,exist_ok=True)
            shard = run_index/("p-"+oid[:2])
            shard.mkdir(mode=0o700,exist_ok=True)
            write_private(shard/(oid+".json"),store.seal(index))
            receipt = {"schema_version":evidence.RECEIPT_VERSION,"operation_id":oid,"plan_id":oid,
                "approval_id":approval["approval_id"],"artifact_id":plan["artifact_id"],"action":"archive",
                "policy_digest":plan["policy_digest"],"registry_digest":plan["registry_digest"],
                "destination":plan["destination"],"source_before":plan["source"]["fingerprint"],"source_after":None,
                "archive_digest":None,"outcome":"blocked","reason_codes":["P3_SYNTHETIC_HISTORY_FIXTURE"],
                "effects":[],"verification":"not_applicable","recorded_at":plan["created_at"],
                "actual_reclaimed_bytes":None,"measurement_complete":False,"recovery_required":False}
            write_private(op/"receipt.json",receipt)
            write_private(op/"receipt.auth.json",store.seal({"operation_id":oid,"digest":p.digest(receipt)}))
        assert len(list(store.operation_ids())) == 1025
    first = w.manager.history(limit=3,run=w.run)
    next_page = w.manager.history(limit=3,cursor=first["next_cursor"],run=w.run)
    assert len(first["records"]) == len(next_page["records"]) == 3
    assert first["records"][-1]["operation_id"] < next_page["records"][0]["operation_id"]
    assert apply(w,template)["outcome"] == "completed"
    with evidence.open_store(w.root) as store:
        assert len(list(store.operation_ids())) == 1026


def test_missing_and_corrupt_index_cannot_hide_uncertainty(workspace):
    w = workspace
    plan, receipt = operation(w,"archive")
    oid = plan["plan_id"]
    index = w.domain/"by-artifact"/w.run/("p-"+oid[:2])/(oid+".json")
    index.unlink()
    page = w.manager.history(limit=20,run=w.run)
    assert page["records"][0]["outcome"] == "recovery_required"
    assert page["records"][0]["operation_id"] == oid
    # Missing global fence is a hard failure, never implicit empty history.
    (w.domain/"active.json").unlink()
    with pytest.raises((OSError,p.PolicyError)):
        w.manager.plan(w.run,"quarantine")
    with pytest.raises(p.PolicyError,match="P3_INDEX_UNCERTAIN"):
        w.manager.history()

def test_capacity_readonly_rejected(workspace, monkeypatch):
    w = workspace
    monkeypatch.setattr(capacity.os, "fstatvfs", lambda fd: fake_capacity(flags=getattr(os, "ST_RDONLY", 1)))
    req = capacity.requirements(p.load_json(p.CONTRACT / "policy.json"), "archive", 1024, True)
    with fs.absolute_dir(w.root) as fd:
        report = capacity.observe(fd, fd, w.clock[0], req, provider="local")
        with pytest.raises(p.PolicyError, match="P3_FILESYSTEM_READ_ONLY"):
            capacity.admit(report)
