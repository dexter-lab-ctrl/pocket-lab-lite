"""Fresh managed PyPI wheelhouse generation and exact offline readback.

Only the repository-pinned PyPI tools and compatible wheels are accepted.
Every selected dependency is bound to its upstream digest and exact lock.
No existing wheelhouse is adopted, replaced or retired. The offline proof
environment remains protected and is not a production/normal tool install.
"""
from __future__ import annotations

from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
from urllib.parse import quote
import zipfile

import dev_storage_policy as p
import documentation_security_tools as tools
from dev_storage_fs import absolute_dir, hash_fd, open_member, require_private, stat_key
from dev_storage_receipts import atomic_bytes, atomic_record

MAX_WHEELS = 512
MAX_WHEEL = 256 * 1024**2
MAX_WHEELHOUSE = 2 * 1024**3
MAX_GENERATION = 4 * 1024**3
MAX_FILES = 100_000
MAX_SECONDS = 1800
MIN_FREE = 2 * 1024**3
MANIFEST = "wheelhouse-evidence.json"
VERSION = "pocketlab-lite.p4-pypi-wheelhouse/v1"


def _packaging():
    # These are existing Python packaging primitives, not an installer action.
    from packaging.requirements import Requirement
    from packaging.tags import sys_tags
    from packaging.utils import canonicalize_name, parse_wheel_filename
    from packaging.version import Version
    return Requirement, sys_tags, canonicalize_name, parse_wheel_filename, Version


def budget(root):
    total = count = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            count += 1
            if count > MAX_FILES:
                raise p.PolicyError("P4_PYPI_GENERATION_FILE_LIMIT")
            info = os.lstat(Path(directory) / name)
            total += info.st_size if stat.S_ISREG(info.st_mode) else 0
            if total > MAX_GENERATION:
                raise p.PolicyError("P4_PYPI_GENERATION_BYTE_LIMIT")
    usage = shutil.disk_usage(root)
    fs = os.statvfs(root)
    if usage.free < MIN_FREE or not fs.f_files or fs.f_favail * 100 < fs.f_files * 5 or fs.f_flag & getattr(os, "ST_RDONLY", 1):
        raise p.PolicyError("P4_PYPI_GENERATION_CAPACITY")
    return total


def environment(root, *, offline=False):
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    env.update(HOME=str(root / "home"), TMPDIR=str(root / "tmp"), TEMP=str(root / "tmp"),
               TMP=str(root / "tmp"), PIP_CONFIG_FILE=os.devnull, PIP_NO_CACHE_DIR="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INPUT="1", PYTHONNOUSERSITE="1")
    if offline:
        env["PIP_NO_INDEX"] = "1"
    return env


def bounded_run(argv, root, deadline, *, offline=False, output=None):
    budget(root)
    if time.monotonic() >= deadline:
        raise p.PolicyError("P4_PYPI_GENERATION_TIME_LIMIT")
    if os.environ.get("POCKETLAB_QLI_EGRESS_REQUIRED") == "1" and not offline:
        try:
            from dev_storage_r01_live_policy import load, require_complete_qli_policy
            from qualification_egress import run_child
            policy, _ = load()
            require_complete_qli_policy(policy)
            result = run_child(policy, [str(item) for item in argv], cwd=Path(root),
                               deadline=deadline,
                               output=Path(output) if isinstance(output, (str, Path)) else None,
                               base_env=environment(root, offline=offline))
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            if isinstance(exc, p.PolicyError):
                raise
            raise p.PolicyError("QLI_EGRESS_CHILD_FAILED") from exc
        if result.get("status") != "completed":
            raise p.PolicyError("QLI_EGRESS_CHILD_FAILED")
        return
    def child_limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_WHEEL, MAX_WHEEL))
    owned_output = None
    stream = output
    if isinstance(output, (str, Path)):
        owned_output = Path(output).open("xb")
        stream = owned_output
    child = None
    try:
        child = subprocess.Popen(argv, cwd=root, env=environment(root, offline=offline),
                                 stdin=subprocess.DEVNULL,
                                 stdout=stream if stream is not None else subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True,
                                 preexec_fn=child_limits)
        while child.poll() is None:
            if time.monotonic() >= deadline:
                raise p.PolicyError("P4_PYPI_GENERATION_TIME_LIMIT")
            budget(root)
            time.sleep(0.5)
        if child.returncode != 0:
            raise p.PolicyError("P4_PYPI_COMMAND_FAILED")
        budget(root)
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if owned_output is not None:
            owned_output.close()


