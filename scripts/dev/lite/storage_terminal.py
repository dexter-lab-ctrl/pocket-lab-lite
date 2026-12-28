"""Development-only display boundary. Never opens storage or issues commands."""
from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import sys
import textwrap
import time
import unicodedata

FORMATS = ("json", "text", "rich")
PALETTE = {"info": "bold blue", "ok": "green", "warn": "yellow",
           "danger": "bold red", "secondary": "default", "muted": "grey58"}
GUIDE = {
    "P4_ACCOUNTING_ENFORCEMENT_STANDARD_BYTES_INSUFFICIENT": "The full producer peak would breach the filesystem byte reserve.",
    "P4_ACCOUNTING_ENFORCEMENT_STANDARD_INODES_INSUFFICIENT": "The required files would breach the inode floor.",
    "P5_PHYSICAL_CAPACITY_INSUFFICIENT": "The full peak would breach the physical backing reserve.",
    "P5_PHYSICAL_PREFERRED_TARGET": "The physical reserve passes but falls below the preferred target.",
    "P5_PHYSICAL_CAPACITY_UNPROVEN": "A fresh verified backing-volume observation is missing.",
    "P5_R04_SHARED_SLOT_BUSY": "Another managed operation occupies the shared slot. Review p5:r04:status.",
    "P5_SOURCE_PACKAGE_TMPDIR_UNAVAILABLE": "The approved private temporary directory cannot be verified without setup.",
    "P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE": "No executable Syft candidate was found in the assurance toolchain.",
    "CACHE_TEMP_UNPROVEN": "No existing writable first-choice TMPDIR. A fallback directory cannot be assumed.",
    "P5_PRODUCER_CAPACITY_UNPROVEN": "Capacity, writable state or inode evidence is missing for a required filesystem.",
    "P5_PRODUCER_PATH_SYMLINK": "The selected path crosses a symbolic link. Review the configured path.",
    "P3_PRIVATE_OWNERSHIP_REQUIRED": "The directory must already be private and owned by this developer.",
    "P5_SOURCE_PACKAGE_TMPDIR_BACKING_CHANGED": "Package scratch and source must share the same device and mount.",
    "P5_PAUSED": "Observation is paused. Review maintenance:status before changing admission.",
    "P3_LOCK_BUSY": "Another operation holds the lock. Wait and inspect maintenance:status.",
    "P5_ACCOUNTING_LOCK_BUSY": "The ledger is busy. Wait for its current writer.",
    "P5_ACCOUNTING_COVERAGE_INCOMPLETE": "Some scopes remain unresolved. Review namespace states in maintenance:preview.",
    "P5_ACCOUNTING_STALE": "Cached proofs are stale. Review a fresh maintenance:preview.",
    "P5_ACCOUNTING_INVALIDATED": "The previous accounting binding changed. Review maintenance:preview.",
    "P5_ACCOUNTING_DEADLINE": "The observation budget expired. Review outstanding proof work.",
    "P5_RESERVATION_UNRESOLVED": "Inspect p5:r03:status before starting more work.",
    "P3_UNRESOLVED_OPERATION": "Review history and the P3 recovery instructions.",
    "P5_STANDING_AUTHORIZATION_UNSUPPORTED": "Automatic effects have no standing authorization.",
    "P5_SYSTEMD_UNAVAILABLE_USE_MANUAL_TASK": "User scheduling is unavailable. Manual review remains available.",
    "P5_R04_WORKSPACE_NOT_ENROLLED": "This workspace has no enrollment. Review p5:r04:status.",
    "P3_REFERENCE_AUTHORITY_INCOMPLETE": "Reference evidence is incomplete. Preserve the artifact.",
}
SECRET = re.compile(
    r"(?i)(?:bearer\s|password|secret|private.?key|access.?key|token|api.?key|"
    r"authorization\s*[:=]|cookie\s*[:=]|gh[pousr]_|github_pat_|AKIA[A-Z0-9]{16}|"
    r"sk-[a-z0-9_-]{12,}|://|-----BEGIN|[a-z0-9_-]{10,}\.[a-z0-9_-]{10,}\.)"
)


