"""Managed browser owner adapter for R03; no producer execution or cleanup."""
from contextlib import contextmanager
import os
from pathlib import Path

import dev_storage_policy as p
import dev_storage_child_session as children
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_browser import NAMESPACE, terminal_receipt
from dev_storage_p5_recovery import binding_digest, wrapper_active

READY = "p5-recovery-ready.json"
VERSION = "pocketlab-lite.p5-r03-browser-ready/v1"


@contextmanager
def open_run(root, value, *, shared=False):
    run = value["recovery"]["run_id"]
    with absolute_dir(Path(root)) as repo:
        if workspace_identity(Path(root), repo) != value["workspace"]:
            raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
        with relative_dir(repo, NAMESPACE + "/" + run, private=True) as owned, lock(owned, shared=shared):
            yield owned


def check_locator(root, value, fd):
    """Check the public locator still names the leased, bound native root."""
    with absolute_dir(Path(root)) as repo:
        if workspace_identity(Path(root), repo) != value["workspace"]:
            raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
        with relative_dir(repo, NAMESPACE + "/" + value["recovery"]["run_id"], private=True) as again:
            if identity(again) != identity(fd):
                raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
    validate_owner(fd, value)


def owner_identity(fd, value):
    d = value["recovery"]
    owner = record(fd, "owner.json", "p4-browser-run")
    root_digest = p.digest(identity(fd))
    if (owner["record_type"] != "owner" or owner["run_id"] != d["run_id"]
            or owner["producer_id"] != value["producer_id"]
            or owner["workspace_digest"] != value["workspace"]
            or owner["source_commit"] != value["source_head"]
            or owner["root_identity_digest"] != root_digest
            or owner["pid"] != d["pid"]
            or owner["process_start_identity"] != "proc-start:" + str(d["start_ticks"])
            or owner.get("child_session_contract") != children.VERSION
            or p.instant(owner["created_at"]) < p.instant(value["created_at"])):
        raise p.PolicyError("P5_R03_OWNER_BINDING_INVALID")
    return p.digest(owner), root_digest


def validate_owner(fd, value):
    d = value["recovery"]
    if owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
        raise p.PolicyError("P5_R03_OWNER_CHANGED")


def drain(fd, value, expected_digest):
    d = value["recovery"]
    owner = record(fd, "owner.json", "p4-browser-run")
    start = record(fd, children.START, "p4-child-session")
    end = children.verified_drain(fd, d["run_id"], expected_digest)
    if (p.digest(owner) != d["owner_digest"] or end["start_digest"] != p.digest(start)
            or start["boot"] != d["boot"]
            or p.instant(start["at"]) < p.instant(owner["created_at"])):
        raise p.PolicyError("P5_R03_CHILD_BINDING_INVALID")
    return end


def terminal_record(fd, value):
    validate_owner(fd, value)
    d = value["recovery"]
    terminal = record(fd, "terminal.json", "p4-browser-run")
    code = terminal["exit_code"]
    interrupted = terminal["outcome"] == "interrupted"
    if (terminal["record_type"] != "terminal" or terminal["run_id"] != d["run_id"]
            or terminal["producer_id"] != value["producer_id"]
            or terminal["owner_digest"] != d["owner_digest"]
            or (code is not None if interrupted else
                type(code) is not int or terminal["outcome"] != ("success" if code == 0 else "failed"))
            or not terminal.get("child_terminal_digest")):
        raise p.PolicyError("P5_R03_TERMINAL_BINDING_INVALID")
    end = drain(fd, value, terminal["child_terminal_digest"])
    if ((not interrupted and end["exit_code"] != code)
            or p.instant(terminal["completed_at"]) < p.instant(end["at"])):
        raise p.PolicyError("P5_R03_TERMINAL_DRAIN_CONFLICT")
    return terminal


def ready_record(value, terminal):
    return {"schema_version": VERSION, "reservation_id": value["reservation_id"],
            "binding_digest": binding_digest(value), "terminal_digest": p.digest(terminal),
            "outcome": terminal["outcome"], "execution_authorization": False}


def publish_ready(fd, value):
    """Called by the actual browser owner, after its finalization attempts."""
    terminal = terminal_record(fd, value)
    atomic_record(fd, READY, ready_record(value, terminal), schema="p5-r03-browser-ready")


def verified_ready(fd, value):
    terminal = terminal_record(fd, value)
    if record(fd, READY, "p5-r03-browser-ready") != ready_record(value, terminal):
        raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
    return terminal


def prove_stopped_incomplete(fd, value):
    # PID absence by itself is never a drain proof.
    validate_owner(fd, value)
    end = record(fd, children.END, "p4-child-session")
    drain(fd, value, p.digest(end))
    if exists(fd, "terminal.json"):
        # The wrapper may have recorded interruption after child drain.
        # Verify its identity and chronology without converting it to a
        # successful or failed completion. Conflicts remain unresolved.
        terminal = record(fd, "terminal.json", "p4-browser-run")
        if terminal["outcome"] == "interrupted":
            if (terminal["record_type"] != "terminal"
                    or terminal["producer_id"] != value["producer_id"]
                    or terminal["run_id"] != value["recovery"]["run_id"]
                    or terminal["owner_digest"] != value["recovery"]["owner_digest"]
                    or terminal["exit_code"] is not None
                    or terminal.get("child_terminal_digest") != p.digest(end)
                    or p.instant(terminal["completed_at"]) < p.instant(end["at"])):
                raise p.PolicyError("P5_R03_TERMINAL_BINDING_INVALID")
        else:
            terminal_record(fd, value)


def finalize_incomplete(fd, value, *, root):
    # The shared coordinator holds admission and this exact owner lease.
    # Never adopt partial publication or infer a successful wrapper outcome.
    check_locator(root, value, fd)
    if wrapper_active(value):
        raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
    prove_stopped_incomplete(fd, value)
    with os.scandir(fd) as members:
        for index, member in enumerate(members):
            if index >= 256 or member.name.startswith(".partial-"):
                raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
    if not exists(fd, "terminal.json"):
        # Derivatives can only follow original terminal publication. Missing
        # terminal plus existing derivative is conflicting history, not
        # permission to reconstruct it. Check only exact code-owned routes.
        from dev_storage_retained_reports import NAME as retained_name
        if exists(fd, retained_name):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        run = value["recovery"]["run_id"]
        with absolute_dir(Path(root)) as repo:
            for base in (".pocketlab-dev/browser-summaries",
                         ".pocketlab-dev/browser-report-trees"):
                try:
                    with relative_dir(repo, base) as namespace:
                        if exists(namespace, run):
                            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
                except FileNotFoundError:
                    pass
        original = record(fd, "owner.json", "p4-browser-run")
        end = record(fd, children.END, "p4-child-session")
        drain(fd, value, p.digest(end))
        receipt = terminal_receipt(original, None, p.digest(end))
        if p.instant(receipt["completed_at"]) < p.instant(end["at"]):
            raise p.PolicyError("P5_R03_TERMINAL_DRAIN_CONFLICT")
        atomic_record(fd, "terminal.json", receipt, schema="p4-browser-run")
    terminal = terminal_record(fd, value)
    if terminal["outcome"] != "interrupted":
        raise p.PolicyError("P5_R03_INCOMPLETE_FINALIZATION_UNSUPPORTED")
    atomic_record(fd, READY, ready_record(value, terminal), schema="p5-r03-browser-ready")


def notify(root):
    from dev_storage_admission import notify_many
    notify_many(root, "browser", "browser-summaries", "browser-report-trees")
