"""Positive R03 producer publication fixtures; actual execution is deferred.

Only pytest-created private Git repositories and generated local fixture data.
Real archive/SBOM, cache readback, P4 publication and P5 settlement are used.
Capacity and process observations are explicit fixture inputs, not host proof.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_admission as admission
import dev_storage_artifact_recovery as artifacts
import dev_storage_cache_generation as generation
import dev_storage_child_session as children
import dev_storage_fs as fs
import dev_storage_p5_abandonment as abandonment
import dev_storage_package_producer as package
import dev_storage_policy as p
import dev_storage_p5_recovery as recovery
import dev_storage_reservation as reservation
import dev_storage_pypi_generation as pypi


@pytest.fixture
def isolated_repo(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir(mode=0o700)
    manifest = {"name": "r03-fixture", "version": "1.0.0",
                "dependencies": {"lodash": "4.17.21"}}
    lockfile = {"name": "r03-fixture", "version": "1.0.0", "lockfileVersion": 3,
                "requires": True, "packages": {"": manifest, "node_modules/lodash":
                {"version": "4.17.21", "resolved": "https://registry.npmjs.org/lodash/-/lodash-4.17.21.tgz"}}}
    for name, body in {".gitignore": ".pocketlab-dev/\n",
                       "package.json": json.dumps(manifest), "package-lock.json": json.dumps(lockfile),
                       "scripts/dev/release-dry-run.sh": "# fixture\n",
                       "scripts/dev/lite/release_artifact_check.py": "# fixture\n"}.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], timeout=15)
    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=R03 fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "disposable fixture")
    monkeypatch.setattr(p, "ROOT", repo)
    for name in ("POCKETLAB_P4_STANDARD_RESERVATION", "POCKETLAB_P4_REAL_CASE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.setattr(reservation, "LocalObservation", lambda *a: None)
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    monkeypatch.setattr(children, "boot_identity", lambda: "d" * 64)
    monkeypatch.setattr(children, "process", lambda pid: {"pid": pid, "start_ticks": 12345, "zombie": False})
    monkeypatch.setattr(admission, "tool_paths", lambda **kw: [repo / ".pocketlab-dev" / "fixture-tmp"])
    return repo


def current(root):
    return p.decode((root / reservation.DOMAIN / reservation.SLOT).read_bytes())


def interrupt_terminal(monkeypatch, producer):
    original = producer.atomic_record
    def interrupt(fd, name, value, **kw):
        if name == "terminal.json" and value.get("outcome") in {"completed", "verified"}:
            raise OSError("fixture crash before terminal publication")
        return original(fd, name, value, **kw)
    monkeypatch.setattr(producer, "atomic_record", interrupt)


def settle(root, monkeypatch, namespace, expected, *, corrupt=None):
    value = current(root)
    assert value["state"] == "active"
    leaf = root / namespace / value["recovery"]["run_id"]
    proof = (leaf / artifacts.OWNER_TERMINAL).read_bytes()
    assert not (leaf / "terminal.json").exists()
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(root)["status"] == "stopped_incomplete"
    assert current(root) == value
    if corrupt:
        corrupt(leaf)
        assert recovery.reconcile(root, value["reservation_id"], finalize_incomplete=True)["status"] == "unresolved"
        assert current(root) == value
        assert not (leaf / artifacts.READY).exists()
        return
    result = recovery.reconcile(root, value["reservation_id"], finalize_incomplete=True)
    assert result["status"] == "completed" and result["producer_outcome"] == expected
    assert result["execution_authorization"] is False
    assert (leaf / "terminal.json").read_bytes() == proof
    assert recovery.reconcile(root, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    assert (leaf / artifacts.OWNER_TERMINAL).read_bytes() == proof


@pytest.mark.parametrize("corrupt", [False, True])
def test_r03_real_package_checkpoint(isolated_repo, monkeypatch, corrupt):
    if shutil.which("syft") is None:
        pytest.skip("actual source package fixture requires approved local Syft")
    monkeypatch.setenv("SYFT_CHECK_FOR_APP_UPDATE", "false")
    with monkeypatch.context() as m:
        interrupt_terminal(m, package)
        with pytest.raises(OSError, match="fixture crash"):
            package.create(isolated_repo, intent=package.INTENT)
    def damage(leaf):
        with (leaf / package.ARCHIVE).open("ab") as stream:
            stream.write(b"corrupt")
    settle(isolated_repo, monkeypatch, package.NAMESPACE, "completed",
           corrupt=damage if corrupt else None)


def test_r03_native_package_pre_effect_abort_publishes_producer_closure(isolated_repo, monkeypatch):
    def abort_before_effect(*args, **kwargs):
        raise package.package.SourcePackageError("fixture pre-effect interruption")

    monkeypatch.setattr(package.package, "_profile", abort_before_effect)
    with pytest.raises(package.package.SourcePackageError, match="pre-effect interruption"):
        package.create(isolated_repo, intent=package.INTENT)

    value = current(isolated_repo)
    leaf = isolated_repo / package.NAMESPACE / value["recovery"]["run_id"]
    assert (leaf / abandonment.CLOSURE).is_file()
    assert not (leaf / "terminal.json").exists()

    monkeypatch.setattr(children, "process", lambda pid: None)
    assessed = abandonment.assess(isolated_repo, value["reservation_id"])
    assert assessed["status"] == "abandonment_eligible"
    assert assessed["proposal"]["original"]["evidence_kind"] == "producer_closure"
    assert value["state"] == "active"


def test_r03_package_effect_start_failure_preserves_active_reservation(isolated_repo, monkeypatch):
    def abort_after_effect_boundary(*args, **kwargs):
        raise package.package.SourcePackageError("fixture uncertain archive interruption")

    monkeypatch.setattr(package.package, "create_archive", abort_after_effect_boundary)
    with pytest.raises(package.package.SourcePackageError, match="uncertain archive interruption"):
        package.create(isolated_repo, intent=package.INTENT)

    value = current(isolated_repo)
    leaf = isolated_repo / package.NAMESPACE / value["recovery"]["run_id"]
    assert not (leaf / abandonment.CLOSURE).exists()
    assert (leaf / "terminal.json").is_file()
    monkeypatch.setattr(children, "process", lambda pid: None)
    assessed = abandonment.assess(isolated_repo, value["reservation_id"])
    assert assessed["status"] == "abandonment_blocked"
    assert assessed["reason_codes"] == ["P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN"]


def test_managed_package_prerequisites_block_before_reservation(isolated_repo, monkeypatch):
    def unavailable(_root):
        raise p.PolicyError("P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE")

    monkeypatch.setattr(admission, "source_package_prerequisites", unavailable)
    monkeypatch.setattr(reservation, "reserve",
                        lambda *_args, **_kwargs: pytest.fail("reservation must not be created"))
    with pytest.raises(p.PolicyError, match="P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE"):
        package.create(isolated_repo, intent=package.INTENT)
    assert not (isolated_repo / reservation.DOMAIN / reservation.SLOT).exists()
    assert not (isolated_repo / package.NAMESPACE).exists()


def github_fixture(monkeypatch):
    data = b"isolated cache payload"
    expected = hashlib.sha256(data).hexdigest()
    monkeypatch.setattr(generation.tools, "load_meta", lambda: {"tools": [
        {"id": "fixture", "version": "1", "install": {"method": "github-release",
         "asset_regex": {"amd64": "asset"}, "tag": "v1"}}]})
    def fetch(tool, root, arch, offline, *, managed=False):
        assert managed
        path = root / "fixture/1/amd64/asset"
        if not offline:
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            (path.parent / "verified.json").write_text(json.dumps({
                "asset_name": "asset", "sha256": expected, "release_tag": "v1"}))
        assert path.read_bytes() == data
        return path, expected
    monkeypatch.setattr(generation.tools, "github_release", fetch)


def pypi_fixture(monkeypatch):
    # Actual local wheel, venv, pip hash-pinned install and pip check. Only
    # upstream transport is substituted. No network/download in this fixture.
    monkeypatch.setattr(generation.tools, "load_meta", lambda: {"tools": [
        {"id": "fixture", "version": "1", "binary": "r03-fixture",
         "install": {"method": "pypi-venv", "package": "r03-fixture", "version": "1",
                     "supported_arches": ["amd64"]}}]})
    original = pypi.bounded_run
    def run(argv, root, deadline, *, offline=False, output=None):
        if "download" in argv:
            wheel = root / "wheelhouse/r03_fixture-1-py3-none-any.whl"
            metadata = "r03_fixture-1.dist-info/"
            rows = {"r03_fixture.py": "def main():\n    return 0\n",
                    metadata+"METADATA": "Metadata-Version: 2.1\nName: r03-fixture\nVersion: 1\n",
                    metadata+"WHEEL": "Wheel-Version: 1.0\nGenerator: r03-fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
                    metadata+"entry_points.txt": "[console_scripts]\nr03-fixture = r03_fixture:main\n"}
            with zipfile.ZipFile(wheel, "w") as out:
                for name, text in rows.items():
                    out.writestr(name, text)
                out.writestr(metadata+"RECORD", "".join(name+",,\n" for name in rows)+metadata+"RECORD,,\n")
            return
        # venv creation and all actual pip commands are local/offline.
        return original(argv, root, deadline, offline=True, output=output)
    monkeypatch.setattr(pypi, "bounded_run", run)
    monkeypatch.setattr(pypi, "upstream_digest", lambda row, deadline: row["sha256"])


@pytest.mark.parametrize("method", ["github-release", "pypi-venv"])
def test_r03_real_cache_checkpoint(isolated_repo, monkeypatch, method):
    monkeypatch.setattr(generation.tools, "is_termux", lambda: False)
    monkeypatch.setattr(generation.tools, "arch_id", lambda: "amd64")
    (github_fixture if method == "github-release" else pypi_fixture)(monkeypatch)
    with monkeypatch.context() as m:
        interrupt_terminal(m, generation)
        with pytest.raises(OSError, match="fixture crash"):
            generation.regenerate(isolated_repo, "fixture", intent=generation.INTENT + "fixture")
    settle(isolated_repo, monkeypatch, generation.NAMESPACE, "verified")


# Native Linux/WSL2 boundary: unlike the other fixtures, this uses actual
# process and boot identities, an actual subreaper and a killed owned wrapper.
def test_r03_native_browser_drained_then_wrapper_killed(isolated_repo, monkeypatch, tmp_path):
    import time
    from dev_storage_browser import NAMESPACE
    # Reload only the process functions from the original source in a separate
    # module namespace; do not reset the fixture's isolated repository.
    import importlib.util
    spec = importlib.util.spec_from_file_location("_r03_native_child", ROOT / "scripts/dev/lite/dev_storage_child_session.py")
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    monkeypatch.setattr(children, "process", native.process)
    monkeypatch.setattr(children, "boot_identity", native.boot_identity)
    signal_path = tmp_path / "wrapper-drained"
    worker = r"""