def safe(value):
    if value is None:
        return "Unknown"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if not isinstance(value, (int, float, str)):
        return "See structured result"
    item = str(value)
    if len(item) > 512:
        return "[oversize value omitted]"
    if SECRET.search(item) or SECRET.search("".join(c for c in item if c.isprintable())):
        return "[redacted]"
    return "".join(c if c.isprintable() and unicodedata.category(c)[0] != "C"
                   else ascii(c)[1:-1] for c in item)


def size(n):
    if type(n) is not int or n < 0:
        return "Unknown"
    for power, unit in ((4, "TiB"), (3, "GiB"), (2, "MiB"), (1, "KiB")):
        if n >= 1024 ** power:
            return f"{n / 1024 ** power:.2f} {unit} ({n} B)"
    return f"{n} B"


def role(value):
    word = str(value).lower()
    if any(x in word for x in ("blocked", "error", "failed", "recovery_required",
                                "refused", "critical", "interrupted", "unresolved")):
        return "danger"
    if any(x in word for x in ("deferred", "paused", "busy", "incomplete", "partial",
                                "stale", "invalidated", "protected", "warning", "watch",
                                "high", "pending", "fallback", "unavailable", "review")):
        return "warn"
    if word in {"complete", "completed", "verified", "success", "healthy", "validated",
                "normal", "configuration_valid", "passed"}:
        return "ok"
    return "secondary"


def protected():
    authority = sys.modules.get("dev_storage_qualification_authority")
    # Hosted CI runners can inherit the service manager's INVOCATION_ID even
    # though this is an explicit, noninteractive display invocation.  CI is
    # already prevented from entering the interactive terminal by terminal();
    # retain the protected boundary for real service callers while allowing
    # explicit text fallback qualification to exercise the display contract.
    invocation = bool(os.getenv("INVOCATION_ID")) and not (
        os.getenv("CI") or os.getenv("GITHUB_ACTIONS")
    )
    return (bool(os.getenv("POCKETLAB_P4_QUALIFICATION_TMPDIR"))
            or invocation
            or (authority is not None and authority.current() is not None))


def terminal():
    return (not protected() and sys.stdout.isatty() and not os.getenv("CI") and not os.getenv("GITHUB_ACTIONS")
            and os.getenv("TERM") != "dumb" and not os.getenv("INVOCATION_ID")
            and not os.getenv("POCKETLAB_QUALIFICATION_CONTEXT")
            and not os.getenv("POCKETLAB_P4_QUALIFICATION_TMPDIR"))


def flags(parser):
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=FORMATS)
    formats.add_argument("--json", action="store_const", const="json", dest="format")
    parser.add_argument("--interactive", action="store_true", help="Review the returned page on a TTY")


def task_options(raw, *, selection=None):
    """Parse Task's single quoted argument separately from the fixed command."""
    parser = argparse.ArgumentParser(allow_abbrev=False)
    flags(parser)
    if selection == "inventory":
        parser.add_argument("--manifest", action="append", default=[])
        parser.add_argument("--namespace", action="append", default=[])
        parser.add_argument("--measure", action="store_true")
    if selection == "reservation":
        parser.add_argument("--reservation")
    if selection == "history":
        parser.add_argument("--cursor")
        parser.add_argument("--outcome")
    try:
        words = shlex.split(raw)
    except ValueError:
        parser.error("Invalid storage options")
    if sum(w.split("=")[0] in {"--format", "--json"} for w in words) > 1:
        parser.error("Select one output format")
    args = parser.parse_args(words)
    extra = []
    for key in ("manifest", "namespace", "cursor", "outcome", "reservation"):
        values = getattr(args, key, None)
        if values is not None:
            for value in values if isinstance(values, list) else [values]:
                extra.append(f"--{key}={value}")
    if getattr(args, "measure", False):
        extra.append("--measure")
    return args.format, args.interactive, extra


def select(args, *, review=False):
    """None selects the entry point's original output, including legacy text."""
    fmt = getattr(args, "format", None)
    interactive = getattr(args, "interactive", False)
    if protected() or getattr(args, "storage_task", False) == "legacy" or fmt == "json" or getattr(args, "trigger", None) == "scheduled":
        return None
    if not fmt and not interactive and not (getattr(args, "storage_task", False) and terminal()):
        return None
    try:
        return View(fmt or "rich", interactive=review and interactive)
    except Exception:
        return None