def wheel_rows(wheelhouse, *, upstream=None):
    Requirement, sys_tags, normalize, parse, Version = _packaging()
    tags = set(sys_tags())
    result = []
    names = set()
    total = 0
    with absolute_dir(wheelhouse) as parent:
        require_private(parent)
        with os.scandir(parent) as entries:
            for entry in entries:
                if len(result) >= MAX_WHEELS or not re.fullmatch(r"[A-Za-z0-9_.+!-]{1,240}\.whl", entry.name):
                    raise p.PolicyError("P4_PYPI_WHEELHOUSE_MEMBER_INVALID")
                try:
                    name, version, _, wheel_tags = parse(entry.name)
                except ValueError as exc:
                    raise p.PolicyError("P4_PYPI_WHEELHOUSE_MEMBER_INVALID") from exc
                if name in names or not tags.intersection(wheel_tags):
                    raise p.PolicyError("P4_PYPI_WHEEL_IDENTITY_CONFLICT")
                names.add(name)
                # open_member validates descriptor identity and forbids crossing mounts.
                with open_member(parent, entry.name, private=False) as fd:
                    initial = os.fstat(fd)
                    if not 0 < initial.st_size <= MAX_WHEEL or initial.st_nlink != 1:
                        raise p.PolicyError("P4_PYPI_WHEEL_LIMIT")
                    total += initial.st_size
                    if total > MAX_WHEELHOUSE:
                        raise p.PolicyError("P4_PYPI_WHEELHOUSE_LIMIT")
                    digest = hash_fd(fd, MAX_WHEEL, seconds=120)
                    with os.fdopen(os.dup(fd), "rb") as raw, zipfile.ZipFile(raw) as archive:
                        members = archive.infolist()
                        if len(members) > MAX_FILES:
                            raise p.PolicyError("P4_PYPI_WHEEL_METADATA_LIMIT")
                        metadata = [member for member in members if re.fullmatch(r"[^/]+\.dist-info/METADATA", member.filename)]
                        if len(metadata) != 1 or metadata[0].file_size > 1024 * 1024:
                            raise p.PolicyError("P4_PYPI_WHEEL_METADATA_INVALID")
                        with archive.open(metadata[0]) as stream:
                            message = BytesParser().parsebytes(stream.read(1024 * 1024 + 1))
                        if normalize(message["Name"]) != name or Version(message["Version"]) != version:
                            raise p.PolicyError("P4_PYPI_WHEEL_METADATA_CHANGED")
                        requirements = []
                        for value in message.get_all("Requires-Dist", []):
                            requirement = Requirement(value)
                            if requirement.url is not None:
                                raise p.PolicyError("P4_PYPI_DIRECT_URL_DEPENDENCY")
                            requirements.append(str(requirement))
                        if len(requirements) > 1024:
                            raise p.PolicyError("P4_PYPI_WHEEL_METADATA_LIMIT")
                    if stat_key(initial) != stat_key(os.fstat(fd)):
                        raise p.PolicyError("P4_PYPI_WHEEL_CHANGED")
                row = {"name": str(name), "version": str(version), "filename": entry.name,
                       "sha256": digest, "bytes": initial.st_size,
                       "requirements_digest": p.digest(sorted(requirements))}
                if upstream is not None and upstream(row) != digest:
                    raise p.PolicyError("P4_PYPI_UPSTREAM_DIGEST_MISMATCH")
                result.append(row)
    if not result:
        raise p.PolicyError("P4_PYPI_WHEELHOUSE_EMPTY")
    return sorted(result, key=lambda row: row["name"])


def upstream_digest(row, deadline):
    if time.monotonic() >= deadline:
        raise p.PolicyError("P4_PYPI_GENERATION_TIME_LIMIT")
    endpoint = "https://pypi.org/pypi/" + quote(row["name"], safe="") + "/" + quote(row["version"], safe="") + "/json"
    value = json.loads(tools.request(endpoint, max_bytes=2 * 1024 * 1024,
                                     managed_deadline=deadline))
    matches = [item for item in value.get("urls", []) if item.get("filename") == row["filename"]
               and item.get("packagetype") == "bdist_wheel" and not item.get("yanked")]
    if len(matches) != 1 or matches[0].get("size") != row["bytes"]:
        raise p.PolicyError("P4_PYPI_UPSTREAM_IDENTITY_MISMATCH")
    return matches[0].get("digests", {}).get("sha256")


