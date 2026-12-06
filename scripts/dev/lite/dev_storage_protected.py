"""Producer-owned protected root and validation receipt metadata.

This module intentionally has no execution authority and no dependency on the
storage manager. Producers can publish bounded provenance without opening
runtime databases, scanning payloads or claiming complete reference coverage.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat

ROOT_OWNER = "p4-storage-owner.json"
ROOT_VERSION = "pocketlab-lite.p4-protected-root/v1"
VALIDATION_VERSION = "pocketlab-lite.p4-validation-receipt/v1"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def root_identity(info):
    return digest([info.st_dev, info.st_ino, info.st_uid])


def publish_root_owner(root, producer, run, commit, *, keep_root=False):
    """Called only at fresh producer allocation. Never adopts an old run."""
    if (producer not in {"qualification-controller", "coordinated-runtime"}
            or not re.fullmatch(r"[a-f0-9]{24}", run)
            or not re.fullmatch(r"[a-f0-9]{40}", commit)):
        raise ValueError("invalid protected producer identity")
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("invalid protected root")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError("protected root must be private")
        marker = {"schema_version": ROOT_VERSION, "producer_id": producer, "run_id": run,
                  "source_commit": commit, "root_identity": root_identity(info),
                  "created_at": utc_now(), "keep_root": bool(keep_root),
                  "reference_complete": False, "execution_authorization": False}
        out = os.open(ROOT_OWNER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                      0o600, dir_fd=fd)
        with os.fdopen(out, "wb") as stream:
            stream.write(json.dumps(marker, sort_keys=True).encode() + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(fd)
        return digest(marker)
    finally:
        os.close(fd)


def validation_receipt(payload):
    """Closed projection. No command, path, raw output or platform data copied."""
    code = payload["exit_code"]
    if type(code) is not int:
        raise ValueError("invalid validation outcome")
    return {"schema_version": VALIDATION_VERSION, "record_digest": digest(payload),
            "source_commit": payload["source_commit"] if re.fullmatch(r"[a-f0-9]{40,64}", str(payload["source_commit"])) else None,
            "started_at": payload["started_at"], "completed_at": payload["ended_at"],
            "outcome": "success" if code == 0 else "failure",
            "sensitivity": "restricted", "reference_complete": False,
            "execution_authorization": False}
