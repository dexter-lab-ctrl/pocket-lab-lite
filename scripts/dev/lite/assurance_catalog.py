"""Developer route policy. Only the existing Task owners can execute these lanes."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
DOCS = "docs/development/assurance/index.md"
PREFIX = "lite:dev:assurance"
TASKS = ("Taskfile.yml", *(f"tasks/Taskfile.{key}.yml" for key in
                           ("lite", "ui", "docs", "readme", "release", "parity", "windows")))
REGISTRIES = tuple(f"security/assurance/{key}.yaml" for key in ("tools", "scenarios", "suites"))
CONTROLLER = "qualification-controller"
WEB = "node npm npx playwright browser"
PORTAL = WEB + " dot java fonts"
CI = ".github/workflows/lite-quality.yml"


@dataclass(frozen=True)
class Lane:
    id: str
    task: str
    scope: str
    requires: tuple[str, ...]
    deps: tuple[str, ...]
    effect: str
    evidence: str
    producer: str | None
    required: tuple[str, ...]


def lane(key, task, scope="unit", tools="", deps="", effect="local-tests",
         evidence="test-summary", producer=None, required=""):
    return Lane(key, task, scope, tuple(("git task python venv " + tools).split()),
                tuple(deps.split()), effect, evidence, producer, tuple(required.split()))


# Dependencies precede their consumers. CI jobs are independent obligations.
GATES = "qualification release"
LANES = (
    lane("backend", "lite:test:backend", tools="pytest"),
    lane("frontend", "lite:test:frontend", tools="node npm vitest"),
    lane("stories", "lite:test:storybook", "component", "node npm", "frontend"),
    lane("mocked", "lite:test:e2e:mocked", "mock", WEB, "frontend", "managed-browser",
         "playwright", "browser-tests"),
    lane("visual", "lite:test:visual", "mock", WEB, "mocked", evidence="playwright"),
    lane("accessibility", "lite:test:a11y", "mock", WEB, "mocked", evidence="playwright"),
    lane("contracts", "lite:contracts:check", "contract", "node npx"),
    lane("consumer", "lite:test:contracts", "contract", "node npm", "contracts"),
    lane("api", "lite:api:check", "contract", "pytest", "backend consumer"),
    lane("openapi", "lite:api:schemathesis", "contract", "schemathesis authority", "api", "approved-read-only-target"),
    lane("breaking", "lite:api:breaking-changes", "contract", "oasdiff", "api"),
    lane("parity", "lite:parity:check", "contract", WEB, "api mocked"),
    lane("events", "lite:test:runtime", "runtime", "pytest", "backend"),
    lane("event-schema", "lite:docs:platform:check", "contract", "node npm", "contracts"),
    lane("sqlite", "lite:docs:sqlite:check", "contract", "java dot"),
    lane("migration", "lite:lifecycle:regression", "runtime", "pytest", "events"),
    lane("trust", "lite:lifecycle:t3-t5-package", "security", "pytest", "migration"),
    lane("negative", "lite:test:redaction", "security", deps="backend", required=GATES),
    lane("registry", "lite:security:assurance:check", "security", "registry", "negative",
         "registry-inspection", "suite-inventory", required=GATES),
    lane("security", "lite:security:assurance:smoke", "security", "registry authority",
         "registry trust", "approved-target", "scenario-report"),
    lane("assurance", "lite:dev:assurance:regression", tools="pytest", required=GATES),
    lane("diagnostics", PREFIX + ":diagnostics:regression", "unit", "pytest", "assurance",
         "local-tests", "assurance-trace/v1"),
    lane("invariants", PREFIX + ":invariants:regression", "contract", "pytest", "diagnostics",
         "local-tests", "seeded-prefix"),
    lane("resilience", PREFIX + ":resilience:regression", "mock", "pytest", "invariants",
         "local-tests", "assurance-results/v1"),
    lane("security-review", PREFIX + ":security:regression", "unit", "pytest registry", "diagnostics",
         evidence="assurance-security/v1", required=GATES),
    lane("edge-review", PREFIX + ":edge:regression", "unit", "pytest", "diagnostics",
         evidence="assurance-performance/v1", required=GATES),
    lane("remote-review", PREFIX + ":remote:regression", "mock", "pytest registry",
         "security-review edge-review invariants resilience", "local-tests", "assurance-remote/v1",
         required=GATES),
    lane("product-review", PREFIX + ":advanced:regression", "contract", "pytest registry",
         "remote-review", "local-tests", "product-fixture/v1", required=GATES),
    lane("storage", "lite:dev:storage:regression", tools="pytest"),
    lane("admission", "lite:dev:storage:p5:regression", "storage", "pytest", "storage"),
    lane("isolated", "lite:photo-backup:candidate:full", "isolated", "nats-server opa",
         "events", "disposable-runtime", "qualification-manifest", required=GATES),
    lane("controller", "lite:lifecycle:runtime:controller", "isolated",
         "node npm nats-server caddy opa", "trust", "managed-prepare",
         "qualification-run/v2", CONTROLLER),
    lane("physical", "lite:test:android", "physical", "ssh authority", effect="approved-device",
         evidence="android-smoke"),
    lane("android-pair", "lite:photo-backup:candidate:android:qualify", "physical", "ssh authority",
         "isolated", "approved-device", "physical/v2"),
    lane("android-browser", "lite:ui:perf:android:baseline", "physical", "node ssh authority",
         "mocked", "approved-device", "android-baseline/1.0.0"),
    lane("ui-qualified", "lite:ui:perf:qualified", "runtime", WEB + " authority",
         "mocked", "approved-target", "ui/1.0.0"),
    lane("sync", "lite:docs:sync", "docs", PORTAL, effect="regeneration"),
    lane("supply", "lite:docs:supply-chain:capture", "security", "syft",
         effect="explicit-capture", evidence="supply-chain"),
    lane("docs", "lite:docs:check", "docs", PORTAL, evidence="strict-drift", required=GATES),
    lane("docs-browser", "lite:test:docs", "docs", WEB, "docs", "managed-browser", "playwright"),
    lane("full", "lite:check", "repository", PORTAL + " pytest", "negative", required=GATES),
    lane("package", "lite:release:dry-run", "release", "node npm", "trust",
         "local-package", "dist-checksums", required="release"),
    lane("release", "lite:check:release", "release", PORTAL + " authority",
         "full package", "approved-live", "release-check", required="release"),
)


def validate(lanes):
    seen, routes = set(), set()
    for item in lanes:
        if (not re.fullmatch("[a-z][a-z0-9-]*", item.id) or item.id in seen
                or not re.fullmatch(r"lite(?::[a-z0-9-]+)+", item.task) or item.task in routes
                or not set(item.deps) <= seen or len(set(item.deps)) != len(item.deps)
                or not set(item.required) <= {"qualification", "release"}):
            raise ValueError("LANE_POLICY_INVALID")
        seen.add(item.id)
        routes.add(item.task)
    if not {"full", "negative", "registry", "docs", "isolated", "release"} <= seen:
        raise ValueError("GATE_MISSING")


def sources(root):
    # Share the handbook's bounded, alias-rejecting flattened Task reader.
    docs = str(ROOT / "scripts/docs")
    if docs not in sys.path:
        sys.path.insert(0, docs)
    from storage.source import Sources
    return Sources(TASKS, root)


def inventory(root=ROOT):
    src = sources(root)
    from storage.source import taskfiles
    return taskfiles(src), src.digests


def registry(root=ROOT):
    sources(root)
    from storage.source import Metadata
    import yaml
    from assurance_source import read
    result = {}
    for path, key in zip(REGISTRIES, ("toolchain", "scenarios", "profiles")):
        value = yaml.load(read(root, path), Loader=Metadata)[key]
        names = sorted(value if isinstance(value, dict) else (r["id"] for r in value))
        if not names or len(set(names)) != len(names) or any(
                not re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", n) for n in names):
            raise ValueError("REGISTRY_INVALID")
        result[key] = names
    return result


def catalog(root=ROOT):
    validate(LANES)
    tasks, digests = inventory(root)
    rows = []
    for item in LANES:
        spec = tasks.get(item.task, {})
        rows.append({**asdict(item), "owner": spec.get("source"),
                     "registered": bool(spec and not spec["internal"] and
                                        (spec["commands"] or spec["deps"]))})
    return rows, digests


# Shared obligations only. Each authority verifies its own observations.
RELEASE_REQUIREMENTS = (
    {"id": "artifact:source-package", "kind": "artifact", "scope": "reproducible source package", "owner": "release package owner", "origin": "scripts/dev/lite/release_source_package.py", "route": "lite:release:dry-run", "mandatory": ("release",), "owner_only": False},
    {"id": "artifact:sbom", "kind": "artifact", "scope": "bound SBOM", "owner": "release package owner", "origin": "scripts/dev/lite/release_source_sbom.py", "route": "lite:release:dry-run", "mandatory": ("release",), "owner_only": False},
    {"id": "provenance:source", "kind": "lifecycle", "scope": "source/build provenance", "owner": "release trust owner", "origin": "scripts/dev/lite/prepare_trusted_release_candidate.py", "route": "lite:lifecycle:t3-t5-package", "mandatory": ("release",), "owner_only": True},
    {"id": "lifecycle:trusted-release", "kind": "lifecycle", "scope": "trusted lifecycle T0-T5", "owner": "release trust owner", "origin": "scripts/dev/lite/sign_trusted_release_candidate.py", "route": "lite:lifecycle:t3-t5-package", "mandatory": ("release",), "owner_only": True},
    {"id": "lifecycle:migration-rollback", "kind": "lifecycle", "scope": "migration and rollback", "owner": "release lifecycle owner", "origin": "scripts/dev/lite/release_artifact_check.py", "route": "lite:lifecycle:regression", "mandatory": ("release",), "owner_only": True},
    {"id": "security:coverage", "kind": "security", "scope": "applicable security controls", "owner": "security assurance owner", "origin": "scripts/dev/lite/assurance_controls.py", "route": "lite:security:assurance:check", "mandatory": ("release",), "owner_only": False},
    {"id": "platform:native", "kind": "native", "scope": "Android/Termux and ARM64", "owner": "device runtime owner", "origin": "scripts/dev/lite/qualify-system-health-android-ui.mjs", "route": "lite:test:android", "mandatory": ("release",), "owner_only": True},
    {"id": "performance:matched-baseline", "kind": "native", "scope": "matched physical performance", "owner": "performance owner", "origin": "src/performance/litePerformanceBudget.js", "route": "lite:ui:perf:qualified", "mandatory": ("release",), "owner_only": True},
    {"id": "owner:approval", "kind": "approval", "scope": "independent Owner acceptance", "owner": "Owner", "origin": "existing release approval contract", "route": None, "mandatory": ("release",), "owner_only": True},
)

QUALITY_JOBS = ("isolated-devpc-qualification", "quick-and-docs", "ui-performance-qualification")