import os, sys, time, subprocess
from pathlib import Path
import dev_storage_policy as p
import dev_storage_admission as admission
import dev_storage_reservation as reservation
import dev_storage_browser as browser
import dev_storage_child_session as children
repo, signal_path = map(Path, sys.argv[1:])
p.ROOT = repo
reservation.LocalObservation = lambda *a: None
reservation.observations = lambda *a: ("linux", [
    {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
     "free_inodes": 2000000, "total_inodes": 3000000}], [])
admission.tool_paths = lambda **kw: [repo / ".pocketlab-dev" / "fixture-tmp"]
browser._git_identity = lambda root: {"head_sha": subprocess.check_output(
    ["git", "-C", str(root), "rev-parse", "HEAD"], timeout=10).decode().strip()}
with browser.managed_run(repo) as (owned, result):
    # The detached descendant still belongs to the original subreaper.
    code = "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(0.3)'],start_new_session=True)"
    assert children.run_child(owned, result, [sys.executable, "-c", code],
                              cwd=repo, env=os.environ.copy()) == 0
    assert result["child_terminal_digest"]
    signal_path.write_text(owned.name)
    time.sleep(30)
"""
    env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL") if k in os.environ}
    env.update(PYTHONPATH=str(ROOT / "scripts/dev/lite"), PYTHONDONTWRITEBYTECODE="1",
               POCKETLAB_P5_PRODUCER_ADMISSION="required", HOME=str(tmp_path))
    proc = subprocess.Popen([sys.executable, "-c", worker, str(isolated_repo), str(signal_path)],
                            cwd=isolated_repo, env=env, stdin=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 25
        while not signal_path.exists() and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert signal_path.is_file() and proc.poll() is None
        run = signal_path.read_text()
        value = current(isolated_repo)
        assert run == value["recovery"]["run_id"]
        owned = isolated_repo / NAMESPACE / run
        with fs.absolute_dir(owned) as fd:
            end = p.decode((owned / children.END).read_bytes())
            assert native.verified_drain(fd, run, p.digest(end))["remaining"] == 0
        assert recovery.inspect(isolated_repo)["status"] == "active"
        proc.kill()  # only the subprocess created by this test
        proc.wait(timeout=5)
        assert recovery.inspect(isolated_repo)["status"] == "stopped_incomplete"
        row = recovery.reconcile(isolated_repo, value["reservation_id"], finalize_incomplete=True)
        assert row["status"] == "completed" and row["producer_outcome"] == "interrupted"
        assert recovery.reconcile(isolated_repo, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
