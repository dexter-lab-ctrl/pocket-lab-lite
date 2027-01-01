"""Explicit pytest plugin. Record case coverage without test names, logs or paths."""
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import assurance_receipts as receipts
from assurance_source import ERRORS, digest


class Inventory:
    def __init__(self):
        self.cases = {}
        self.partial = False

    def pytest_deselected(self, items):
        self.partial |= bool(items)

    def pytest_collection_finish(self, session):
        for item in session.items:
            if item.nodeid in self.cases or len(self.cases) >= 8192:
                self.partial = True
                break
            self.cases[item.nodeid] = {}

    def pytest_runtest_logreport(self, report):
        row = self.cases.get(report.nodeid)
        if row is None or report.when in row:
            self.partial = True
            return
        row[report.when] = "skipped" if hasattr(report, "wasxfail") else report.outcome

    def record(self, key):
        states = []
        for phases in self.cases.values():
            if "failed" in phases.values():
                states.append("F")
            elif "skipped" in phases.values():
                states.append("S")
            elif not self.partial and phases == dict(setup="passed", call="passed", teardown="passed"):
                states.append("P")
            else:
                states.append("B")
        return dict(run=key, inventory=digest(list(self.cases)), states="".join(states))

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session, exitstatus):
        try:
            commit, key = self.selector.split(":")
            with receipts.opened(ROOT, commit, key) as (fd, start):
                receipts.require(start["mode"] == "pytest")
                receipts.store(fd, "cases", self.record(key))
        except ERRORS:
            print("Pytest receipt unavailable", file=sys.stderr)


def pytest_configure(config):
    owner = Inventory()
    owner.selector = os.environ.pop("POCKETLAB_PYTEST_RECEIPT", "")
    config.pluginmanager.register(owner)
