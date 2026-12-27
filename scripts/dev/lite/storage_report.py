"""Summarize a small, already-produced JSON report. No verification or execution."""
from __future__ import annotations

import argparse
import json
import sys

from storage_terminal import View, flags, task_args
from storage_views import projection

MAX_REPORT = 512 * 1024
GATES = ("stable_convergence", "capacity_fail_closed", "independent_oracle", "no_false_low",
         "no_unauthorized_effects", "fixture_preserved", "peak_rss", "routine_latency",
         "cached_status_latency", "cooperative_latency")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate report field")
    return result


def read(stream):
    raw = stream.read(MAX_REPORT + 1)
    if len(raw) > MAX_REPORT:
        raise ValueError("Report too large")
    source = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(source, dict):
        raise ValueError("One JSON object required")
    row = source.get("body", source)
    if not isinstance(row, dict):
        raise ValueError("Invalid envelope")
    result = projection(row)
    for key in ("result", "summary", "measurements", "counts", "authority", "stage_demand",
                "high_water", "coverage", "evidence", "receipt", "proposal", "released_allowance"):
        part = row.get(key)
        if isinstance(part, dict):
            result[key] = projection(part)
            if key == "result":
                for nested in ("counts", "authority"):
                    if isinstance(part.get(nested), dict):
                        result[key][nested] = projection(part[nested])
    gates = row.get("gates")
    if isinstance(gates, dict):
        result["gates"] = {key: gates[key] for key in GATES if key in gates and
                           gates[key] in ("pass", "fail", "not_applicable", "unavailable")}
    for key in ("cases", "lanes", "records", "candidates", "decisions"):
        items = row.get(key)
        if isinstance(items, list):
            result[key] = [projection(entry) for entry in items[:8] if isinstance(entry, dict)]
            result["reported_rows"] = len(items)
            break
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    flags(parser)
    selected, _ = task_args(argv)
    args = parser.parse_args(selected)
    if sys.stdin.isatty():
        parser.error("Redirect a saved report to stdin")
    try:
        row = read(sys.stdin.buffer)
        encoded = json.dumps({"verified_by_view": False, "reported": row},
                             sort_keys=True, allow_nan=False, ensure_ascii=True)
    except (ValueError, TypeError, OSError, RecursionError):
        print("Expected one UTF-8 JSON object of at most 512 KiB.", file=sys.stderr)
        return 2
    if args.format == "json":
        print(encoded)
    else:
        view = View(args.format or "rich")
        view.show("Report only | unverified input | no authority", row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
