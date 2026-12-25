"""Bounded QTC history retention and rehydration fixtures."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
if str(LITE) not in sys.path:
    sys.path.insert(0, str(LITE))

import qtc_history_retention as retention


def make_tree(root):
    (root / "previous/protected-source/.git/objects").mkdir(parents=True)
    (root / "previous/protected-source/README.md").write_text("protected\n")
    (root / "previous/reviewed-source.bundle").write_bytes(b"bundle-bytes")


def test_archive_item_records_hashes_and_rehydrates_without_clobber(tmp_path, monkeypatch):
    source = tmp_path / "transaction"
    source.mkdir()
    make_tree(source)
    item = retention.ArchiveItem(
        "transaction", "a" * 64, source, source,
        "transaction-" + "a" * 64,
        (source / "previous/protected-source", source / "previous/reviewed-source.bundle"),
    )
    run_root = tmp_path / "run"
    run_root.mkdir()
    result = retention.archive_one(item, run_root, "b" * 64, {"status": "COMPLETED"})
    run = run_root / "transactions" / item.archive_root_name
    assert result["file_count"] >= 3
    manifest = retention.verify_item(run)
    assert manifest["archive_digest"]
    assert {row["path"] for row in manifest["files"]} >= {
        "previous/protected-source/README.md",
        "previous/reviewed-source.bundle",
    }

    # Rehydrate against a separate fixed-root fixture, preserving the exact
    # relative paths and refusing to overwrite an existing object.
    fixed_root = tmp_path / "fixed-upgrade-root"
    fixed_root.mkdir()
    monkeypatch.setattr(retention, "UPGRADE_ROOT", fixed_root)
    temporary = retention.extract_verified(run, manifest)
    try:
        destination = fixed_root / "transactions" / item.item_id
        destination.parent.mkdir()
        retention.merge_no_clobber(temporary, destination)
    finally:
        if temporary.exists():
            import shutil
            shutil.rmtree(temporary)
    assert (destination / "previous/protected-source/README.md").read_text() == "protected\n"
    assert (destination / "previous/reviewed-source.bundle").read_bytes() == b"bundle-bytes"
    with pytest.raises(retention.RetentionError, match="QTC_RETENTION_RESTORE_CONFLICT"):
        retention.merge_no_clobber(destination, destination)


def test_inventory_rejects_generated_cache_and_links(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "__pycache__").mkdir()
    (root / "__pycache__/module.pyc").write_bytes(b"cache")
    assert all("__pycache__" not in row["path"] for row in retention.inventory(root))

    (root / "__pycache__/module.pyc").unlink()
    (root / "__pycache__").rmdir()
    (root / "link").symlink_to(root / "missing")
    with pytest.raises(retention.RetentionError, match="QTC_RETENTION_SYMLINK"):
        retention.inventory(root)


def test_archive_digest_changes_fail_verification(tmp_path):
    source = tmp_path / "history"
    source.mkdir()
    (source / "manifest.txt").write_text("history\n")
    item = retention.ArchiveItem("history", "c" * 64, source, source.parent,
                                 "history-" + "c" * 64, (source,))
    run_root = tmp_path / "run"
    run_root.mkdir()
    retention.archive_one(item, run_root, "d" * 64, {"status": "COMPLETED"})
    run = run_root / "history" / item.archive_root_name
    archive = run / "payload.tar.gz"
    archive.write_bytes(archive.read_bytes() + b"changed")
    with pytest.raises(retention.RetentionError, match="QTC_RETENTION_ARCHIVE_DIGEST_MISMATCH"):
        retention.verify_item(run)
