"""Explicit Storage Watch controls. The review surface has no send or acknowledge action."""
import argparse
from datetime import timedelta
import json
import os
import re
import shlex
import sys

import dev_storage_policy as p
from dev_storage_planning import now_utc
from dev_storage_reservation import CANONICAL_PRODUCERS
import storage_terminal as ui
from storage_watch import RULES, HEX
import storage_watch_db as store

VERSION = "storage-watch/v1"
HELP = {
    "WATCH_HOST_CRITICAL": "Physical backing volume below emergency reserve",
    "WATCH_HOST_HIGH": "Physical backing volume under high pressure",
    "WATCH_HOST_WARNING": "Physical backing volume below watch floor",
    "WATCH_HOST_NORMAL": "Physical backing volume back at preferred capacity",
    "WATCH_MANAGED_HIGH": "Managed allocation crossed the high watermark",
    "WATCH_MANAGED_LOW": "Managed allocation reached the low watermark",
    "WATCH_COVERAGE_LOST": "Previously complete accounting is incomplete",
    "WATCH_COVERAGE_COMPLETE": "Complete accounting observed again",
    "WATCH_SUSTAINED_GROWTH": "Managed storage grew across three comparable days",
    "WATCH_GROWTH_STOPPED": "Comparable daily samples stopped growing",
    "WATCH_SLOT_SETTLED": "Exact reservation reached a terminal state",
    "P5_R03_FINALIZATION_MISSING": "Stopped producer needs review",
    "P5_R03_TERMINAL_VERIFIED": "Producer stopped with settlement outstanding",
    "P3_FENCE_CLEAR": "Lifecycle evidence reports no open operation",
    **ui.GUIDE,
}
LEVEL = {1: "warning", 2: "critical"}
ERRORS = {"WATCH_UNSAFE", "WATCH_INTERRUPTED", "WATCH_CORRUPT", "WATCH_MISSING",
          "WATCH_SELECTION_INVALID", "WATCH_CAPACITY", "WATCH_BUSY", "WATCH_CONFIG_INVALID"}


def project(entry, now, age):
    r = dict(entry)
    if (r["reason"] not in HELP or r["rule"] not in RULES or r["level"] not in LEVEL
            or r["producer"] not in {"", *CANONICAL_PRODUCERS.values()}
            or r["state"] not in ("open", "resolved")
            or r["coverage"] not in ("unknown", "complete", "invalidated", "partial", "stale")
            or r.get("kind") not in {None, "open", "recurrence", "resolution", "escalation", "acknowledgement"}
            or any(not HEX.fullmatch(r[k]) for k in ("alert_id", "policy") + tuple(
                k for k in ("fingerprint", "binding", "event_id", "latest") if k in r))
            or r["resource"] != "workspace" and not HEX.fullmatch(r["resource"])
            or not re.fullmatch("[0-9a-f]{32}", r["run"])
            or any(not re.fullmatch("[0-9a-f]{40,64}", r[k]) for k in ("head", "tree"))
            or any(p.utc(r[k]) != r[k] for k in ("ack", "first_seen", "last_seen") if r.get(k) is not None)
            or any(type(r[k]) is not int for k in ("value", "target", "occurrence", "recorded", "uncertain")
                   if r.get(k) is not None)):
        raise ValueError("WATCH_CORRUPT")
    seconds = int((now - p.instant(r["last_seen"])).total_seconds())
    r.update(age_seconds=seconds if seconds >= 0 else None, severity=LEVEL[r["level"]],
             freshness="uncertain" if r.get("uncertain") or seconds < 0 else
             "stale" if seconds > age else "recorded", explanation=HELP[r["reason"]],
             next_step="task lite:dev:storage:" + {"recovery": "p5:r03:status",
                       "lifecycle": "history", "growth": "insights"}.get(r["rule"], "doctor"))
    return r


