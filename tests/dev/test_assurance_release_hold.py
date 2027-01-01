"""The narrowed assurance branch keeps release effects explicitly denied."""
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
HOLD = ROOT / "scripts/dev/lite/release_scope_hold.py"
WORKFLOW = ROOT / ".github/workflows/release-dist.yml"


def test_release_scope_hold_denies_execution():
    result = subprocess.run([sys.executable, str(HOLD)], cwd=ROOT,
                            text=True, capture_output=True, check=False)
    assert result.returncode != 0
    assert result.stderr.strip() == "protected_publisher_authority_deferred_to_workstream_3"


def test_release_workflow_holds_before_release_material_and_publisher_code():
    text = WORKFLOW.read_text()
    publish = text.split("\n  publish-trusted:", 1)[1]
    assert "environment: pocketlab-release-signing" in publish
    hold = publish.index("release_scope_hold.py")
    assert hold < publish.index("actions/download-artifact")
    assert hold < publish.index("POCKETLAB_RELEASE_SIGNING_SEEDS")
    assert "release_preflight.py" not in publish
    assert "release_preflight" not in (ROOT / "scripts/dev/lite/sign_trusted_release_candidate.py").read_text()
    assert "release_preflight" not in (ROOT / "scripts/dev/lite/publish_trusted_release.py").read_text()
