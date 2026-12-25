#!/usr/bin/env bash
set -Eeuo pipefail

# POCKETLAB_RELEASE_DRY_RUN_ACTIVE_SCOPE_EXCLUDES
# Historical migration/fix scripts are retained for auditability, but they are not
# active runtime, contract, API, worker, frontend, docs, or validation code.
# Retired-symbol release blocking must apply to active code paths only.
ACTIVE_SCOPE_EXCLUDES=(
  --exclude-dir=.git
  --exclude-dir=.venv
  --exclude-dir=node_modules
  --exclude-dir=dist
  --exclude-dir=site
  --exclude-dir=storybook-static
  --exclude-dir=.pocketlab-dev
  --exclude-dir=__pycache__
  --exclude-dir=migrations
  --exclude='*.bak'
  --exclude='*.orig'
  --exclude='*.rej'
  --exclude='*.patch'
  --exclude='*.zip'
  --exclude='*.tar'
  --exclude='*.gz'
)

PYTHON="${POCKETLAB_DEV_PYTHON:-${PYTHON:-.venv/bin/python}}"
if [[ ! -x "$PYTHON" ]]; then PYTHON=python3; fi

version="${1:-dev-$(date '+%Y%m%d-%H%M%S')}"
repo_root="$(pwd -P)"
p5_reservation="$("$PYTHON" scripts/dev/lite/dev_storage_admission.py guard --producer release-dry-run --version "$version" --caller-pid "$$")"
out="$($PYTHON scripts/dev/lite/release_source_package.py validate-output \
  --repo-root "$repo_root" --version "$version" \
  | "$PYTHON" -c 'import json, sys; print(json.load(sys.stdin)["output_directory"])')"
iac_dir="pocket-lab-final-structure/pocket-lab-iac-api-compatible"

# A dry-run directory belongs to a single invocation. Never adopt stale output.
# An atomic directory claim prevents concurrent invocations sharing this version.
mkdir -m 700 "$out/.dry-run-claim" || { echo "ERROR release output already claimed" >&2; exit 2; }
shopt -s nullglob dotglob
for existing in "$out"/*; do
  [[ "$existing" == "$out/.dry-run-claim" ]] || { echo "ERROR release output already contains artifacts" >&2; exit 2; }
done
shopt -u nullglob dotglob
"$PYTHON" scripts/dev/lite/dev_storage_admission.py bind-release --reservation "$p5_reservation" --version "$version" --caller-pid "$$"

bash scripts/dev/check-architecture-contract.sh
# Release qualification follows the current Lite backend contract rather than
# the historical blanket backend suite. The canonical task is bounded, timeout-
# protected, plugin-isolated, and shared with the normal Lite quality gate.
task lite:test:backend
bash scripts/dev/check-bootstrap.sh
# The current Lite repository no longer requires the historical full-profile IaC
# tree. If a checkout intentionally carries it, keep validating and packaging it;
# otherwise record the absence explicitly instead of failing a Lite release.
if [[ -d "$iac_dir" ]]; then
  bash scripts/dev/check-iac.sh
else
  echo "INFO Lite release: optional legacy/full-profile IaC tree is not present; skipping IaC validation/package."
fi
bash scripts/dev/check-supply-chain.sh
[[ -f package.json ]] && npm run build

source_archive="$out/pocketlab-source-$version.tar.gz"
source_provenance="$out/pocketlab-source-provenance.json"
"$PYTHON" scripts/dev/lite/release_source_package.py create \
  --profile source \
  --repo-root . \
  --output "$source_archive" \
  --provenance "$source_provenance"
[[ -d dist ]] && tar -czf "$out/pocketlab-pwa-$version.tar.gz" dist
[[ -d dist ]] && tar -czf "$out/pocketlab-pwa-dist-$version.tar.gz" dist
"$PYTHON" scripts/dev/lite/release_source_package.py create \
  --profile runtime \
  --repo-root . \
  --output "$out/pocketlab-runtime-$version.tar.gz"
if [[ -d "$iac_dir" ]]; then
  "$PYTHON" scripts/dev/lite/release_source_package.py create \
    --profile iac \
    --repo-root . \
    --output "$out/pocketlab-iac-$version.tar.gz"
fi
"$PYTHON" scripts/dev/lite/release_source_package.py create \
  --profile bootstrap \
  --repo-root . \
  --output "$out/pocketlab-bootstrap-$version.tar.gz"
# Missing optional Syft is recorded as skipped. Optional catalog failures are
# recorded as failed and allow this ordinary dry-run to continue without a
# qualified SBOM; source/archive/provenance/publication integrity failures
# still fail closed.
"$PYTHON" scripts/dev/lite/release_source_sbom.py --archive "$source_archive" --provenance "$source_provenance"
"$PYTHON" scripts/dev/lite/release_source_sbom.py --verify --archive "$source_archive" --provenance "$source_provenance"
# Only invocation-owned artifacts are included, not locks, partials or prior checksums.
assets=("pocketlab-source-$version.tar.gz" "pocketlab-source-provenance.json"
        "pocketlab-runtime-$version.tar.gz" "pocketlab-bootstrap-$version.tar.gz"
        "sbom-association.json")
if [[ -d "$iac_dir" ]]; then assets+=("pocketlab-iac-$version.tar.gz"); fi
for asset in "pocketlab-pwa-$version.tar.gz" "pocketlab-pwa-dist-$version.tar.gz"; do
  tar -tzf "$out/$asset" >/dev/null
  assets+=("$asset")
done
if [[ -f "$out/sbom.spdx.json" ]]; then assets+=("sbom.spdx.json"); fi
(cd "$out" && sha256sum -- "${assets[@]}" > .checksums.partial && mv -- .checksums.partial checksums.txt)
if command -v cosign >/dev/null 2>&1; then (cd "$out" && cosign sign-blob --yes --output-signature checksums.txt.sig checksums.txt) || true; else echo "WARN: cosign not installed; GitHub release can sign/attest later."; fi

# Mirror the canonical release-dist workflow artifact contract at the repository
# root so Taskfile.release can validate the exact Lite PWA asset shape locally.
# A dry run has no immutable release tag, so pocketlab-lite-release.json remains
# absent just as it does for a source-build workflow run.
[[ -d dist ]] || { echo "ERROR Lite release: dist directory was not produced" >&2; exit 2; }
for required in index.html manifest.webmanifest sw.js; do
  [[ -f "dist/$required" ]] || { echo "ERROR Lite release: missing dist/$required" >&2; exit 2; }
done
command -v zip >/dev/null 2>&1 || { echo "ERROR Lite release: zip is required to create dist.zip" >&2; exit 2; }
rm -f dist.zip checksums.txt pocketlab-lite-release.json
(cd dist && zip -q -r ../dist.zip .)
sha256sum dist.zip > checksums.txt

"$PYTHON" scripts/dev/lite/dev_storage_admission.py complete-release --reservation "$p5_reservation" --version "$version" --caller-pid "$$"
"$PYTHON" scripts/dev/lite/dev_storage_admission.py notify-release || true
echo "Release dry-run artifacts: $out"
echo "Canonical Lite PWA artifacts: dist.zip checksums.txt"