def listing(root, *, history=False, state=None, severity=None, rule=None, producer=None,
            days=None, page=1, limit=8):
    now = p.instant(now_utc())
    age = p.load_json(p.CONTRACT / "policy.json")["evidence_max_age_seconds"]
    data = dict(status="no_store", entries=[], page=page, more=False, history=history)
    with store.store(root) as db:
        if db is None:
            return data
        totals = dict(db.execute("SELECT level,count(*) FROM alerts WHERE state='open' GROUP BY level"))
        data.update(status="recorded", critical=totals.get(2, 0), warning=totals.get(1, 0),
                    workspace=db.execute("SELECT workspace FROM control").fetchone()[0])
        if not HEX.fullmatch(data["workspace"]):
            raise ValueError("WATCH_CORRUPT")
        clauses, params = ["1"], []
        for key, value in (("level", {"warning": 1, "critical": 2}.get(severity)),
                           ("state", state or (None if history else "open")), ("producer", producer), ("rule", rule)):
            if value is not None:
                clauses.append(key + "=?")
                params.append(value)
        if days:
            clauses.append("recorded>=?" if history else "last_seen>=?")
            since = now - timedelta(days=days)
            params.append(int(since.timestamp()) if history else p.utc(since.isoformat()))
        table, order = ("alert_events", "recorded DESC,rowid DESC") if history else (
            "alerts", "level DESC,last_seen DESC,fingerprint")
        sql = "SELECT * FROM " + table + " WHERE " + " AND ".join(clauses) + " ORDER BY " + order
        rows = db.execute(sql + " LIMIT ? OFFSET ?", (*params, limit+1, limit*(page-1))).fetchall()
        data.update(entries=[project(r, now, age) for r in rows[:limit]], more=len(rows) > limit)
    return data


def tone(r):
    if r["freshness"] != "recorded" and r["state"] == "resolved":
        return "muted"
    return "ok" if r["state"] == "resolved" else "danger" if r["level"] == 2 else "warn"


def headline(view, root):
    try:
        data = listing(root, limit=1)
        if data["status"] == "no_store":
            view.field("Storage Watch", "No recorded alerts", "muted")
            return
        view.field("Storage Watch", f'{data["critical"]} critical / {data["warning"]} warnings recorded', "info")
        for top in data["entries"]:
            view.line(top["explanation"] + " | " + top["freshness"], tone(top))
            view.line("task lite:dev:storage:alerts", "info")
    except Exception:
        view.field("Storage Watch", "Recorded alerts unavailable", "muted")


def render(view, data):
    view.heading("Pocket Lab Lite | Storage Watch")
    if "entries" not in data:
        for key, value in data.items():
            if key not in {"schema_version", "command", "execution_authorization"}:
                view.field(key.replace("_", " ").capitalize(), value, "ok" if value in {
                    "enabled", "acknowledged", "accepted_by_adapter", "ready"} else
                    "warn" if value in {"deferred", "uncertain", "unavailable"} else
                    "danger" if value in {"failed", "blocked"} else "muted" if value in {
                    "off", "unknown", "disabled"} else "info")
    else:
        view.heading(("Event history" if data["history"] else "Recorded conditions") + f' | Page {data["page"]}')
        if not data["entries"]:
            view.line("No recorded alerts in this selection. Current health is unverified.", "muted")
        for r in data["entries"]:
            age = r["age_seconds"]
            view.line(f'{r["severity"].upper()} | {r.get("kind", r["state"])} | {r["explanation"]}', tone(r))
            view.field("Evidence", r["freshness"] + (" | unknown age" if age is None else f" | {age//60} min ago"))
            view.field("Scope", r["producer"] or r["rule"])
            if r.get("value") is not None:
                view.field("Observed / target", ui.size(r["value"]) + " / " + ui.size(r["target"]))
            view.field("Reason", r["reason"])
            if not data["history"]:
                view.field("Acknowledged", bool(r["ack"]))
            view.field("Alert ID", r["alert_id"])
            view.line(r["next_step"], "info")
        if data["more"]:
            view.line(f'Continue with --page {data["page"]+1}', "info")
    view.line("No lifecycle operation authorized.", "muted")


