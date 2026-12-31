#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'

repo_root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$repo_root"

fail() {
  printf '[ui-performance-android-baseline] ERROR: %s\n' "$*" >&2
  exit 1
}

[[ -n "${LITE_ANDROID_CDP_URL:-}" ]] || fail 'LITE_ANDROID_CDP_URL must be set by the Android CDP runner.'
[[ -n "${LITE_BASE_URL:-}" ]] || fail 'LITE_BASE_URL must be set to the exact-SHA candidate origin.'
[[ -n "${LITE_PERF_SOURCE_COMMIT:-}" ]] || fail 'LITE_PERF_SOURCE_COMMIT must be set.'
[[ "$LITE_PERF_SOURCE_COMMIT" =~ ^[0-9a-f]{40}$ ]] || fail 'LITE_PERF_SOURCE_COMMIT must be an exact 40-character Git commit.'
command -v node >/dev/null 2>&1 || fail 'node is required.'
command -v powershell.exe >/dev/null 2>&1 || fail 'Windows PowerShell is required for sanitized Android state capture.'

repetitions="${LITE_ANDROID_BASELINE_REPETITIONS:-3}"
if ! [[ "$repetitions" =~ ^[0-9]+$ ]] || (( repetitions < 3 || repetitions > 5 )); then
  fail 'LITE_ANDROID_BASELINE_REPETITIONS must be an integer from 3 through 5.'
fi

# The physical matrix is intentionally fixed-size. A qualifier can return
# non-zero for truthful target/gate misses, but it must still produce every
# safe interaction report before the run is eligible for baseline analysis.
# Android Chrome occasionally loses the foreground candidate tab between the
# control page and the measured page; retry the complete qualifier once from
# a clean evidence directory instead of normalizing a partial run.
qualification_scope="${LITE_ANDROID_QUALIFICATION_SCOPE:-all}"
case "$qualification_scope" in
  all) default_expected_interaction_reports=28 ;;
  home) default_expected_interaction_reports=18 ;;
  access) default_expected_interaction_reports=15 ;;
  recovery) default_expected_interaction_reports=4 ;;
  system-health) default_expected_interaction_reports=9 ;;
  *) fail 'LITE_ANDROID_QUALIFICATION_SCOPE must be all, home, access, recovery or system-health.' ;;
esac

device_state_args=()
if [[ -n "${POCKETLAB_ANDROID_DEVICE_SERIAL:-}" ]]; then
  [[ "${POCKETLAB_ANDROID_DEVICE_SERIAL}" =~ ^[A-Za-z0-9._:-]+$ ]] \
    || fail 'POCKETLAB_ANDROID_DEVICE_SERIAL contains unsupported characters.'
  device_state_args=(-DeviceSerial "${POCKETLAB_ANDROID_DEVICE_SERIAL}")
fi

expected_interaction_reports="${LITE_ANDROID_EXPECTED_INTERACTION_REPORTS:-$default_expected_interaction_reports}"
if ! [[ "$expected_interaction_reports" =~ ^[0-9]+$ ]] || (( expected_interaction_reports < 1 )); then
  fail 'LITE_ANDROID_EXPECTED_INTERACTION_REPORTS must be a positive integer.'
fi
qualifier_attempts=3

staging_root=".pocketlab-dev/android-performance-baseline/${LITE_PERF_SOURCE_COMMIT}"
rm -rf "$staging_root"
mkdir -p "$staging_root"

