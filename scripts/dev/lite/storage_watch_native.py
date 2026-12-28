"""One local channel, fixed payload vocabulary. Independent of Linux P5 imports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import threading

TITLE = "Pocket Lab Lite Storage Watch"
MESSAGES = {
    "critical": "Storage needs attention. Review Storage Watch alerts.",
    "warning": "New storage warning. Review Storage Watch alerts.",
    "recovery": "Storage recovery recorded. Review Storage Watch history.",
    "test": "Local notification test. No storage action.",
}
RESULTS = {"ready", "denied", "unavailable", "accepted_by_adapter", "failed", "uncertain"}


def payload(key, severity):
    if not re.fullmatch("[a-f0-9]{64}", key) or severity not in MESSAGES:
        raise ValueError("Invalid payload")
    return json.dumps(dict(version=1, id=key, severity=severity, title=TITLE, body=MESSAGES[severity]),
                      separators=(",", ":"), sort_keys=True).encode()


def environment():
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        release = platform.release().lower()
        if "microsoft" in release or os.getenv("WSL_DISTRO_NAME"):
            return "wsl2" if "wsl2" in release else "wsl"
        return "linux"
    return "unsupported"


def restricted():
    return (any(os.environ.get(k) for k in (
        "CI", "GITHUB_ACTIONS", "SSH_CLIENT", "SSH_CONNECTION", "SSH_TTY", "container",
        "POCKETLAB_QUALIFICATION_CONTEXT", "POCKETLAB_P4_QUALIFICATION_TMPDIR", "PYTEST_CURRENT_TEST"))
        or os.name == "posix" and (os.geteuid() == 0 or Path("/.dockerenv").exists()
                                     or Path("/run/.containerenv").exists()))


def invoke(argv, data=b"", *, timeout=2):
    """Read at most 1025 bytes. Never expose process output or inherit loader switches."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LANG", "XDG_RUNTIME_DIR", "DISPLAY",
           "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS", "WSL_INTEROP", "SystemRoot", "LOCALAPPDATA",
           "USERPROFILE", "TEMP", "TMP", "APPDATA") if k in os.environ}
    if os.name == "posix":
        env["PATH"] = "/usr/bin:/bin"
    with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          env=env, shell=False, cwd=str(Path(argv[0]).parent), bufsize=0) as proc:
        out = bytearray()

        def read():
            while len(out) <= 1024:
                block = proc.stdout.read(1025-len(out))
                if not block:
                    break
                out.extend(block)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            if data:
                proc.stdin.write(data)
            proc.stdin.close()
            code = proc.wait(timeout=timeout)
            reader.join(0.2)
            if reader.is_alive() or len(out) > 1024:
                raise ValueError("Adapter response unavailable")
            return code, bytes(out).strip()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def trusted_tool(name):
    for folder in ("/usr/bin", "/bin"):
        path = Path(folder, name)
        if not path.exists():
            continue
        actual = path.resolve(strict=True)
        if (actual.is_file() and os.access(path, os.X_OK)
                and all(item.stat().st_uid == 0 and not item.stat().st_mode & 0o022
                        for item in (actual, *actual.parents, *path.parents))):
            return str(path)
    raise ValueError("Trusted system tool unavailable")


def linux_session():
    address = os.getenv("DBUS_SESSION_BUS_ADDRESS", "")
    if not re.fullmatch(r"unix:path=/[A-Za-z0-9_./-]+", address):
        return "session_bus_unavailable"
    bus = Path(address[10:])
    if not stat.S_ISSOCK(bus.lstat().st_mode) or bus.stat().st_uid != os.geteuid():
        return "session_bus_unavailable"
    trusted_tool("notify-send")
    cmd = [trusted_tool("gdbus"), "call", "--session", "--dest", "org.freedesktop.DBus",
           "--object-path", "/org/freedesktop/DBus", "--method",
           "org.freedesktop.DBus.NameHasOwner", "org.freedesktop.Notifications"]
    if invoke(cmd, timeout=1) != (0, b"(true,)"):
        return "notification_service_unavailable"
    server = [trusted_tool("gdbus"), "call", "--session", "--dest", "org.freedesktop.Notifications",
              "--object-path", "/org/freedesktop/Notifications", "--method",
              "org.freedesktop.Notifications.GetServerInformation"]
    code, details = invoke(server, timeout=1)
    return "ready" if code == 0 and details.startswith(b"(") else "notification_service_unavailable"