class Options(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid Storage Watch arguments. Use --help.\n")


def parse(argv):
    words = list(argv)
    parser = Options(allow_abbrev=False)
    if not words or ui.protected() or os.getenv("POCKETLAB_QUALIFICATION_CONTEXT"):
        parser.error("")
    command = words.pop(0)
    if len(words) == 1 and words[0].startswith("--storage-task="):
        try:
            words = shlex.split(words[0].split("=", 1)[1]) if len(words[0]) <= 2048 else ["--invalid"]
        except ValueError:
            parser.error("")
    keys = [w.split("=")[0] for w in words if w.startswith("--")]
    if len(words) > 24 or len(keys) != len(set(keys)) or any(len(w)>540 or not w.isprintable() for w in words):
        parser.error("")
    ui.flags(parser)
    if command == "alerts":
        parser.add_argument("--history", action="store_true")
        parser.add_argument("--severity", choices=LEVEL.values())
        parser.add_argument("--rule", choices=RULES)
        parser.add_argument("--state", choices=["open", "resolved"])
        parser.add_argument("--days", type=int, choices=range(1, 31))
        parser.add_argument("--page", type=int, choices=range(1, 65), default=1)
        parser.add_argument("--producer", choices=sorted(CANONICAL_PRODUCERS.values()))
    elif command == "acknowledge":
        parser.add_argument("--alert-id", required=True)
    elif command == "enable":
        parser.add_argument("--adapter", required=True, choices=["linux", "windows", "macos"])
        parser.add_argument("--minimum", choices=LEVEL.values(), default="warning")
        parser.add_argument("--cooldown", type=int, default=900)
        parser.add_argument("--attempts", type=int, default=2)
        parser.add_argument("--recovery", action="store_true")
        parser.add_argument("--helper", default="")
        parser.add_argument("--sha256", default="")
    elif command not in {"status", "test", "disable"}:
        parser.error("")
    args = parser.parse_args(words)
    if command == "acknowledge" and not HEX.fullmatch(args.alert_id):
        parser.error("")
    if args.interactive and command != "alerts":
        parser.error("")
    return command, args


def main(argv=None):
    command, args = parse(sys.argv[1:] if argv is None else argv)
    fmt = args.format or ("rich" if ui.terminal() else "json")
    view = None if fmt == "json" else ui.View(fmt, interactive=args.interactive)
    try:
        while True:
            if command == "alerts":
                data = listing(p.ROOT, **{key: getattr(args, key) for key in
                    ("history", "severity", "rule", "state", "producer", "days", "page")})
            elif command == "acknowledge":
                data = dict(status=store.acknowledge(p.ROOT, args.alert_id))
            else:
                from storage_watch_delivery import control
                data = control(p.ROOT, command, args)
            data.update(schema_version=VERSION, execution_authorization=False, command=command)
            if not view:
                print(json.dumps(data, sort_keys=True))
            else:
                render(view, data)
            if not view or not view.interactive or command != "alerts" or not data["entries"]:
                return 2 if data["status"] in {"failed", "unavailable", "uncertain", "deferred"} else 0
            from storage_console import choose
            rows = data["entries"]
            choices = [r["explanation"] for r in rows] + ["Next page", "Previous page"]
            selected = choose(view, choices)
            if selected in {"q", "b", ""}:
                return 0
            if not selected.isascii() or not selected.isdigit() or len(selected) > 2:
                continue
            number = int(selected)
            if 1 <= number <= len(rows):
                for k, v in rows[number-1].items():
                    view.field(k, v)
            elif number == len(rows)+1 and data["more"]:
                args.page += 1
            elif number == len(rows)+2 and args.page > 1:
                args.page -= 1
    except (KeyboardInterrupt, EOFError):
        return 130
    except Exception as exc:
        reason = str(exc) if str(exc) in ERRORS else "WATCH_UNAVAILABLE"
        data = dict(status="unavailable", reason=reason, schema_version=VERSION,
                    command=command, execution_authorization=False)
        if view:
            render(view, data)
        else:
            print(json.dumps(data, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
