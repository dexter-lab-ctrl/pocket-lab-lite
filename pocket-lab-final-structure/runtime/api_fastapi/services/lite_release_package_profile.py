"""Dependency-free shared release packaging profile (publisher and verifier)."""

POLICY_PREFIX = "security/policies/opa/"
MIGRATION_PREFIX = "pocket-lab-final-structure/runtime/api_fastapi/db/schema/"
RUNTIME = "pocket-lab-final-structure/runtime/"
BOOTSTRAP = "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts/"
RUNTIME_PROFILE = "runtime-review-v1"
INSTALLABLE_RUNTIME_PROFILE = "runtime-install-v1"
DEPENDENCY_MANIFEST = RUNTIME + "runtime-dependencies.json"
# The review profile remains supported for existing signed declarations.  It
# is intentionally not execution-eligible.  The install profile adds the
# explicit dependency closure and is the only profile admitted to a live
# isolated runtime owner.
RUNTIME_PROFILE_ROOTS = (
    RUNTIME.rstrip("/"), BOOTSTRAP.rstrip("/"), POLICY_PREFIX.rstrip("/"),
    "scripts/dev/lite", "contracts", "schemas", "operations", "runbooks",
    "package.json", "package-lock.json",
)

# Single completeness contract for publisher, CLI and signed consumer.
REQUIRED = frozenset({
    RUNTIME + "requirements.txt",
    RUNTIME + "api_fastapi/services/lite_policy_opa.py",
    RUNTIME + "api_fastapi/services/release_runtime.py",
    RUNTIME + "api_fastapi/services/release_update_process.py",
    BOOTSTRAP + "start-dashboard.sh",
    BOOTSTRAP + "install-pwa-ui.sh",
    POLICY_PREFIX + "pocketlab/pocketlab.rego",
    "package.json", "package-lock.json",
})
RUNTIME_PROFILE_REQUIRED = REQUIRED | {
    "scripts/dev/lite/backend_runtime_promotion.py",
    "scripts/dev/lite/coordinated_runtime_promotion.py",
    BOOTSTRAP + "lite/reconcile-runtime.sh",
}
RUNTIME_INSTALL_REQUIRED = RUNTIME_PROFILE_REQUIRED | {DEPENDENCY_MANIFEST}

MAX_SOURCE_BYTES = 256 * 1024 * 1024
MAX_EXPANDED_BYTES = 512 * 1024 * 1024
MAX_ENTRIES = 12000
MAX_MEMBER_BYTES = 64 * 1024 * 1024

def required_members(profile):
    if profile == RUNTIME_PROFILE:
        return RUNTIME_PROFILE_REQUIRED
    if profile == INSTALLABLE_RUNTIME_PROFILE:
        return RUNTIME_INSTALL_REQUIRED
    if profile is None:
        return REQUIRED
    raise ValueError("unsupported coordinated release profile")

def valid_install_dependencies(value):
    return (isinstance(value, dict)
            and type(value.get("schema_version")) is int
            and value["schema_version"] == 1
            and value.get("profile") == INSTALLABLE_RUNTIME_PROFILE
            and value.get("frontend_artifact") == "signed-dist.zip"
            and value.get("python_requirements") == RUNTIME + "requirements.txt"
            and value.get("node_lockfile") == "package-lock.json"
            and value.get("migration_root") == MIGRATION_PREFIX
            and value.get("policy_root") == POLICY_PREFIX)