def helper(config, host):
    # Independent operator pin. A writable SQLite record cannot nominate a program.
    path = Path(config["helper"])
    name = "PocketLab.StorageWatch.exe" if config["adapter"] == "windows" else "PocketLabStorageWatch"
    if (not path.is_absolute() or path.name != name or str(path) != os.getenv("POCKETLAB_WATCH_HELPER")
            or config["digest"] != os.getenv("POCKETLAB_WATCH_SHA256")
            or str(path).startswith(("//", "\\\\")) or path.resolve(strict=True) != path
            or any(part.is_symlink() or getattr(part, "is_junction", lambda: False)()
                   for part in (path, *path.parents))):
        raise ValueError("Helper identity unavailable")
    if host == "wsl2":
        socket_path = os.getenv("WSL_INTEROP", "")
        if not re.fullmatch(r"/run/WSL/[0-9]+_interop", socket_path) or not stat.S_ISSOCK(os.stat(socket_path).st_mode):
            raise ValueError("Interop unavailable")
        code, mapping = invoke([trusted_tool("wslpath"), "-w", str(path)], timeout=1)
        if code or not re.fullmatch(rb"[a-zA-Z]:\\[^\x00-\x1f]+", mapping):
            raise ValueError("No local host mapping")
    before = path.stat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= 32*1024**2
            or not os.access(path, os.X_OK)):
        raise ValueError("Invalid helper")
    with path.open("rb") as stream:
        if (not os.path.samestat(before, os.fstat(stream.fileno()))
                or sha256(stream.read(before.st_size + 1)).hexdigest() != config["digest"]
                or not os.path.samestat(path.stat(), before) or path.stat().st_mtime_ns != before.st_mtime_ns):
            raise ValueError("Helper pin mismatch")
    return str(path)


def native_result(config, action, data=b""):
    path = helper(config, environment())
    code, raw = invoke([path, action], data)
    allowed = {"ready", "denied", "unavailable"} if action == "status" else RESULTS - {"ready"}
    for status in allowed:
        if code == 0 and raw == ('{"version":1,"status":"' + status + '"}').encode():
            return status
    return "uncertain" if action == "send" else "unavailable"


def interoperability():
    if environment() != "wsl2":
        return "not_applicable"
    path = os.getenv("WSL_INTEROP", "")
    try:
        if re.fullmatch(r"/run/WSL/[0-9]+_interop", path) and stat.S_ISSOCK(os.lstat(path).st_mode):
            return "socket_present"
    except OSError:
        pass
    return "unavailable"


def capability(config):
    host = environment()
    selected = config["adapter"]
    if selected == "off":
        return "disabled"
    if restricted():
        return "session_restricted"
    if host == "wsl2" and selected == "windows" and interoperability() != "socket_present":
        return "interop_unavailable"
    if selected not in ({"windows", "linux"} if host == "wsl2" else {host}):
        return "unsupported_channel"
    try:
        if selected == "linux":
            return linux_session()
        return native_result(config, "status")
    except (OSError, ValueError, subprocess.SubprocessError):
        return "helper_or_session_unavailable"


def deliver(config, key, severity):
    data = payload(key, severity)
    state = capability(config)
    if state != "ready":
        return "unavailable" if state in {"denied", "disabled", "unsupported_channel"} else "deferred"
    try:
        if config["adapter"] == "linux":
            # Closed vocabulary contains no markup, shell, path or URI fields.
            code, _ = invoke([trusted_tool("notify-send"), "--app-name", TITLE, "--",
                              TITLE, MESSAGES[severity]])
            return "accepted_by_adapter" if code == 0 else "uncertain"
        return native_result(config, "send", data)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "uncertain"