def task_args(argv, *, legacy="json", selection=None):
    """Only the Task invocation supplies the marker as argv[0]."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or not args[0].startswith("--storage-task="):
        return args, False
    fmt, interactive, extra = task_options(args.pop(0).split("=", 1)[1], selection=selection)
    if fmt is None and not terminal():
        # Leave the original text formatter in charge for legacy Task pipes.
        if legacy == "text":
            extra.append("--format=text")
        return args + extra, "legacy"
    if fmt:
        extra.append("--format=" + fmt)
    if interactive:
        extra.append("--interactive")
    return args + extra, True


class View:
    def __init__(self, fmt="text", *, interactive=False):
        self.width = max(16, min(112, shutil.get_terminal_size((80, 24)).columns))
        self.interactive = interactive and terminal() and sys.stdin.isatty()
        self.unicode = (sys.stdout.encoding or "").lower().replace("-", "") == "utf8"
        self.rich = None
        self.started = time.monotonic()
        self.events = 0
        self.context = {}
        if fmt == "rich" and terminal() and "NO_COLOR" not in os.environ:
            try:
                from rich.console import Console
                from rich.text import Text
                self.rich = Console(file=sys.stdout, width=self.width, markup=False,
                                    highlight=False, emoji=False), Text
            except Exception:
                pass

    def line(self, value="", tone="secondary"):
        if not self.unicode:
            value = value.encode("ascii", "backslashreplace").decode()
        if self.rich:
            try:
                console, text = self.rich
                console.print(text(value, style=PALETTE[tone]), overflow="fold", crop=False)
                return
            except Exception:
                self.rich = None
        for line in textwrap.wrap(value, width=self.width, break_on_hyphens=False,
                                  replace_whitespace=False, drop_whitespace=True) or [""]:
            print(line, flush=True)

    def heading(self, title):
        rule = "─" if self.unicode else "-"
        self.line()
        self.line(title.upper() + " " + rule * max(0, self.width - len(title) - 1), "info")

    def field(self, title, value, tone=None):
        value = safe(value)
        tone = tone or role(value)
        mark = {"ok": "✓" if self.unicode else "+", "warn": "!", "danger": "x"}.get(tone, " ")
        width = min(29, self.width // 2)
        if self.width < 46 or len(title) > width:
            self.line(title)
            self.line(f"  {mark} {value}", tone)
        else:
            self.line(f"  {title:<{width}} {mark} {value}", tone)

    def finding(self, item):
        state = item["state"]
        self.field(safe(item["scope"]), state,
                   "muted" if state in {"unknown", "disabled"} else role(state))
        self.line("    " + safe(item["explanation"]))
        self.line("    " + safe(item["code"]) + " | " + safe(item["at"]))

    def event(self, title, state="working", **facts):
        """A bounded, append-only live trace. A start never implies completion."""
        try:
            self.context.update(facts)
            if self.events < 32:
                self.events += 1
                mark = "…" if self.unicode else "..."
                if state != "working":
                    mark = safe(state)
                self.line(f"{time.monotonic() - self.started:5.1f}s  {mark}  {title}", role(state))
        except Exception:
            self.events = 32

    def receipt(self, title, state, **facts):
        # Receipt callbacks can run inside producer finally blocks. A display
        # interrupt there must not preempt the engine's remaining finalizers.
        try:
            self.event(title, state, **facts)
        except KeyboardInterrupt:
            self.events = 32
            self.context["display_interrupted"] = True

    def reservation(self, value):
        if value.get("reservation_created") is True:
            self.event("Workspace reservation acquired", "verified", reservation=value)
        else:
            self.event("No new reservation reported", "skipped", reservation=value)

    def settled(self, value):
        if value.get("reservation_id"):
            self.event("Reservation settlement returned", "completed", settlement="completed")
        else:
            self.event("No local reservation to settle", "skipped", settlement="skipped")

    def show(self, title, result, **options):
        # Only the projection is inside this guard. Never retry the operation.
        try:
            from storage_views import render
            render(self, title, result, **options)
        except KeyboardInterrupt:
            if not self.interactive:
                raise
            # Cancel page navigation after dispatch without re-entering storage.
            self.interactive = False
        except Exception:
            try:
                print("Storage display unavailable. Outcome unknown here. Review existing evidence.",
                      file=sys.stderr)
            except OSError:
                pass