qualifier_statuses=()
for run_index in $(seq 1 "$repetitions"); do
  run_name="$(printf 'run-%02d' "$run_index")"
  run_root="$staging_root/$run_name"
  mkdir -p "$run_root/evidence"

  node scripts/dev/lite/qualify-ui-performance-android-baseline.mjs     --label "${run_name}-before"     --samples 3     --output "$run_root/baseline-before.json"

  powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass     -File scripts/dev/lite/capture-ui-performance-android-state.ps1     "${device_state_args[@]}"     >"$run_root/device-state.json"

  qualifier_status=1
  evidence_count=0
  evidence_files=()
  attempt_codes=()
  for qualifier_attempt in $(seq 1 "$qualifier_attempts"); do
    rm -rf .pocketlab-dev/performance
    mkdir -p .pocketlab-dev/performance

    set +e
    if [[ "$qualification_scope" == access ]]; then
      node scripts/dev/lite/qualify-ui-performance-android-access.mjs
    elif [[ "$qualification_scope" == recovery ]]; then
      LITE_ANDROID_KEEP_CANDIDATE_PAGE=1 \
        node scripts/dev/lite/qualify-ui-performance-android-recovery.mjs
    else
      # The paired after-control sample must reuse the same Android Chrome
      # foreground target. Home/all CDP qualification otherwise closes the
      # candidate tab before the after-control probe can attach to it.
      LITE_ANDROID_KEEP_CANDIDATE_PAGE=1 \
        node scripts/dev/lite/qualify-ui-performance-android-cdp.mjs
    fi
    qualifier_status=$?
    attempt_codes+=("$qualifier_status")
    set -e

    shopt -s nullglob
    if [[ "$qualification_scope" == access ]]; then
      evidence_files=(.pocketlab-dev/performance/ui-performance-android-access-*.json)
    elif [[ "$qualification_scope" == recovery ]]; then
      evidence_files=(.pocketlab-dev/performance/ui-performance-android-recovery-*.json)
    else
      if [[ "$qualification_scope" == system-health ]]; then
        evidence_files=(.pocketlab-dev/performance/ui-performance-android-system-health-*.json)
      else
        evidence_files=(.pocketlab-dev/performance/ui-performance-android-cdp-*.json)
      fi
    fi
    shopt -u nullglob
    evidence_count="${#evidence_files[@]}"
    if (( evidence_count == expected_interaction_reports )); then
      break
    fi
    if (( qualifier_attempt < qualifier_attempts )); then
      printf '[ui-performance-android-baseline] %s produced %s/%s reports on attempt %s; retrying the complete qualifier from a clean evidence directory.\n' \
        "$run_name" "$evidence_count" "$expected_interaction_reports" "$qualifier_attempt" >&2
    fi
  done
  qualifier_statuses+=("$qualifier_status")

  (( evidence_count == expected_interaction_reports )) || fail "${run_name} produced ${evidence_count}/${expected_interaction_reports} physical Android interaction reports after ${qualifier_attempts} attempts."
  # Preserve every original exit even when a later attempt finally supplied the matrix.
  (IFS=,; printf '{"schema_version":1,"exits":[%s]}\n' "${attempt_codes[*]}" > "$run_root/attempts.json")
  cp "${evidence_files[@]}" "$run_root/evidence/"
  if [[ "$qualification_scope" == recovery ]] && [[ -f .pocketlab-dev/performance/android-recovery-interactions.json ]]; then
    cp .pocketlab-dev/performance/android-recovery-interactions.json "$run_root/recovery-interactions.json"
  fi

  node scripts/dev/lite/qualify-ui-performance-android-baseline.mjs     --label "${run_name}-after"     --samples 3     --output "$run_root/baseline-after.json"

  printf '[ui-performance-android-baseline] %s captured %s interaction reports; qualifier exit=%s\n'     "$run_name" "$evidence_count" "$qualifier_status"
done

rm -rf .pocketlab-dev/performance
mkdir -p .pocketlab-dev/performance

node scripts/dev/lite/analyze-ui-performance-android-baseline.mjs   --runs-root "$staging_root"   --output-dir .pocketlab-dev/performance   --write-summary .pocketlab-dev/performance/android-baseline-summary.json

printf '[ui-performance-android-baseline] repeated qualification complete; raw runs=%s normalized=%s\n'   "$repetitions" ".pocketlab-dev/performance"
printf '[ui-performance-android-baseline] underlying qualifier exits: %s\n' "${qualifier_statuses[*]}"