def lock_bytes(rows):
    return "".join(row["name"] + "==" + row["version"] + " --hash=sha256:" + row["sha256"] + "\n"
                   for row in rows).encode("ascii")


def verify_installed(rows, baseline, installed):
    _, _, normalize, _, Version = _packaging()
    def mapping(items):
        result = {}
        if not isinstance(items, list) or len(items) > MAX_WHEELS + 16:
            raise p.PolicyError("P4_PYPI_INSTALLED_SET_LIMIT")
        for row in items:
            name = normalize(row["name"])
            if name in result:
                raise p.PolicyError("P4_PYPI_INSTALLED_SET_CONFLICT")
            result[name] = str(Version(row["version"]))
        return result
    expected = mapping(baseline)
    expected.update({row["name"]: row["version"] for row in rows})
    if mapping(installed) != expected:
        raise p.PolicyError("P4_PYPI_INSTALLED_SET_CHANGED")
    return p.digest(sorted(expected.items()))


def installed_list(python, root, deadline, filename):
    path = root / filename
    bounded_run([str(python), "-m", "pip", "list", "--format=json"], root, deadline,
                offline=True, output=path)
    with absolute_dir(root) as fd:
        from dev_storage_fs import read_bounded
        return p.decode(read_bounded(fd, filename, 256 * 1024, private=False))


def regenerate(tool, root, owner, arch):
    spec = tool["install"]
    _, _, normalize, _, Version = _packaging()
    package, version = normalize(spec["package"]), str(Version(spec["version"]))
    if spec.get("supported_arches") and arch not in spec["supported_arches"]:
        raise p.PolicyError("P4_PYPI_ARCHITECTURE_UNSUPPORTED")
    deadline = time.monotonic() + MAX_SECONDS
    for name in ("wheelhouse", "tmp", "home"):
        (root / name).mkdir(mode=0o700)
    with absolute_dir(root) as fd:
        require_private(fd)
        budget(root)
        bounded_run([sys.executable, "-m", "venv", "--copies", str(root / "offline-proof")], root, deadline)
        python = root / "offline-proof/bin/python"
        baseline = installed_list(python, root, deadline, "bootstrap-distributions.json")
        bounded_run([str(python), "-m", "pip", "download", "--index-url", "https://pypi.org/simple",
                     "--only-binary=:all:", "--dest", str(root / "wheelhouse"), package + "==" + version],
                    root, deadline)
        rows = wheel_rows(root / "wheelhouse", upstream=lambda row: upstream_digest(row, deadline))
        if sum(row["name"] == package and row["version"] == version for row in rows) != 1:
            raise p.PolicyError("P4_PYPI_PINNED_TOOL_MISSING")
        lock = lock_bytes(rows)
        atomic_bytes(fd, "requirements.lock", lock, limit=256 * 1024)
        # No dependency resolver or direct URL is allowed during readback.
        # Install every exact hash-pinned wheel; pip check verifies closure.
        bounded_run([str(python), "-m", "pip", "install", "--no-index", "--no-deps",
                     "--require-hashes", "--only-binary=:all:", "--find-links", str(root / "wheelhouse"),
                     "-r", str(root / "requirements.lock")], root, deadline, offline=True)
        bounded_run([str(python), "-m", "pip", "check"], root, deadline, offline=True)
        installed = installed_list(python, root, deadline, "installed-distributions.json")
        installed_digest = verify_installed(rows, baseline, installed)
        binary = root / "offline-proof/bin" / tool["binary"]
        if not binary.is_file() or binary.is_symlink():
            raise p.PolicyError("P4_PYPI_TOOL_ENTRYPOINT_MISSING")
        if wheel_rows(root / "wheelhouse") != rows:
            raise p.PolicyError("P4_PYPI_WHEELHOUSE_CHANGED")
        value = {"schema_version": VERSION, "owner_digest": p.digest(owner), "package": package,
                 "version": version, "architecture": arch, "python": platform.python_version(),
                 "platform": sys.platform, "members": rows, "lock_digest": hashlib.sha256(lock).hexdigest(),
                 "installed_digest": installed_digest, "offline_dependency_check": True,
                 "total_bytes": sum(row["bytes"] for row in rows),
                 "generation_bytes": budget(root), "reference_complete": False,
                 "execution_authorization": False}
        atomic_record(fd, MANIFEST, value, schema="p4-pypi-wheelhouse", limit=512 * 1024)
        return p.digest(value), value["total_bytes"]
