"""Explicit platform-only parser fixture. Never calls setup, status or send."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
from storage_watch_native import payload, MESSAGES


def check(helper, raw, expected):
    reply = subprocess.run([str(helper), "validate"], input=raw, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, check=True, timeout=10, shell=False)
    if len(reply.stdout) > 128 or json.loads(reply.stdout) != {"version": 1, "status": expected}:
        raise ValueError("Unexpected validation response")


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve(strict=True)
    if binary.name not in {"PocketLab.StorageWatch.exe", "PocketLabStorageWatch"}:
        raise ValueError("Use the explicit reviewed build")
    for level in MESSAGES:
        check(binary, payload("a"*64, level), "valid")
    data = payload("b"*64, "test")
    for invalid in [b"", b"x"*513, b"{}", data+b"\n", data.replace(b'"version":1', b'"version":2'),
                    data.replace(b"Local", b"<b>Local</b>"), data.replace(b"test", b"run"),
                    data.replace(b'"id":', b'"id":"duplicate","id":'), data[:-1]+b',"command":"x"}',
                    data.replace(b"Local", b"\\u001b]Local"), data.replace(b"b"*64, b"file://a")]:
        check(binary, invalid, "failed")
