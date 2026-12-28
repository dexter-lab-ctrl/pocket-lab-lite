# Developer storage lifecycle: P1A, P2 and P3

**Historical P1A:** implemented and subsequently independently qualified within the recorded local and CI scope. [PR #664](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/664) was merged at `5da1bd2a63834cc72a81b881b06a9de5de7f04f1`; the qualified feature head was `1898fbef7aa143e221f8c79bf441103c5dae4b73` and [CI run 47435621108](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/47435621108) succeeded. This reconciles P1B-DOC-001 without retroactively changing the original implementation-only record or claiming physical/NAS/production qualification.

**P2:** report-only implementation with an independent continuation qualification executed on the Dev-PC. Focused Q0-Q6 evidence is recorded below; the final documentation, repository, and exact-head CI gates remain distinct from the historical implementation handover and from P7 production qualification. No merge, release, deployment, NAS operation, or lifecycle execution is authorized by this document.

## Storage Watch contextual notifications

**Source implemented · Codex qualification pending · UNVALIDATED**

Use Storage Watch to answer “What changed since the last observation?” A manual or already scheduled Observe run can record a finding. Desktop delivery starts disabled. No additional service, wake-up, schedule or network provider is involved.

| Question | Command |
|---|---|
| What needs attention? | `task lite:dev:storage:alerts` |
| Which conditions are critical? | `task lite:dev:storage:alerts -- --severity critical --format text` |
| Which browser issues changed this week? | `task lite:dev:storage:alerts -- --history --days 7 --producer browser-tests` |
| Which managed issues resolved? | `task lite:dev:storage:alerts -- --history --state resolved --rule managed` |
| How can I inspect exact evidence? | `task lite:dev:storage:alerts -- --json` or `--interactive` |
| How do I acknowledge the current occurrence? | `task lite:dev:storage:alerts:acknowledge -- --alert-id "$ALERT_ID"` |
| Is a channel configured? | `task lite:dev:storage:notifications:status` |

Console **14** opens review. **15** shows capability. Numbers or rich-terminal arrows select a detail or another page, B/Q returns. Plain output supports narrow terminals, ASCII and NO_COLOR. Non-TTY defaults to JSON, so request `--format text` for a plain report. History is newest first, eight entries per page. Use `--page 2` to continue. The VS Code Alerts task only reads. The Taskfile powers help and Bash/Zsh completion.

Illustrative human output, with identity abbreviated here only

```text
POCKET LAB LITE | STORAGE WATCH
RECORDED CONDITIONS | PAGE 1

CRITICAL | open | Stopped producer needs review
Evidence             recorded | 12 min ago
Scope                browser-tests
Reason               P5_R03_FINALIZATION_MISSING
Acknowledged         No
Alert ID             <full occurrence ID>
task lite:dev:storage:p5:r03:status

No lifecycle operation authorized.
```

Blue marks information, emerald marks recorded resolution, amber marks warnings, red marks critical conditions and slate marks unavailable or secondary evidence. Overview, Doctor and Insights append a human summary of recorded issues. Existing machine contracts and exit statuses remain separate. The new command envelope is `storage-watch/v1` with `execution_authorization=false`. “No recorded alerts” says nothing about current health. Recorded age measures observation time. Even recent results are historical. Use a read-only diagnosis before making decisions.

### Publication and event policy

1. P5 owns collection and the R01 SQLite commit. Only a published manual or scheduled Observe result is eligible. A valid deferred result may still contain current capacity. Preview, rollback, paused and coalesced runs supply no transition.
2. PR #678 history stays a separate, optional publication. Its failure removes trend evidence. The original summary, exit status, receipt and cursor remain authoritative. Watch receives existing measurements in memory without another inventory.
3. After the coordinator releases its lease, Watch checks the run, workspace, source head/tree, policy and configuration digests, time, coverage and optional bounded status evidence. A failed supplement leaves unavailable findings uncertain. Optional failure diagnostics go to the human view or stderr. The persisted queue reports adapter outcomes separately.
4. Fingerprints bind workspace, rule and applicable volume, reservation or producer identity. They exclude ordinary commits and run IDs. Each occurrence has an exact alert ID. An event binds that occurrence to the observed run, commit, tree, policy, reason and time. Older or duplicate publications cannot replace the newer view.
5. One alert transaction updates current state and records the transition plus any eligible outbox row. A separate claim transaction commits before native submission. No external submission holds an accounting, maintenance or Watch lease.

| Evidence | New or worsening | What can close the condition |
|---|---|---|
| Independently measured WSL backing volume | P5 warning or high opens a warning. Critical below the emergency floor escalates once | Comparable normal band on the same volume |
| Complete managed allocation | P2 high watermark opens a warning | Complete low watermark. Between, partial and lower bounds cannot clear it |
| Comparable Insights history | Three consecutive UTC days of rising complete daily samples spanning at least the P2 high–low interval | Three comparable non-increasing daily samples |
| Accounting coverage | Loss after verified comparable coverage warns once. An initial incomplete ledger stays quiet | Complete attributable coverage |
| Producer operation | Exact active slot plus measured full-peak filesystem, applicable destination, inode or physical shortfall is critical | Terminal evidence for that same reservation ends the operation-specific concern |
| Recovery | R03 stopped incomplete or terminal awaiting settlement, or a P3 unresolved fence | Same-slot terminal evidence or a verified clear P3 fence respectively |

A running wrapper alone is insufficient. A destination must match an observed filesystem in the reservation. Unobserved boundaries and absent R02 stage evidence confer no approval. No inferred pressure from file sizes, elapsed time or a missing scheduled run. Unchanged findings refresh the evidence without another transition. Stale, missing or incomparable observations cannot resolve an open occurrence. Positive confirmation can bind the issue to a new comparison scope. Severity retains the highest open level until resolution. A recurrence gets a new ID. Acknowledgement records local intent, cancels waiting delivery for that issue and leaves the issue open. Escalation resets acknowledgement.

### Private SQLite and delivery policy

The fixed private file is `.pocketlab-dev/storage-watch/alerts.sqlite3`. The R01 ledger and its 64 MiB limit remain independent. The separate derived producer registry lists Insights and Watch outside the P2 policy-bound producer set. This preserves existing scheduler override bindings. Neither derived store is a P3 selection root. R01 excludes the Watch child from absence stamps only after private ownership, mount, member, schema and integrity checks. Unexpected siblings remain in membership. A hot journal, changed alias, corrupt file or incompatible schema can make an absence proof unavailable. Preserve the files for review.

| Data | Limit and behavior |
|---|---|
| SQLite v1 | 4 MiB, 4 KiB pages, FULL synchronous, DELETE journal with a separate 4 MiB + 128 KiB inspection allowance. No WAL or migration on reads |
| `control` | Workspace, validated private delivery options, publication cursor and last acceptance or uncertainty time |
| `alerts` | 64 open and up to 64 recent resolved conditions |
| `alert_events` | 512 transitions. Active latest events and delivery references stay pinned |
| `notification_deliveries` | 256 records. Pending, deferred, attempted and uncertain work stays protected |

During writes, completed history is eligible for count or 30-day eviction. Protected exhaustion defers new derived state with `WATCH_CAPACITY`. Busy, interruption and unsafe custody fail closed. Listings never initialize or repair files. Do not delete or substitute a database to clear warnings.

The default minimum is warning. Use `--minimum critical` to narrow it. `--cooldown` accepts 60–86400 seconds, default 900. `--attempts` permits 1–3 total attempts, default 2. `--recovery` opts into resolution messages. New eligible events only. One Observe coalesces eligible messages with critical priority, retaining the individual rows. Reconfiguration and disable cancel waiting requests. Already claimed calls can finish. There is no historical replay on enable.

The queue expires waiting requests after one day. Only a later eligible Observe can retry a known pre-submission deferral while evidence remains applicable. A daily schedule may miss that window. Critical transitions bypass cooldown. A timed-out submission or a lost outcome is uncertain. An abandoned claim becomes uncertain on a subsequent eligible dispatch after 30 seconds. No automatic resend of uncertainty. `accepted_by_adapter` means local submission only. User visibility, reading and exactly-once OS presentation remain unproven.

### Optional local desktops

The P5 custody implementation requires the existing Linux descriptor and mount primitives. Native notification helpers can be built and qualified independently on Windows and macOS. Their availability does not establish native P5 filesystem support. Use the CLI on a supported workspace whenever the desktop is unavailable.

| Environment | Explicit choice and requirements |
|---|---|
| Desktop Linux | `--adapter linux` uses trusted system gdbus and notify-send, a same-user local session bus, an existing Freedesktop notification owner and server response |
| WSL2 | `--adapter windows` uses the Windows build below with an existing interop socket and verified local drive mapping. Linux is an explicit alternative only with a working desktop session |
| Native Windows | Windows App SDK helper, non-elevated interactive account, explicit registration, enabled notification settings and a qualified engine host |
| macOS | Signed app with stable bundle identity, current console user and explicit alert permission |
| CI, SSH, containers, privileged users and headless sessions | No automatic installation or session borrowing. CLI fallback wherever P5 is supported |

Linux operators can provision libnotify and GIO using their normal trusted distribution process. Do not start a graphical session from the scheduler. A systemd user unit may lack an interactive session bus. Never copy another user's environment.

```bash
task lite:dev:storage:notifications:enable -- --adapter linux --minimum warning --cooldown 900 --attempts 2
task lite:dev:storage:notifications:status
# Only with explicit consent to submit one benign desktop message
task lite:dev:storage:notifications:test
task lite:dev:storage:notifications:disable
```

#### Windows setup and WSL2 reuse

Use a reviewed .NET 10 SDK, matching Windows App SDK runtime and current-user private local install directory. Review the pinned NuGet dependency and resolved provenance in qualification. Keep the complete publish directory together. Restrict replacement of all dependency files and parent directories to trusted principals. Use a disposable build checkout. On x64 in PowerShell, with an independently approved output directory in `$out`

```powershell
dotnet publish scripts/dev/lite/storage-watch/windows/PocketLab.StorageWatch.csproj -c Release -r win-x64 -p:Platform=x64 --self-contained false -o $out
$helper = Join-Path $out 'PocketLab.StorageWatch.exe'
python tests/dev/storage_watch_native_contract.py $helper
& $helper register
& $helper status
Get-FileHash -Algorithm SHA256 -LiteralPath $helper
```

For ARM64 use `win-arm64` and `ARM64`. Review output and identity before registration. The unpackaged helper uses the current user’s AppNotificationManager registration and an explicit local path marker. Activation is inert. To retire, disable delivery first and invoke `& $helper unregister` from the same installation. No service, administrator token or WNS setup.

In the intended WSL2 session provide the reviewed executable’s absolute Linux mapping and lowercase SHA-256 independently. Use the exact configured values in the trusted launcher environment and the enable command. No host path, distribution, user or drive letter is built in.

```bash
export POCKETLAB_WATCH_HELPER="$(wslpath -u "$APPROVED_WINDOWS_EXE")"
export POCKETLAB_WATCH_SHA256="$REVIEWED_LOWERCASE_SHA256"
task lite:dev:storage:notifications:enable -- --adapter windows --helper "$POCKETLAB_WATCH_HELPER" --sha256 "$POCKETLAB_WATCH_SHA256" --minimum critical
task lite:dev:storage:notifications:status
```

Both pins must be present and match at invocation. Do not infer that a future scheduled session inherits them. Requalify the entire installation after changes. An executable digest alone cannot attest the dependent libraries or Windows ACLs.

#### macOS setup

Use an operator-owned app location and an existing reviewed signing identity. Build on macOS 13+ with Xcode command line tools. Set `APP` to the approved absolute path ending in `PocketLabStorageWatch.app`.

```bash
mkdir -p "$APP/Contents/MacOS"
cp scripts/dev/lite/storage-watch/macos/Info.plist "$APP/Contents/Info.plist"
helper="$APP/Contents/MacOS/PocketLabStorageWatch"
swiftc -swift-version 5 -framework UserNotifications -framework SystemConfiguration scripts/dev/lite/storage-watch/macos/main.swift -o "$helper"
python3 tests/dev/storage_watch_native_contract.py "$helper"
codesign --force --options runtime --sign "$SIGNING_IDENTITY" "$APP"
codesign --verify --strict "$APP"
"$helper" authorize
"$helper" status
shasum -a 256 "$helper"
```

Only `authorize` requests permission. Review the signed binary's pin and use the identical helper options with `--adapter macos` on a qualified host. Revoke permission in System Settings after disabling. The helper consumes canonical JSON on stdin, capped at 512 bytes. Both native parsers accept a fixed title, ID, severity, version and exact predefined text. They reject extra fields and actions. Console previews and helper tests cannot establish an actual desktop display.

Platform references include the [Freedesktop specification](https://specifications.freedesktop.org/notification/latest/), [Windows console guidance](https://learn.microsoft.com/windows/apps/develop/notifications/app-notifications/app-notifications-console), [WSL interoperability](https://learn.microsoft.com/en-us/windows/wsl/interop) and [Apple authorization flow](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications).

### Safe withdrawal

Disable desktop submission. Preserve the local database and any journal. Stop referencing the optional helper and unregister or revoke only its own identity. Return to the reviewed prior source through normal repository change control. Retain P3/P4 evidence, reservation records, R01, Insights, Observe settings and scheduler state. An older checkout can see the Watch directory as a new sibling and conservatively refresh absence evidence. No deletion, reset or implicit migration is part of rollback.

Independent source and platform qualification follows the [Storage Watch handover](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/engineering/chatgpt/storage-watch-qualification.md). Recommendation 7 remains deferred.

## Developer productivity and operational insights

**Source implemented · Codex qualification pending · UNVALIDATED**

Start with the question you need to answer. These commands use the same local Dev/Test workspace as the storage console. They never run a producer.

| Question | Command |
|---|---|
| What needs attention first? | `task lite:dev:storage:doctor` |
| Does the source package peak fit? | `task lite:dev:storage:preflight -- --producer source-packaging` |
| What changed in the last week? | `task lite:dev:storage:insights -- --days 7` |
| What does a reason code mean? | `task lite:dev:storage:help -- --search P5_R03_WRAPPER_ACTIVE` |
| Which tasks deal with recovery? | `task lite:dev:storage:help -- --search recovery` |
| Which producer inputs are supported? | `task lite:dev:storage:help -- --search preflight` |

Console **14** reviews alerts and **15** shows notification status. Console **10** searches task metadata. **11** reviews seven days, **12** runs Doctor and **13** offers a numbered producer picker. Empty selection cancels preflight. No free-form command is dispatched. The existing **03** confirmation remains the only console path that requests Observe.

### Read a diagnosis before planning work

Doctor groups live capacity and policy observations, producer readiness, maintenance and evidence gaps. Each finding includes scope, UTC timestamp, state, code and explanation. The investigation command prioritizes recovery, then a blocked operation, an unknown result, a warning and a deferral. A missing dependency cannot prove readiness. A healthy observation applies to its own scope only.

- Source and WSL guest may describe the same filesystem. Never sum them. Windows backing is discovered from the workspace mapping. Native Linux omits that extra backing requirement. A configured archive destination is observed independently. NAS remains disabled in this projection.
- Managed coverage and pressure come from the existing bounded maintenance status. A cached R01 observation can be stale even when recent. No read-side reproving or automatic Observe occurs.
- R02 transition samples cannot reduce initial demand. R03 may require owner review even if storage looks ample. R04 distinguishes an occupied shared slot, an unavailable coordinator and a locally serialized workspace without enrollment.
- User scheduling configuration, timer enablement, activity and a service result with a recorded start time are separate observations. A missing user manager yields unknown. A successful service exit alone cannot establish that an observation was published.

### Advisory producer capacity

Use one exact `--producer` selector. The checks use the standard entry point’s paths, P4 class/profile bindings and the P5 reservation assessor. P4 artifact shape limits and P5 peak allowances have different purposes.

| Producer | Assessed boundaries | Conditions outside the assessment |
|---|---|---|
| `source-packaging` | Source, package output and existing private same-mount temporary root | No directory creation or mode repair. A Syft candidate must exist. The real producer verifies the tool and clean source. |
| `browser-tests` | Source, managed browser output, npm and configured temporary path | Browser availability and actual workload |
| `qualification-controller` | Standard new run parent, nested evidence, npm and pip | Custom paths, existing run resume, qualification grants and execution |
| `developer-tool-cache` | Managed generation, pip and existing writable first-choice TMPDIR | No temporary probe file. Fallback selection, tool ID and intent remain producer responsibilities. |

The assessor groups common filesystems, applies byte and inode reserves and tests all applicable physical mappings against the full peak. It gives no credit for planned cleanup. The local reservation gate and shared coordinator serialize work. A local active reservation or occupied shared slot blocks the advisory. An unenrolled checkout can receive a warning about local-only coordination. An unavailable required observation yields unknown. Inspection cannot acquire a reservation, release an allowance, enroll, sign, resolve recovery or authorize a job.

`proceed` and `proceed_with_warning` describe a point-in-time estimate. `blocked` and `unknown` require review. At execution the real producer must revalidate and obtain its own reservation. For cache generation, set the existing tool and intent inputs only at that boundary.

### Review evidence over time

The default window covers today through the report cutoff and the six preceding UTC dates. Select one to seven days. A row in the table shows the last publication on that date in GiB. A question mark means unknown or inapplicable. JSON preserves exact bytes, run IDs, timestamps, workspace, source commit and tree, policy and configuration digests. The report shows the number of distinct published observations available, not an expected schedule count.

1. A validated SQLite publication takes precedence over the convenience copy with the same run ID. Legacy JSON cannot establish a trend. A single run gives insufficient history.
2. Deltas compare the earliest and latest available samples of each metric. Comparisons require matching source, workspace, platform, configuration and policy throughout the selected observations and distinct timestamps. A managed total additionally requires complete SQLite accounting with matching observed and allocated values. Missing observations are never interpolated. Guest and host deltas describe free space. Managed deltas describe allocation.
3. R02 supplies the latest measurement and up to eight linked historical rollover pairs by ID. Sampled high-water values can miss intervening peaks. The current R03 slot is shown separately, even outside the time window. Retained-incomplete or abandoned work is never counted as producer success. Receipt-based released allowance does not establish physical savings. Logical file size and allocated blocks are separate measures.
4. The P3 section uses the first 40 effective receipts in operation-ID order, filtered by recorded timestamp. Use `history` for further pages. Undated unresolved entries have no invented date. R04 counts dated terminal producer claims for this workspace, excluding P3 claims and compacted history. Local and shared records can describe the same work. Never add their counts.
5. Scheduled outcomes count published observations only. Skipped, paused, coalesced and failed-before-publication invocations may leave no sample. Recorded elapsed and process CPU milliseconds cover the observation from the start of P5 collection through the SQLite session, before convenience publication. They exclude CLI startup and do not count child CPU. Unknown overhead remains unknown.

**Optional history contract.** Only a successful persistent manual or scheduled Observe reaches the best-effort writer after the SQLite commit. The private sibling `.pocketlab-dev/storage-insights/observations.json` uses `storage-observations/v1` with compact allowlisted fields and a consistency digest. It confers no trust or execution rights. The cache retains at most 84 distinct runs and 128 KiB, pruning samples older than seven elapsed days on the next publication. The report always enforces its calendar window. One exclusive temporary slot of at most 128 KiB bounds interrupted writes. A malformed cache, unsafe path or leftover staging file can prevent further convenience writes. Preserve uncertain files for review. Authoritative observations, reservations and receipts are independent. Doctor, Preview, Insights and task search never create history.

### Command discovery and shell completion

`task lite:dev:storage:help` reads the root Taskfile as data. The seven groups cover everyday monitoring, diagnostics and preflight, maintenance and insights, producers, policy and lifecycle administration, recovery and coordination, and qualification. Search accepts up to 80 printable characters. P2 signals and references, the R03 reason registry and the terminal guide supply contextual explanations. Input names are shown without values. Protected/native tasks keep their original prerequisites and formats. A command listing is never approval.

Choose the appropriate shell. Save the definition in a new private location, inspect it, then source it explicitly. For Bash, one session can use the following commands.

```bash
completion_dir="$(mktemp -d)" || exit 1
task lite:dev:storage:completion -- --shell bash > "$completion_dir/storage.bash"
cat "$completion_dir/storage.bash"
# After review
source "$completion_dir/storage.bash"
```

For Zsh with completion initialized, use the following commands.

```zsh
completion_dir="$(mktemp -d)" || exit 1
task lite:dev:storage:completion -- --shell zsh > "$completion_dir/storage.zsh"
cat "$completion_dir/storage.zsh"
# After review
source "$completion_dir/storage.zsh"
```

Try completing `task lite:dev:storage:doc` with Tab. The definition replaces the current shell’s task completion for this session. Start a fresh shell to return to its prior configuration. Recreate the definition after Taskfile changes. Neither generation nor completion edits a startup file. Tab uses literal task names without invoking Task, reading storage, running producers or evaluating command text.

### VS Code workspace tasks

Open the repository in the Linux or WSL development environment with the existing project tooling available. In the Command Palette choose **Tasks: Run Task** and filter for **Pocket Lab Lite · Storage**. Choose Overview, Doctor, Preflight, Preview, Insights, Producer Measurements or Operation History for reads. Preflight presents four fixed options. **Observe (refresh evidence)** explicitly requests a publication. All eight use a process task from the workspace root in the integrated terminal. No extension, folder-open action, file watcher, approval or background process is added.

### Output and independent qualification

Use `-- --format text`, `-- --format rich` or `-- --format json` after the task name alongside command-specific arguments. Redirected defaults for the new reports are JSON. Completion emits sourceable plain shell text by default and for both human formats, with JSON available explicitly. Machine output follows `contracts/dev-storage/storage-productivity.schema.json`. No report grants execution. A returned report exits 2 for blocked, recovery-required or unknown. Warning, deferred and partial reports still require reading the status even with exit 0. Invalid options emit a generic error on stderr and exit 2. Existing storage commands retain their own contracts.

**Codex handover · none of these steps were run during authoring.**

1. Record the remote draft head and tree, local identity, free space and tool availability. Run `task lite:dev:storage:productivity:regression`, then `task lite:dev:storage:terminal:regression`. Record skips and unavailable shells.
2. Run the existing `lite:dev:storage:regression`, `p2:regression`, `p3:regression`, `p4:regression`, `p5:regression` and `p5:r05` tasks under the same storage prefix. Preserve existing gates and exclusions.
3. On the Dev-PC, compare read-only JSON, narrow/plain and Rich views against the existing native evidence. Exercise all four selectors without launching a producer, check the console’s cancellation paths, try both shells in isolated sessions and verify the seven editor reads. Inspect the Observe definition without activating a live writer.
4. Use disposable fixtures for Observe, failure injection, invalid bindings, cache caps and corruption. Measure elapsed time, CPU and peak staging bytes. Confirm no evidence change on reads, including before and after protected-context refusals. Keep live activation and historical cleanup outside this work.
5. Run `task lite:docs:generate`, `task lite:docs:check` and `task lite:check`. Review generated task references, Codebase Map, contract changes and source-census implications. Keep historical records intact.
6. Publish scoped corrections on the feature branch. Repeat affected gates and verify required CI on the final exact head. Report evidence, exclusions and remaining risks for Owner review. No merge or release is implied.

To roll back, stop sourcing optional completion definitions and revert the feature commits in reverse order after review. Leave SQLite, R02–R04 evidence and any uncertain convenience files intact. No migration or scheduler change is needed.

## Development Storage terminal experience

**Source implementation · independent qualification pending · UNVALIDATED / NOT RUN**

### Quick start

```bash
task lite:dev:storage
task lite:dev:storage:maintenance:status
task lite:dev:storage:maintenance:preview -- --interactive
task lite:dev:storage:inventory -- --interactive
task lite:dev:storage:history -- --format text
task lite:dev:storage:maintenance:status -- --format json
```

Opening the console performs no storage read. Select an item by number and Enter. On supported POSIX Rich terminals, up/down changes the selection and Enter opens it. Use Q to leave the menu. Run Observe requires choosing 03 and typing `observe`. It can refresh observation evidence. It cannot perform lifecycle effects. Direct `maintenance:observe` remains an explicit run. The console offers no producer execution, deletion, approval, recovery operation, schedule change, enrollment or privileged qualification.

In an interactive result, use **1–8** for that page's rows, **F** to filter by producer, class or disposition, an empty filter to reset, **N/P** for pages, **J** for a limited JSON view of the selection or page, and **B/Q** to return. History requests its next exact cursor only on demand, retaining up to four prior result pages. Inventory uses the already returned observation and exact artifact selector. Preview joins only matching artifact and producer identities on that decision page. Filters never re-enumerate storage. Labels may be abbreviated. Use full identities in details or the original JSON.

Inventory accepts repeatable `--manifest`, `--namespace` and optional `--measure`. Explain retains `POCKETLAB_STORAGE_MANIFEST` and `POCKETLAB_STORAGE_ARTIFACT_ID`. Plan additionally requires `POCKETLAB_STORAGE_ACTION`. History accepts `--cursor` and `--outcome`. The disposition status tasks accept `--reservation`. Existing selector and evidence checks still apply. Task passes display options as a single quoted value and parses them separately from the fixed command. A formatting option cannot replace mode, trigger, intent or approval.

### Formats and automation

| Invocation | Behavior |
|---|---|
| Supported Task on a terminal | Compact Azure Horizon headings, aligned values, unambiguous words and markers. Neutral background for light and dark themes. |
| `--format rich` | Lazy development-only Rich. Standard terminal palette. No installation at invocation. Text fallback when unavailable. |
| `--format text` | Plain, wrapping output with no ANSI. ASCII on non-UTF-8 output. |
| `--format json` or `--json` | Original serializer for existing structured results, including errors and exit codes. No presentation, navigation or progress. Keep machine plans and receipts using this format. |
| Direct Python or redirected default | Original JSON or native producer stream. Task run, inventory, explain and history retain their prior text defaults when redirected. Console fallback lists commands without reading input. |
| CI, dumb terminals and service contexts | No prompts or animation. NO_COLOR disables Rich while keeping numbered navigation on a compatible TTY. Scheduled Observe retains the existing fixed invocation. |
| Managed browser | Native Playwright output remains visible. Explicit JSON, newly supported here, directs native output and the run label to stderr and reports run ID and child exit on stdout. |
| Protected, signing, execution and test lanes | Original machine or pytest output. Use the separate display-only reader on an already sanitized JSON report if applicable. |

Keep `requirements-dev.txt` on the Dev-PC. The storage presenter has no runtime installation, persistent session, polling thread or alternate screen. Piped automation should specify JSON explicitly when parsing structured data. Native diagnostics may appear on stderr. Human review JSON is a field-limited projection and cannot be submitted as evidence.

### Reading the result

The following **illustrative excerpts** describe display states. They are not captured output or evidence of any workspace state.

```text
Storage console           01 Storage overview   02 Maintenance preview
                          03 Run Observe        04 Artifact inventory
Overview                  Observation readiness   ready_for_observation
                          Current verified total  Unknown
                          R02 Peak admission      Not loaded
Observe                   … Verify allocation identities
                          Result                  deferred
                          Recorded effects        None
Preview                   01  browser / report      protected
                          02  docs / scratch        review_eligible
Inventory                 Review due              Yes
Explain                   Supported only          archive
                          Execution authorized    No
History                   Operation receipt       recovery_required
Source package            … Generate and check the SBOM association
Browser                   … Run mocked desktop and mobile Playwright projects
Cache                     … Build PyPI environment
```

- **R01** shows verified current usage only for complete current accounting. A cached snapshot cannot prove current usage. A lower bound is not a full total. Zero is meaningful only when measured. Coverage, reconciliation, proof counts and namespace states describe work remaining. Read guest, backing host, source, destination and NAS separately. Each IEC quantity includes exact bytes. Inode floor is a percentage where reported.
- **R02** shows advisory samples, current reservation identity, coverage, stage demand and sampled high water when returned. Full-peak fallback retains conservative demand. Inspect an existing rollover disposition separately to identify the historical record. No historical association is inferred from the latest sample.
- **R03/R04** show a reservation, terminal outcome or shared claim when the corresponding handler supplies it. Retained-incomplete preserves historical evidence. Released allowance is not a measurement of removal or physical reclamation. Unresolved recovery needs independent review.
- **R05** distinguishes configuration, timer state, last trigger, next trigger, service result and last scheduled observation. A known zero trigger for a loaded timer is labeled separately. Absent timestamps remain unknown. Missing systemd does not start a replacement scheduler.
- **Policy and authority** remain with P0 observations, P1A producer cleanup, P2 protection, P3 exact plans and approvals, P4 ownership and P5 coordination. Review eligibility does not remove a hold. Deferred Observe may have recorded useful evidence while managed usage remains unknown. No activity marker promises completion. Producer-specific outcomes reflect existing receipts and settlement calls. Missing scratch, archive size or reclamation facts remain unconfirmed.

### Specialized tasks and machine-only exceptions

Use the prefix `task lite:dev:storage`. Suffixes below omit the initial separator. Braces expand into the listed alternatives. PR #677 brought the original 121 storage tasks to 124. The productivity increment adds five commands and a regression lane. Use the live task catalog for the current inventory.

| Suffix or family | Entry point and output contract |
|---|---|
| No suffix | Manager → console. Numbered menu or noninteractive help. |
| `maintenance:{status,preview,observe,assisted,automatic}` | Manager → maintenance. Cached overview, read-only candidate review or stage events and exact returned proposals/blockers. Automatic remains fail-closed. |
| `maintenance:{pause,resume}`, `maintenance:schedule:{status,enable,disable}` | Same coordinator. Prior pause flag and committed result, or scheduler configuration and available clock/service observations. Changes require the original explicit tasks. |
| `inventory`, `explain`, `plan`, `history` | Manager. Selected metadata, exact explanation, plan summary or ordered receipt pages. Preserve the original plan with explicit JSON. Direct manager capacity/provider reads use the same display. |
| `policy:{validate,evaluate,explain}` | P2 policy CLI. Configuration, budget, reasons, protection and retention review only. |
| `p4:source:managed`, `p4:browser:managed`, `p4:cache:regenerate` | Package, browser and cache entry points. Producer-specific transitions and terminal outcomes. Native diagnostics retained. |
| `p5:r02:status`, `p5:r03:status`, `p5:r03:{abandonment,retained-incomplete}:status`, `p5:r04:status` | Measurement, recovery, disposition and coordination status handlers. Read-only human views and canonical machine results. |
| `p5:r03:reconcile`, `p5:r03:{abandonment,retained-incomplete}:proposal`, `p5:r03:retained-incomplete:execute`, `p5:r04:{enroll,reconcile}` | **Native only.** Exact proposal, approval, receipt and transaction contracts stay on their original CLIs. Read selected fields separately with terminal summary. |
| `regression`, `policy:regression`, `release:{syft,syft:actual,zip}`, `p2:regression` | Native pytest or composed lanes. The actual Syft contract retains its prerequisites. |
| `p3:{validate,inventory,admission,archive,general-archive,directory-restore,recovery,provider,capacity,history,regression}` | Native compilation and pytest lanes for lifecycle, evidence and provider contracts. These task names are tests. Use the manager for interactive reads. |
| `p4:qualification:{preflight,case,real-case,sign-case,assemble,static}` | **Native only.** Preflight, case runner, signing, assembly and static checks. Never pass signing inputs to the renderer. |
| `p4:regression`, `p4:{c1,c2,c3,c4,c5,c6}:regression`, `p4:c2:authority:regression`, `p4:c2:{source,standard}`, `p4:c3:{historical,custodian}` | Native compilation and pytest results. Preserve precise test selection and failure output. |
| `p4:c2:enforcement:discover`, `p4:c2:c3:handoff`, `p4:c3:{current-source,authority,reviewer,qualify}` | **Native only.** Enforcement discovery, handoff, custody, independent review and qualification. Use existing sanitized reports only. |
| `p4:{c4,c5,c6,c4-c6}:qualify`, `p4:standard:preflight`, `p4:{c4-c6,q8-003}:standard:{qualify,replay}` | Original selection and Standard drivers. Summary can distinguish a prepared selection from actual counts, exclusions and replay outcomes. |
| `p5:{validate,policy,admission,scheduler,accounting,regression,r05}`, `p5:r02:{measurement,admission}`, `p5:r04:regression` | Native pytest, including cumulative R05. Test outcomes come from the test runner. |
| `p5:r03:{regression,phase-b,residual,producer-qualification}`, `p5:r03:{abandonment,retained-incomplete}:regression` | Native isolated recovery pytest lanes. No operator disposition is implied. |
| `p5:r01:{deterministic,native,authority,durability}`, `p5:r01:live:regression` | Native pytest. Keep evidence, failure traces and skips visible. |
| `p5:r01:{performance,stress,validate-result,source-census,authority-matrix}` | Original benchmark, validator and source reports. Summary accepts small existing benchmark reports and shows recorded gates and times. |
| `p5:r01:package-{c,d,e,f}` and their `:source` tasks, `p5:r01:package-q:handover` | Native source contracts, pytest, or explicit deferral. Handover is never a pass. |
| `p5:r01:live:{status,source-status,qualify,resume,run-status}` | **Protected/native only.** Keep QTC and live machine outputs isolated. No console invocation. |
| `terminal:summary`, `terminal:regression` | Unprivileged report reader and ordinary focused pytest task. Neither runs a producer. |

Read an existing sanitized report without changing the producing command or its exit status.

```bash
task lite:dev:storage:terminal:summary < "$REPORT"
```

The reader accepts one UTF-8 JSON object up to 512 KiB, rejects duplicate keys, and shows only selected fields and up to eight rows. It does not check signatures or confirm authenticity. Keep the original evidence and producer exit. Use original tools for larger reports, raw pytest streams and restricted records. Do not pipe keys, approval inputs or confidential evidence. See [R05 consolidated qualification](developer-storage-r05-consolidated-qualification.md), [R04 coordination](developer-storage-r04-cross-workspace-coordination.md) and [retained-incomplete handling](developer-storage-p5-retained-incomplete.md).

### Implementation checkpoint

| Increment | Source scope | Qualification |
|---|---|---|
| A | `storage_terminal.py`, `storage_views.py`, development dependency and fixtures | Pending |
| B | `storage_console.py`, manager, maintenance, status and managed producer callbacks | Pending |
| C | Policy, disposition status, `storage_report.py`, Taskfile, CI, tests and map inputs | Pending |

The draft PR records the exact published commit and tree for each increment. The work is reversible at the source level. Revert the feature commits in reverse order under normal review if needed. Do not roll back ledger data, trust material, timers, reservations or producer evidence for a presentation rollback.

### Independent Codex qualification and finalization

**UNVALIDATED / NOT RUN.** Pin the PR head and tree recorded in the draft ledger. Reconcile any newer commits before collecting evidence. Use a clean, private Dev-PC checkout. Do not reuse historical reservations, update protected bundles or activate schedules.

1. Inspect the effective diff and new module imports. Confirm the development-only Rich range in `requirements-dev.txt` against the existing CI constraints. No separate Python development lock was identified in this requirements-based installation path. Refresh a derived lock only if the current branch now requires one. Leave production dependencies and npm locks alone.
2. In the approved isolated development environment, use the existing dependency workflow, then run the focused checks first.

```bash
git rev-parse HEAD 'HEAD^{tree}'
git diff --check origin/main...HEAD
.venv/bin/python -m pip install -c requirements-ci-openapi-constraints.txt -r requirements-dev.txt
task lite:dev:storage:terminal:regression
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q -ra tests/dev/test_dev_storage_p5_orchestration.py tests/dev/test_dev_storage_p5_scheduler.py tests/dev/test_dev_storage_p3_inventory.py tests/dev/test_dev_storage_p4_browser.py
```

3. Compare original and proposed JSON stdout bytes, stderr and exit codes on identical synthetic success, refusal, busy and interruption fixtures. Compare direct invocation and Go Task forwarding. Exercise missing Rich, CI, redirected stdin/stdout, ASCII, NO_COLOR, dumb terminals, dark/light palettes and narrow/normal/wide PTYs. Exercise numeric and arrow selection, escape, Ctrl-C restoration, empty pages, cursor backtracking, malformed input and rendering faults. Prove that dispatch happens once and settlement still runs. Use mocked producer boundaries. Do not run a real producer for display qualification.
4. Exercise only safe local reads on the Dev-PC. Keep the console on read-only routes. Measure median and p95 wall time, CPU and peak RSS over repeated identical cached status and disposable preview fixtures on base and candidate. Record sample count, cold import and warm runs separately, output size, redraw/event count and any changes in timeout or ledger behavior. Keep the original observation budgets. Investigate any regression before accepting the change.

```bash
task lite:dev:storage
task lite:dev:storage:maintenance:status -- --format json
task lite:dev:storage:maintenance:status -- --format text
task lite:dev:storage:maintenance:preview -- --interactive
task lite:dev:storage:inventory -- --interactive
task lite:dev:storage:history -- --interactive
task lite:dev:storage:p5:r02:status
task lite:dev:storage:p5:r03:status
task lite:dev:storage:p5:r04:status
task lite:dev:storage:maintenance:schedule:status
```

5. Run the existing synthetic regression lanes and documentation gates in order. Check each lane's prerequisites and record external or separately authorized cases as deferred. Review generated Task references, knowledge views and Codebase Map changes. Keep new files Git-visible before generation. Do not edit generated pages by hand.

```bash
task lite:dev:storage:regression
task lite:dev:storage:p2:regression
task lite:dev:storage:p3:regression
task lite:dev:storage:p4:regression
task lite:dev:storage:p5:regression
task lite:dev:storage:p5:r05
task lite:docs:generate
task lite:docs:check
task lite:check
```

6. Preserve the actual passed, failed, skipped, errored and deferred counts, durations, command exits, environment and source IDs. Record unavailable counts as unknown. After any authorized fixes or generated updates, repeat affected gates and require GitHub CI for the exact final commit. Report the run URL and required jobs. Owner review and merge remain separate decisions. No operational changes follow from a passing presentation suite.

## Why this exists

The P0/P0.5 investigation found two accumulation paths:

1. The release dry-run used a filesystem-wide archive of `.` and excluded
   only one release subdirectory. Local development state could therefore
   enter the source archive, and the optional SBOM scanned the same broad
   filesystem scope.
2. MkDocs and documentation Playwright runs shared a long-lived temporary
   namespace. Each run could leave generated site data, browser temporary
   files, and MkDocs transforms behind without a producer-owned completion
   record.

The historical P0/P0.5 reports and receipts remain the baseline evidence. They
record the validated NAS migration and local source removal, approximately
60.617 GB of Linux filesystem allocation recovered, and operator-reported
Windows VHDX reclamation. Those two storage measurements are not added
together. NAS server-side ACL verification remains outstanding, and the
Windows result is not byte-exact. P1A does not repeat or extend that cleanup.

## Release source-input contract

`scripts/dev/lite/release_source_package.py` is the canonical P1A packaging
helper.

- Selection begins with `git ls-files --cached`; arbitrary untracked files are
  never included.
- Selected bytes come from the current working tree, so modified tracked
  files remain visible to a supported dirty dry-run. The provenance record
  records the `HEAD` commit/tree identity and whether the worktree was clean,
  tracked-dirty, untracked-only, or both.
- Deleted tracked files are omitted as part of the current worktree view, but
  required source members fail closed if absent.
- `.git`, `.pocketlab-dev`, virtual environments, dependency directories,
  generated site/build/report namespaces, qualification/runtime scratch, and
  known private credential/configuration names are explicitly forbidden by
  path. This is path policy, not a broad extension filter; tracked schemas,
  fixtures, canonical evidence, and documentation remain eligible.
- Symlinks, Git submodules, special files, nested mounts, parent-link escapes,
  absolute paths, traversal paths, and hard/symbolic links in output archives
  are rejected. The source archive contract emits regular files and
  directories only.
- The source archive and its compact provenance are validated before atomic
  publication. Partial files are private to the current invocation and are
  removed only by that invocation. Existing release directories are not
  deleted or replaced.

The dry-run keeps the existing artifact names and boundaries:

- `pocketlab-source-<version>.tar.gz` plus
  `pocketlab-source-provenance.json` are the source set;
- runtime, bootstrap, and optional IaC archives are selected from their
  explicit tracked roots;
- PWA archives and `dist.zip` remain separate PWA artifacts;
- `checksums.txt`, optional signing, release identity, and existing bootstrap
  and runtime naming remain unchanged;
- the optional SBOM is scoped to the validated source archive rather than
  `dir:.`.

The protected coordinated source ZIP in the release workflow continues to use
its registered Git profile. The same validator now checks its ZIP members,
approved profile roots, traversal safety, duplicate paths, forbidden local
state, and special-file metadata before attestation.

### Clean and dirty semantics

`clean` packages the tracked worktree corresponding to the recorded `HEAD`.
`dirty-tracked` packages current tracked bytes and records the `HEAD` as the
identity anchor; the archive is not represented as an immutable release.
`untracked-only` records that local untracked state existed but excludes it.
`dirty-tracked-and-untracked` does both. A user must commit and qualify the
resulting immutable source identity before publishing a release.

## Documentation scratch ownership

`npm run test:docs` now enters
`scripts/dev/lite/run-docs-tests.py`. The wrapper uses the existing
`dev-scratch.sh` contract and allocates a unique collision-checked
`playwright/docs-<short-token>/` root for each invocation. The full UUID run
identity remains in the manifest and persistent evidence paths; the shorter
scratch token keeps Chromium Unix socket paths within platform limits. The configured root
precedence is:

1. `POCKETLAB_DEV_TMPDIR`;
2. `TMPDIR`;
3. `TMP`;
4. `TEMP`;
5. the repository development scratch default.

The Android/Termux scratch contract is unchanged. P1A does not move active
work to NAS or make NAS availability a prerequisite.

Each run has a persistent, atomically written manifest under the local
validation evidence area. It contains only bounded metadata:

- schema and producer identity;
- run and creation/completion timestamps;
- repository/`HEAD` identity;
- exact owned scratch path and run identity;
- owner and owned subprocess PID/start identities;
- active lease state (empty for the current producer, retained as a future
  lifecycle boundary);
- disposable versus preserved artifact classes;
- server ownership and cleanup result.

It never records raw environment variables, credentials, request bodies, or
unbounded command output. MkDocs diagnostics are files in the persistent run
evidence path; the cleanup receipt is a small sanitized persistent record.

`playwright.docs.config.ts` preserves the existing desktop/mobile projects,
base URL, browser resolution, trace/screenshot/video retention, and
`reuseExistingServer: !process.env.CI` behavior. Managed runs publish HTML,
JUnit, screenshots and traces below the unique persistent evidence path
`docs-scratch/runs/<run-id>/reports/`; this removes the shared report-writer
race while keeping the validation evidence tree available to CI artifact
consumers. The web-server command is now `docs_mkdocs_server.py`, which:

- records the MkDocs process identity when the server is actually started;
- gives that invocation an isolated temporary MkDocs configuration whose
  generated site directory is inside the run root;
- keeps the existing server reusable when Playwright elects to reuse it;
- never claims or stops an externally supplied server; and
- preserves bounded MkDocs diagnostics under the same persistent run path.

The supported `npm run test:docs`, `task lite:test:docs`, and CI entry points
use the managed wrapper. A direct `npx playwright test --config
playwright.docs.config.ts` invocation is intentionally unmanaged: it receives
its own unique scratch/report/diagnostic namespace, does not finalize or
delete it, and must be treated as operator-owned evidence. It never stops an
existing documentation server. `POCKETLAB_SKIP_DOCS_WEB_SERVER=1` likewise
marks the server as external and only the current run's browser evidence is
owned by the wrapper.

The temporary MkDocs configuration uses guarded, line-structured replacements
for the four current configuration boundaries (`docs_dir`, `site_dir`,
`custom_dir`, and the release-inventory hook). Each boundary must occur once;
configuration drift fails closed rather than silently producing a site with
the wrong source or output directory.

Successful cleanup requires all of the following immediately before removal:

- current repository identity and source `HEAD` still match the manifest;
- the exact run directory is inside the configured `playwright` namespace;
- the run root is real, non-symlinked, same-device, and contains no nested
  mount or special-file escape;
- no tracked source path is inside it;
- every owned process is stopped and its PID/start identity remains
  revalidated; and
- no unresolved active lease remains; and
- the cleanup is for that exact manifest, not a shared namespace or age-based
  directory match.

If the test fails, MkDocs/browser startup fails, configuration fails, or the
run is interrupted, the original non-zero or signal-derived test status is
preserved and persistent diagnostics remain. An active or unresolvable owned process,
missing/corrupt manifest, PID mismatch, path traversal, symlink escape,
permission error, or interrupted cleanup retains the run for later lifecycle
review. Repeated finalization is idempotent for a terminal manifest. P1A does
not implement abandoned-root age garbage collection.

After the Playwright launcher exits, the managed wrapper makes one bounded
graceful `SIGTERM` attempt against each still-running, start-identity-verified
producer-owned process group. External or reused servers are never signalled;
PID reuse or any unresolved process identity protects the run root instead.

The existing mocked Playwright runner, its raw-HAR sanitization, Playwright
MCP output, transform caches, qualification roots, coordinated-runtime roots,
promoted evidence, and unknown scratch remain outside this producer's cleanup
scope.

Lifecycle manifests and receipts are bounded (64 KiB and 16 KiB respectively)
and contain no raw environment, credentials, request bodies or command output.
They are retained as producer evidence; long-term receipt retention and
abandoned-run retirement remain P2/P3 policy work.

## Regression entry points

The bounded synthetic suite is wired through:

```bash
task lite:dev:storage:regression
```

It covers the release selector and archive validator in
`tests/dev/test_release_source_package.py`, and documentation ownership,
concurrency, process identity, failure preservation, server reuse, traversal,
symlink/mount/permission protection, idempotence, receipts, overrides, and
NAS-independent operation in `tests/dev/test_docs_scratch_lifecycle.py`.

CI runs the same task in the existing Lite quality workflow. No full
repository archive, production MkDocs generation, release dry-run, or full
Playwright suite is required by these regressions.

## Rollback

To roll back P1A before merge, revert the P1A commits or restore the previous
release-dry-run and `test:docs` command contracts on a review branch. Do not
delete old release directories or shared Playwright roots as part of rollback.
Existing P1A manifests and retained failure roots are evidence; remove one
only after its exact producer ownership is re-established under a separately
authorized lifecycle policy.

## Historical P1A qualification handover

The following table preserves the original implementation-session dispositions. Later independent local and exact-head CI qualification superseded the original pending status within its actual scope (see the header); it does not establish every optional physical, runtime, NAS or release lane. The P2 qualification plan is below.

| Stage | Purpose and command | Expected result and storage/evidence boundary |
|---|---|---|
| A. Lightweight static checks | `python3 -m py_compile scripts/dev/lite/release_source_package.py scripts/dev/lite/docs_scratch_lifecycle.py scripts/dev/lite/docs_mkdocs_server.py scripts/dev/lite/run-docs-tests.py`<br>`bash -n scripts/dev/release-dry-run.sh scripts/dev/lite/dev-scratch.sh`<br>`git diff --check` | **UNVALIDATED**. Syntax and whitespace checks only; no release or site artifacts. Stop on any non-zero result and retain command output. |
| B. Synthetic release package | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_release_source_package.py` | **UNVALIDATED**. Synthetic tar/ZIP files are created below pytest temp space and removed by pytest. Retain the test report; stop on any failure. |
| C. Synthetic docs lifecycle | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_docs_scratch_lifecycle.py` | **UNVALIDATED**. Small isolated run roots only; failure roots are intentionally retained inside the test fixture and discarded with that fixture. Retain receipts for failed cases if the test harness exposes them. |
| D. Existing focused contracts | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_scratch_policy.py tests/docs/test_enterprise_completion.py tests/docs/test_release_inventory_experience.py tests/backend/test_lite_development_documentation_platform.py` | **UNVALIDATED**. Static/source contract coverage; no full docs generation. Stop before broader gates if scratch or release contracts fail. |
| E. Controlled docs browser smoke | After checking available host storage: `task lite:test:docs` | **UNVALIDATED**. One per-run docs scratch root is disposable on success; reports, traces, screenshots, JUnit and failure roots are retained according to outcome. Stop on low capacity, startup failure, or unexpected external-server ownership. |
| F. Isolated packaging qualification | Run the synthetic release test again on the intended host, then invoke `release_source_package.py create` only against a newly created small Git fixture with an explicit output directory; do not run `task lite:release:dry-run`. | **UNVALIDATED**. The fixture archive must validate and the output directory must be removed after evidence capture. Stop if any path is outside the fixture or any partial artifact remains. |
| G. CI qualification | `gh pr checks <PR_NUMBER> --repo dexter-lab-ctrl/pocket-lab-lite --watch` | **UNVALIDATED**. CI owns its isolated runner artifacts. Retain the workflow URL and exact head SHA; do not interpret unrelated green jobs as P1A proof. |
| H. Later comprehensive qualification | Only with separate operator authorization: the repository's broader docs/release gates and any physical/runtime lanes. | **DEFERRED**. No full production docs build, release dry-run, security scan, Server Phone action, NAS write, or P2–P7 work is part of P1A implementation. |

## P2/P3 boundary and remaining limitations

P1A supplies producer identity, exact ownership, sanitized receipts, and
safe finalization primitives for future policy integration. It does not add a
general filesystem collector, retention timers, age-based abandoned-root
retirement, NAS archive provider, registry/database, frontend storage screen,
runtime API, NATS stream, PM2 service, or automatic historical-artifact
archival. Those belong to the separately scoped P2/P3 lifecycle work.

P0.5 NAS ACL verification, byte-exact Windows post-compaction accounting,
platform matrix qualification, and measured P1A storage savings remain
**UNVALIDATED** or **DEFERRED**. No P1A storage improvement is claimed.


## P2 — Declarative lifecycle policy

### Evidence and intent

P0/P0.5 established storage accumulation and migration boundaries. P1A added exact producer-owned cleanup and release source containment. P1B reconciled ownership, accounting, and infrastructure findings. The operator accepted the historical incident's evidence gap; that is not closure of the deferred NAS authorization or historical archive exposure findings. No historical archive content or private infrastructure observations are reproduced here.

P2.0 investigation `pocket-lab-lite-p2.0-20261205T102655Z-p2-0` at the merged P1A SHA independently established bounded positive Syft 1.50.0 and review ZIP results, but found two defects: **P2.0-SYFT-001 (medium)** and **P2.0-ZIP-001 (high)**. Both subphases failed their full contract despite their positive fixture results. P2.0C implements targeted corrections; only a later independent session can establish their qualification. P7 production readiness is not established.

### Corrected release contracts

```mermaid
flowchart TD
    A[Validated tracked-source archive and provenance] --> B[Exact archive SHA-256]
    B --> C[Syft file source into owned partial]
    C --> D{Execution, structure, coverage, identity}
    D -->|Accepted| E[No-clobber SBOM and association]
    D -->|Rejected| F[Explicit failed status; no qualified SBOM]
    B -->|Syft unavailable| G[Explicit skipped association]
    E --> H[Re-admit association and current checksums]
    G --> H
    I[Shared coordinated release profile] --> J[Publisher and CLI]
    I --> K[Signed runtime consumer]
    J --> L[Required member, boundary and declaration admission]
    K --> M[Existing trust and inventory decisions]
```

The helper `scripts/dev/lite/release_source_sbom.py` uses only `file:<archive>`, never broad directory scanning or extraction. It binds the source archive digest, commit/tree/dirty provenance, source profile, SPDX version, Syft creator version, SBOM digest and bounded coverage to a versioned association. Missing optional Syft produces a skipped record and no SBOM. An optional execution, parsing, SPDX, or coverage failure produces an explicit failed association, no qualified SBOM bytes, and permits the ordinary dry-run to continue; an explicitly required SBOM fails closed. Source/archive/provenance mutation, publication conflict, association-integrity, and checksum-admission failures remain fail-closed integrity errors. Output and association are individually atomically published, no-clobber, under an invocation lock. A pair without a valid association is not complete; the checksum step re-admits the association before selecting explicit current artifacts. No historical outputs are overwritten. A crashed run's claimed output directory requires owner review, not automatic deletion. The association is not a signature. Coverage is a bounded discovery policy, not full SPDX conformance or production completeness; P7 remains responsible for production evidence.

The dependency-free `lite_release_package_profile.py` supplies the authoritative required sets for legacy, review and install profiles and their size bounds. The coordinated CLI alias resolves to review. The install profile adds explicit dependency closure. CLI required-member additions cannot weaken the profile. ZIP validation checks containment, names, type, duplicates, CRC, admission bounds and install manifest before publication; the workflow additionally binds source filename, digest, source commit, tag and profile before attestation. Existing consumer signature/trust, migration and policy inventory and execution eligibility remain authoritative. Review is not install authorization. P7 still owns signed production end-to-end qualification.

### Producer authority and normalized facts (P2.1–P2.2)

```mermaid
flowchart LR
    A[Existing producer manifests and receipts] --> B[Bounded read-only adapters]
    C[Explicit sanitized facts] --> D[Strict facts contract]
    B --> D
    E[Versioned policy and producer registry] --> F[Pure advisory evaluator]
    D --> F
    G[Explicit reference and capacity observations] --> D
    F --> H[Protection, retention, tier, budget and reasons]
    H --> I[JSON or concise operator explanation]
    I -. no execution authority .-> J[P3 separate future authorization]
```

The source of truth is `contracts/dev-storage/producer-registry.json`. It records namespace ownership, supported producer schema versions, artifact classes, sensitivity and capability. Longest exact namespace wins; duplicate and ambiguous case rules fail closed. It recognizes managed docs, qualification controller, coordinated runtime, unmanaged browser tests, source packaging, production release, release evidence, security assurance, reusable tool caches, historical archives, and unknown producers. Recognition does not mean full metadata support.

| Producer | P2 observation scope |
|---|---|
| Managed documentation | v2 manifest and matching receipt; scratch, persistent run evidence, manifest and receipt separately |
| Qualification controller | v2 run manifest, phase, lease, cleanup, recovery and existence facts; PASS is not absence |
| Coordinated preflight | v1 report; aggregate where exact root cannot be established |
| Source packaging | Selected source provenance; historical/sensitive hold remains |
| Other registered producers | Explicit normalized facts or unknown/protected; further adapters and producer proof in P4 |

The evaluator never takes over producer cleanup. Observation selects at most 32 explicit repo-relative known metadata paths, checks local mount containment and no-follow file identity, limits metadata sizes, and reads only bounded JSON. It does not follow arbitrary manifest paths, recurse into directories, inspect databases, signal processes, enumerate NAS or discover the entire filesystem. Alternate scratch roots or unsupported schemas are protected/unknown. Actual reference completeness, process liveness, regeneration and allocation must be proven through appropriate observations; conservative adapters intentionally leave them unknown.

The facts schema separates producer identity, producer outcome, normalized and original lifecycle, existence, ownership, sensitivity, containment, measurement and references. An artifact ID is SHA-256 over canonical producer/run/path/type/source/schema/record-kind identity; path reuse is not identity reuse. Exact and aggregate records differ. Counts, apparent bytes and allocated bytes are independent typed fields. Unmeasured values are null with reason, never inferred from directory metadata. A confirmed absent root has zero additional reclaimable bytes; evidence still present is evaluated separately. Overlapping parent/child or shared allocation identities are not summed. Historical, partial and estimated measurements cannot masquerade as current complete allocation. No positive reclaimable-byte promise is emitted.

### Protection and references (P2.3)

Protection is deny-overrides, independent of age and pressure. All relevant reason codes are accumulated and sorted. Unknown producer/ownership, active or uncertain lease/process/group, unresolved shutdown or recovery, checkpoint, promoted evidence, release or consumer reference, pin, audit/investigation/exposure hold, incomplete references, sensitivity, unsupported/stale metadata, unqualified destination, unsafe filesystem, and aggregate records all prevent disposal candidacy. Unknown is not false. A pin review date never removes the pin. References include target identity, source identity, origin, observation time, confidence and review date; duplicate or dangling reference identities reject the input. No setting may disable mandatory protection or set execution authorization true.

Examples of reason families: `PRODUCER_UNKNOWN`, `OWNERSHIP_UNRESOLVED`, `ACTIVE_LEASE`, `PROCESS_IDENTITY_UNCERTAIN`, `RECOVERY_DEPENDENCY`, `CHECKPOINT_PRESENT`, `CONSUMER_REFERENCE_PRESENT`, `OPERATOR_PIN`, `HISTORICAL_EXPOSURE_HOLD`, `PATH_CONTAINMENT_UNCERTAIN`, `EVIDENCE_STALE`, `AGGREGATE_NOT_ACTIONABLE`, `ARTIFACT_ALREADY_ABSENT`, `RETENTION_REVIEW_DUE`. The evaluator source owns the complete current reason set. Decisions include missing evidence, evidence/reference IDs, operator approval requirement and explicit false execution authorization. A review candidate is not an apply plan.

### Retention and storage tiers (P2.4, current P5 review thresholds)

Review days are proposed defaults, not automatic expiration:

| Artifact class | Review rule |
|---|---|
| Successful managed scratch | Existing producer-owned cleanup, no new P2 retirement |
| Proven abandoned scratch | 1 day |
| Regenerable scratch | 2 days |
| Routine reports | 3 days |
| Failed diagnostics / reusable cache | 7 days each |
| Qualification environments | 14 days |
| Lifecycle metadata | 30 days |
| Interrupted, unmanaged, promoted, security, historical, recovery, unknown | Indefinite protection/owner review |

P5 changes review ages only, not expiry or execution authority. Authoritative lifecycle plans, journals, receipts, signing, qualification and activation records remain protected. Existing P3 plans bind the policy digest; do not reinterpret historical receipts under the new policy. Use explicit authoritative retention anchors and an explicit evaluation timestamp. Missing or future anchors and stale observations cannot imply eligibility. Local working storage is for regenerable artifacts, protected local for evidence/recovery, optional NAS for future reviewed archive, restricted archive for sensitive material, and independent backup for irreplaceable evidence. Restricted and NAS destinations remain disabled; observed capability is separate from authorization. NAS may be unconfigured, unavailable, unvalidated, authorization-blocked, available but disabled, or future qualified capability, but P2's effective authorization is always blocked. No fallback to ordinary local SSD is authorized.

### Budgets and pressure (P2.5)

All sizes are integer bytes; display below uses GiB (2^30 bytes).

| Dimension | Default or behavior |
|---|---|
| Managed working budget | 32 GiB, high 90%, low 70% |
| Protected working set / persistent evidence | Separate accounting, excluded from managed eviction |
| Routine / large operation reserve | 8 / 16 GiB minimum, max(reserve, estimated peak) |
| Linux guest reserve | 128 GiB |
| Physical host thresholds | Preferred 100, watch 75, warning 50, emergency 32 GiB |
| NAS budget/reserve | Unconfigured; no capacity or fallback assumption |
| Inodes | Independently assess reliable free percentage; default floor 5% |

Host free space >=100 GiB healthy; 75–<100 watch; 50–<75 warning; 32–<50 high; <32 critical. Guest capacity never substitutes for physical host capacity. Unknown/stale measurements yield incomplete headroom. Accounting reports measured subtotal and completeness separately. Pressure is an advisory signal only, not admission enforcement or retirement permission.

### Deterministic policy and CLI (P2.6)

`contracts/dev-storage/` contains versioned registry, policy, facts and decision contracts. `scripts/dev/lite/dev_storage_policy.py` uses strict JSON Schema admission and semantic validation. Pure evaluation consumes explicit UTC/timezone-aware time and sorted facts and references; stable canonical digests bind policy and evaluation identities. Unsupported versions/fields, invalid enum/type/threshold, duplicate identities and unsafe paths fail closed. Policy override via `--policy` is bounded to supported fields; it cannot enable execution or NAS activation. The report includes pressure context and structured decision dimensions. The same substantive inputs yield the same decision; no network, implicit current time, filesystem mutations or live services are required. No P3 apply, archive, restore or inventory command exists.

The following fixed-time evaluation was executed during the independent continuation qualification and remains a reproducible example:

```bash
task lite:dev:storage:policy:validate
POCKETLAB_STORAGE_FACTS=tests/dev/fixtures/p2-storage-facts.json \
POCKETLAB_STORAGE_AT=2026-12-05T10:00:00Z \
task lite:dev:storage:policy:evaluate
```

```bash
.venv/bin/python scripts/dev/lite/dev_storage_policy.py evaluate \
  --facts tests/dev/fixtures/p2-storage-facts.json \
  --at 2026-12-05T10:00:00Z --format text
# Explain one actual emitted artifact ID using the same facts and time:
# POCKETLAB_STORAGE_ARTIFACT_ID=<ID> plus the above environment
# task lite:dev:storage:policy:explain
```

For later selected real metadata, use `observe --manifest <exact-repo-relative-manifest> --at <explicit-time>` with one or more approved paths, never an unbounded inventory. The report is stdout only; if saving it, the operator must use a protected, invocation-owned evidence directory. Unknown means investigate rather than clean. A configuration or schema error exits nonzero without permissive defaults.

### P2-Q — Historical handover and independent continuation

The implementation handover below is retained as historical context. It correctly recorded that its tests and checks were not executed in that earlier session. The continuation qualification was performed later by one primary agent with bounded resource use, existing writable local scratch, no NAS/phone/production build, and no historical cleanup. Do not treat the historical P1A run as P2 evidence.

| Gate | Later command / evidence |
|---|---|
| Q0 identity | `git status --short --branch`; `git rev-parse HEAD`; inspect draft PR, main base and exact committed diff |
| Q1 static | `python3 -m py_compile scripts/dev/lite/dev_storage_policy.py scripts/dev/lite/dev_storage_adapters.py scripts/dev/lite/release_source_package.py scripts/dev/lite/release_source_sbom.py pocket-lab-final-structure/runtime/api_fastapi/services/lite_release_package_profile.py pocket-lab-final-structure/runtime/api_fastapi/services/lite_release_package.py`; `bash -n scripts/dev/release-dry-run.sh`; `git diff --check origin/main...HEAD`; `task lite:dev:storage:policy:validate`; parse changed YAML/JSON with approved local toolchain |
| Q2 policy | `task lite:dev:storage:policy:regression`; expect exact reason codes and authorization false, not a candidate-derived action |
| Q3 existing | `task lite:dev:storage:regression`; focused `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_scratch_policy.py tests/docs/test_enterprise_completion.py tests/docs/test_release_inventory_experience.py tests/backend/test_lite_development_documentation_platform.py`; include qualification-controller and existing coordinated consumer tests as appropriate |
| Q4A Syft | `task lite:dev:storage:release:syft`; then `POCKETLAB_P2_REAL_SYFT=<approved-existing-Syft-1.50.0-binary> task lite:dev:storage:release:syft:actual` after verifying tool provenance; no download in the task, no repository-wide scan |
| Q4B ZIP | `task lite:dev:storage:release:zip`; reproduce P2.0 exact-commit positive and twelve boundary-negative fixtures using small synthetic Git commits; confirm all required omissions and review/install admission, declaration/digest binding and consumer eligibility |
| Q5 observation | Run explicit selected `observe` examples against existing bounded manifests/receipts, capture sanitized results and compare producer evidence; no recursive inventory |
| Q6 deterministic accounting | Run fixture evaluation twice at identical time, compare canonical JSON, exercise physical/guest separation, stale and unmeasured values, overlap and holds |
| Q7 docs and CI | Inspect IA and generated codebase/documentation contracts; regenerate affected projections only in independently authorized qualification. Inspect actual focused CI runs; remediate confirmed failures without weakening gates |
| Q8 exact head | Commit justified corrections on the same branch, update existing draft PR, attach exact-head qualification evidence, recommend readiness separately. Do not merge under this handover |

The combined task is `task lite:dev:storage:p2:regression`. It is wired into existing Lite quality CI, distinct from real-tool and production release qualification. The new tests cover synthetic SBOM failures, association, exact member omission, ZIP unsafe members, policy decisions, references, measurements and read-only observation safety. The preexisting source contract assertion now points to the helper and its unchanged archive-scoped invocation rather than the unsafe inline redirect. No generated documentation or codebase-map projections have been fabricated; assess regeneration at Q7.

### Traceability, remaining limitations and rollback

| Requirement | Implementation or boundary |
|---|---|
| P2.0-SYFT-001 | Helper, dry-run publication and association; focused regressions; P7 deferred |
| P2.0-ZIP-001 | Shared profile and required sets, CLI, publisher workflow, consumer; bounded tests |
| P2.1–P2.2 | Registry, typed facts, stable identity and bounded adapters; unsupported coverage remains protected |
| P2.3–P2.4 | Reference observations and protection, retention and tiers |
| P2.5–P2.6 | Typed separate accounting, pressure, deterministic report-only evaluation |
| P2-Q | New fixture tests, Taskfile, existing CI integration and this handover |
| P1B-DOC-001 | Historical P1A status reconciliation above |
| P2-R01–P2-R10 | Prior reconciliation recommendation range retained for independent exact-ID reconciliation; substantive requirements addressed across the preceding sections, original numbered recommendation text not independently located |

P3 controlled archive/cleanup, P4 broader producer adapters/proof, P5 maintenance/enforcement, P6 conditional optimization and P7 production qualification remain outside P2. The NAS ACL and least-privilege findings and historical exposure questions remain operator-deferred; do not inspect archives or attempt remediation in P2. The runtime-tree changes are limited to the release profile/consumer contract; no UI, API storage endpoints, worker/supervisor, device, network or runtime service changes are required. No historical data migration, restart or NAS operation is needed. Revert the P2 commits on the feature branch or close its draft PR to roll back; keep historical artifacts, producer receipts and diagnostics intact. A failed or claimed dry-run directory is retained for owner review, not automatically cleared. Do not reset or clean a user's worktree.

**Disposition:** focused independent qualification is complete within the bounded Q0-Q6 scope; final Q7/Q8 evidence remains governed by the established generation, documentation-check, broad-gate, exact-head CI, and operator merge-decision records. No production release or merge is authorized.

## Independent P2 continuation qualification (2026-12-05)

This section records the bounded continuation execution separately from the
historical implementation handover above. The repository was synchronized on
`feat/dev-storage-p2-lifecycle-policy` at the initial implementation head
`d4164ad6e128b8541c1d53c35825887d13812eac`; `origin/main` was
`5da1bd2a63834cc72a81b881b06a9de5de7f04f1`. The local branch matched its
remote, the worktree had no unrelated changes, and PR #665 remained open,
draft, and unmerged.

The bounded resource baseline was 75,223,994,368 bytes free on the mounted
physical H: volume (70.06 GiB), 860,689,518,592 bytes free in the Linux WSL
filesystem, 64,847,352 free Linux inodes, and 6,814,093,312 bytes available
memory. Existing documentation and validation scratch was inspected only at
its known bounded paths; no complete `.pocketlab-dev` inventory was run.

### Focused gate results

| Gate | Result and evidence |
|---|---|
| Q0 | **PASS** — repository, PR, branch, eight-commit implementation baseline, current CI state, scope, and review gaps reconciled. |
| Q1 | **PASS** — required Python compilation, shell syntax, whitespace, policy validation, JSON Schema instances, and YAML parsing succeeded. |
| Q2 | **PASS** — `task lite:dev:storage:policy:regression`: 130 passed in 0.98s; execution authorization remained false. |
| Q3 | **PASS** — `task lite:dev:storage:regression`: 43 passed in 1.66s; additional P1A/docs/consumer compatibility set: 84 passed in 167.90s with one existing Starlette/httpx deprecation warning. |
| Q4A | **PASS within bounded scope** — synthetic Syft lane: 15 passed; approved Syft 1.50.0 actual lane: 2 passed, 38 deselected. The exact-commit fixture produced equal directory/archive coverage and 5 packages. Production SBOM generation and attestation remain P7. |
| Q4B | **PASS within bounded scope** — coordinated ZIP lane: 23 passed, 17 deselected; consumer suite: 17 passed with one existing deprecation warning. Exact-commit Git archive and the 13-case negative matrix were exercised; no live installation or production ZIP was performed. |
| Q5 | **PASS within stated scope** — 13 individually selected Dev-PC metadata rows were observed read-only. All decisions retained `execution_authorization=false`; protected and unknown evidence remained conservative. No cleanup, database access, signaling, NAS access, or Server Phone access occurred. |
| Q6 | **PASS** — fixed-time JSON, text, explanation, and repeated-equivalent evaluations preserved policy/artifact identities, reason ordering, result ordering, integer byte accounting, pressure separation, and protection precedence. |
| Q7 | **FINALIZATION GATE** — documentation/contracts and exact-head CI are qualified only by the final commands and evidence recorded in the continuation report. |
| Q8 | **FINAL RECONCILIATION** — merge recommendation remains separate from production qualification; no merge, release, or deployment is authorized. |

### Review finding and historical recommendation dispositions

| Finding | Disposition |
|---|---|
| P2-RV01 | **RESOLVED — VALIDATED** — optional Syft absence is skipped; optional execution, parsing, structure, and coverage failures are explicit failed associations that continue an ordinary dry-run without SBOM bytes; required SBOM failures remain closed. |
| P2-RV02 | **RESOLVED — VALIDATED** — publisher, CLI validator, and consumer use the registered profile; exact-commit ZIP fixtures cover required-member omissions, profile boundaries, metadata safety, CRC, case collisions, declarations, digests, and admission limits. |
| P2-RV03 | **RESOLVED — VALIDATED WITH P7 LIMITATION** — bounded publication, association, no-clobber, checksum re-admission, cleanup, stale-output, conflict, and concurrent-invocation behavior passed synthetic qualification; cryptographic production attestation remains outside scope. |
| P2-RV04 | **RESOLVED — SPECIFIC VERIFICATION LIMITATION** — selected actual documentation, qualification, and coordinated-runtime metadata was read conservatively; unsupported producers and full historical inventory remain protected for P4. |
| P2-RV05 | **RESOLVED — VALIDATED** — schemas, registry, adversarial facts/configuration, protection reasons, and side-effect absence preserve report-only behavior. |
| P2-RV06 | **RESOLVED — VALIDATED** — separate managed/protected/evidence accounting, integer reserve mathematics, pressure boundaries, guest/host separation, and unknown-measurement semantics passed. |
| P2-RV07 | **RESOLVED — VALIDATED** — the supplied P2-R01 through P2-R10 reconciliation is preserved below; operator deferrals and accepted historical evidence gaps are not represented as independent verification. |
| P2-RV08 | **RESOLVED — FINALIZATION EVIDENCE REQUIRED** — the source documentation was corrected before established generation; generated projections and strict repository gates are recorded separately after execution. |

| Historical item | Reconciled disposition |
|---|---|
| P2-R01 NAS Everyone ACL | **OPERATOR DEFERRED**; no remediation reopened. |
| P2-R02 NAS archive identity | **OPERATOR DEFERRED**; no remediation reopened. |
| P2-R03 possible historical archive exposure | **OPERATOR DEFERRED**; no archive inspection reopened. |
| P2-R04 Dev-PC incident attribution | **OPERATOR ACCEPTED — HISTORICAL EVIDENCE GAP**; not claimed conclusively ruled out. |
| P2-R05 removed scratch modeling | **P2 corrective modeling — VALIDATED** through typed absent/protected decisions. |
| P2-R06 count/byte semantics | **P2 typed measurement correction — VALIDATED**. |
| P2-R07 protected/unknown populations | **P2 protection — VALIDATED**; remaining producer instrumentation is P4. |
| P2-R08 budget/reserve refinement | **P2.5 — VALIDATED**. |
| P2-R09 stale P1A wording | **Documentation correction — VALIDATED** by this source update and final docs gates. |
| P2-R10 Syft and ZIP verification | **P2.0 executed; P2.0C — VALIDATED** within the bounded non-production scope above. |

The continuation evidence is report-only. It does not grant deletion,
archive, compression, transfer, restore, apply, admission, NAS, production,
or device authority. The final report retains exact commands, source identity,
limitations, and resource observations; this document does not convert the
historical P1A or P2.0 evidence into current production qualification.

## P2-QF — Redaction evidence boundary qualification (2026-12-05)

The final local P2 increment investigated two protected historical
`docs-scratch` Playwright trace assets that the original broad redaction scan
reported as `cookie`. Both files are regular files with the same SHA-256 as
the locked `playwright-core` 1.60.0 trace-viewer asset
`defaultSettingsView-D31xz8zv.js`; the match is a source expression shaped like
`cookie=x.value`, not an HTTP header or captured cookie value. This classifies
the specific match as verified third-party source code. It does **not** prove
that the entire historical trace is free of sensitive material, so the trace
roots remain protected and every other eligible text asset remains scanned.

The selected correction is a narrow provenance-aware rule in
`scripts/dev/lite/redaction_check.py`. It normalizes only that expression when
the complete file name, size, and digest match the locked dependency bytes.
There is no run-ID, directory-wide, filename-only, JavaScript-wide, or
`.pocketlab-dev` exclusion. A modified copy, misleading filename, unknown
provenance, adjacent credential, or any other secret-like match remains
fail-closed. Structured JSON/HAR header objects and browser-storage cookie
values are also scanned; only `[REDACTED]` is accepted as a redaction marker.
The same helper is used by the security-assurance publication path.

The current task continues to scan generated contracts, generated
documentation, fixtures, HAR/trace text and the retained validation tree in
one explicit gate. The verified classification is emitted as an informational
disposition rather than silently ignored. No historical artifact, manifest,
receipt, lease, process or producer lifecycle state is modified by this
qualification. P2-QF focused tests and the established redaction and
validation checks are the evidence for this correction; the final broad-gate
and exact-head CI dispositions remain recorded in the protected qualification
report.


## P3 — Original implementation snapshot (historical)

This section records the original six-commit implementation at `e47a1741e93c5d040ef82b6514d58669807dda4b`. It is preserved as historical implementation evidence, not the current P3-C capability reference. The continuation below supersedes its single-member, NAS-observation-only and recovery limitations.

**PARTIAL IMPLEMENTATION DELIVERED — independent execution, qualification and remaining implementation pending.** Source authored on the P3 feature branch; no tests, compilation, schema checks, lifecycle operations or documentation generators were executed during implementation. The mutation lane is confined to freshly generated private synthetic qualification fixtures. Existing producer observations remain non-executable. This is not production qualification or historical artifact authorization.

### Authority and scope

P1A producers continue to own their lifecycle and cleanup. P2 is declarative policy, including mandatory protection, retention review, resource accounting and `execution_authorization=false`. P3 introduces a separate explicit operator approval and admission layer. P2 candidacy alone cannot authorize execution. Neither storage pressure nor age grants permission. P3 is Dev-PC tooling only; it adds no production API, frontend, broker, service, runtime or device dependency.

```mermaid
flowchart TD
    A[Registered producer metadata] --> B[Bounded inventory]
    B --> C[P2 advisory evaluation]
    C --> D[Exact immutable plan]
    D --> E{Independent producer authority}
    E -->|Incomplete| F[Blocked explanation]
    E -->|Synthetic fixture authority| G[Exact local approval]
    G --> H[Locked revalidation]
    H --> I[Journal before effects]
    I --> J[Archive / quarantine / retirement / restore]
    J --> K[Immutable receipt or recovery required]
```

The historical Dev-PC incident remains OPERATOR ACCEPTED — HISTORICAL EVIDENCE GAP. Deferred NAS server-side ACL/confidentiality/account and historical exposure investigations remain deferred, not disproven. No historical artifact is authorized for processing.

### Inventory and planning

`dev_storage_inventory.py` reuses P2 adapters for documentation manifests and receipts, qualification controller metadata, coordinated preflight reports, and source package provenance. Select exact metadata paths or the registered docs, qualification, coordinated or releases namespace. Default inventory is a bounded namespace summary, not a complete disk census. Maximum 32 selected metadata paths and 256 direct children per namespace. Unknown records are not turned into exact targets. Aggregate and absent records retain P2 meanings. Optional stat-only measurement of present exact documentation records uses a 1024-entry, depth-16, cooperative two-second budget; a blocking filesystem syscall is not forcibly interrupted. No raw media, database, JetStream or NAS content traversal. Symlinks, special files and mount boundaries prevent complete measurement. Overlap and shared hard-link allocation prevent complete/disjoint accounting. No physical savings are guaranteed.

`dev_storage_planning.py` creates a single-artifact canonical SHA-256 plan with a 30-minute expiry, observation and policy/registry/decision identities, source and destination fingerprints where available, action, estimates and reasons. The plan ID binds all substantive fields. Retain/review/reconcile are informational; archive/quarantine/retire/restore of historical producer artifacts remain blocked. A plan is not authorization. Multi-target batches are not implemented.

### Approval and execution

`dev_storage_execution.py` uses a fresh private synthetic workspace initialized exclusively by the qualification harness API. It does not import existing artifacts. Its producer writes a deterministic known payload, not arbitrary input bytes. This deliberately avoids claiming missing producer authority for documentation scratch, qualification environments, preflight reports, releases or historical artifacts. Those require P4 instrumentation and reference completeness. The actual Git repository root is not a qualification workspace.

`dev_storage_receipts.py` stores restrictive local approval envelopes using a private local authentication key and exact plan digest, approval ID, expiry, action and intent. The operator invokes approve with `authorize:ACTION:PLAN_ID` and apply with the exact plan and approval ID. A generic confirmation flag is insufficient. Local same-UID trust is not cryptographic nonrepudiation; a hostile account with access to the key and workspace is outside this model.

The private domain lock is acquired with a bounded one-second wait. Destination locks are acquired for publication. No stale timestamp-based lock deletion. Source identity, expected content, current producer evidence, policy and registry digests, P2 eligibility, expiry, path and destination identity are re-observed. Private fixture authority is not a replacement for a real producer's lock/lease protocol. Failure prevents admission; the operation journal precedes side effects.

`dev_storage_fs.py` uses no-follow fd-relative opens, mount identity checks, private ownership, bounded reads, Git-index protection, and Linux no-clobber rename semantics. Unsupported platforms/filesystems fail closed. The implementation targets Linux/WSL and does not assert ARM64 or WSL2 behavioral qualification until independently exercised.

### Archive, optional NAS boundary, quarantine and retirement

`dev_storage_archive.py` accepts an explicitly configured private external local root via `POCKETLAB_DEV_ARCHIVE_ROOT` or `--archive-root`. It rejects overlapping workspace and destination roots, binds mount/device/inode identity, checks immediate local capacity and inode floor, and does not add guest and physical free capacity. Physical-host capacity remains independently unqualified.

The current executor is intentionally limited to one generated regular file, `payload.txt`. It streams a bounded gzip USTAR archive (64 MiB content cap) to an invocation-owned partial bundle, associates a manifest with plan/run/source/member/archive digests, verifies strict expected membership and content, flushes and publishes via no-clobber rename, then verifies published bytes. The original is retained. General directory/multi-member archival and already-compressed real artifact handling remain missing. An archive whose original is subsequently removed is not automatically an independent backup.

The NAS observation boundary accepts explicit destination configuration and expected mount identity, checks actual CIFS/SMB filesystem identity, capacity and read-only status, and rejects an absent or incorrect mount without local fallback. It does not create or inspect historical NAS archives. NAS write execution/activation is not implemented. P2 NAS authorization stays blocked and its tier remains disabled; later activation requires separate operator authorization, server-side destination prerequisites, and qualification of publication/durability semantics.

Quarantine uses exact same-filesystem no-clobber rename of the generated payload; no reclaimable physical bytes are claimed. Retirement requires the separate exact plan, approval, prior verified archive and quarantine lineage. It unlinks only the admitted synthetic file, never recursively removes a tree. Neither quarantine nor archive automatically retires the source. A partially irreversible retirement may not be reversible.

### Restore, recovery and evidence

Restore admits a separate plan referencing a completed archive or quarantine operation; the exact expected bytes are verified and restored into private staging before no-clobber publication to the isolated restores namespace. No live producer directory is overwritten or started. The strict synthetic archive contract rejects unexpected members, traversal, duplicate members, links and size/checksum mismatches.

The journal preserves durable intent and intermediate state. Final receipts are immutable and bounded. A replay of a completed operation returns its receipt; unresolved evidence prevents repeat mutation. Read-only reconciliation describes source, quarantine, restore and partial/archive observations without automatically removing unknown evidence. Recovery mutation is not implemented; an unresolved operation requires owner review and a separately designed and authorized recovery action. No recovery daemon exists.

Operation metadata resides in a private `.pocketlab-dev/storage-p3` domain under the synthetic workspace. The protected lifecycle-evidence producer classification must not authorize future purges. Records are bounded to 256 KiB, operation enumeration to 1024 IDs and history to 1–100 rows, sorted by operation ID with cursor and outcome filter. This is not chronological indexing. Receipts use sanitized stable reason codes, not raw exception contents, environment values, credentials or payloads. Estimated savings are not actual reclaimed bytes. No automatic retention purge. P2-QF redaction behavior remains unchanged.

### CLI and tasks

Future usage only; do not execute a historical mutation. From the repository:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace docs --format json
.venv/bin/python scripts/dev/lite/dev_storage_manager.py explain --manifest "$MANIFEST" --artifact-id "$ARTIFACT_ID"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py plan --manifest "$MANIFEST" --artifact-id "$ARTIFACT_ID" --action review
.venv/bin/python scripts/dev/lite/dev_storage_manager.py history
```

For independently provisioned private synthetic qualification fixtures only:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" --format json
.venv/bin/python scripts/dev/lite/dev_storage_manager.py plan --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" --artifact-id "$ARTIFACT_ID" --action archive --archive-root "$ARCHIVE_ROOT" --format json > "$PLAN_FILE"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py apply --preview --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py approve --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --intent "authorize:archive:$PLAN_DIGEST" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py apply --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --approval "$APPROVAL_ID" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py reconcile --qualification-root "$FIXTURE_ROOT" --operation-id "$OPERATION_ID" --archive-root "$ARCHIVE_ROOT"
```

Use the returned identities rather than inventing values. Fixture initialization is an internal test-harness API, not a public provisioning or import command. Retirement selects `--location quarantine` in inventory and uses an exact prior archive reference; restore uses an exact archive or quarantine reference. Approval is a manager-issued ID, not caller-authored approval JSON. Read-only plans can use an explicit `--at`; approval and apply use the current clock. The `provider` command exposes destination observation only. No convenience command bypasses admission.

Tasks: `lite:dev:storage:inventory`, `lite:dev:storage:explain`, `lite:dev:storage:plan`, `lite:dev:storage:history`. Explain and plan use `POCKETLAB_STORAGE_MANIFEST`, `POCKETLAB_STORAGE_ARTIFACT_ID` and for plan `POCKETLAB_STORAGE_ACTION`. Qualification tasks: `lite:dev:storage:p3:validate`, `lite:dev:storage:p3:inventory`, `lite:dev:storage:p3:admission`, `lite:dev:storage:p3:archive`, `lite:dev:storage:p3:regression`. Existing P1A/P2 tasks and gates are preserved. Lite quality adds the bounded synthetic regression task; no production operations are wired to normal runtime.

### Implementation traceability and remaining gaps

All rows below are source-authored, not executed or qualified. P3.0–P3.8 source is present, but complete general-purpose scope has not been delivered.

| ID | Canonical source / reused contracts | Boundary and authored regression | Gate / limitation |
|---|---|---|---|
| P3.0 | contracts/dev-storage/p3-*.schema.json; P2 facts/decision/policy and registry | Strict versioned records, separate authorization; inventory schema tests | Q1; independent schema/adversarial admission qualification pending |
| P3.1 | dev_storage_inventory.py, dev_storage_fs.py; P2 adapters | Bounded enumeration/measurement, unknown, overlap and links; test_dev_storage_p3_inventory.py | Q2/Q8; existing producer facts incomplete |
| P3.2 | dev_storage_planning.py; P2 evaluator | Determinism, exact selection, expiry, policy binding; inventory and execution tests | Q3; single artifact only |
| P3.3 | dev_storage_execution.py, dev_storage_receipts.py, dev_storage_fs.py | Private approvals, locking, fresh admission, source/destination revalidation; execution tests | Q3; synthetic authority only, real producer process/lease integration P4 |
| P3.4 | dev_storage_archive.py; P2 capacity/protection | Local streaming verified no-clobber bundle; archive tests, mocked NAS observations | Q4; single file; NAS writes not implemented |
| P3.5 | dev_storage_execution.py | Exact quarantine and separately approved retirement of generated payload; execution tests | Q5; no historical, directory or general producer retirement |
| P3.6 | dev_storage_archive.py, dev_storage_execution.py | Private restore, interruption, reconciliation/idempotency; archive/ execution tests | Q6; recovery mutation missing |
| P3.7 | dev_storage_receipts.py; protected lifecycle-evidence registry entry | Private journal, bounded history and immutable receipts; execution/archive tests | Q6/Q7; independent durability and redaction verification pending |
| P3.8 | dev_storage_manager.py, Taskfile.yml, lite-quality.yml | Explicit CLI, synthetic qualification tasks, no automatic operations | Q1/Q9/Q10; qualification-only mutation |
| P3-Q | tests/dev/p3_storage_fixture.py, three test_dev_storage_p3_* files, this guide | Authored isolated fixtures, no executed counts | Q0–Q10; expanded adversarial matrix and actual platform qualification remain |

Module paths in this table are under `scripts/dev/lite/` unless otherwise specified. Tests are under `tests/dev/`. The policy defaults (budgets, watermarks, reserves, pressure thresholds, retention-review ages and disabled NAS tier) are not altered. Registry additions identify the new private lifecycle evidence and isolated fixture producer. Existing producer registry entries are preserved.

### Independent Codex qualification handover

Do not start broad qualification before resolving the remaining implementation scope. Use the feature branch and exact head; inspect source and compare against the P3 requirements. The following is a future sequence, not execution evidence.

| Gate | Future activity / command | Acceptance |
|---|---|---|
| P3-Q0 | git fetch; git status --short --branch; git rev-parse HEAD; review changed files, toolchain and capacity | Exact branch/head; clean scope; record gaps, physical and guest capacity separately |
| P3-Q1 | task lite:dev:storage:p3:validate; git diff --check; inspect YAML and JSON Schema contracts using repository validation tooling | Static and contract admission pass; no generated projection fabrication |
| P3-Q2 | task lite:dev:storage:p3:inventory; task lite:dev:storage:policy:regression; task lite:dev:storage:p2:regression | Read-only fixtures; P2 authorization false, protections and measurements unchanged |
| P3-Q3 | task lite:dev:storage:p3:admission | Exact digest/approval, expiry, locks, revalidation and rejection evidence |
| P3-Q4 | task lite:dev:storage:p3:archive | Synthetic local archive and mocked NAS admission; source retained, verified publication; no NAS activation |
| P3-Q5 | task lite:dev:storage:p3:admission | Synthetic quarantine, separate retirement approval, blocked unsafe inputs, no real historical cleanup |
| P3-Q6 | task lite:dev:storage:p3:archive; task lite:dev:storage:p3:regression | Verified restore, interruption, receipts, idempotency; no unresolved uncertainty mislabeled success |
| P3-Q7 | task lite:dev:storage:regression; task lite:test:redaction; task lite:validation:check | P1A/P2 and release/redaction contracts preserved; no runtime/device/NAS effects |
| P3-Q8 | Explicit read-only inventory/explain of selected actual metadata | Protected/unknown remain blocked; no actual historical mutation |
| P3-Q9 | task lite:docs:generate; task lite:docs:check; task lite:check | Run in this order only after focused qualification/corrections; preserve all gates and size budgets |
| P3-Q10 | Commit corrected sources and generated outputs; push; inspect exact-head GitHub CI | Record actual evidence, update draft PR, recommend readiness; no merge/release without separate approval |

Focused reproduction: rerun only the failed synthetic test using the relevant file and pytest `-k` filter. Retain sanitized failure evidence; do not repeatedly run broad gates. Add missing failure injection, actual platform checks and multi-member/provider coverage as necessary. Use repository writable scratch conventions rather than assuming /tmp; constrain fixtures and monitor storage reserves. No live NAS/Server Phone/historical mutation. A failing automated workflow is not a reason to weaken a gate.

### Canonical inputs and regeneration

The guide, MkDocs navigation, enterprise ownership and validation-coverage generator inputs, P3 schemas, registry, source/tests/Taskfile/CI are canonical changes. The subsequent qualification session must regenerate the Codebase Map and delta, repository inventory, generated developer documentation and task references, contract projections, IA, ownership, validation coverage and relevant knowledge artifacts using the established generation pipeline. Examples: `contracts/generated/knowledge/repository-codebase-map.json`, `contracts/generated/knowledge/repository-codebase-delta.json`, `docs/generated/assets/knowledge/repository-codebase-map.json`, `docs/generated/development/knowledge/codebase-map.md`, `docs/generated/development/task-reference.md` and `contracts/generated/documentation-enterprise/validation-coverage.json`. No generated output is hand-fabricated or regenerated in this implementation session.

### Rollback and roadmap

Source rollback is a reviewed revert of P3 commits on the feature branch; do not delete historical evidence or private operation metadata. There is no runtime restart or migration. Future authorized irreversible unlink is not guaranteed reversible. Preserve archives, journals and partials for owner review.

| Phase | Disposition |
|---|---|
| P1A/P2 | Historical qualified baseline; not P3 evidence |
| P3 | Partial implementation authored; synthetic mutation lane only; independent qualification and remaining implementation pending |
| P4 | Deferred producer-authority/reference integration |
| P5 | Deferred scheduling/admission automation |
| P6 | Deferred conditional storage optimization |
| P7 | Deferred production qualification |

No immediate production release appears necessary from the developer-only source scope; this is an unvalidated source-based assessment. Codex must independently confirm release impact. No merge, release, NAS activation, actual historical operation or production readiness claim is authorized.


## P3-C — General-purpose lifecycle execution

**General functional paths implemented; focused independent qualification executed.** The continuation on PR #666 replaces the original single-payload restriction with a bounded exact-artifact engine. The authorized mutation producer remains the isolated synthetic qualification authority only. Focused static, schema, synthetic lifecycle, recovery, provider, compatibility and bounded read-only Dev-PC observations have now been executed; documentation generation, the final repository gate and exact-head CI remain separate finalization evidence.

The Windows physical-volume/VHDX mapping and measurement adapter is implemented for the applicable WSL2 path and fails closed when mapping, freshness or structured interop validation is unavailable. WSL guest capacity remains distinct from physical host capacity. Other unproven producer, filesystem, infrastructure and conflicting evidence states remain blocked. This is not an authorization to process historical data.

### Authority, policy and scope

P1A retains producer-owned cleanup. P2 remains the sole declarative policy; `execution_authorization=false` is unchanged. P3 has an independent exact-plan approval and execution admission layer. `ExecutionAuthority` separates producer facts, source ownership, capabilities, coordination and revalidation from the general lifecycle mechanics. Only the fixed code-registered `QualificationAuthority` is admitted for mutation; arbitrary caller facts, classes, paths and historical producer manifests cannot establish execution authority. Its independently owned workspace and deterministic generated file, directory or compressed payload are not transferable to an ordinary Git workspace by copying metadata. Real producer integration, process/lease/reference authority and producer-specific destination mapping remain P4.

```mermaid
flowchart TD
    P1[P1A producer authority] --> A[ExecutionAuthority contract]
    S[Synthetic qualification authority] --> A
    R[Future real producer authorities P4] -.-> A
    P2[P2 advisory policy] --> I[Inventory and explanation]
    I --> P[Immutable single artifact plan]
    P --> O[Explicit approval]
    A --> L[Locked revalidation]
    O --> L
    L --> E[General lifecycle engine]
    E --> F[Local or separately gated NAS provider]
    E --> J[Durable journal and receipt]
    J --> C[Read-only reconciliation]
    C --> P
```

One plan binds one independently owned artifact, which may contain many members. Multi-artifact batch transactions, global retirement, automated scheduling and cross-artifact rollback are excluded. The normal UI, FastAPI, Caddy, NATS, worker/agent/supervisor and runtime release architecture is unchanged.

The P2 mapping uses existing advisory enums: a verified disposable candidate with `potential_disposal_review` may be considered for archive, quarantine or retirement; verified retain/review may be considered for archive, not retirement. Restore requires verified archive/quarantine lineage plus current mandatory protection admission; recovery requires exact unresolved lineage and an independently approved recovery plan. Unknown, protected, incomplete, conflicting, and unsupported producer states never authorize mutation.

### Exact artifact inventory, plans and formats

The real producer inventory remains bounded to registered namespaces and exact metadata selection (32 metadata paths, 256 direct entries per namespace; optional stat-only measurement up to 1024 entries, depth 16 and cooperative two-second budget). For an admitted execution artifact the engine observes every member by descriptor, with content digest, type, size and identity snapshot. The v2 plan binds deterministic member inventory and digest, source root identity, policy/registry/decision digests, destination, sensitivity, format, resource assumptions and recovery detail as applicable. The existing 30-minute expiry, canonical SHA-256 plan identity and private HMAC approval provenance remain.

| Bound | Default |
|---|---:|
| Members including directories | 512 |
| Relative depth | 16 |
| Member path | 200 portable ASCII characters, USTAR representable |
| Single file | 256 MiB |
| Expanded content | 512 MiB |
| Canonical member inventory | 96 KiB |
| Archive | 520 MiB |
| Cooperative tree work | 120 seconds |
| Individual hash work | 30 seconds |
| Evidence record | 256 KiB |

Limits are bounded implementation constants, not unlimited modes. Work deadlines do not interrupt blocked filesystem syscalls. Symlinks, ambiguous hardlinks, special objects, mount changes, case collisions, unsafe names, Git metadata, unexpected members and incomplete evidence block. Directory entries include empty directories. Source identity and member observations are rechecked at publication and irreversible boundaries. The trust model requires cooperating producer/destination locks and a private local operator account; hostile same-UID processes are not isolated by HMAC or advisory locks.

Ordinary files and mixed trees use streamed `tar.gz`. A single compressed-source filename with suffix ZIP, TAR.GZ/TGZ, GZ, XZ, ZST, BZ2 or 7Z uses an uncompressed USTAR container. This deterministic choice treats source bytes as opaque, not as proof of internal archive safety. No unpacking of historical archives, compression optimization, CAS or deduplication is introduced.

```mermaid
flowchart LR
    A[Admitted artifact root] --> B[File and directory members]
    B --> C[Exact plan and approval]
    C --> D[Invocation-owned partial bundle]
    D --> E[Stream and synchronize]
    E --> F[Manifest and full verification]
    F --> G[No-clobber publication]
    G --> H[Published readback and receipt]
    H --> I[Source retained]
```

The general archive v2 format preserves actual sensitivity, exact plan and producer lineage, inventory, digests, source measurements and restore contract. Normalized USTAR headers use regular files and directories, modes 0600 and 0700, no privileged ownership restoration or unsafe metadata extensions. Streamed verification checks every expected member, exact file size and digest, complete structure, archive checksum and absence of extra data. No unrestricted extraction. Publication uses invocation-owned partials, durable checkpoints, descriptor-relative no-follow identity checks, fsync and atomic no-clobber rename where supported; no check-then-overwrite fallback. Source remains intact on successful archive.

### Providers and capacity

Local archive configuration is explicit, private, non-overlapping and bound to actual filesystem/mount/directory identity. The common filesystem provider also implements NAS execution with default-disabled activation. NAS must be explicitly configured, expected mount identity must match a supported CIFS/SMB filesystem, and qualification and activation must separately precede ordinary exact operation approval. A missing/remounted NAS never falls back to the directory beneath the mount.

Qualification requires an exact operator-reviewed infrastructure evidence digest and a bounded invocation-owned capability probe: separate lock, file and directory no-clobber publication, synchronization and readback. Its authenticated receipt is not independent server ACL/confidentiality, cross-client locking or crash durability proof. Separate activation binds the fresh qualification identity, mount and private evidence domain. Activation is versioned and has an explicit operator-authorized revocation record; renewal requires the exact prior generation, preserved historical evidence and fresh qualification. Revocation blocks future admission without deleting the original activation evidence, and a stale or remounted provider is not silently reactivated. Unsupported semantics fail closed. Actual NAS infrastructure qualification and activation remain disabled in this session. Earlier NAS security deferrals and the historical incident disposition are unchanged.

Capacity admission observes source and applicable destination via live descriptor-relative `fstatvfs`, including read-only state and reliable inode counts; NAS observation is separate when applicable. P2 reserves and policy thresholds are reused without changing defaults. Peak assumptions are conservative and bound to the plan, not dependent on compression savings or future retirement. Re-observation occurs before effects, with before/after observations in durable evidence. Same-filesystem reserves are not summed as independent free pools. Native Linux does not require a Windows observation. On WSL, the adapter maps the active distribution through its registered VHDX to the associated Windows volume using bounded structured PowerShell output; physical free bytes, VHDX apparent length, guest free bytes and destination capacity remain separate fields. Missing, stale, ambiguous or incorrectly associated observations block affected real operations. Actual Windows SSD reclamation is never inferred from guest unlink, and actual reclaimed bytes remain unknown without measurement proof.

### Quarantine, retirement and restoration

Quarantine is exact-root same-filesystem no-clobber rename of a file or directory. It retains complete members and verifies source absence and destination identity. Quarantine lineage binds the plan, approval, original and resulting fingerprints, and exact member inventory. It is not physical reclamation.

Retirement is separate from archive/quarantine. A fresh approved retirement plan requires current producer authority, current P2 disposal eligibility, exact quarantine lineage and verified archive preservation. The tree engine removes only originally enumerated members in deepest-first order using descriptor-relative operations, rechecking ancestor/member identities and preservation proof before removals. Unexpected members are not adopted. There is no generic recursive deletion utility. An interruption records uncertainty and any observed member effects; the archive remains preserved, and unauthorized repeated removal is fenced. A single archive is not automatically independent backup.

Restore is a separate plan referencing verified archive or quarantine lineage. It expands one exact member inventory into private staging, validates the complete tree and all digests including empty directories, and publishes no-clobber to the controlled restore namespace. Compressed files recover the original opaque bytes. Existing destination data is not replaced, and no producer/runtime is started. Unsupported filesystem semantics block.

### Explicit recovery and effective evidence

```mermaid
flowchart TD
    A[Incomplete operation] --> B[Read-only reconcile]
    B --> C{Exact effect and lineage established}
    C -->|No| D[Preserve and block]
    C -->|Yes| E[Immutable recovery plan]
    E --> F[Separate approval]
    F --> G[Locked revalidation]
    G --> H[Supported recovery disposition]
    H --> I[Linked immutable recovery record]
    I --> J[Effective receipt and fence resolution]
```

The original receipt and journal remain immutable. `plan --action recover` binds original plan, approval, receipt digest, observed state, member inventory, policy, destination and a specific disposition. The general approval/apply boundary is reused. Supported disposition names are `confirm_archive`, `confirm_quarantine`, `confirm_restore`, `confirm_retirement`, `preserve_partial_archive`, `preserve_partial_restore`, `resume_retirement`, `cancel_unstarted`, `cancel_no_effect` and `finalize_index`. Confirmation requires actual verified effects; owned partials may be retained under an exact no-clobber name; remaining retirement requires a fresh plan for only surviving original members and a verified archive. Unknown partial ownership or conflicting evidence is preserved and blocked. No automatic rollback, background mutation or automatic approval.

The durable single-flight active pointer is sealed before journal creation and retained until verified final or linked recovery evidence is durable. Receipts, authenticated checkpoints, per-member effects and recovery links associate operation/plan/approval/source/destination/manifest identities. Effective state is derived rather than rewriting original receipts. Repeated completed recovery returns the linked disposition; conflicting recovery identities fail closed. Bounded repair of an interrupted empty index creation is supported; arbitrary corrupt established index/evidence is not guessed or overwritten. Known interruption boundaries were exercised with deterministic fault injection; ambiguous corruption remains owner-review blocked.

### Protected evidence and history

The general evidence domain can be explicitly initialized in the real repository; read-only queries never initialize it. The isolated qualification domain is separate and private. Control records, keys, approvals, receipts, journals and recovery evidence are protected and are not lifecycle artifact targets. Only reserved authority-owned artifact/quarantine/restore locations in the qualification workspace are eligible.

Operation records are stored by operation ID prefix under `operations/p-xx/<id>` with exact lookup, per-run index association, authenticated lineage and active fencing. A bounded history query is limited to 1–100 results and 1024 inspected records per query, with 4096 inspected entries per shard. There is no arbitrary total population limit on operation creation. The primary journal, not derived index omissions, governs history. Missing or conflicting evidence blocks admission or reports uncertainty. The old flat store can be read but is not implicitly migrated or made executable. No automatic metadata expiry or evidence deletion.

### Contracts and operator interface

The v1 plan/inventory/archive/approval shapes remain explicitly distinguished from v2. New admitted plans and archives use v2, and linked recovery approval uses the recovery-aware v2 shape. Existing v1 operation and receipt shapes are retained with authenticated sidecars. Additional strict schemas: `p3-capacity-observation`, `p3-nas-qualification`, `p3-nas-activation`, `p3-nas-revocation`, `p3-recovery`. Old pre-continuation approvals are not authority to run changed semantics. No P2 contract is silently reinterpreted.

Existing commands remain: inventory, explain, plan, approve, apply (including preview), history, reconcile, provider. New commands: capacity, init-evidence, provider-qualify, provider-activate, provider-revoke and provider-renew. All are through `scripts/dev/lite/dev_storage_manager.py`. Read-only commands remain non-mutating. Future example read-only actual observation:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace docs --format json
.venv/bin/python scripts/dev/lite/dev_storage_manager.py capacity
.venv/bin/python scripts/dev/lite/dev_storage_manager.py provider --provider nas
```

Synthetic qualification setup is the private harness API `initialize_qualification(root, at=..., kind="file"|"tree"|"compressed")`; no import-any-path command. For subsequent independently authorized synthetic qualification only, use the existing plan/approve/apply workflow above; select `--action archive`, `quarantine`, `retire` or `restore`, appropriate `--reference` and exact `--artifact-id` (retirement selects `--location quarantine` when observing). To plan recovery:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py plan --action recover \
  --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" \
  --reference "$ORIGINAL_OPERATION_ID" --archive-root "$ARCHIVE_ROOT" > "$RECOVERY_PLAN"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py approve \
  --qualification-root "$FIXTURE_ROOT" --plan "$RECOVERY_PLAN" --digest "$RECOVERY_DIGEST" \
  --intent "authorize:recover:$RECOVERY_DIGEST" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py apply \
  --qualification-root "$FIXTURE_ROOT" --plan "$RECOVERY_PLAN" --digest "$RECOVERY_DIGEST" \
  --approval "$APPROVAL_ID" --archive-root "$ARCHIVE_ROOT"
```

Use actual returned identities. `history --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" --limit 20` filters bounded history, and `reconcile --operation-id "$OPERATION_ID"` with the same qualification root and archive configuration exposes linked evidence. `capacity` with qualification root, fixture ID, action and reference explains operation assumptions.

Explicit real evidence setup is `init-evidence --intent initialize:repository-p3-evidence`; it is not part of read-only inventory or default qualification. Optional future actual NAS setup requires separately authorized infrastructure qualification, then `provider-qualify --provider nas --archive-root "$ARCHIVE_ROOT" --expected-nas-mount "$MOUNT_ID" --qualification-digest "$INFRASTRUCTURE_EVIDENCE_DIGEST" --intent "qualify:nas:$MOUNT_ID:$INFRASTRUCTURE_EVIDENCE_DIGEST"`, followed only after review by `provider-activate --provider nas --archive-root "$ARCHIVE_ROOT" --expected-nas-mount "$MOUNT_ID" --qualification-id "$QUALIFICATION_ID" --intent "authorize:nas:$MOUNT_ID:$QUALIFICATION_ID"`. Later operator-authorized revocation uses the exact activation identity and `provider-revoke`; replacement uses fresh qualification, the exact revoked generation and `provider-renew`. These are documentation of the implemented interface, not authorization or instructions to activate the actual NAS during Q0–Q10. Provider root/mount may also be configured using `POCKETLAB_DEV_ARCHIVE_ROOT` and `POCKETLAB_DEV_NAS_MOUNT_IDENTITY`. Per-operation approval remains separate and required. Actual NAS activation remains disabled and was not exercised.

### P3-C implementation and review ledger

All implemented rows below are **IMPLEMENTED**; focused qualification status is recorded in the independent P3-Q report and the final section below. Source filenames are relative to scripts/dev/lite; regression files are under tests/dev. Synthetic mutation and mocked provider results do not qualify real producers or actual NAS infrastructure.

| Increment | Source and functional path | Regression / gate |
|---|---|---|
| C1 | dev_storage_authority.py, execution: trusted protocol, fixed synthetic authority, file/tree/compressed fixture generation | general, admission; Q2/Q3; P4 real authority deferred |
| C2 | dev_storage_tree.py, archive, planning, v2 schemas: bounded member identity, streaming, verification | general/archive; Q4 |
| C3 | tree.format_for, common archive/restore: opaque compressed byte preservation | general; Q4/Q6 |
| C4 | dev_storage_provider.py, qualification/activation schemas: common gated local/NAS path | provider_evidence; Q4; actual NAS intentionally disabled |
| C5 | tree.retire, execution: exact directory rename, verified archive, separate retirement | general/admission/recovery; Q5 |
| C6 | tree staging/copy, archive verification, execution: complete private restore | general/archive; Q6 |
| C7 | dev_storage_recovery.py, recovery schema, receipts: approved confirmation, preservation, continuation, linked state | recovery; Q6 |
| C8 | capacity, receipts, execution, planning, authority: review findings below | general/provider_evidence/recovery; Q3/Q7 |
| C9 | CLI, strict schemas, Taskfile, existing CI lane, canonical guide and generation inputs | all focused tasks; Q1–Q10; generated projections regenerated and checked, exact-head CI recorded separately |

| Finding | Source correction | Residual boundary |
|---|---|---|
| RV01 | receipts: sharded primary records, bounded cursor, run association, durable active pointer and exact lineage; compact >1024-record fixture authored | Established corrupt evidence blocked; bounded empty-index repair only; Q7 |
| RV02 | capacity: P2 reserve reuse, live source/destination/guest/NAS observations, applicable unknown blocking, pre/post records and structured WSL physical-volume adapter | **RESOLVED — VALIDATED WITH PLATFORM SCOPE**: active Ubuntu WSL2 mapped to the associated H: NTFS volume; unsupported/ambiguous interop remains fail-closed; Q3/Q8 |
| RV03 | recovery/receipts: authenticated checkpoints, original receipt preservation, linked recovery and effective state | Unknown or conflicting effects blocked; durability qualification pending; Q6/Q7 |
| RV04 | execution: actual P2 advisory enums mapped by operation, current decision identity revalidation | Future real producer capability integration P4; Q2/Q3 |
| RV05 | authority/receipts: explicit protected repository evidence domain, isolated fixture scope and protected control records | No evidence cleanup/automatic migration; Q7 |

### Regression and independent qualification handover

Original P3 inventory, execution and archive regression files remain; fixtures and expected contracts were extended. New `test_dev_storage_p3_general.py`, `test_dev_storage_p3_recovery.py`, `test_dev_storage_p3_provider_evidence.py` and `test_dev_storage_p3_capacity.py` cover directory/format/authority behavior, recovery effects/approval/lineage, provider activation lifecycle, capacity admission and bounded scalable evidence respectively. `p3_storage_fixture.py` generates small invocation-owned data, not historical payloads. Existing P1A/P2, release and redaction lanes remain. The focused P3 regression passed 175 tests after corrective changes; the dedicated lanes and bounded actual observations are recorded below. Platform, cross-client SMB/crash behavior and real producer lease/process semantics require separate evidence; those remain outside this P3 scope.

| Gate | Future command or activity | Acceptance |
|---|---|---|
| Q0 | Resolve main and exact feature head, inspect continuation diff and ledger, toolchain and resource baseline | Reconcile residual engineering gaps and scope |
| Q1 | task lite:dev:storage:p3:validate; git diff --check | Compile and strict schema/config/Taskfile admission, no weakened gates |
| Q2 | task lite:dev:storage:p3:inventory; task lite:dev:storage:policy:regression; task lite:dev:storage:p2:regression | P2 false authorization, bounded read-only facts, protection precedence |
| Q3 | task lite:dev:storage:p3:admission; task lite:dev:storage:p3:capacity | Exact approval/revalidation, resource assumptions and fail-closed unknown capacity |
| Q4 | task lite:dev:storage:p3:archive; task lite:dev:storage:p3:general-archive; task lite:dev:storage:p3:provider | Complete streamed archive verification, opaque compression, local and mocked NAS only |
| Q5 | task lite:dev:storage:p3:admission; task lite:dev:storage:p3:general-archive | Directory quarantine, separate exact retirement and partial failure |
| Q6 | task lite:dev:storage:p3:directory-restore; task lite:dev:storage:p3:recovery; task lite:dev:storage:p3:regression | Restore tree, explicit recovery, immutable original evidence |
| Q7 | task lite:dev:storage:p3:history; task lite:dev:storage:regression; task lite:test:redaction; task lite:validation:check | >1024 metadata records, index/fence integrity, P1A/P2/release/redaction unchanged |
| Q8 | Selected actual inventory/explain/capacity observation, read-only | No historical processing or NAS activation; separate physical and guest facts |
| Q9 | task lite:docs:generate; task lite:docs:check; task lite:check | Only after focused corrections and qualification; regenerate canonical projections, preserve size budgets |
| Q10 | Commit corrections and generated outputs, push, inspect exact-head CI | Record actual results, update existing draft PR, recommend readiness; no merge/release |

Run focused reproduction by selecting the relevant pytest file and `-k` case in the existing writable scratch conventions, not repeated broad suites. Never create large payloads just to exercise limits; use controlled observations and compact metadata. Qualify only synthetic mutation and mocked NAS, never actual historical artifacts or Server Phone. Do not treat this handover as validation.

### Generated ownership, rollback and roadmap

Canonical inputs are this guide, MkDocs navigation, enterprise documentation generator ownership and validation inputs, producer registry, schemas, source and Taskfile/CI. The established generation pipeline regenerates affected Codebase Map/delta, repository inventory, developer task reference, generated contract projections, documentation IA/ownership/coverage and knowledge artifacts. Generated outputs are never hand-authored; this qualification records the completed generation and strict-check results above.

Reviewed source-level reverts on the existing feature branch are the rollback mechanism; preserve existing evidence, archive and partial data. Irreversible authorized retirement cannot be automatically rolled back. Real producer integration remains P4, automation P5, conditional optimization P6, production qualification P7. No immediate production release is expected from the developer-only changed-file scope, subject to independent confirmation. Actual NAS remains disabled and no historical mutation, merge, release or deployment is authorized.

## P3-Q — Independent corrective qualification (2026-12-06)

This section records the single-agent corrective qualification of the current
PR #666 feature head. It supplements the historical implementation sections
above; it does not rewrite historical evidence or grant authority to process
existing producer artifacts.

### Corrective findings

| Finding | Result | Evidence and boundary |
|---|---|---|
| P3-QF01 authoritative Windows physical capacity | **RESOLVED — QUALIFIED FOR THE ACTIVE WSL2 PATH** | `dev_storage_capacity.py` maps the active WSL2 distribution through the exact registered VHDX to its associated Windows volume using bounded structured PowerShell, validates provenance/freshness/association and fails closed for unknown or stale observations. The current Dev-PC mapped Ubuntu to H: NTFS; the adapter and an independent `Get-Volume` observation both reported 74,787,786,752 free bytes. Guest free bytes remain separate. Unsupported/non-WSL mappings remain explicit unknown or not applicable. |
| P3-QF02 NAS activation revocation and renewal | **RESOLVED — SYNTHETIC PROVIDER LIFECYCLE QUALIFIED** | Versioned activation, exact-generation revocation, preserved historical activation evidence and fresh-qualification renewal are covered by provider regressions. Revocation blocks future admission and does not require the unavailable NAS to return. No actual NAS probe, mount, write or activation occurred. |
| P3-QF03 practical archive and artifact limits | **RESOLVED — BOUNDED SCOPE QUALIFIED** | Existing coherent limits remain: 512 members, depth 16, path 200, file 256 MiB, expanded content 512 MiB, inventory 96 KiB, archive 520 MiB, 120-second tree work, 30-second hash work and 256 KiB evidence. Boundary arithmetic, streaming, member integrity and controlled small multi-member fixtures passed. Multi-gigabyte throughput and production-scale performance remain unvalidated. |
| P3-QF04 evidence, index and interruption recovery | **RESOLVED — KNOWN STATES QUALIFIED; AMBIGUITY FAILS CLOSED** | Sharded history, active-operation fencing, immutable receipts, linked recovery and deterministic interruption cases passed. Bounded empty-index repair is supported only when authoritative evidence is unique; corrupt, conflicting or ambiguous records remain blocked for owner review. |
| P3-QF05 adversarial regression completeness | **RESOLVED — MATERIAL SYNTHETIC REGRESSIONS EXECUTED** | The focused P3 suite passed 175 tests after corrective changes, including authority/plan/approval tampering, capacity mapping failures, provider state changes, archive/member attacks, retirement/restore/recovery failures and no-side-effect rejection paths. Real producer/process lease and remote infrastructure semantics remain P4/infrastructure evidence. |

### Gate results through bounded Dev-PC observation

| Gate | Result and exact scope |
|---|---|
| Q0 | **PASS — REPOSITORY AND IMPLEMENTATION RECONCILIATION**. Main, feature head, PR state, toolchain, resource baseline, source ledger and corrective gaps were independently inspected. |
| Q1 | **PASS — STATIC, SCHEMA AND CONFIGURATION**. `task lite:dev:storage:p3:validate`, strict JSON parsing and focused contract checks passed; no schema strictness was weakened. |
| Q2 | **PASS — INVENTORY, AUTHORITY AND P2 COMPATIBILITY**. Inventory, policy, P2 release/Syft/ZIP and coordinated consumer lanes passed; P2 `execution_authorization` remained false and actual producers remained blocked. |
| Q3 | **PASS — PLANNING, APPROVAL, CAPACITY AND ADMISSION**. Admission and capacity lanes passed with fresh host/guest/destination separation, exact plan/approval binding and rejection fencing. |
| Q4 | **PASS WITHIN LOCAL FILESYSTEM AND MOCKED NAS SCOPE**. Archive, general archive, compressed-byte, provider and synthetic multi-member lanes passed. Actual NAS infrastructure remains unqualified and disabled. |
| Q5 | **PASS WITHIN INVOCATION-OWNED SYNTHETIC SCOPE**. Directory quarantine, separate retirement authorization, preservation continuity and partial-failure fencing were exercised through the admission/general archive lanes. |
| Q6 | **PASS WITHIN CONTROLLED EXCEPTION/INTERRUPTION SCOPE**. Directory restore passed 3 selected tests; recovery passed 11 tests; the complete P3 suite passed 175 tests after corrections. Physical power-loss and remote-server crash durability were not claimed. |
| Q7 | **PASS — HISTORY, EVIDENCE, REDACTION AND COMPATIBILITY**. History passed 2 selected tests; P1A regression passed 43 tests; redaction and validation checks passed. Existing protected evidence was preserved. |
| Q8 | **PASS WITHIN BOUNDED READ-ONLY DEV-PC SCOPE**. `inventory --namespace docs --format json` remained incomplete/report-only with execution authorization false; `capacity --format json` returned a current WSL2 physical mapping. No historical mutation or actual NAS operation occurred. |
| Q9 | **PASS — GENERATION AND DOCUMENTATION QUALIFICATION**. `task lite:docs:generate` completed through the established source-owned pipeline; pinned `task lite:docs:check` passed, including strict MkDocs, SchemaSpy, Codebase Map and runtime-network checks. |
| Q10 | **PUBLICATION FINALIZATION**. The qualified source and generated projections are ready for commit/push; exact-head CI and PR readback are external publication evidence recorded in the protected report. Merge, release and deployment remain unauthorized. |

The actual mutation boundary remains the fixed synthetic qualification authority
and its invocation-owned workspace. Existing docs, qualification, release,
trace, diagnostic and lifecycle evidence remain protected or report-only. No
actual NAS activation, historical artifact processing, production runtime
mutation, release publication, tag, merge or branch deletion occurred.

## P4 — producer recognition and protection (partial, unvalidated)

The existing manager now exposes a read-only `producers` command and
`producers --producer-path RELATIVE` for lexical namespace recognition.
The command reads the canonical registry and reports all thirteen classifications,
explicitly separates registry capability from real execution authority, and
reports the existing synthetic bounds. Selection is digested; no selected
path is opened, no historical payload is read, and existence remains unknown.
Longest canonical namespace wins; case variants are denied authority. In a
real checkout the synthetic fixture namespaces are protected lifecycle evidence.
P2 advisory semantics and P3 synthetic execution are unchanged.

```mermaid
flowchart LR
  A[Producer catalog or lexical selection] --> B[Canonical P2 registry]
  B --> C[Recognition and protection reasons]
  C --> D[Read-only result]
  E[P3 synthetic qualification] --> F[Existing execution authority]
```

The initial recognition increment did not grant real producer authority. The
continuation below adds narrowly scoped completion-summary authority, protected
producer observations, and isolated qualification profiles. Retained reports,
controller/runtime components, source packages, assurance payloads and caches
still require complete reference and producer coordination contracts.
Do not enable mutation based on this view. Existing producer cleanup is unchanged.
The focused P4 regression task is authored but not executed. Independent Codex
qualification must include existing P1A/P2/P3 compatibility and canonical docs
regeneration; the remaining engineering gaps must be completed before full P4
qualification or merge.

### Opt-in managed mocked browser producer

`task lite:dev:storage:p4:browser:managed` creates a unique private
`.pocketlab-dev/browser-runs/<run-id>` with an immutable owner record,
run-local browser temporary files and reports, and a terminal receipt bound
to the owner digest. The fixed mocked lane does not reuse an external server
or record raw HAR; existing direct browser and HAR workflows are unchanged.
The manager can observe these records via `inventory --namespace browser`.
Missing, conflicting or interrupted evidence remains protected; completion
alone is not process quiescence or complete reference evidence. No report,
trace or temporary file is automatically removed, archived, or retired by P4.
Existing browser consumers are not migrated to this opt-in lane. The new schema,
producer observation and synthetic regressions require independent qualification.


### P4 continuation — implemented source, independent qualification pending

The two fixed completion-summary producers can emit a newly generated, bounded
`summary.json` only after a matching successful terminal record. A private
owner record binds the new run, workspace, root identity, digest and profile.
The producer and lifecycle manager share a namespace lock. Source terminal
receipts and all raw reports remain protected; existing runs cannot be adopted
without the new producer contract and owner record.

The summary authority supports archive, controlled restore and recovery only.
It does not support quarantine or retirement. Local archive destination and
existing exact-plan approval, fresh capacity admission, immutable journal and
receipt requirements apply. No automatic operation or real producer activation
is part of this implementation session. The legacy digest-attestation activation
record is no longer admitted for new operations. A separately pinned Ed25519
public key verifies a versioned envelope covering exact workspace, producer,
profile, fixed capability set, integration, policy, registry and contracts.
The signature covers Q0–Q12 evidence digests; expiry is bounded to seven days.
Renewal requires fresh signed evidence and the current generation identity;
revocation and prior generations are retained. A changed binding invalidates
new admission. Signer independence and the private evidence domain are explicit
trust assumptions: a signature alone does not establish that scenarios were
actually run. No real qualification evidence or activation is created here.

The following are reference commands, not authorization or qualification results:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producers
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace browser-summaries
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace docs-summaries
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace validation-receipts
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace tool-receipts
task lite:dev:storage:p4:regression
```

New controller root ownership and coordinated preflight dispositions, bounded
validation receipts, source-package SBOM association and tool installation
receipts improve observation. They do not prove all consumer dependencies or
authorize execution against those producers.

| Profile | Members | Maximum file | Maximum expanded | Scope |
| --- | ---: | ---: | ---: | --- |
| Existing P3 | 512 | 256 MiB | 512 MiB | Existing isolated synthetic authority |
| P4 small completion summary | 1 | 4 KiB | 4 KiB | Two explicitly activated summary producers only |
| P4 generated tree | 768 | 256 MiB | 2 GiB | Synthetic fixture and exact sanitized managed Playwright derivative (max 702 members, 4 KiB per file; qualification pending) |
| P4 compressed file | 1 | 4 GiB | 4 GiB | Code-generated private fixture only |

Profile selection is bound to trusted producer ownership, plan and archive
manifest digests; widened limits are scoped to that operation. The tree
checkpoint represents larger identity sets using a bounded list. The
compressed profile preserves original compressed bytes rather than
recompressing them. Arithmetic preflight is not throughput or capacity proof.
Regression fixtures use small bytes, including a 600-file generated tree; no
multi-GiB payload is required by those fixtures.

### Continuation: source engineering, not qualification

> **P4 PARTIAL — DO NOT MERGE OR ACTIVATE.** These source contracts have not
> been compiled, executed or independently qualified in the continuation.
> Existing qualified P1A/P2/P3 historical evidence must not be reinterpreted.

```mermaid
flowchart TD
 A[Producer terminal provenance] --> B[Private deterministic summary]
 B --> C[Closed summary reference record and sealed holds]
 D[Independent signer and pinned public key] --> E[Signed qualification envelope]
 E --> F[Versioned activation generation]
 C --> G[Exact producer and run plan v3]
 F --> G
 G --> H[Exact plan approval]
 H --> I[Domain lock then producer namespace lock]
 I --> J[Fresh admission]
 J --> K[Local byte-preserving archive or controlled restore]
 K --> L[Protected receipt and linked recovery]
 L --> M[Original approval-time activation for fenced recovery only]
```

The copy-only reference scope is intentionally closed, not a global filesystem
index. The owner digest, explicit registered sources and fixed root membership
must agree. New summaries publish a reference-closure record; prior summaries
without it are protected rather than adopted. Permanent sealed pin, audit and
investigation holds block admission under the P2 policy. Existing manager and
producer namespace locks serialize writes. No unrelated reader is claimed to
participate, no source deletion is supported, and no uncoordinated same-UID
access is protected by a cryptographic anti-rollback mechanism.

Plan and archive v3 bind the exact activation generation and producer-scoped
restore destination. v1/v2 schemas remain readable without silently widening
historical limits. Only authenticated, already-fenced copy-only operations can
use their historical activation during recovery; expiry or revocation does not
grant a new mutation. A changed integration or conflicting evidence requires
owner review. Reconciliation can return immutable records even if the current
producer authority is unavailable. Old v2 real-summary operation recovery is
not upgraded automatically.

The following read-only commands are authored for later use, not executed:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-status --producer-id browser-tests
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-reference --producer-id browser-tests --producer-run-id "$RUN_ID"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace coordinated-runs
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace developer-packages
```

The explicit `producer-hold` command accepts an exact run, a hold kind
(pin, audit, investigation), and intent `hold:PRODUCER:RUN:KIND`. No automatic
hold release exists. No activation is required to inspect the fixed reference
record or add a protection hold. Trust provisioning and activation are separate
owner-authorized operations; do not run them until independent qualification.

### Protected producer integrations

The coordinated runtime runner now publishes immutable per-run owner and
terminal records under `.pocketlab-dev/validation/coordinated-runtime/runs`.
Root-local identity, candidate commit/tree, keep-root intent, report digest and
cleanup disposition are separate. The existing runner only removes its own
root after service shutdown and exact root ownership admission; missing
provenance retains the root. Historical terminal removal is not evidence of
current existence. No database, raw runtime report or retained component is
admitted by the manager.

The explicit `lite:dev:storage:p4:source:managed` task creates a fresh private
developer-package run using the existing tracked-source packager and SBOM
association functions. It requires a clean source and binds commit/tree,
selection, archive/provenance and SBOM association digests. Missing, failed
or skipped SBOM evidence remains protected. The task never publishes a
release. The original compressed artifact remains protected; it is not yet
an admitted larger-profile source, and no archive is decompressed or
recompressed by this continuation.

### Qualification and remaining requirements

The source-authored Q0–Q12 catalog is
`contracts/dev-storage/p4-qualification-scenarios.json`. It is not qualification
evidence. The catalog records the executable *subset* and exact missing
coverage. The existing CI source invokes the focused P4 regression task,
which now includes the qualification catalog tests. No test or CI job has
been executed or inspected in this implementation-only session.

```bash
# Only in the independent Dev-PC qualification session, after closing source gaps:
export POCKETLAB_P4_EXPECTED_HEAD="<reviewed-exact-feature-head>"
export POCKETLAB_P4_EXPECTED_BRANCH=feat/dev-storage-p4-producer-integration
export POCKETLAB_P4_EXPECTED_TREE='<independently-reviewed-Git-tree>'
export POCKETLAB_P4_EXPECTED_WORKSPACE='<independently-reviewed-workspace-digest>'
export POCKETLAB_P4_EXPECTED_CONTRACTS='<independently-reviewed-contracts-digest>'
task lite:dev:storage:p4:qualification:preflight
task lite:dev:storage:p4:qualification:static
task lite:dev:storage:p4:regression
task lite:dev:storage:regression
task lite:dev:storage:policy:regression
task lite:dev:storage:p3:regression
task lite:docs:generate
task lite:docs:check
```

Do not sign passed qualification rows from this source catalog. Independent
Codex must collect actual exact-head evidence for every required scenario and
review all gaps before issuing a signed envelope. Generated documentation,
knowledge/Codebase Map, task references and enterprise source fingerprints
remain pending regeneration. The generator sources include the new contract
inputs and fixed sibling-import resolution for developer storage modules.

| Increment | Source disposition | Outstanding implementation |
| --- | --- | --- |
| P4.0 | Partial | Registry expanded; full source-grounded consumer/writer/reference ledger |
| P4.1 | Partial | Per-capability/class generations and dual-signed trust rotation authored; independent receipt chain and external anti-rollback remain open |
| P4.2 | Partial | Copy-only summaries and sanitized test-report trees authored; raw retained report and reader/child closure remain open |
| P4.3 | Partial | Protected controller root metadata and cleanup identity guard; independently eligible component authority remains open |
| P4.4 | Partial | Per-run runtime provenance; complete component/child/recovery coordination |
| P4.5 | Partial | Fresh managed source package and SBOM binding; sensitive class, consumer/promotion closure and real compressed archive/restore |
| P4.6 | Partial | Protected bounded validation receipts; complete sanitized assurance producer contract |
| P4.7 | Partial; no retirement authority | Cooperative installer cache lock and bounded fresh GitHub generation evidence; complete readers, PyPI regeneration and exact retirement remain open |
| P4.8 | Partial | Broader protected-domain cross-producer closure |
| P4.9 | Partial | Exact sanitized real report-tree profile authored; real compressed profile and qualification remain open |
| P4.10 | Partial | Full reader/writer and consumer closure beyond fixed summary; end-to-end recovery and concurrency tests |
| P4.11 | Partial | Expanded CLI, contracts, tasks and canonical docs; remaining producer integration and generated projections |
| P4-Q | Authored subset only | Correct Q0–Q12 grouping and additional regressions; complete adversarial and real-producer scenarios and independent execution |

Rollback is source-only through normal revert commits on the feature branch
after operator review. Do not delete the storage evidence domain, activation
history, hold records, runtime roots, historical packages or protected receipts.
No historical or production mutation, NAS activation, release or merge is authorized.


### R1–R4 continuation source additions

No real activation, tool download, archive, restore, runtime operation, test,
documentation generation or CI investigation was performed in this source
continuation. The disposition remains **partial source implementation**.

- R1: archive and restore capability histories are separately bound to producer
  and artifact class; recovery retains the exact historical grant. Dual-signed
  qualifier rotation preserves the genesis and ordered key history. Local
  append-only evidence is not an external anti-rollback ledger. Real-producer
  planning and apply use domain then producer namespace locks; namespace identity
  is rechecked. Installer cache access uses a separate bounded cooperative lock.
- R2: the managed Playwright reporter emits allowlisted project, outcome, retry
  and opaque test identifiers. A new private report derivative contains only
  deterministic JSON members, never raw traces, screenshots, logs, titles or
  credentials. Actual controller and runtime roots, source package bytes,
  raw security evidence and legacy cache payloads are still protected. A fresh
  managed GitHub tool-cache generation verifies upstream digest and offline
  readback at completion; this is not proof of current regeneration, PyPI
  dependency closure, all readers or permission to retire.
- R3: exact artifact-class plan/restore selection binds the real report-tree
  profile. Local archive provider admission rejects workspace aliases using
  mount-device and mount-root coordinates. No real quarantine, retirement or
  NAS authority is introduced.
- R4: canonical scenario IDs Q0–Q12 retain their requirement mapping, scope,
  command, expected evidence, safety, cleanup and recovery. These are authored
  cases, not execution receipts. Q11 actual Dev-PC qualification remains
  missing; other groups retain explicit gaps.

Read-only inspection after separate synchronization:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-status --producer-id browser-tests --artifact-class sanitized-test-report-tree --capability archive
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace browser-report-trees
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace docs-report-trees
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace cache-generations
```

A separately approved future bounded cache-generation run uses
`lite:dev:storage:p4:cache:regenerate` with exact tool ID and intent
`regenerate:managed-tool-cache:TOOL_ID`. It is not a retirement task, is
GitHub-release-only, and must not run on Termux. Do not use it as proof of
qualification until actual evidence is reviewed.


## P4 independent evidence and trust-anchor continuation — partial source, unvalidated

**PHASE P4 — PARTIAL SOURCE IMPLEMENTATION PUBLISHED.** This section supersedes earlier current-state descriptions; the previous sections are historical implementation context. No qualification, real producer operation, signing, activation, CI investigation or documentation regeneration was performed. The canonical [source reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json) preserves P4.0–P4.11, P4-R1–R4, P4-Q and Q0–Q12 and identifies remaining source gaps. It is not authority.

### Independent evidence and external trust

The independently reviewed source HEAD, tree, branch, workspace identity and contract fingerprint are explicit preflight inputs. `dev_storage_case_runner.py` collects a bounded source-owned static/synthetic case into an unsigned draft, with a digest of bounded output rather than raw output; explicit independent signer review is needed for a signed case receipt. `dev_storage_case_evidence.py` checks exact scope, source, run, case, signer, result, evidence digest, chronology and receipt predecessor chain before manifest admission. The fixture digest currently binds the case definition's fixture descriptor; full real fixture identity and memory/capacity observations remain open. The canonical case catalog has no complete real scope; new activation must fail closed. A signed legacy list of arbitrary digests is not sufficient for new operations.

The independently administered Unix socket anchor uses signed fresh challenges and a durable SQLite prepare/commit checkpoint. Its service must be installed from independently reviewed source under a different service UID, with separately controlled private signing key, durable database and protected socket parent outside the mutable developer workspace. The client uses `POCKETLAB_P4_ANCHOR_SOCKET` and `POCKETLAB_P4_ANCHOR_PUBLIC_KEY`; no local-only fallback. This is an operational prerequisite, not an instruction to provision or contact a real anchor now. Existing unanchored history is not silently adopted; migration and recovery after source changes remain incomplete. An unresolved prepare blocks admission; `producer-anchor-status` and `producer-anchor-reconcile` expose exact checkpoint review, not arbitrary history repair. Preserve all evidence and require independent administrator review if local and external histories diverge. No simultaneous-compromise guarantee is claimed.

```mermaid
flowchart TD
    C[Reviewed case catalog and exact source] --> R[Bounded independent case collection]
    R --> S[Independent review and signed receipts]
    S --> V[Exact scoped manifest verifier]
    V --> A[Activation transition]
    A --> P[External anchor prepare]
    P --> L[Local immutable record]
    L --> F[External anchor commit]
    F --> G[Fresh admission check]
    G --> O[Existing exact-plan operation boundary]
    V -->|Incomplete scope| B[Blocked]
    P -->|Unavailable or conflicting anchor| B
```

### Managed package source verification

`dev_storage_package_integrity.py:verify_archive` checks the actual tar stream against the pinned Git tree/blob identities and executable modes, computes the selection digest from actual archived bytes and is called before SBOM association and again afterwards. The existing compressed package remains protected. This is not sensitivity, promotion, reference, capacity or compressed archive/restore qualification. No production-release or `dist.zip` publication semantics change.

### Qualification source handover

The new subordinate case catalog is `contracts/dev-storage/p4-qualification-cases.json`. `lite:dev:storage:p4:qualification:case` invokes the isolated collector; `collect`, `sign-case` and `assemble` are separate source interfaces, and no actual receipts or signatures have been generated. Q4/Q6/Q11/Q12 have no new executable subordinate cases; remaining groups are partial. Do not sign a passing manifest or activate real authority with incomplete coverage. Existing P1A/P2/P3 historical operations and protected domains must remain intact. The enterprise generator includes the developer source and P4 tests as fingerprint inputs, and Codebase Map resolves the known P4 test-to-script import boundary. **GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.**


## P4 continuation: producer components and real observation source (unvalidated)

**Current disposition: PHASE P4 — PARTIAL SOURCE IMPLEMENTATION PUBLISHED.** This section supersedes earlier progress statements. Source-only continuation from `61c8c2dd9bfa4013239039812c7acd7d69158fff`; independent qualification and generated output reconciliation remain pending. See `contracts/dev-storage/p4-source-reconciliation.json` for the canonical requirement ledger.

- Managed browser launches record child session start identity, terminal observation and bounded session scan. Successful parent exit alone is not sufficient for derivative publication. Raw retained report observations are stat-only; escaped child sessions and unknown readers remain protected.
- The validation, qualification-controller and coordinated-runtime producers publish fresh deterministic sanitized summaries, respectively `sanitized-validation-summary`, `controller-cleanup-summary` and `runtime-cleanup-summary`. They use the common small profile, copy-only archive/restore and fenced recovery source. Original evidence and runtime roots stay protected. No new scope is active or qualified.
- A separate managed PyPI wheel-only generation records transitive resolved wheel digests, official per-wheel upstream SHA-256, exact hash lock and isolated offline install/distribution readback. Ordinary installers cannot adopt managed generation paths; exact wheelhouse membership and cross-process cache coordination are authored. Unknown external readers and cache retirement remain protected.
- Class/profile-scoped restore lineage and activation schema compatibility are strengthened. The case catalog has 17 subordinate cases across all Q0–Q12 groups. All 14 operation scopes remain partial. The explicit `lite:dev:storage:p4:qualification:real-case` task only collects unsigned actual managed docs/browser/validation observation drafts in a reviewed isolated private Dev-PC checkout. It is not operation qualification and must not be used to activate authority. Browser dependencies must be provisioned independently; no live runtime, phone, NAS or release activity is permitted.

Remaining source gaps include actual component and raw report ownership/consumer closure, real compressed package sensitivity/promotion/reference and operation admission, exact cache quarantine/retirement, broader reader/writer lease integration, historical authority migration and recovery, complete real producer and operation qualification/resource evidence. No tests, compilation, CI, real producer runs, signing, activation, generated docs or release operations were executed in this continuation.

## P4 mandatory engineering continuation — partial source, qualification blocked

**PHASE P4 — PARTIAL SOURCE IMPLEMENTATION PUBLISHED — MANDATORY SOURCE BLOCKERS REMAIN.** This section supersedes prior current-state counts and capability statements. The [canonical reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json) remains the source-gap record. All validation source is **AUTHORED — NOT EXECUTED**. No real operation, signing, anchor provisioning, activation, documentation generation or CI inspection occurred.

- Actual producer fixture readback: docs, managed browser, validation and managed compressed package. Case receipt v2 binds descriptor-verified allocation, owner, payload and source identity; signing re-reads the fixture. Historical v1 is not fresh real-fixture evidence. Full resource and operation-effect evidence remain missing.
- External trust: offline independently signed migration review may establish an initial migrated checkpoint only on an empty external ledger. The network client cannot request migration. The separate administrator must independently review history and retain the original evidence. Historical recovery re-reads original signed Git objects for policy, registry and case catalog and still requires the original authenticated operation and external history; incompatible profiles fail closed. Full migration/recovery coverage remains incomplete.
- Managed browser and documentation wrappers use a gated Linux child subreaper to establish descendant drain proof. Missing proof and reused external documentation servers do not authorize new derivative publication. Raw report contents and diagnostic evidence remain protected. Complete eligible retained-component reader and recovery authority remains missing.
- Real compressed developer packages: `developer-source-package` with profile `p4-managed-compressed-package/v1` (one file, maximum 4 GiB), registered `PackageAuthority` and shared exact-plan archive/restore/recovery path. Original package bytes, Git tree/blob/mode, terminal provenance and SBOM association are rechecked. A separately signed exact-package classification review is required, in addition to independent scope qualification, external trust and plan approval. No package retirement or release promotion authority. Historical, unmanaged and production release packages remain protected. Complete promotion/consumer closure, producer resource admission, and actual lifecycle qualification are still required.
- Tool-cache regeneration: exact managed namespace/generation locks, descriptor-bound GitHub payload membership and hash readback, ordinary installer exclusion. Existing wheel-only PyPI regeneration remains unqualified. No real cache quarantine or retirement authority exists; do not attempt cleanup using regeneration receipts.
- Controller/runtime: existing fixed cleanup-summary derivatives are not actual component lifecycle authority. Additional eligible components, service/lease closure and descriptor-bound cleanup/recovery remain mandatory. Security assurance: the existing validation summary does not complete assurance derivative coverage.

The case catalog now contains **18 subordinate cases** spanning Q0–Q12, with **16 partial real operation scopes** and four actual producer observation lanes. No scope is source-complete or independently qualified by these changes. Q4-004 is actual managed package producer observation, not archive/restore/recovery qualification. Finish the mandatory source blockers before independent qualification; do not sign or activate incomplete scopes. The existing regression, preflight, static, case and real-case Taskfile interfaces remain; independent signing and assembly are separate explicit tasks. 

**GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.** Generated outputs were not changed or marked current. Preserve prior PR history in `docs/development/p4-pr-667-history-at-3a87d96.md`.

## P4 mandatory engineering continuation — cache authority, resource evidence and actual observations

**PARTIAL SOURCE IMPLEMENTATION PUBLISHED — QUALIFICATION-ONLY HANDOVER BLOCKED.** This section supersedes earlier current-state counts and the earlier statement that no cache retirement source exists. All new cases and source are authored, not executed. No activation, provisioning, operation, CI inspection or generated-document refresh took place.

- The independent case collector binds a freshly delegated Linux cgroup-v2 child, CPU usage, peak memory and processes, OOM/process-limit events, population drain, and sampled filesystem free-byte/inode reserve. V3 real fixture receipts bind these observations. Independent qualification requires a reviewed private isolated checkout, cgroup delegation, `POCKETLAB_P4_CGROUP_PARENT` and `POCKETLAB_P4_CGROUP_IDENTITY` (digest of exact delegated parent path and descriptor identity). This is not a security sandbox for arbitrary untrusted code. Exact temporary and archive/restore allocation peaks are explicitly not measured by shared filesystem capacity samples; full resource and operation-effect evidence remains a source blocker.
- Fresh managed GitHub-release and PyPI wheelhouse generations publish exact source/tree/tool/platform/owner/payload membership and digest readback. The reusable payload is distinct from installed tools, proof environments, locks, terminal records and ordinary caches. The narrow `managed-cache-generation-payload` class uses `p4-managed-cache-payload/v1` (513 members including directory; 256 MiB per file; 2 GiB total). Existing shared P3 exact-plan machinery provides authored archive, quarantine, retirement, restore and historical recovery paths. No new scope is qualified or active.
- Comparison is read-only: `python scripts/dev/lite/dev_storage_cache_generation.py --compare-old OLD_RUN --compare-replacement NEW_RUN`. Exact later replacement membership and compatibility are required. A separate explicit `producer-cache-replacement` manager command, with `--producer-id developer-tool-cache --artifact-class managed-cache-generation-payload --producer-run-id OLD_RUN --replacement-run-id NEW_RUN --intent bind-cache-replacement:COMPARISON_DIGEST`, binds the exact comparison and writes a permanent reverse hold first. This is not activation or approval. Retirement requires a verified archive, matching quarantine lineage, a seven-day grace period and independent scoped admission. No implicit deletion or whole-generation retirement. Complete external/active readers and recovery qualification remain mandatory.
- Newly managed controller and coordinated-runtime cleanup paths additionally observe same-UID process references using a bounded two-sample guard. Missing permission, observation limits or unresolved references preserve the root. The guard does not claim global reader/lease closure, kill arbitrary processes or establish independent component authority.
- Q4-005/006 cover actual isolated GitHub/PyPI cache producer observation; Q4-007 covers actual controller prepare/retained cleanup (candidate and exact first-parent baseline); Q4-008 covers actual isolated coordinated runtime retained cleanup. Controller/runtime may provision or operate disposable run-local inputs only in a separately approved future Dev-PC qualification session. No live production, Server Phone, NAS, release promotion, cutover or arbitrary root removal is permitted.

There are **22 authored subordinate cases**, **20 partial real operation scopes**, and **eight actual producer observation lanes**. No scope is source-complete. Missing actual controller/runtime component lifecycle authority, broader assurance/report derivatives, cross-producer leases and promotion/reader closure, complete resources, actual lifecycle-effect/recovery/adversarial cases, and complete historical trust transitions remain engineering blockers. All activation remains fail-closed. The [canonical ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json) records the exact remaining requirements. See preserved prior PR description in `docs/development/p4-pr-667-history-at-9f0680b7.md`.

**GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.**


## P4-C1 through P4-C3 implementation session 1 — partial source, unvalidated

**PARTIAL SOURCE IMPLEMENTATION — MANDATORY C1–C3 SOURCE BLOCKERS REMAIN.** This section supersedes the immediately preceding current-state counts. Starting feature HEAD: `41e17a2076a33a4094263a71564ec90129fddf28`; source continuation through `5008ace2146594106dfd3b089381c80a04528938`; previous PR description preserved at [p4-pr-667-history-at-41e17a20.md](p4-pr-667-history-at-41e17a20.md). Source-only: no tests, compilation, static/schema/contract checks, qualification, real operations, trust provisioning, signing, migration, rotation, activation, CI inspection, generation or release were executed.

### C1 — Cooperative shared authority (partial)

The P3 manager remains the sole lifecycle executor. P2 remains advisory. The new `descriptor_lease` in `dev_storage_fs.py` reopens the directory inode (not a duplicate open-file description), uses bounded nonblocking shared/exclusive kernel flock and releases by descriptor close. `ordered_artifact_leases` sorts sibling descriptors by device/inode and rejects duplicate physical identity. Existing `dev_storage_receipts.lock` and ordinary `cache_scope` use the same primitive; no second lease store, stale-PID stealing or general deletion engine. Current acquisition hierarchy is domain/receipt lock, producer namespace, sibling artifact generations sorted by device/inode. This is **not** a completed universal destination/recovery lock hierarchy. Descriptor mount identity, private ownership and existing disjointness checks remain required.

`dev_storage_references.shared_view` projects existing profile reference records, immutable owner, workspace, root, run, hold and replacement digests. It does not persist a competing registry. Summary/report/package/component copy-only derivative views retain their upstream protection; `SummaryAuthority.facts` adds the digest to existing P2 evidence and P3 exact-plan decision re-admission. `reference_status` holds shared reader or exclusive hold-writer locks. `dev_storage_real_case.readback` coordinates namespace and generation readers. Cache comparison and binding use ordered sibling locks; permanent reverse holds are preserved and inbound lineage checked. Cache facts deliberately keep reference_complete false until real external closure is established. No source mutation or new authority is granted by a view.

Actual participant integration remains incomplete: documentation/browser supported readers and retained reports (C5); audit/investigation and publication consumers (C5); controller/runtime service and retained-root consumers (C4); package promotion and release consumers and wheelhouse/installed tool readers (C6). Complete shared lifecycle/destination/recovery hierarchy, cross-producer reference/hold lineage, alias/mount and recovery-under-active-reference qualification remain C1/C7. A cooperative lock, empty hold list, stale PID or same-UID process scan is not proof of global closure. Preserve all unknown domains.

### C2 — Independent observations and resource accounting (partial)

The existing delegated Linux cgroup-v2 child accounting remains intact. `Scope.sample` now rejects OOM, process-limit and memory/process peak breaches in addition to CPU and sampled free-space/inode reserves. `verify_resources` rejects numeric peaks for the v1 shared-filesystem collector and rejects explicitly exact-required budgets. Logical bytes and observed allocated blocks are not peak allocation. There is no supported exact temporary, staging, archive/restore or aggregate allocation high-water collector in this session. Do not treat periodic sampling, sparse/compressed logical size, current quota occupancy or cgroup memory peaks as exact filesystem high-water. An independently reviewed mechanism with exact attributable high-water and admission/enforcement must be engineered before closure; no privileged fallback or guessed zero.

`dev_storage_synthetic_case.py` has a bounded role, distinct from execution authority: Q8-002 parent prepares a fresh private P3 synthetic fixture and exact archive plan, independently records owner/source/membership and disjoint destination, and later reads the archive and restored payload through existing descriptor primitives and archive verifier. The child invokes only the existing P3 manager with explicit synthetic approvals. Source/owner identity and content are compared before/after; unexpected entries in observed source, archive, restore and quarantine boundaries reject. V4 receipt explicitly binds synthetic observation to exact case/run/candidate/workspace, reviewed producer scope/profile/capabilities and signer; signing re-reads the retained fixture in the same private output directory. This does not qualify an actual producer or establish universal prohibited-effect coverage. Parent setup/readback is outside the child cgroup resource observation; full case accounting remains incomplete. Actual producer fixture receipts remain v3; historical formats are retained without granting a new v4 case description-only fallback.

Q11-002 exercises collector/resource verifier regression source, including unsupported exact measurement and original Git schema digest. Full independent operation effects for actual producer classes, mutation/recovery effects, exact attribution, full case resource enforcement and real/synthetic fixture closure remain C2/C8 source blockers.

Future Dev-PC prerequisites: exact candidate and reviewed private disjoint checkout/output; independently delegated cgroup parent with `POCKETLAB_P4_CGROUP_PARENT` and `POCKETLAB_P4_CGROUP_IDENTITY`; real capacity reserves and owned fixtures; independently administered signing key outside candidate; separate exact-storage accounting infrastructure when implemented. Keep incomplete scopes and evidence for review. No phone/NAS/production, automatic deletion, trust provisioning or activation. Q8-002 uses the existing `lite:dev:storage:p4:qualification:case` and `...:sign-case` interfaces; same retained output is mandatory for synthetic signing. Existing preflight/static/real-case/assemble tasks remain. New later-only targeted tasks: `lite:dev:storage:p4:c1:regression`, `lite:dev:storage:p4:c2:regression`, `lite:dev:storage:p4:c3:regression`. They are authored, not executed.

### C3 — Historical review and external anti-rollback (partial)

`historical_manifest` reads canonical trust and activation chains using existing bounded store primitives. For source-bound historical evidence it verifies original Git head/tree, policy, registry, schema-set digest and the signed evidence/case bundle at the original event time. Historical signer applicability and revocation scope are preserved. The bounded v2 review input adds the manifest and digest; `verify_migration_history` reconciles ordered trust/event chains, signer time, scope heads, generations and revocation with the exact state. The externally administered `Ledger.establish_reviewed_checkpoint` requires v2 history for a new migration, the independent review signature and explicit intent; v1 already-established checkpoints remain readable. Existing external SQLite atomic migration review/checkpoint transaction is reused. Same exact committed review/transition may be acknowledged idempotently; no ancestor rollback. No local-only fallback. Digest-only legacy histories lacking original source binding and histories beyond current review bounds (64 activation events, 48 KiB manifest) remain blocked for new migration rather than guessed.

`rotate_trust` validates dual signatures and explicit event digest; it resumes only the exact externally pending rotation and exact local predecessor/state, or acknowledges an identical already committed latest rotation. `Client.reconcile`/ledger commit likewise recognize only exact current checkpoints. Existing historical admission remains distinct from new activation. Full independently reviewed original historical profile/integration reconstruction, ordered per-event migration advancement and durable local progress/terminal reconciliation receipts, broader legacy source association and fault injection across every boundary remain C3 source work. The external trust service and signer are separately administered; local history digest is not independent review. No real provisioning, trust migration, key rotation or signing has occurred.

Operational prerequisites: reviewed external service source, separate service UID and private durable state, independently controlled signer, pinned service public key, verified historical Git objects and records, independent signed history review and explicit operator migration approval, independent rotation approval. Preserve mismatches and pending transitions for operator review. Never roll back external monotonic state to match source rollback.

### Reconciliation and source rollback

24 authored subordinate cases, 20 partial real operation scopes, eight actual producer observation lanes, zero newly activated capabilities. All seventeen P4 requirements and twelve original blocker identities remain in the canonical ledger, with C1–C3 contributions and outstanding dependencies; none is globally closed. P4-C4–C8 remain source engineering. Session 2 may consume the interfaces but must not assume C1–C3 complete; complete their unresolved architectural gaps before qualification-only handover. Reviewed forward revert commits in reverse dependency order are the source rollback mechanism. Restore neither external anchor sequence nor historical authorization; changed contracts/integration digest require review. No CI assessment/remediation or documentation generation performed.

**GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.**


## P4-C1 through P4-C3 continuation — source-only implementation

**PARTIAL SOURCE IMPLEMENTATION — NOT VALIDATED, NOT QUALIFIED.** This section supersedes earlier current-state counts and descriptions of missing foundations; the prior session remains historical evidence. Starting HEAD: `e75a8290dfb966bc5ed411bcbc465d08e2b10a77`. Source continuation through `950ef08ad1b399df9399288097259c5a9203a91b`. Prior PR description: [p4-pr-667-history-at-e75a8290.md](p4-pr-667-history-at-e75a8290.md).

### C1 — Shared lifecycle and reader coordination

The existing P3 manager now acquires domain, producer namespace, exact artifact(s), then external archive provider and internal quarantine/restore destination leases. Planning and observation use shared descriptor leases; apply and recovery require exclusive mutation coordination. Cache replacement pairs use deterministic physical inode order. The actual Q4 producer readback opens all selected namespaces before acquiring all artifact leases, rejects duplicate physical identity and rechecks namespace/path identity before returning evidence. Existing exact-plan re-admission, hold records, permanent reverse references, sensitivity protections and P2 advisory boundary remain authoritative. No external session or unmanaged reader is assumed absent. Actual component, promotion, audit/investigation and external consumer hooks remain C4–C6; full durable cross-producer dependency/active-reference and alias/mount recovery coverage remains C1/C7.

### C2 — Independent measured copy case and exact virtual allocation

Q8-002 and Q8-003 use separate source-owned before/operation/after commands under one reviewed cgroup-v2 scope and one elapsed/output budget. The parent retains the baseline and verifies the readback independently. Actual Q4 publication lanes also use the before/after collector. This is not arbitrary-process or host-wide accounting.

Q8-003 adds a narrowly scoped independent allocation filesystem. `dev_storage_allocation_fs.py` owns 4096-byte data blocks and inode charges in a private SQLite database; each visible mutation and its peaks are committed together. Sparse files charge only allocated data blocks plus an inode, rename transfers staging charges to published archive/restore roles, and an unlinked open inode remains charged until release. Hard virtual incremental limits: temporary 64 MiB, combined staging 64 MiB, archive/restore 128 MiB, aggregate 256 MiB. Virtual capacity is 4 GiB and 8192 inodes; reserve 2 GiB and 4096 inodes. The independent service requires 4 GiB available backing capacity at startup and samples a 2 GiB/4096-inode backing reserve during mutations. Backing-file/physical-host allocation, service CPU/memory and uninstrumented normal filesystem allocations are not exact virtual peaks.

`dev_storage_allocation.py` exposes a bounded independent signed Unix-socket control protocol; one case/run/source/scope is fixed, begin and finish responses are challenge-bound and carry the exact mount identity. An exact case requires a fresh separate-UID Linux FUSE mount, pinned independent Ed25519 allocation public key (not the qualifier key), and a private retained receipt directory disjoint from mount and checkout. The administrator must independently review the source and prepare a private empty backing directory, empty mountpoint, private key file (32 bytes), accessible protected socket parent, and scope JSON containing the exact review fields `qualification_run_id, case_id, source_head, source_tree, workspace, executor_id, producer_id, artifact_class, capabilities, profile_id` (case Q8-003). No automatic setup, package installation or mounting is authorized by a source-only implementation session. The source-owned later-only service command is:

```text
python scripts/dev/lite/dev_storage_allocation.py --state STATE_DIR --mount MOUNTPOINT --socket SOCKET_PATH --key PRIVATE_KEY_FILE --scope SCOPE_JSON --uid QUALIFICATION_UID --gid QUALIFICATION_GID
```

Run only under the separately administered non-root service UID, on an independently approved isolated Linux Dev-PC with reviewed FUSE3/pyfuse3/trio, explicit allow_other configuration, and cryptography dependency. Neither the service nor the qualifier may be root. The qualification review adds `allocation: {mount, socket, public_key}`. The case runner binds the signed baseline to the synthetic P3 filesystem exception; ordinary filesystem/provider and actual producer admission remain unchanged. Signed terminal allocation evidence is verified by `p4-allocation-proof.schema.json` and the v2 resource verifier; the signer re-reads the frozen terminal proof and fixture. Existing v1 resource receipts retain their explicit unavailable-exact disposition. No real producer, physical disk, NAS or production mutation measurement is claimed. Incomplete or uncertain mount/state is preserved; do not reuse it. Separate administrator-controlled teardown only after evidence review; no automated cleanup. Full actual-producer effects/resource attribution, independent service resource accounting and end-to-end mount qualification remain.

### C3 — Ordered migration and independent rotation consent

The external ledger derives a v3 checkpoint for initial trust and every reviewed historical rotation and activation/revocation event, deterministically sorted with per-scope predecessor checks. The entire ordered prefix and review commit in one SQLite transaction or none do. State reads reconstruct the prefix from the protected review and reject changed/incomplete prefixes. Exact retry acknowledges the same committed checkpoint only. The local reconciliation path re-observes historical state/source/tree and exact external checkpoint and persists a sealed terminal reconciliation receipt before admission of new transitions; historical recovery remains distinct. Original source-bound history additionally reconstructs integration/profile values from bounded original Git blobs using a restricted known expression grammar; no historical Python is executed. Unsupported historical expression forms and digest-only legacy records without reviewed source association remain blocked from new migration.

New trust rotation preparation/commit requires a separately administered signed review of the exact dual-signed event, old public key, workspace, current checkpoint and reviewed timestamp. The external service stores consent by immutable event digest. The later-only administrator command is `dev_storage_anchor_service.py authorize-rotation --state-dir STATE_DIR --workspace WORKSPACE --key-file KEY_FILE --rotation-review REVIEW_JSON --intent authorize-reviewed-rotation:REVIEW_DIGEST`. The review uses `p4-anchor-rotation-review.schema.json`, the existing external key, and the exact event/predecessor; it must be independently reviewed. A mismatched or stale approval cannot authorize another transition. Existing exact pending/committed retry remains; no automatic key generation, migration, rotation or activation. Broader legacy associations, all historical expression formats, exhaustive migration/rotation interruptions and independent execution remain pending.

### Current reconciliation

25 authored subordinate cases, eight actual producer observation lanes, 20 partial real operation scopes, zero newly activated capabilities. The canonical ledger preserves all seventeen requirements, twelve blockers and Q0–Q12. Q8-003 is a synthetic, exact virtual allocation case, not actual-producer coverage. C1–C3 have materially advanced but are not declared fully source-complete. C4–C8 remain engineering. No tests, compilation, static/schema checks, qualification, lifecycle operations, CI inspection/remediation, service provisioning, signing, migration, rotation, activation, generated-output reconciliation or release were executed. Existing targeted regression tasks include the newly authored allocator tests; they remain unexecuted. Source rollback requires reviewed forward reverts, never external trust state rollback.

**GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.**


## P4-C1–C3 continuation record — superseded by the current takeover record below

**P4-C1–C3 PARTIAL SOURCE IMPLEMENTATION — MANDATORY SOURCE BLOCKERS REMAIN.** This is the current source disposition; the previous PR description is retained in [p4-pr-667-history-at-ddcd8e76.md](p4-pr-667-history-at-ddcd8e76.md). Starting feature HEAD `ddcd8e7633d11da703207b0479ff39766ec86bd9`; source changes through `6dafa04dbd18e99be507a0864d3eb19a9bfa590e` plus this reconciliation commit. No source-complete declaration and no qualification-only handover.

### C1 — Actual cooperative consumer and writer integration

The existing P3 manager and registered authority remain the only lifecycle execution path. `consumer_read_leases` rejects overlapping nested namespaces as well as repeated physical identities. `PackageAuthority.publish_classification` acquires the exact artifact writer lock and independently re-observes its source owner and run-root identity before publication; the classification receipt grants no execution authority. Ordinary tool installation re-admits fixed install destinations and cache roots under the existing cache writer lease; ordinary `local_binary`, `locate_binary`, `version_matches` and `smoke_test` reject a managed generation reached through a resolved path or file-mount coordinate. Managed producer-only generation proof remains separate. No arbitrary filesystem scan or automatic tool adoption is introduced.

These checks protect participating code paths, not arbitrary external consumers, concurrent uncooperative same-UID writers, installed-environment internals or unknown bind/hard-link relationships. The current copy-only derivatives, permanent replacement reverse holds, source/destination coordination and fail-closed cache reference view remain. Durable cross-producer dependency identities, the remaining supported reader/writer hooks, full alias/mount and active-reference recovery cases are still mandatory C1/C4–C7 source work.

### C2 — Actual producer publication preservation and resource enforcement

Q4-001–Q4-008 now collect a v5 actual publication observation under the existing independent before/operation/after collector. `preserved_artifacts` uses shared ordered descriptor leases to inventory at most 32 pre-existing registered artifact roots, exact selected payload content/identity and bounded top-level metadata, including observed holds. The separately observed post-publication fingerprints must equal the baseline. The collector binds the observation into the receipt, the verifier checks the exact scope and baseline digest, and the independent signer re-observes the new producer payload and the prior registered payloads. For cache generations, protected proof directories are identity-bound only; their arbitrary internal files are not claimed to be exhaustively measured. Any changed or unsupported pre-existing artifact blocks collection/signing. This does not prove all effects outside the selected namespaces or authorize archive, restore, quarantine, retire or recover.

The existing delegated cgroup scope now rechecks memory.max, memory.swap.max and pids.max before/after attachment and throughout sampling; a memory.max event fails closed even when no OOM kill occurs. The v1 resource receipt remains sampled host capacity and attributable aggregate child-process counters, not exact physical storage high-water. Q8-002 and Q8-003 remain synthetic; the latter is exact **virtual fixed-block** allocation only. Actual-producer lifecycle effects, actual-producer attributable allocation admission/peaks, independent service resource accounting and physical backing attribution remain mandatory C2 engineering. The collector still explicitly rejects exact allocation for non-synthetic lanes. Do not reinterpret Q4 publication or Q8 synthetic evidence as real operation qualification.

### C3 — Reviewed historical association and durable migration progress

`p4-historical-source-association.schema.json` and `p4-historical-source-associations.schema.json` define immutable independent Ed25519-signed original-source associations: exact historical event/evidence digests, scope and binding, qualifier identity, event time, source commit/tree, original contract/manifest and supporting evidence digests. The manager `producer-anchor-history-associate` accepts only an exact signed set from a disjoint external file under the existing domain lock, before migration intent. The verifier reads bounded original Git objects and original local-only schema, reconstructs known historical integration/profile expressions without evaluating historical Python, checks the original digest-only envelope and signs nothing. Unknown formats or missing provenance are fail-closed unless independently supported and accepted by the exact signed association; supporting evidence digests identify independently reviewed external evidence and are not fabricated by the manager. Association digests enter the ordered external migration history; no new activation is granted.

`producer-anchor-migration-intent` verifies the independent exact ordered review and records sealed durable pending intent before offline external import. The v2 local terminal reconciliation receipt binds the exact intent digest, original historical association set, external anchor key, source head/tree and accepted checkpoint. A changed or missing bound intent prevents accepting that v2 receipt. Existing pre-intent v1 terminal receipts retain compatibility only without the new local association/intent records. Existing external atomic prefix replay, independently approved rotation prepare/commit and exact-current retry are retained. Further historical format compatibility, full end-to-end legacy provenance and interruption/rollback cases, and migration reconciliation continuity beyond the initial migration checkpoint remain source work. Independent review, signing, provisioning, migration/rotation and operational qualification are separate prerequisites and have not occurred.

Later-only command shapes (do not execute in this source-only session):

```text
python scripts/dev/lite/dev_storage_manager.py producer-anchor-history-associate --historical-associations /independent/reviewed-associations.json --intent associate-history:ASSOCIATION_SET_DIGEST
python scripts/dev/lite/dev_storage_manager.py producer-anchor-migration-candidate
python scripts/dev/lite/dev_storage_manager.py producer-anchor-migration-intent --migration-review /independent/reviewed-migration.json --intent record-migration-intent:REVIEW_DIGEST
# Independent administrator reviews and imports the exact ordered history using the existing external anchor service.
python scripts/dev/lite/dev_storage_manager.py producer-anchor-reconcile --intent reconcile-anchor:CHECKPOINT_DIGEST
```

These are documented command shapes, not an instruction to execute qualification or migration now. Exact externally reviewed inputs, isolated Dev-PC, trusted service/key separation and future independent checks are required. Never roll back external trust state to match a source revert.

### Reconciliation and qualification boundary

25 authored subordinate cases, eight actual producer publication lanes, 20 partial real operation scopes, zero newly activated capabilities. Q3-002, Q4-001–008, Q6-001 and Q11-002 are extended without executing or signing any cases. The canonical source ledger retains all seventeen P4 requirement identities, twelve blockers and thirteen scenario groups. All real scopes remain partial. C1–C3 still require source engineering; C4–C8 remain separately outstanding. No compilation, tests, lint, static/schema checks, CI inspection/remediation, runtime/device/NAS operations, signing, migration, rotation, activation, generated documentation or release was executed.

**CI ASSESSMENT AND REMEDIATION DEFERRED — NOT ASSESSED IN THIS SESSION.**

**GENERATED OUTPUT RECONCILIATION PENDING INDEPENDENT QUALIFICATION.**


## P4-C1–C3 takeover reconciliation — 2026-12-07

This section is the current authored source record for the Dev-PC takeover of PR #667. It supplements, and does not overwrite, the preserved historical PR descriptions. Current repository source, executable tests and generated outputs remain authoritative over this narrative.

### Current disposition

**P4-C1–C3 PARTIAL IMPLEMENTATION — MANDATORY SOURCE BLOCKERS REMAIN.** Focused Dev-PC validation passes for the implemented additions, but the mandatory C1–C3 completion gates are not all closed. No independent operational qualification, production activation, merge, release, Server Phone operation, NAS operation or privileged infrastructure provisioning was performed.

- **C1:** A durable descriptor-bound dependency registry now records publication, component, package, cache, replacement-lineage and active consumer relationships. Supported publication/readback paths bind exact producer and generation identities, and consumer sessions hold durable references across the real read window. Unknown external readers, full consumer-graph closure, alias and mount identity transitions, and changed-reference/interrupted-publication recovery remain protected or incomplete source work.
- **C2:** The independent lifecycle-effect observer validates exact P3 plan, receipt, source, destination and preservation effects for supported isolated fixtures. The eight actual producer lanes still provide publication observations rather than complete actual-producer lifecycle-effect and physical/backing-store allocation qualification. Resource and allocation evidence must not be promoted beyond those bounds.
- **C3:** The versioned reconciliation receipt and durable migration-lineage pointer preserve exact migration continuity across a later ordinary checkpoint transition. Broader historical-format reconstruction, exhaustive interruption/replay coverage and operationally independent migration or rotation remain incomplete or separately authorized work.

### Focused Dev-PC validation executed

The following repository-owned checks passed against the takeover working tree before final documentation regeneration:

| Command | Result |
| --- | --- |
| `task lite:dev:storage:p4:qualification:static` | `5 passed` |
| `task lite:dev:storage:p4:c1:regression` | `52 passed` |
| `task lite:dev:storage:p4:c2:regression` | `29 passed` |
| `task lite:dev:storage:p4:c3:regression` | `28 passed` |
| `task lite:dev:storage:p4:regression` | `138 passed` |
| `task lite:dev:storage:p3:regression` | `175 passed` |
| focused lifecycle-effect regression | `4 passed` |
| focused migration/trust/qualification regression | `13 passed` |

These are source and development checks, not independent qualification evidence. The final `task lite:docs:generate` and `task lite:docs:check` completed successfully. The repository-owned full gate `task lite:check` also passed against source commit `f64c4eb3104acf68a21536787602d8d096f27ad3`, with all 20 recorded gates passing. Its protected toolchain used the existing local Temurin JDK at `/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1` (`17.0.20.1`), together with Node `24.16.0`, Python `3.14.4`, Chrome `149.0.7827.102`, Playwright `1.60.0` and Task `3.50.0`. The full gate included `74 passed` documentation browser tests, `2 passed` accessibility tests and `62 passed` backend documentation tests. Warnings remain for protected validation receipts, stale Browserslist data, Redocly's existing 100 warnings, Vite/Storybook chunk sizes and the Material for MkDocs advisory; none changed the gate result.

### Authored source additions and boundaries

The takeover adds versioned contracts for durable cross-producer dependencies, independently observed lifecycle effects, migration reconciliation and migration lineage. It wires the dependency authority into supported publication and readback paths, adds consumer-session reference leases, binds replacement lineage, and adds focused adversarial coverage. It also corrects the duplicate terminal-publication error boundary, rejects empty preservation inventories as proof of a complete baseline, and enforces schema validation for migration reconciliation receipts.

The additions do not create a second lifecycle manager, grant production activation, treat a producer success message as independent effect evidence, treat Q8-003 virtual fixed-block accounting as physical storage proof, or infer that unknown readers are absent. Unsupported or unverified conditions remain protected and fail closed.

A final-head CI regression exposed an authority-boundary defect in the P3/P4 integration: the Q8-003 allocation-mount guard was being evaluated for ordinary P3 provider paths, and a producer authority could be selected without the required artifact-class boundary. The correction keeps the allocation guard behind the explicit allocation binding, preserves P3 provider-owned rejection for ordinary non-local paths, and permits the legacy no-class summary lookup only inside an initialized repository evidence domain. The P3 and P4 regression suites above pass after this correction. This fixes integration behavior; it does not establish actual-producer physical allocation proof or close the remaining C1–C3 gates.

### Qualification and operational boundary

The canonical source ledger continues to preserve all seventeen P4 requirement identities, all twelve blocker categories, Q0–Q12 and the existing producer/case identities. C4–C8 remain separately outstanding. Independent review, signing, allocation-service/FUSE provisioning, production trust transitions, lifecycle activation, device/NAS operations and release publication remain outside this source-engineering validation.


## Increment 1 C1-A — actual consumer and durable dependency closure — 2026-12-07

This addendum records the bounded Increment 1 implementation at source commit
[`31d73d4f7b6b1f497622b67575fd69cf39a1f453`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/31d73d4f7b6b1f497622b67575fd69cf39a1f453).
It supplements the preserved P4-C1–C3 takeover records and does not declare
global C1, C2 or C3 completion.

### Source closure

The source-derived consumer census in
[`p4-consumer-census.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/31d73d4f7b6b1f497622b67575fd69cf39a1f453/contracts/dev-storage/p4-consumer-census.json)
keeps Q4-001 through Q4-008 tied to the executable lane definitions in
`dev_storage_real_case.py`. The supported bounded consumer path is:

```text
real_case.readback / preserved_artifacts
    → consumer_read_leases
    → durable dependency_authority.consumer_scope
    → exact producer/run/artifact/generation/profile/workspace identity
    → existing P2 admission and P3 exact-plan re-admission
```

The dependency authority now provides immutable, semantically checked direct
and reverse relations, unique acquisition instances, exact durable releases,
bounded multi-artifact transactions, recoverable partial transaction state,
single-snapshot status projections, bounded registry capacity and tamper
detection. Publication alone leaves `reference_complete` false. Only an
explicit bounded-cooperative coverage relation can establish that projection;
active, retained, interrupted or unresolved references remain mutation-blocking,
and `execution_authorization` remains false. Unknown or unmanaged readers are
not inferred absent.

P3 consumes these facts through `Manager._dependency_reasons` for ordinary
producer paths and recovery preparation. This is an admission/reconciliation
constraint only; it does not create a second lifecycle executor or grant
execution authority.

### Focused Dev-PC evidence

The following checks passed against the source tree above. Pytest processes
used distinct basetemp directories because the repository fixture owns a shared
default scratch location.

| Check | Result |
|---|---|
| `task lite:dev:storage:p4:c1:regression` | `62 passed` |
| `task lite:dev:storage:p4:qualification:static` | compile passed; `5 passed` |
| dependency-authority suite | `15 passed` |
| producer and real-readback paths | `40 passed` |
| P3 execution and recovery paths | `31 passed` |
| changed-module compilation | passed |
| four authored contract JSON documents | parsed successfully |
| Temurin JDK | `/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1`, `17.0.20.1` |

The broad `task lite:check`, `task lite:docs:generate` and
`task lite:docs:check` gates were intentionally not run in Increment 1; they
are reserved for the final documentation/gate increment. No generated
projection was manually edited or regenerated here.

### Remaining boundary

C1-B filesystem alias and mount identity hardening, crash/stale-session
recovery and changed-reference interruption matrices remain separate source
work. Actual producer resource/lifecycle-effect accounting, historical
compatibility beyond the supported bounded path, C4–C8 engineering,
independent qualification, activation, merge, release, Server Phone and NAS
operations remain pending or prohibited.

## Increment 2 C1-B — filesystem identity and reference recovery — 2026-12-07

This addendum records the shared C1-B implementation on top of the verified
C1-A bounded consumer integration. It preserves the existing P2 policy and P3
exact-plan lifecycle authorities; it does not add a lifecycle executor or grant
execution authorization.

The implementation is published in
[`1084b2098b74f3d27dbbf0513a111c236eaa852e`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/1084b2098b74f3d27dbbf0513a111c236eaa852e),
tree `00451817668a8117bef088e1ab38e849c434920b`.

### Source closure

The supported bounded path now binds coverage to the executable consumer census
and its checked-in contract. `record_reference_coverage()` rejects arbitrary
participant lists, records the census digest in the coverage lineage, and
`target_status()` invalidates coverage when the source-derived scope changes.
Publication alone remains incomplete, unknown external readers remain
protected, active or retained references remain mutation-blocking, and
`execution_authorization` remains false.

Consumer acquisition and release now have immutable durable phase records under
the dependency registry: prepared, active, release-prepared and released.
Each phase binds the exact relation participants, acquisition session, process
start identity, process group/session, boot identity and bounded scope. A
prepared or uncertain transaction remains unresolved after process restart.
Process-only sessions cannot be cleared merely because a PID disappeared;
process-group reconciliation requires exact same-boot terminal evidence and is
idempotent for the original transaction. No age-based cleanup is used.

Filesystem coordination now rechecks parent and artifact descriptor identity,
sorts lease acquisition by mount/device/inode, rejects physical aliases,
rechecks all leased descriptors before consumption, and verifies each owner
root identity against the descriptor actually held. The existing domain →
namespace → artifact/dependency → destination → exact-plan re-admission → P3
ordering remains authoritative.

The P3 plan observation identity and recovery observation digest now include
the current exact dependency snapshot. A changed coverage, active-reference,
unresolved-transaction or unavailable-authority projection therefore invalidates
the old plan during re-admission/recovery instead of being silently rebound to
historical approval.

### Focused Dev-PC evidence

| Check | Result |
|---|---|
| `task lite:dev:storage:p4:c1:regression` | `69 passed` |
| `tests/dev/test_dev_storage_p4_c1b.py` | `7 passed` |
| `task lite:dev:storage:p3:regression` | `175 passed` |
| actual producer readback/effect suites | `13 passed` |
| changed-module Python compilation | passed |
| local Temurin JDK | `/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1` — `17.0.20.1` |

The C1-B regression includes a separate subprocess interruption that leaves a
durable prepared transaction, verifies protective unresolved status after the
child exits, rejects uncertain process-only reconciliation, and exercises
hard-link and symlink alias rejection. The P3 regression was run serially
because its legacy fixture owns a shared scratch namespace; a parallel
diagnostic invocation was not treated as validation evidence.

The Increment 2 contract explicitly defers `task lite:docs:generate`,
`task lite:docs:check`, and `task lite:check`; none is claimed as executed in
this addendum. Generated documentation remains a projection for the later
finalization increment.

### Remaining boundary

This closes the shared bounded C1-B filesystem/reference recovery source scope,
not all P4. C2-A actual-producer resource and lifecycle-effect accounting,
C3 historical/anti-rollback completion, C4–C8 producer-specific work,
independent qualification, activation, merge, release, Server Phone/NAS
operations and privileged infrastructure remain pending or prohibited.

## Increment 3 C2-A — actual lifecycle effects — 2026-12-07

This addendum records the C2-A source implementation on top of the verified
C1-B filesystem and reference-recovery boundary. It preserves the existing
P2 policy and P3 lifecycle manager as the only lifecycle execution authority.
It does not activate production operations or convert development evidence into
independent operational qualification.

### Implemented source boundary

The implementation binds a test-only, qualification-scoped execution context
to one exact case, producer, artifact class, profile, operation, source
commit/tree, full contract digest and private case workspace. The context is
signed with a disposable development key, has an expiry and single-use
consumption, rejects production roots and cannot grant activation. Ordinary
producer admission remains unchanged outside that context.

Actual lifecycle cases now enter through
`scripts/dev/lite/dev_storage_real_lifecycle_case.py`. The adapter runs the
existing registered producer entry point, performs descriptor-bound readback,
records source-derived bounded reference coverage, then uses the existing P3
`Manager.plan()`, approval, exact-plan re-admission and `apply()` path. It does
not implement a second filesystem executor.

The lifecycle observer now records independent before and after state, exact
source/destination identity, member and content observations, archive
verification, operation-specific effect state, original/recovery lineage and a
complete protected-artifact preservation envelope. A supplied empty or legacy
preservation list is not accepted as proof. Publication evidence, lifecycle
effect evidence, resource evidence, signatures, qualification and activation
remain separate evidence types.

The catalog preserves the original 25 cases and adds executable bindings for
actual lifecycle and recovery coverage (`Q8-004` through `Q8-027` and `Q9-002`
through `Q9-011`). All eight existing producer lanes and all twenty registered
operation scopes remain represented; unsupported cache, raw-evidence,
production and retained-artifact transitions remain protected.

### Verified actual development execution

At source `2737fa27fc0a52662c8a42bf145fd0514e28a9e6`, tree
`46861356a84a221f01ae0a88c95a51d0264fc37d`, a fresh independent clone ran the
actual `security-assurance` producer for a sanitized validation summary. The
case published run `b765082fde30a99cc7f6cd41d688411c`, then executed an
authorized P3 archive with plan `2ff1e124b7b985f81b60649b2643f66e213400a77a8a6c03b2afa2c64ed16d26`
and approval
`19692e98e80a2f4a369d1202243f8679502f6a1b12a53cf47d3d01c901e577a1`.
The terminal result was `completed` / `archive_published`; the independently
bound observation digest was
`3cdebe1a9324f2dc2ec48de6a62b3cb58763fcda13406b7c595845ccbe06d891`, and the
publication digest was
`d56bfd3db9065d6ee10ba0338bf25257f3334a9b96a7d8fd949b63ce5e6f354c`.

This is bounded Dev-PC fixture evidence, not independent operational
qualification. The remaining actual producer lanes, restore/quarantine/
retirement variants and controlled interrupted recovery cases remain source
implemented but unexecuted in this increment. C2-B still owns actual allocation,
peak, backing-store, service-resource and whole-case accounting. C3 and C4–C8
remain separate work. Local `task lite:docs:generate`, `task
lite:docs:check` and `task lite:check` remain intentionally deferred; no
generated projection was manually changed.

## Increment 4 C2-B — bounded actual accounting — 2026-12-08

This addendum records the forward-only C2-B source integration starting from
feature HEAD `f9d1bf8cd5a9e4a651ce941d36aa49d82527ad69`. It preserves the
historical C2-A partial disposition above and does not claim shared C2 closure,
independent operational qualification or production activation.

### Accounting boundary

Actual lifecycle cases now have a versioned
`pocketlab-lite.p4-case-resources/v3` resource record. The record binds the
qualification case and run, source commit/tree, registered producer/profile,
operation, artifact generation, private workspace, cgroup resource scope,
initial and terminal filesystem observations, lifecycle-effect digest and the
final resource identity. `dev_storage_case_runner.py` finalizes this evidence
only after the existing P3 effect has been independently observed; an open or
incomplete accounting snapshot cannot be signed as a successful case.

`dev_storage_actual_accounting.py` uses the existing descriptor-bound
`dev_storage_fs.measure()` boundary on private local `ext4` roots. It reports
logical and filesystem-allocated block observations separately, tracks initial
and terminal root inventories, samples temporary/staging/archive transitions,
and records a `sampled_transition_high_water` peak. It does not relabel a
virtual allocator counter or a host free-space delta as physical allocation.
The evidence explicitly records that device-level physical backing,
metadata/journal allocation, open-but-unlinked retention, shared service
overhead, reflink/shared-extent attribution and continuous reserve enforcement
are unsupported without a dedicated reviewed boundary.

The exact filesystem boundary covers the case-owned producer state,
temporary/staging state, configured archive/restore root and the case-owned
evidence-output root. The independent signer re-reads that same terminal root
inventory. Cgroup output and capacity safeguards remain distinct observations;
collector preparation, signer CPU/memory and continuous peak enforcement are
still outside the delegated child boundary. This limitation is deliberate and
fail-closed rather than an implied complete whole-case allocation proof.

The reviewed qualification context may carry a separately trusted accounting
authority identity, including its public-key identity and exact boundary. The
authority is verified before it is embedded in the context and is compared
again during signer readback; it cannot be self-declared by the producer or
executor. Lifecycle observations also bind the exact artifact generation, not
only the producer run. The resource record explicitly reports
`delegated_child_processes_only` until a complete reviewed case boundary is
available, and lifecycle qualification rejects that coverage status rather
than treating child-only cgroup evidence as whole-case enforcement.

The existing Q8-003 synthetic exact virtual fixed-block allocation contract is
unchanged. Virtual allocation, bounded local filesystem blocks, device-level
physical backing allocation and independent allocation-service resources are
separate evidence types and cannot substitute for one another.

### Resource and authority integration

Lifecycle resource scopes now carry the accounting scope through actual
producer publication, P3 lifecycle execution, independent terminal
observation and preservation verification. One monotonic case deadline is
propagated through those phases. Existing cgroup CPU, memory, swap, process,
output and capacity checks remain authoritative; changed or unavailable limits
remain protective. Qualification-only context, P2/P3 admission, C1 reference
protection, signer readback and activation boundaries are unchanged.

The source contracts reject a physical or shared-service claim without its
independent authority, reject an unfinalized actual accounting record, require
the exact action/artifact/state/effect binding, and preserve historical v1/v2
resource and Q8-003 evidence semantics. The new
`p4-independent-accounting-proof/v1` verifier rejects self-declared,
mis-bound, incomplete and replayed physical/service proofs. The C2-B case task
and the established C1, P3, P4 and static tasks exercise these boundaries.

### Development validation and remaining prerequisites

The final focused serial validation for this increment recorded:

| Check | Result |
|---|---|
| `task lite:dev:storage:p4:c2:regression` | `40 passed` |
| `task lite:dev:storage:p4:c1:regression` | `69 passed` |
| `task lite:dev:storage:p3:regression` | `175 passed` |
| `task lite:dev:storage:p4:regression` | `170 passed` |
| `task lite:dev:storage:p4:qualification:static` | compile passed; `5 passed` |
| Contract JSON and schema validation | `231` files parsed; `60` schema metaschemas valid |
| Actual accounting fixture tests | `10 passed`; finalized readback, exact effect/generation binding, deadline, trusted-authority proof, child-only boundary rejection and Q8-003 separation |

No fresh actual-producer accounting case was executed on this Dev-PC because
the required delegated writable case cgroup (`POCKETLAB_P4_CGROUP_PARENT` and
its exact identity) is not available to the unprivileged user. The repository
correctly fails closed with `P4_CASE_RESOURCE_DELEGATION_REQUIRED`; no cgroup,
mount, quota or privileged accounting service was provisioned. Even if a
child-only cgroup were supplied, its `delegated_child_processes_only` evidence
would be rejected for lifecycle qualification until collector, evidence and
signer phases are covered by an explicitly reviewed complete-case boundary. No
authorized independent physical backing-store or service-accounting boundary
is available, so those properties remain unvalidated rather than inferred.

The C2-A carry-forward remains explicit: all eight lanes and twenty registered
scopes stay cataloged, but broader actual-lane execution, interrupted recovery,
independent operational signing and mutation qualification are not converted
to PASS by accounting tests. C3 and C4–C8 remain separate work. Local
`task lite:docs:generate`, `task lite:docs:check` and `task lite:check` remain
deferred; generated projections were not manually edited.

## Increment 4 C2-B source-closure continuation — 2026-12-08

This continuation preserves the earlier C2-B partial record and documents the
completion order used to establish shared C2 source closure for the supported
bounded path. It does not grant operational qualification or activation.

Prepared archive-reference readback is now a read-only observer phase: it does
not sample the mutable reference transaction registry while durable read leases
are held. Failed actual-accounting snapshots cannot be emitted with a v3
schema version and v1 fields. The qualification-only authority admits the
exact reviewed summary restore action, and the bounded C2 task now includes
the existing C2-A effect and qualification suites.

A fresh isolated security-assurance producer case exercised the real producer,
the existing P3 archive/restore path, independent before/after effect
observation, protected-artifact readback and the complete delegated case
resource boundary. Q8-012 archive and Q8-013 restore both passed with finalized
v3 resource evidence; Q8-013 passed test-key signer readback. The resulting
local accounting is descriptor-bound ext4 filesystem-block observation with
sampled transition high-water semantics. It is not a physical backing-store,
metadata/journal or shared-service proof.

Accordingly, shared C2 source engineering is closed for the implemented
bounded local path: the actual-producer adapter, P2/P3 lifecycle authority,
independent effect observer, actual accounting scope, whole-case resource
boundary, external physical/service proof verifier and fail-closed evidence
integration are present and regression-covered. Physical/service attribution,
continuous enforcement-grade peaks, broader actual-lane and interrupted
recovery execution, independent operational signing and C3/C4-C8 remain
separate validation or engineering work. Q8-003 remains synthetic virtual
allocation evidence. Local `task lite:docs:generate`, `task lite:docs:check` and
`task lite:check` remain deferred; no generated projection was hand-edited.

The final fresh cases were bound to source `7d784048265212febf411e548428561eb9d145e1`,
tree `52fe44f74309309f0adfb1a36d4cad355d5625b7` and qualification run
`cf006afd92da402c828b9201649da35f`. Q8-012 archive completed with operation
`7dc0f64426a8f31e69851eec140463984a5fb89a116f17bcedbb117ceda4c358`,
`303104` bytes sampled aggregate incremental peak and complete-case resource
coverage. Q8-013 restore consumed that exact producer generation and completed
with operation `b87975df15a25bc9006efe3e3461432fbd474aab4964b376382a646a3e2d7c53`,
`270336` bytes sampled aggregate incremental peak and complete-case coverage.
Both operation-specific preservation observations were verified and both
development test-key signer readbacks passed; neither test key nor local ext4
block sampling is independent operational physical/service authority.

## C2 remaining source continuation — dedicated accounting protocol (unvalidated)

The owner-approved profile revision and current final-head qualification are
recorded in [P4 C2 Standard baseline — scope rationalization and closure record](p4-c2-standard-closure-2026-12-08.md).
That additive record preserves this historical high-assurance continuation,
defines the native WSL2 Standard profile, retains Enhanced as optional and
fail-closed, and does not begin C3. It is the current source/qualification
disposition for the revised C2 acceptance contract.

Starting HEAD `7cb6cd3f9cbc5661308ba64db4a89f546d3b6e0a`, tree `63883edba08f93e030bb8df12d7f03860267dd95`. Added an independently signed begin/recover/finish transaction interface, reviewed mount/storage and exact case binding, exclusive category peak semantics, capacity and reserve rejection, residual allocation/process rejection, and terminal replay/conflict handling. Local sampled ext4 blocks and synthetic Q8-003 remain separate. Legacy terminal-only proofs cannot satisfy mandatory allocation-time enforcement. The existing case runner rejects mandatory physical/service cases before collection because no independent transport is provisioned. The interface is not a quota implementation or evidence of operational enforcement.

The transaction verifier is a source building block, not completed C2 closure: protected trust and external transport, durable service journal, complete terminal receipt/approval/preservation readback, dual physical/service proof composition, broader actual producer interruption/recovery cases and operational qualification remain prerequisites. No production capabilities activated. No tests, CI, builds, generators or qualification executed. Focused source test task: `task lite:dev:storage:p4:c2:authority:regression` (deferred).

## C3-A historical and migration source continuation — 2026-12-10

The [C3-A source continuation](p4-c3-a-source-completion.md) records partial source engineering and mandatory remaining gaps. Standard C2 remains historically closed at its original source. The existing external anchor, activation and P3 recovery paths are retained; signed origin readback now binds later checkpoints to the original migration. Historical v2 evidence is read against original Git objects and an actual bounded case bundle. Unproven source-unbound evidence blocks migration; no historical record grants new authority. Coordinated client/service upgrade, independent trust prerequisites and local qualification remain pending. See [C3-B Codex handover](p4-c3-b-codex-handover.md). No validation was executed.

## P4 Stage 2A — bounded producer integration (2026-12-11)

[Stage 2A source checkpoint and mandatory Codex takeover](p4-stage-2a-c4-c6-codex-handover-2026-12-11.md) supersedes stale current-status summaries, not historical records. C1-B and original C2 Standard evidence remain at their original bounded identities. C3 Standard closed at executable source `27a73f828a4a489850071009ecde5275b69b879a` under automated development review, not operational trust. C4 fixed protected component inventory, C5 derivative publication and validation source rechecks, C6A package classification/reference and release namespace guards, C6B exact replacement dependency checks are partial source integration only. Existing P2/P3, C1–C3 authority, resources and effect observations remain unchanged. All actual C4 and C6B cases, including archive/restore, are Enhanced-required under the current catalog; do not relabel. C5/C6A Standard source completion and qualification pending. See canonical reconciliation increment 18 for 36 deliverables, 20 scopes and detailed backlog. No validation executed; generated output reconciliation pending Codex finalization. execution_authorization=false; operational_trust=false.

## P4 Stage 2B — C4–C6 implementation and targeted validation (2026-12-11)

[The Stage 2B implementation and validation report](p4-stage-2b-c4-c6-implementation-validation-2026-12-11.md) records the bounded Codex takeover. The executable source candidate is `20cdb05174479e193c79854daff23fcf5458d3d3`, tree `934121fc5f3fbbf141501d908045b8b242b4717f`. C4 controller/runtime source engineering and targeted synthetic validation are complete within the authorized scope, while actual Enhanced qualification remains deferred. C5 documentation/browser/assurance and C6A package source engineering and targeted validation are complete, with formal Standard qualification pending. C6B source engineering and synthetic validation are complete, while actual GitHub/PyPI cache operations remain Enhanced-deferred and fail-closed.

The focused lanes passed: C4 `17`, C5 `33`, C6 `35`, release-package `23`, package/cache/dependency set `76`, C1 `74`, C2 authority `17`, C3 `60`, compatibility/authority set `54`, and qualification-selection tests `8`. The current catalog remains 59 cases / 20 scopes / 39 Standard / 20 Enhanced. The exact combined Standard selection contains 39 cases and is prepared but not executed. No actual Enhanced case, broad repository gate, production/device operation, or operational signing was performed.

[The Stage 2C Standard qualification handover](p4-stage-2c-standard-qualification-handover-2026-12-11.md) defines the exact source-bound preflight, case selection, evidence, review, cleanup and Enhanced exclusions. The requested qualification-evidence archive was not run: formal C4–C6 qualification is not complete, so the archive precondition fails closed. No NAS archive copy was created and no local evidence was deleted. `execution_authorization=false`; `operational_trust=false`.

## P4 Stage 2C — Standard qualification attempt (2026-12-11)

[The Stage 2C qualification report](p4-stage-2c-standard-qualification-2026-12-11.md) records the first current-source execution of the 39-case Standard profile. Candidate source `1f15b23ea628b994a9b380f68f9c6d46b7f106ac` / tree `9acdf1c0862e8cc6c8b864a42fe5be00dfe85967` and current contract/catalog identities were verified before execution. The run `80c1221ce11b431bb4d843b8a3697e91` individually verified 20 current-source receipts, including the four Standard producer publication cases Q4-001 through Q4-004, and executed zero Enhanced cases.

The run stopped fail-closed at mandatory Standard historical-compatibility case Q8-003. Its exact virtual fixed-block contract requires a separately reviewed fresh separate-UID FUSE allocation service, signed allocation socket, independent public key, and reviewed delegation boundary. Those prerequisites are not available or authorized on this Dev-PC. The source rejects the missing allocation review with `P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED`; a local allocator unit fixture cannot substitute for the required independent mount/service evidence. The remaining 18 Standard lifecycle/recovery cases were not started, so no aggregate Standard result or read-only replay exists.

The partial evidence and failed-run checkout remain local and preserved for diagnosis. The journal read-only check found four released reservations and no active reservations; no current qualification process remained. No NAS was accessed, no archive or `.partial` archive was created, and no local evidence was deleted. Formal Standard qualification is `BLOCKED — Q8-003 PREREQUISITE UNAVAILABLE`; Enhanced remains `DEFERRED — UNQUALIFIED — FAIL-CLOSED`, with both authority flags false.
## P4 Stage 2C continuation — Q8-003 allocation and C4–C6 Standard closure (2026-12-13)

The owner-approved Option B continuation completed the missing Q8-003 Standard allocation boundary and then executed a fresh exact-source aggregate qualification. The executable candidate was `f7e8bca0c63c10ccf4bfd67d91c73a4e232d9e24`, tree `cca72be6a01ed6087d99d18aeb0c366bce15f17e`, with contract digest `6475e671fe2f38c9a254ca147d4b7ab42b8e6a25ab7fadbe9a4b8bc219e0e41f` and catalog digest `4bc1bc9991e8dba7c12e51ad6add682793426dc5383bcdcd16200c862315dce9`.

Standalone Q8-003 run `c7df099d8d3c4231900670eb4cd006d3` completed as `Q8_003_STANDARD_QUALIFIED`. It verified the separate non-root allocation service, fresh FUSE mount, reviewed public-key binding, signed baseline, terminal-frozen allocation proof, exact virtual fixed-block peaks, source preservation, archive integrity, restore equivalence and independent terminal readback. The service, mount, disposable identity and run-owned resources were cleaned under the existing authority. Host physical backing allocation was not measured.

Fresh aggregate run `ec914ff3c03f42d293621134921537f5` completed with `STANDARD_DEVELOPMENT_QUALIFIED`: 39 Standard cases required, 39 completed, zero failed, zero missing; 20 Enhanced cases excluded and zero executed. The aggregate reviewer was the deterministic `automated-development-reviewer`; it is not an independent human or operational authority. Receipts, independent effects, resources, recovery lineage, journal reservations, protected-domain observations and cleanup were reconciled. Execution authorization, operational trust and qualification grant remain false.

The qualified Standard scope covers C5 documentation/browser/assurance and C6A managed compressed packages. C4 controller/runtime and C6B managed-cache actual operations remain Enhanced-deferred; only their applicable Standard compatibility/shared evidence is included in this closure. The full additive reconciliation is recorded in [P4 Stage 2C increment 21](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json), including all 36 deliverables, their 36 S2B associations and all 51 gate dispositions. The prior blocked run `80c1221ce11b431bb4d843b8a3697e91`, its evidence, checkout and scratch remain preserved.

The current qualified evidence is retained locally under `/home/dj/p4s/stage2c-standard-20261212T235258Z-r9`. NAS access and external archival were not performed. Stale inactive rebuildable qualification checkout/scratch artifacts were removed only after exact ownership, process and mount checks; no historical evidence or unrelated processes were deleted. P4-C7/P4-C8, Enhanced assurance and operational qualification remain outside this closure.

## P4 Stage 3 — C7–C8 Standard development closure (2026-12-13)

The additive [Stage 3 C7–C8 closure report](p4-stage-3-c7-c8-standard-closure-2026-12-13.md)
records the final current-source development qualification. The exact
executable source is `75113ace2a273516a4502db3baac544eb652ee49` with tree
`2010c0ec5bb7d63242f90f5de256c3eaccc5671f`. The fresh run
`9dedc5d828604403896e894c933a0908` completed all 39 mandatory Standard cases,
with zero failures and zero missing cases. Twenty Enhanced cases remained
excluded and zero Enhanced operations executed. The aggregate and its
read-only replay both verified source, contract/catalog identity, receipt
integrity, independent effects, resource observations, recovery lineage,
protected domains, journal, reservations, review completeness and cleanup.

Stage 3A found the existing P3 exact-plan manager, C1 dependency/reference
authority, P3 recovery authority and receipt/effect boundaries sufficient for
the applicable Standard path. C7 therefore required current-source execution,
concurrency, fenced recovery and idempotency validation rather than a
competing lifecycle implementation. Q9-002, Q9-003, Q9-004, Q9-005, Q9-010
and Q9-011 exercised the applicable Standard recovery lanes. Unknown external
readers, managed-cache operations, controller/runtime actual operations and
uncertain lineage remain fail-closed.

Fresh Q8-003 proof used the existing separate service/FUSE allocation boundary
and records committed virtual fixed-block allocation: 4096-byte blocks,
4294967296-byte virtual capacity, 520192-byte aggregate peak, 28672-byte
archive/restore peak, 20480-byte staging peak and 192 allocation mutations.
The terminal disposition was `terminal-frozen`; host physical backing
allocation was not measured. Execution authorization, operational trust and
qualification grant remain false.

Historical custody was reconciled separately in the
[Stage 3 archive-custody report](p4-stage-3-historical-archive-custody-2026-12-13.md).
Increment 21's earlier local-retention statement remains unchanged as a
historical record; the later verified NAS archive state is additive. The
canonical current-state reconciliation is the additive Increment 22 in
`p4-source-reconciliation.json`; historical C1–C6 qualification identities,
failed-run evidence, deliverables, backlog associations and gate identities
remain preserved.

## P5 Stage 1 — maintenance implementation handover

**Disposition: follow-up source implementation authored; independent qualification and residual Stage 1 boundaries pending.** The developer-only coordinator reuses P2 policy/adapters and P3/P4 exact plan authority. It cannot create operational trust, standing authorizations, activation or qualification grants. P4 historical Standard evidence remains historical; Enhanced is deferred. No historical data or NAS effects are authorized.

### Developer interface

| Task | Result |
| --- | --- |
| `lite:dev:storage:maintenance:observe` | Bounded advisory observation and latest report; no lifecycle effects |
| `lite:dev:storage:maintenance:assisted` | Current exact archive proposals when existing P3/P4 authority admits them; separate explicit approval remains required |
| `lite:dev:storage:maintenance:automatic` | Truthful blocked/deferred result with no effects when standing authority is unavailable |
| `lite:dev:storage:maintenance:status` / `:preview` | Read-only cached status / fresh advisory preview |
| `lite:dev:storage:maintenance:pause` / `:resume` | Local pause/resume of future runs, not force interruption |
| `lite:dev:storage:maintenance:schedule:enable` / `:disable` / `:status` | Explicit optional user-level timer setup, stop future scheduling, or status |

All three modes dispatch through `dev_storage_manager.py maintenance run --mode MODE`. JSON is the CLI default; mode tasks select terminal text. Exit 0 means success/no work/deferred observation, 2 means invalid/error/blocked, and 3 means recovery required. Always inspect the reported outcome and reason code. In particular `P5_STANDING_AUTHORIZATION_UNSUPPORTED` is not an authorization.

An assisted plan may be exported with `maintenance export-plan --plan-id PLAN_ID`. Keep its exact JSON private, select the exact producer, artifact class, run, local archive root and plan digest from that proposal, and use the existing P3 `apply --preview` readmission path. Any later `approve` and `apply` remain distinct, explicitly authorized P3 actions using the exact intent and issued approval ID. This handover does not authorize applying plans. Do not use an old plan after source, policy, profile, reference or activation changes.

### Review ages, pressure and protections

Retention values are review thresholds, never automatic removal instructions.

| Class | Previous days | P5 days |
| --- | ---: | ---: |
| Abandoned scratch | 3 | 1 |
| Regenerable scratch | 7 | 2 |
| Routine reports | 14 | 3 |
| Failed diagnostics | 30 | 7 |
| Reusable cache | 30 | 7 |
| Qualification environment | 90 | 14 |
| Metadata | 180 | 30 |

Successful scratch cleanup continues to belong to the producer. Holds, absent artifacts, protected historical archives, unknown identities, active dependencies, unresolved recovery and missing authorization are not overridden by age. Existing budgets are unchanged. Physical backing, guest, source, destination and NAS are distinct; an unknown observation is not zero and physical host savings are never inferred from guest allocation. P2's partial metadata adapters cannot prove complete managed allocations. P5 measures only selected owner-bound derivative roots using bounded stat-only observations, excluding overlaps and inode aliases; the allocation lower bound is distinct from reclaimable bytes. Assisted mode may use the exact P4/P3 policy decision for independently re-observed candidates. P2 still separates protected and managed storage. The managed-pressure result remains unknown where coverage is incomplete; a verified lower bound can prove high pressure, never low pressure. Configured local destination pressure and separate inode pressure are observed without granting lifecycle authority.

### Bounded state and scheduling

`contracts/dev-storage/p5-maintenance.json` defaults to Observe with automation and schedule disabled, an empty allowlist, 100 metadata candidates, 10 proposals, 30-second cooperative observation budget, 60-second dirty coalescing, daily and weekly intervals. The private `.pocketlab-dev/storage-p5` namespace holds a replaceable latest record, workspace/policy-bound local config and bounded advisory dirty hints. Latest record cap is 4 MiB; local configuration and hints are each capped at 16 KiB. No history database or persistent worker is introduced. Existing P3/P4 evidence is not pruned. The cursor and hints are not proof of complete inventory.

The optional systemd user service and timer are rendered only on explicit setup; no installation, timer run, linger, WSL wake or sudo is authorized here. One-shot Observe uses the repository venv and same coordinator. Daily scheduling combines a persistent calendar timer with a 24-hour activation interval and a durable scheduled timestamp independent of manual runs. Weekly extended review is a bounded attempt, not a guarantee of complete inventory. Dirty revisions are bound to continuation cursors; a changed revision restarts that namespace's page. Existing directory lease coordinates manual and timer invocations; disable stops future scheduling rather than killing in-flight work. When systemd is unavailable use manual Observe. Status and preview do not create maintenance state.

### Admission boundary and S1-G01–S1-G04 follow-up

The previous opt-in always-blocked admission seam has been replaced at the actual repository producer entry points. A private, schema-bound single reservation slot at `.pocketlab-dev/storage-p5/admission/reservation.json` serializes P5-managed high-impact producer admissions in a workspace. It binds workspace, producer, exact run scope, path digest, filesystem identities, source head/tree, policy, peak allowance and reservation identity. Capacity observations use existing P3 local and WSL backing-volume adapters and the P4 Standard application-level formula. P3 apply is coordinated with the same admission gate. An exact P4 Standard development case can reuse its already executing journal reservation after source, case, producer and filesystem-boundary revalidation; no operational activation or qualification is issued.

| Producer | Conservative planned additional bytes | Planned inodes |
| --- | ---: | ---: |
| Docs / browser | 8 GiB each | 200,000 each |
| Qualification controller | 24 GiB | 600,000 |
| Coordinated runtime | 16 GiB | 400,000 |
| Release dry-run | 16 GiB | 300,000 |
| Source package | 10 GiB | 100,000 |
| Cache generation | 8 GiB | 200,000 |

These are code-owned planning allowances, not independently measured peak maxima or kernel-enforced quotas. The full allowance is conservatively rechecked against current free capacity at material stage boundaries, with no credit from anticipated archive/delete effects. Serialization prevents concurrent P5-managed commitments in this workspace; external writers and other workspaces are outside that guarantee. Nonrepository direct fixture calls remain separate from real repository admission. No unconsumed allocation is inferred from a sampled free-space delta.

Successful exact producer terminals, or independently drained docs/browser children with matching terminal outcomes, can complete a reservation. Uncertain interruption, failed publication or missing proof retains the active slot across process restart. Status exposes sanitized reservation identity/state. No expiry, force-clear, generic release or deletion path was added. Preserve evidence and use the existing producer-owned cleanup/recovery path where applicable; unresolved cases lacking a supported terminal replay still require explicit reconciliation work. Do not delete the slot to bypass admission.

Assisted exact planning now includes independently reviewed managed source packages via P4 package authority, as well as docs/browser derivative summaries/report trees and sanitized validation summaries. Package review metadata is only a request to re-evaluate the current signed classification, activation, dependencies and source; historical package bytes remain protected. The stored plan is tied to producer, run, profile and policy; export rechecks current source, exact digest, existing reservation fence and P3 preview. Controller/runtime/cache Enhanced effects remain deferred.

| Gap | Authored follow-up | Remaining boundary |
| --- | --- | --- |
| S1-G01 | Owner-bound stat measurements, overlap/alias rejection, P2 exact accounting, destination/inode pressure, revision-aware cursor | No complete inventory or cross-page current total asserted; namespace enumeration cap can defer large indexes; hard planning deadlines and measured resource bounds not qualified |
| S1-G02 | Exact derivative and reviewed-package proposal dispatch, P4 profile binding, source-bound export | Positive actual P4 archive proposals and all reference/hold/profile races still independently unqualified |
| S1-G03 | Mandatory real producer admission, durable serialized reservation, P4 Standard journal reuse, stage rechecks, exact drained terminal release | Planning allowances unmeasured; cross-workspace/external writers not covered; uncertain terminal replay and additional producer paths require independent review |
| S1-G04 | Persistent scheduled timestamp, dirty revision binding, stale source invalidation, result/profile binding and regression fixtures | Actual scheduler timing/concurrency, redaction and comprehensive source-preservation scenarios still unqualified; generated docs pending |

No archive, restore, retirement, cleanup of historical artifacts, NAS action, scheduler activation or independent qualification was performed by the implementation session.

### Independent qualification (not executed)

| Gate | Future Codex action |
| --- | --- |
| Q0 | Reconcile exact base/head/tree and historical P4 Standard versus current-source qualification |
| Q1 | `task lite:dev:storage:p5:validate`; strict config/schema and CLI contracts |
| Q2 | `task lite:dev:storage:p5:policy`; modes, retention, holds and false authority |
| Q3 | Extend and run bounded pressure/observation fixtures in `test_dev_storage_p5_policy.py` |
| Q4 | Extend exact producer planning and protected-path fixtures in `test_dev_storage_p5_orchestration.py` |
| Q5 | Independently exercise real producer admission and reservations, then `task lite:dev:storage:p5:admission`; reconcile unsupported interruption and current-source P4 compatibility |
| Q6 | Isolated common mode behavior, recovery fences and no effects; orchestration fixtures |
| Q7 | `task lite:dev:storage:p5:scheduler`; concurrency, missed runs and bounded results |
| Q8 | Separately authorized Dev-PC read-only observations; guest/Windows capacity distinction |
| Q9 | Focused `task lite:dev:storage:p5:regression`, existing P1–P4 compatibility/redaction and then documentation generation/checks and broad gates when appropriate |
| Q10 | Exact-head CI and draft PR finalization; release impact assessment; no merge authorization |

Tests in `tests/dev/test_dev_storage_p5_{policy,admission,orchestration,scheduler}.py` and the bounded CI lane are authored, not executed. Generated documentation is pending; never fabricate generated output. The follow-up implements the principal admission, pressure and exact-package paths and extends fixtures. Independently reconcile residual boundaries in the gap table, test the actual integrations, and complete any missing scenario coverage before claiming Stage 1 complete. Then extend this same coordinator and branch for the remaining roadmap sections 11–24 (standing authorization lifecycle if independently qualified, advanced retry/recovery, history/observability/retention, UX, measurements and controlled rollout). P6 deduplication, P7 production qualification and automatic retirement are excluded.

Targets remain unmeasured: no idle daemon, cached status 1 second, routine observation 5 seconds, cooperative budget 30 seconds, memory below 100 MiB, no routine full scan and zero unauthorized effects. No safety reduction to meet targets.

Rollback is a reviewed source revert, not an evidence purge or irreversible data rollback. If separately enabled in a future session, disable the timer before reverting the implementation; preserve unresolved P3/P4 evidence.

## P5 Stage 1C — R01 Managed-Allocation Aggregation

**Disposition: SQLite-backed source implementation authored; independent qualification pending.**
This section supersedes the earlier JSON-only partial accounting design. The
principal cross-invocation reducer is now implemented in source. No execution
evidence is claimed; the remaining qualification and coverage limitations below
are release blockers.

### C1–C5: authority, enumeration and current allocation

The coordinator uses fixed producer metadata namespaces, bounded native directory
continuation, P2 classification, and a separate read-only exact P4 accounting
observation. Accounting does not invoke archive-plan admission or create an
activation, approval, reservation, lifecycle operation, receipt, or effect.
Existing Assisted proposal review remains independently authorized under P3/P4.
Historical archives require independent classification review; incomplete cache
reference closure remains protected. P4 dependency evidence is read under its
existing authority and lock; invocation-local reuse applies only to accounting,
not operation admission.

~~~mermaid
flowchart TD
    A[Fixed producer namespaces] --> B[Bounded generation-bound pages]
    B --> C[P2 classification]
    B --> D[Read-only exact P4 provenance and references]
    D --> E[Descriptor member proofs]
    C --> F[Private SQLite transaction]
    E --> F
    F --> G[Reopen and revalidate retained proofs]
    G --> H[Disjoint current allocation or incomplete lower bound]
    H --> I[P5 pressure and coverage report]
    J[Existing Assisted proposal review] --> I
~~~

Native 64-bit Linux getdents64 uses a 4096-byte buffer. Directory identity,
mount, stat stamp, dirty revision and generation bind opaque continuation.
Continuous lookahead and fresh-descriptor resume verification precede cursor
publication. Unsupported, nonprogressing or ambiguous cookies fail closed;
small-directory lexical fallback retains the 256-entry cap. Native candidate
filesystems are ext2/ext3/ext4/xfs/btrfs/tmpfs/f2fs; actual qualification is
required before treating any as supported operationally. Missing namespaces
are proved through an existing ancestor without creating them. Enumeration
rotates among 17 fixed namespaces; a stable exhausted namespace is not silently
restarted. Package container selection excludes the independent historical
release namespace. A native oversized directory with ambiguous cookies can
remain incomplete; there is no universal oversized fallback.

A read-only P4 observation captures exact owner, source, reference, hold,
dependency and applicable review evidence. It produces per-member relative
path, physical identity digest and allocated block count. Descriptor stat
proofs include identity, type, size, times, and allocation. Git index and
source integration binding protect against staged or implementation changes.
Only sanitized metadata/proof digests are retained, not artifact contents,
tokens or raw dependency records. Existing regular-file, hardlink, symlink and
mount fences remain in force. Retained members are reopened without following
symlinks; actual st_blocks times 512 and identity are compared to the exact
observation. Compatible observations can contribute across invocation IDs.

Dirty, source, namespace and evidence changes invalidate coverage or trigger
bounded refresh. Duplicate identities, ancestor overlaps and case/path aliases
are excluded, not silently replaced. Known producer-owned absent paths are
retired only from the derived ledger. Replacement attribution requires current
exact evidence; missing metadata alone does not prove an extant allocation has
vanished. Ambiguous cases remain unresolved. Protected and persistent allocations
are separate; no physical reclamation guarantee is inferred from filesystem
block counts.

Completeness requires exhausted compatible namespace generations, current
member and authority evidence, and no unresolved or conflicting records. A
partial verified lower bound can establish high pressure, but cannot establish
low pressure. Unknown is not zero. The 32 GiB budget and integer 90%/70%
hysteresis are unchanged; physical, guest, destination, inode and NAS dimensions
remain separate. This is a bounded cooperative observation, not an atomic
filesystem snapshot. Arbitrary external/noncooperative writes between reads
remain outside that guarantee (R04 deferred).

### C6: private SQLite persistence and recovery

The standard-library SQLite database is located at
`.pocketlab-dev/storage-p5/accounting/ledger.sqlite3`, below the existing
private P5 state domain. No daemon, new service or external database dependency
is introduced. Legacy latest.json remains as migration context; its samples
and cursors are not promoted to current SQLite proofs. Preview uses an
in-memory ledger. Status opens persistent state read-only without creation.

| Table | Purpose |
|---|---|
| ledger_generation | Bound workspace/source/policy/config/integration generation |
| namespace_coverage | Per-scope continuation and exhaustion |
| artifact_observation | Classification, selected metadata identity and refresh state |
| proof_group / proof_member | Normalized, reusable evidence stamps |
| artifact_proof | Artifact-to-evidence relationship |
| allocation_identity | Descendant path, physical identity and allocated bytes |

Indexes support artifact and inode lookup, coverage and refresh. Existing outer
P5 lease serializes publication. SQLite uses foreign keys, trusted_schema OFF,
a code-owned schema, application ID and schema version, DELETE rollback journal,
FULL synchronous mode, and a bounded cache. One transaction publishes rows,
coverage and result together; page savepoints protect against partial admission.
Publication includes binding, generation, publication ID and coverage digest.
There are no authority mutations in this transaction.

| Source bound | Value |
|---|---:|
| Database page size | 4096 bytes |
| Main database pages | 16384 (64 MiB main DB) |
| Artifact records | 8192 |
| Allocation/proof members | 131072 |
| Paths per proof | 16384 |
| Normalized row | 4 KiB |
| Publication | 4 MiB |
| SQLite cache target | 2 MiB |

Journal and a retained quarantine consume additional disk; the main database
limit is not a total disk or RSS bound. Capacity, unsafe slot, corruption or
deadline failure must not produce a false complete result. A corrupt derived
database is isolated using fixed nonclobber quarantine names
`ledger.invalid` and `ledger.invalid-journal`; the old publication is not
promoted. One quarantine slot is retained; a further corruption or unsafe slot
requires review. Scheduled recovery remains subject to manual re-observation.
Producer metadata, reservations and authoritative evidence are not deleted.
No automatic destructive migration or arbitrary path cleanup exists.

### C7: integration and qualification infrastructure

Observe, Assisted and Automatic use the same accounting generation. Existing
proposal admission and execution fences remain separate. Preview is nonpersistent;
cached status marks retained measurements historical rather than claiming a
current allocation. The inventory_complete flag remains false; accounting.complete
is the distinct managed-allocation coverage contract. State and result schemas
carry publication references and bounded accounting diagnostics.

Default cooperative observation limit is 30 seconds, at most 100 normalized
metadata rows, and a shared cap of 10 exact accounting/proposal attempts.
Assisted reserves a proposal slot at the default cap; a configured cap of one
can be consumed entirely by accounting. Deadlines propagate through hashing,
tree reads, Git, locks, dependency scans, capacity and SQLite progress. A
blocked kernel I/O or fsync is not a hard real-time bound. Revalidating retained
proofs can exceed the cooperative deadline at large scales; no complete result
may be invented to bypass that limit.

The accounting and regression tasks include the new SQLite fixtures. They
author nonempty cross-cycle convergence, replay, nested change and protected
reclassification, alias exclusion, savepoint capacity/rollback, corrupt and
unsafe database handling, in-memory preview, abrupt process-exit rollback,
and two native namespaces with more than 256 members each. The native fixture
measures wall/CPU time, RSS, process I/O, database size, proof counts and
invocations using synthetic classification with real pagination/stat/SQLite.
The earlier JSON fixtures remain compatibility coverage. None were executed.

### C8: R01 requirement traceability

All entries are source-level, unvalidated. "Authored" is not a pass result.

| ID | Source disposition | Evidence / remaining boundary |
|---|---|---|
| R01-001 | Authored | Coordinator, P2/P4 authority, profiles and private state audit |
| R01-002 | Authored | Generation-bound persistent managed allocation reducer |
| R01-003 | Authored | Workspace/source/index/policy/config/integration binding |
| R01-004 | Authored | Per-descendant physical identity, relative path, blocks and proof |
| R01-005 | Bounded | Native continuation; unsupported or ambiguous cookies incomplete |
| R01-006 | Authored | Oversized native and multiple namespace fixtures |
| R01-007 | Authored | Transactional durable cross-invocation observations |
| R01-008 | Authored | Current cross-cycle reduction after proof revalidation |
| R01-009 | Authored | Descendant identity and ancestor/path conflict exclusion |
| R01-010 | Authored | Conservative ambiguity exclusion and unresolved states |
| R01-011 | Authored | Nested proof and dirty generation invalidation |
| R01-012 | Authored | Current stat verification, temporal refresh and cached-status fence |
| R01-013 | Bounded | Exact replacement and confirmed absence; uncertain rename/reuse unresolved |
| R01-014 | Authored | Nonempty complete aggregate source path and synthetic fixture |
| R01-015 | Preserved | Existing P2 protection and bucket policy |
| R01-016 | Authored | Read-only exact P4 observation independent of archive eligibility |
| R01-017 | Authored | Current complete sum or partial high/unknown pressure |
| R01-018 | Preserved | Independent capacity and reserve dimensions |
| R01-019 | Authored | Private bounded SQLite with indexed proof storage |
| R01-020 | Authored | Legacy isolation, schema binding and derived corruption quarantine |
| R01-021 | Authored | Atomic publication, outer lease, savepoint and process-exit fixtures |
| R01-022 | Bounded | Cooperative deadlines and state limits; resource targets unmeasured |
| R01-023 | Authored | Existing coordinator modes integrated |
| R01-024 | Authored | Read-only status and nonpersistent preview |
| R01-025 | Authored | State/result publication binding and aggregate diagnostics |
| R01-026 | Partial coverage | Focused fixtures authored; full actual-P4 and concurrency matrix outstanding |
| R01-027 | Partial coverage | Native ledger instrumentation authored; full coordinator performance matrix outstanding |
| R01-028 | Authored | Existing Taskfile accounting/regression lane extended |
| R01-029 | Authored | Canonical documentation updated; generated artifacts not regenerated |
| R01-030 | Authored | Independent qualification and rollback handover below |

### Independent qualification and release gates

The principal source implementation is present; do not interpret this as
complete independent qualification or proof that the entire R01 matrix is
satisfied. Actual P4 end-to-end authority verification, full coordinator
convergence on oversized inventories, exhaustive rename/inode reuse and
concurrent Observe/Assisted/crash timing scenarios still require coverage.
Native cookie ambiguity and maximum-scale proof sweep convergence are explicit
limitations, not tested guarantees. Unsupported filesystems remain incomplete.

Use a disposable WSL2 ext4 checkout pinned to the reviewed feature HEAD/tree,
not the Server Phone, NAS or live producer workspace. The following are future
qualification commands only:

~~~bash
task lite:dev:storage:p5:accounting
task lite:dev:storage:p5:regression
task lite:dev:storage:p5:policy
task lite:dev:storage:p5:admission
task lite:dev:storage:p5:scheduler
task lite:dev:storage:p5:validate
~~~

Record exact source identity, mount/filesystem, page progress, proof counts,
complete totals and independently calculated disjoint bytes; exercise dirty,
reference, replacement and interruption boundaries. Capture before/after
authoritative evidence hashes, wall/CPU time, peak RSS, bytes read/written,
database/journal/quarantine growth and invocations to convergence. Targets
remain approximately one second cached status, five seconds routine
observation, 30 seconds cooperative maximum and below 100 MiB memory.
They have not been measured. Extend fixtures for actual P4 (not synthetic
classification), complete coordinator performance and all outstanding cases
before release acceptance. No test, syntax check, build, benchmark, schema
execution, documentation generation, workflow intervention, live producer,
scheduler or lifecycle operation was performed in this source session.

Rollback is a reviewed source revert on the feature branch. Preserve both the
SQLite and legacy derived state for investigation; an older reader does not
understand the SQLite publication. Do not delete P5 state blindly, active
reservations or authoritative evidence. R02 (peak/remaining allocation),
R03 (interrupted producer terminal replay), R04 (cross-workspace/external
writers) and R05 (comprehensive qualification) remain deferred.


## P5 Stage 1C R01 — Stage 2 C9–C13 source continuation

**Source disposition: R01 SOURCE IMPLEMENTATION PARTIAL — SPECIFIC IMPLEMENTATION GAPS REMAIN.**
The C1–C8 record above is historical. This section supersedes its description
of the ext4 fallback and updates the source/fixture ledger. No test, compiler,
linter, schema validator, benchmark, documentation generator, operational
producer, maintenance/scheduler action or CI intervention was executed in
this continuation. The checked-in files are source, not qualification receipts.
PR #668 remains draft; the final feature HEAD/tree are recorded in its
continuation report rather than embedded in a self-referential Git tree.

### C9 — Supported filesystem and reconciliation

On local ext4, native cookies are positions, not entry counts. A native page
uses continuous lookahead, a fresh-descriptor anchor comparison, the namespace
stamp and its dirty revision. Nonprogressing/colliding/nonmonotonic cookies,
duplicate names across adjacent buffers, or mismatched resume anchors are not
accepted as verified progress. Stable ext4 ambiguity can restart a distinct
lexical generation; discarded native page observations are not committed.
The fallback reopens the namespace and keeps only the smallest bounded page
after the last name, scanning at most 8192 directory entries per census. It
does not load the entire namespace into memory or repeatedly admit only the
first 256 entries. The cap counts directory entries, not just managed artifacts.
On exhaustion the coordinator independently checks matching membership against
the same-generation SQLite observations or staged transaction; a missing
member causes a fresh lexical generation. A deadline leaves the earlier
verified position or a partial retry. Membership does not establish P2
classification, ownership, allocation or nested immutability.

Non-ext4 filesystems retain the earlier native allowlist and small lexical
fallback contract; native portability is not qualified. Unsupported, changed,
oversized beyond the census bound, or ambiguous namespaces remain incomplete.
The census itself may not finish under an extreme deadline; no universal
filesystem snapshot or arbitrary external-writer guarantee is supplied.

~~~mermaid
flowchart TD
  A[Fixed producer namespace] --> B[Native page and continuous anchor]
  B --> C{Reopened position verified?}
  C -->|Yes| D[Stage bounded metadata and exact observations]
  C -->|Stable ext4 ambiguity| E[New lexical generation]
  C -->|Changed or unsupported| F[Incomplete]
  E --> D
  D --> G{Exhaustion claimed?}
  G -->|Yes| H[Bounded ext4 census against staged or durable membership]
  H -->|Mismatch| E
  H -->|Verified| I[Commit observations and cursor together]
  G -->|No| I
  H -->|Deadline or cap| F
~~~

Logical path, producer/run, selected metadata membership, physical allocation
identity and full stat proof remain distinct. SQLite retirement compares
independently verified absence of payload and metadata, or exact current
replacement evidence and full member stamp signatures. Missing metadata with
an extant payload is unresolved. A conflicting replacement is retained rather
than silently overwriting a different independently observed allocation.
Inode equality alone is not replacement authority. Reconciliation uses a
persisted bounded keyset; discovery reserves part of its budget for queued
refreshes when possible. The full fairness and rename/inode-reuse matrix
(including a bounded native reuse scenario) remains open. Only derived
accounting rows are eligible for retirement.

### C10 — SQLite and proof resource hardening

The C6 data model and private path are unchanged. No schema-table migration,
external DB, daemon or execution authority was introduced. New optional
state/result fields retain resume anchor, membership verification, proof cursor
and instrumentation. Source binding still isolates incompatible implementations.
Exact unchanged renewable rows can retain the historical observation time
when semantic fields, proof-group digests and allocation signatures agree;
the current publication still needs actual proof reopens. Namespace coverage
uses change-only UPSERT. Cursor, proof, allocation and publication changes
remain in the existing outer P5 lease and SQLite transaction.

The reducer streams bounded artifact rows, retaining only a minimal global
conflict index, uses indexed physical-identity conflict lookup, and caches at
most 4096 paths and 4096 proof groups per invocation. Evicted allocation proofs
are reopened; no cache persists as current evidence across invocations.
On supported Linux x86-64/aarch64, ProofReader probes openat2 availability
and uses kernel BENEATH, NO_SYMLINKS, NO_MAGICLINKS and NO_XDEV containment
with two read-only O_PATH reopens and descriptor stat comparison. If the
feature probe fails, the existing safe descriptor walker is used. An unsafe
individual resolution is not retried using a weaker path. The backend is
reported for independent comparison.

The main DB remains 4096-byte pages, 16384 pages (64 MiB), 8192 artifact
records, 131072 allocation/proof members, 16384 paths per proof, 4 KiB
normalized row, 4 MiB publication and 2 MiB SQLite cache target. The four
allowed derived DB/journal/quarantine files have individual safe-open size
checks, not a hard aggregate disk quota. One fixed quarantine slot is
retained; temp memory, journal growth, Python collections and kernel buffers
must be measured. SQLITE_FULL, SQLITE_BUSY/LOCKED, deadline interruption
and known accounting capacity/deadline errors produce a deferred unknown
result after rollback where necessary. Existing publication remains usable
as historical evidence. An unsafe DB or unknown failure is not silently
adopted. No producer file or authority receipt is changed during recovery.

The 30-second cooperative default and combined 10 exact attempts/100
metadata rows remain. The coordinator reserves 60% of the observation
window for reduction/publication; the projection deadline leaves up to
3 seconds (15% for smaller windows) for publication. These are scheduling
choices, not measured performance guarantees. An individual blocked I/O or
fsync is not preemptible by the cooperative timer.

~~~mermaid
flowchart LR
  A[Producer metadata] --> B[Bounded discovery]
  B --> C[P2 classification and read-only P4 authority]
  C --> D[Descendant identities and proof stamps]
  D --> E[(Private SQLite)]
  E --> F[Generation-fenced reconciliation]
  F --> G[Bounded proof reopen and conflict exclusion]
  G --> H{All current proofs and coverage?}
  H -->|Yes| I[Complete managed allocation]
  H -->|No| J[Verified partial lower bound or unknown]
  I --> K[Existing pressure policy]
  J --> K
  K --> L[P5 coordinator result]
~~~

**Current-observation boundary:** a durable proof cursor schedules the
next verification attempt; it is not a persisted freshness attestation.
A record contributes current bytes only when compatible with the current
scope generation and source binding, within applicable freshness limits,
and its evidence and physical allocation reopen agree in the current
observation. Shared proof reuse is invocation-local. A complete total still
requires one full current sweep. If that sweep exceeds the observation
window, only that invocation's verified subset may establish a lower bound,
and the next invocation rotates the pending keyset. This prevents starvation
of proof checking but **does not guarantee maximum-scale complete
cross-invocation convergence**. A genuine observation-window/epoch mechanism
or sufficiently bounded full-sweep strategy is still required for R01-008
and R01-022 closure. Arbitrary external writers and global snapshots remain
R04. Unknown is never zero; a partial high may establish high but a partial
low may not clear high pressure. The 32 GiB budget and 90/70 watermarks are
unchanged. Historical samples, protected/evidence allocation and independent
capacity dimensions are not a reclamation promise.

### C11 — Source regression inventory

- Native/fault-model: ext4 cookie ambiguity, 255/256/257/544-entry fallback,
  interrupted cursor replay, generation change, cap refusal and missing
  membership; prior native multi-namespace, sparse/hardlink and overlap tests.
- Derived reconciliation: extant payload with missing metadata, confirmed
  absence, physical replacement ambiguity, rotating keyset, cache eviction,
  unsafe symlink/special/mount resolution and proof parity.
- Actual authority: browser summary producer publication and exact P4
  accounting read with synthetic Git identity but real private receipt,
  ownership, reference census, active dependency and authenticated hold
  mechanisms. Asserts no activation, no execution authorization, independent
  bytes and unchanged evidence during accounting; payload tamper is rejected.
  Test-owned holds are created/removed only in disposable fixture. This is
  not a full actual-P4 integration matrix for reports, components, cache or
  packages, and does not grant operational trust.
- Coordinator: synthetic 544 single-file records across browser/docs summary
  namespaces, Observe/Assisted, independently computed allocation, actual
  SQLite and filesystem, with fixture-only mocked producer facts.
- Durability/concurrency: previous rollback/quarantine, unsafe DB links,
  abrupt process exit; separate-process SQLite reader during an uncommitted
  writer; real P5 lease contention for Observe/Observe, Observe/Assisted,
  Observe/Status and Assisted/Status; dirty notification during publication;
  deterministic SQLITE_FULL/INTERRUPT/BUSY/LOCKED fault injection.
  No actual ENOSPC filesystem or independent SQLite competing-writer
  qualification has been executed or fully authored.
- Missing: full actual-P4 producer and authority-negative matrix, native
  inode reuse/rename/recreation and nested membership matrix, actual disk
  exhaustion, exhaustive publication interruption/migration/logical
  corruption and real external writer race scenarios, plus complete
  authority-state/pressure transition and fairness matrices. Existing
  fixtures are not weakened or treated as passing.

### C12 — Synthetic qualification harness and acceptance contract

The new tests/dev/dev_storage_r01_benchmark.py supports 100, 256, 544, 1000,
2500, 5000 and 8192 single-file artifacts and the 8193 capacity case. It
splits runs across two namespaces; its deliberately simple fixture has
one run, selected owner member and physical payload per target record.
It reports these separately; proof-member count is unavailable rather than
inferred from artifact count. Its independent oracle sums distinct physical
payload st_blocks × 512, excluding synthetic held payloads. It does not
reuse the reducer. Stable and mixed profiles cover cold initialization,
repeated discovery/reopen/convergence, warm observation, cached Status,
Preview, Assisted, file/metadata mutation, synthetic hold/release, dirty
revision, replacement and absence. The fixture's time/Git/capacity/producer
facts are synthetic. It is not an actual-P4 benchmark or a nested subtree
oracle. The fixed clock also does not qualify real elapsed freshness expiry.

Output is stdout JSON, versioned by
contracts/dev-storage/p5-r01-benchmark-result.schema.json; source HEAD/tree,
platform/filesystem, configured scale, independent expectation, per-call
samples, wall/CPU/RSS, proc I/O when available, DB/journal/quarantine/derived
bytes, convergence and individual gates are recorded. Missing child RSS
and other unsupported metrics remain null. Before/after fixture hashes
support stable-profile preservation; the mixed profile intentionally changes
fixture data. The over-capacity case requires explicit capacity evidence
rather than merely timing out. The full nested proof, sparse/hardlink/overlap
performance shape, actual P4 workload, interrupted publication profile,
complete peak journal/temporary storage, proof-member cardinality, child
RSS and authoritative-state preservation across all mixed workloads remain
unimplemented. Do not interpret an unavailable measurement as zero or pass.

The harness accepts no mutable user-specified workspace: it allocates a
fresh private temporary directory under /tmp, checks local ext4 and at least
512 MiB available, bounds scale and run duration, and removes only its
own fixture. Taskfile adds an outer process timeout. This is a WSL2 developer
harness, not a Termux or operational-server task. Results should be retained
outside the checkout. The temporary fixture is not retained by default.

| Gate | Required independent evidence |
|---|---|
| Correctness (strict) | Independent allocation match, no duplicate identities, no false complete or low pressure, no unauthorized effects, convergence of stable supported inventory |
| Status objective | Median approximately 1 second, separate cached samples |
| Routine objective | Median approximately 5 seconds, separate warm samples |
| Cooperative budget | 30 seconds per observation; not a kernel I/O hard guarantee |
| Memory objective | Process peak RSS below 100 MiB, distinguish child memory availability |
| Recovery | Prior committed publication/coverage intact or truthful deferral; derived-state-only quarantine |

### C13 — Updated traceability and gap ledger

Status is source-level only. All qualification entries below are **Not executed**.
A source-authored row is not proof that it passes. Where a prior C8 entry is
now Partial, that reflects the newly inspected boundary rather than a
redefinition of the requirement.

Source aliases (all under scripts/dev/lite/): M = dev_storage_maintenance.py,
S = dev_storage_accounting_sqlite.py, A = dev_storage_accounting.py,
P = dev_storage_pagination.py, O = dev_storage_observation.py,
E = dev_storage_execution.py. Test symbols below are in the P5 accounting,
SQLite or orchestration modules, or the P4 authority/benchmark contract
modules identified in C11. Command abbreviations expand to:

| Alias | Future qualification command |
|---|---|
| D | task lite:dev:storage:p5:r01:deterministic |
| N | task lite:dev:storage:p5:r01:native |
| A | task lite:dev:storage:p5:r01:authority |
| U | task lite:dev:storage:p5:r01:durability |
| B | task lite:dev:storage:p5:r01:performance |
| S | task lite:dev:storage:p5:r01:stress |
| V | task lite:dev:storage:p5:r01:validate-result -- /path/to/result.json |
| R | task lite:dev:storage:p5:regression |
| P | task lite:dev:storage:p5:policy and task lite:dev:storage:p5:admission |

| ID | Original requirement | Source status | Source evidence | Regression evidence | Future command | Qualification | Expected behavior and limitation |
|---|---|---|---|---|---|---|---|
| R01-001 | Coordinator, P2/P4, profiles and state authority audit | Partial | [R01 authority audit](developer-storage-r01-authority-audit.md); M.run_observation; E.Manager.accounting_observation | R01 exact producer/class, reference, dispatch and direct authority fixtures | A | Not executed | Canonical 14-identity inventory and nine exact classes mapped; source corrections authored; exhaustive source/negative and actual coordinator matrices remain open. |
| R01-002 | Generation-bound persistent managed reducer | Authored | S.Ledger.bind/project | test_nonempty_cross_invocation_complete_replay_and_cached_read | D | Not executed | Compatible retained observations; independent totals match. |
| R01-003 | Workspace/source/index/policy/config/integration binding | Authored | A.binding; M.run; M.dispatch | test_rollback_binding_reset_and_capacity_savepoint; test_forged_local_binding_is_not_permissive | D/R | Not executed | Changed binding cannot inherit prior current total. |
| R01-004 | Descendant relative path, identity, blocks and proof | Authored | E.Manager.accounting_observation; S.Ledger.merge/project; O.ProofReader | test_descendant_alias_conflict_and_stat_mismatch; test_r01_proof_reader_parity_and_unsafe_members | D | Not executed | Measured disjoint st_blocks × 512; no mount escape. |
| R01-005 | Bounded native continuation and ambiguous-cookie fallback | Authored | P.batch/finalize/verify_exhaustion | test_ext4_lexical_fallback_converges_after_cookie_ambiguity; test_ext4_exhaustion_rejects_skipped_native_member | D/N | Not executed | Stable ext4 within 8192 directory entries; unsupported behavior explicit. Deadline can prevent census completion. |
| R01-006 | Oversized native and multiple namespace fixtures | Authored | P.batch; M.observe | test_native_cookie_pages_above_old_enumeration_cap; test_oversized_multiple_namespaces_persistent_completion | N | Not executed | Eventual native enumeration of bounded stable fixtures. |
| R01-007 | Transactional durable cross-invocation observations | Authored | S.Ledger.merge/publish | test_process_exit_rolls_back_unpublished_page; test_r01_sqlite_reader_cannot_see_uncommitted_publication | U | Not executed | Only committed coverage visible after interruption. |
| R01-008 | Current cross-cycle reduction after proof revalidation | Partial | S.Ledger.project/_proof_order; O.ProofReader | test_proof_order_wraps_without_promoting_previous_evidence; test_r01_coordinator_nonempty_cross_cycle | N/S | Not executed | No stale proof promotion; full sweep must fit; maximum-scale convergence still open. |
| R01-009 | Descendant identity and ancestor/path conflict exclusion | Authored | A.conflicts; S.Ledger.project | test_same_inode_and_parent_child_across_pages_and_namespaces; test_descendant_alias_conflict_and_stat_mismatch | D | Not executed | No duplicate physical allocation. |
| R01-010 | Conservative ambiguity exclusion | Authored | S.Ledger.reconcile_absent/project | test_reused_logical_path_different_physical_stamp_is_unresolved | D | Not executed | Ambiguous replacement remains unresolved, not zero. |
| R01-011 | Nested proof and dirty generation invalidation | Authored | A.current_scopes; M.run_observation; O.ProofReader | test_nested_change_reference_change_and_protected_reclassification; test_r01_dirty_notification_during_publication | D/U | Not executed | Changed descendant excluded; later hint not overwritten. |
| R01-012 | Stat verification, temporal refresh, historical Status | Authored | S.Ledger.project; M.dispatch | test_bounded_probe_cache_reopens_evicted_allocations; test_nonempty_cross_invocation_complete_replay_and_cached_read | D | Not executed | Current proof reopened; historical Status not current. |
| R01-013 | Exact replacement, verified absence and uncertain rename/reuse | Partial | S.Ledger.reconcile_absent/_allocation_signature/_reconciliation_page | test_current_generation_missing_metadata_retains_existing_payload; test_reused_logical_path_different_physical_stamp_is_unresolved | D | Not executed | Retire only derived records; full metadata/payload rename and native inode reuse matrix missing. |
| R01-014 | Nonempty complete managed aggregate | Authored | M.run_observation; S.Ledger.project | test_r01_coordinator_nonempty_cross_cycle | N | Not executed | Observe and Assisted 544 synthetic records match independent nonzero oracle; maximum scale not established. |
| R01-015 | P2 protection and bucket policy | Preserved | dev_storage_policy.py:accounting_bucket; E.Manager.accounting_observation | test_exact_replacement_preserves_p2_protection_and_no_duplicate; test_r01_real_summary_accounting_without_activation | D/A | Not executed | Reference uncertainty/holds remain protected. |
| R01-016 | Read-only exact P4 independent of archive eligibility | Partial | E.Manager.accounting_observation; PackageAuthority.accounting_owner; Ledger.project | Nine direct authority fixture lanes; test_r01_reviewed_package_requires_current_external_observation | A | Not executed | Exact binding and package external trust read-only fence authored; end-to-end and exhaustive negative qualification missing. |
| R01-017 | Complete total or partial high/unknown pressure | Preserved | M.pressure_memory/hysteresis; S.Ledger.project | test_unobserved_empty_is_unknown_but_observed_empty_is_zero; test_partial_high_and_low_boundary_use_existing_policy | D/P | Not executed | 32 GiB and integer 90/70 hysteresis; never false low. |
| R01-018 | Independent capacity and reserve dimensions | Preserved | M.run_observation; dev_storage_pressure.py | Existing P5 policy/admission fixtures | P | Not executed | Physical, guest, inode, destination and managed pressures remain separate. |
| R01-019 | Private bounded SQLite and indexed proof storage | Authored | S._configure/_verify_schema; S.Ledger._bounds | test_rollback_binding_reset_and_capacity_savepoint | D/U | Not executed | 64 MiB main DB; not total disk or RSS. |
| R01-020 | Legacy isolation, schema binding and derived quarantine | Authored | S.session/_quarantine; M.read_latest_detail | test_corruption_quarantine_and_read_only_preview; test_unsafe_ledger_link_never_opened_or_removed | U | Not executed | No authoritative data overwritten; one quarantine slot. |
| R01-021 | Atomic publication, lease and savepoint recovery | Authored | S.Ledger.publish; M.domain | test_process_exit_rolls_back_unpublished_page; test_r01_coordinator_real_process_lease | U | Not executed | No competing or partial publication; other recovery timing cases remain open under 026. |
| R01-022 | Cooperative deadlines, resource limits and convergence | Partial | S.Ledger.project/diagnostics/merge; O.ProofReader; M.observe | test_r01_sqlite_resource_deferral_preserves_prior_publication; test_bounded_probe_cache_reopens_evicted_allocations | D/U/S | Not executed | Bounded caches and failure deferral; complete sweep and total RSS/journal peak guarantees remain open. |
| R01-023 | Existing coordinator modes | Preserved | M.dispatch/run_observation | test_all_modes_no_automatic_effect_and_pause; test_r01_coordinator_nonempty_cross_cycle | R/N | Not executed | Automatic remains blocked; no new execution authority. |
| R01-024 | Read-only Status and nonpersistent Preview | Preserved | M.dispatch; S.read_publication/session | test_status_and_preview_do_not_create_state; test_corruption_quarantine_and_read_only_preview | R/U | Not executed | No persistent preview writes; Status historical. |
| R01-025 | State/result binding and diagnostics | Authored | S.Ledger.reference/publish; p5-maintenance-state/result schemas | test_nonempty_cross_invocation_complete_replay_and_cached_read; test_r01_benchmark_result_contract_unsupported_is_not_passed | D | Not executed | Cursor and observations atomic; new diagnostics optional. |
| R01-026 | Comprehensive regression infrastructure | Partial | tests/dev/test_dev_storage_p4_authority.py; test_dev_storage_p4_dependencies.py; test_dev_storage_p5_orchestration.py; test_dev_storage_p5_sqlite.py; test_dev_storage_p5_accounting.py | Nine direct authority lanes; synthetic class/profile and dispatch; existing coordinator lease and publication fixtures | A/U/N | Not executed | Actual end-to-end producer/coordinator matrix, PyPI, native inode reuse, real disk-full/lock contention and complete crash/authority matrix remain open. |
| R01-027 | Full performance qualification matrix | Partial | tests/dev/dev_storage_r01_benchmark.py; p5-r01-benchmark-result.schema.json | test_r01_benchmark_result_contract_unsupported_is_not_passed | B/S/V | Not executed | Seven scales plus overflow; synthetic single-file workloads only; full tree/authority/crash/metrics matrix missing. |
| R01-028 | Taskfile regression and qualification integration | Authored | Taskfile.yml:lite:dev:storage:p5:r01:* | Focused deterministic/native/authority/durability/benchmark tasks | D/N/A/U/B/S/V | Not executed | No heavy benchmark added to fast CI; task execution pending. |
| R01-029 | Canonical documentation and source integration | Authored | docs/development/developer-storage-lifecycle.md | Manual source review; documentation generation outside session | R | Not executed | Historical C1–C8 record preserved; current limitations supersede earlier wording. |
| R01-030 | Independent qualification and rollback handover | Authored | This section; draft PR #668 | Exact-head handover and all future tasks | D/N/A/U/B/S/V/R/P | Not executed | No runtime qualification; complete missing source gates before acceptance. |

### Independent qualification handover (future, not executed)

Use a fresh disposable WSL2 Ubuntu checkout on local ext4 (not /mnt/c, NAS,
live producer state or Server Phone). Pin the exact PR continuation HEAD
and tree, verify a clean checkout, install the existing dev dependencies and
Task/pytest, ensure Python/SQLite, Linux procfs, filesystem and inode capacity,
and preserve source identity in every result. Use a disposable fixture-only
test root and never reuse operational state. No activation, production
qualification grant, scheduler operation or archive destination is needed
for the newly authored accounting fixtures. Review the pre-existing P5
scheduler and validation tasks before running in the disposable environment.

~~~bash
task lite:dev:storage:p5:r01:deterministic
task lite:dev:storage:p5:r01:native
task lite:dev:storage:p5:r01:authority
task lite:dev:storage:p5:r01:durability
task lite:dev:storage:p5:accounting
task lite:dev:storage:p5:regression
task lite:dev:storage:p5:policy
task lite:dev:storage:p5:admission
task lite:dev:storage:p5:scheduler
task lite:dev:storage:p5:validate
~~~

For a bounded small and stress sample, capture stdout JSON to a private
evidence directory outside the checkout. The harness exit code is not
a substitute for inspecting gates. A full stable matrix uses a fresh
fixture for every scale, including the overflow case; run one at a time.

~~~bash
EVIDENCE="$(mktemp -d "$HOME/pocketlab-r01-evidence.XXXXXX")"
task lite:dev:storage:p5:r01:performance > "$EVIDENCE/small-task.log"
task lite:dev:storage:p5:r01:stress > "$EVIDENCE/stress-task.log"
for scale in 100 256 544 1000 2500 5000 8192 8193; do
  timeout --kill-after=5s 3660s .venv/bin/python tests/dev/dev_storage_r01_benchmark.py \
    --disposable --scale "$scale" --profile stable --seconds 3600 \
    > "$EVIDENCE/stable-$scale.json"
  # Record nonzero exits/timeout; do not transform failures into success.
  task lite:dev:storage:p5:r01:validate-result -- "$EVIDENCE/stable-$scale.json"
done
~~~

Capture per-task logs, result JSON, exit codes, resource measurements and
actual unsupported conditions; do not infer success from absent output.
For mixed workload evidence use the same direct harness command with
--profile mixed. Record the source identity, separately distinguish
synthetic and actual authority fixture evidence, and preserve no-effect,
allocation-discrepancy and nonconvergence findings. Complete the missing
source/fixture matrix and requalify the exact remediation SHA/tree before
merge readiness can be assessed.

Rollback: reviewed non-force revert of the continuation commits on this
feature branch; do not reset main or rewrite PR history. Preserve derived DB,
journal and quarantine for diagnosis, and all authoritative evidence,
reservations and producer data. Older source may refuse newer publication
bindings. Do not delete the private accounting domain blindly. Recovery
must remain within the existing P5/P3/P4 rules; R02–R05 remain deferred.



### R01-001 authority-audit continuation

See the [producer and authority reconciliation ledger](developer-storage-r01-authority-audit.md) for the updated source-only findings, exact producer/class/profile matrix, direct authority fixture lanes and independent qualification handover. This continuation remains **Partial**; it supersedes the earlier statement that only browser-summary direct authority coverage was authored, not the historical qualification limitations. No test, build, benchmark, actual producer operation or CI action was executed.


## R01-001-A source census checkpoint

See the [producer source census](developer-storage-r01-producer-source-census.md) and [Package B preparatory handover](developer-storage-r01-package-b-handover.md). The pinned ledger and graph/discovery shards record partial source evidence only. R01-001-A remains open; overall R01-001 remains Partial, and Package B is not ready. Earlier audit history and F001–F005 remain preserved. No independent validation or operational activation occurred.

## R01-001-A source-reconciled lifecycle continuation

The preceding lifecycle checkpoint is retained as historical evidence. The current Package A lifecycle source map is `contracts/dev-storage/audit/r01-001-a/artifact-lifecycle.json`, which records 51 artifact/profile routes and links them to the exact source revision in `ledger.json`. It maps creation, ownership, metadata, active/terminal/failure/interruption/cancellation states, derivative versus protected original evidence, current versus historical proof, references/holds, replacement, archive recognition and P2/P3/P4/P5 boundaries without granting an action.

The source census also records 30,502 applicable branch predicates, 17 selectors, 9 real profiles, 2 synthetic profiles and 10 external boundaries. Unknown, incomplete, stale, active, protected, unsupported or externally unavailable evidence remains conservative; measurement is not lifecycle permission, and SQLite remains a derived projection. The historical-archive namespace has no established current writer; source-packaging dry-run output is not silently promoted to historical authority.

This is source implementation closure for R01-001-A only. The checker, regression source, lifecycle map and documentation were not executed or independently qualified. Cleanup, archive publication, trust provisioning, activation, native filesystem identity/allocation, pressure convergence and overall R01 closure remain deferred to their separately authorized packages.

## R01-001-B authority interaction handoff

The Package A lifecycle source map is now complemented by the authoritative
Package B source matrix at
`contracts/dev-storage/audit/r01-001-b/authority-matrix.json`. It binds the
exact nine real producer/class/profile routes, two synthetic fixture routes and
all unsupported real combinations to namespace, producer, workspace, run,
metadata, terminal, current-proof, reference/hold, dependency, P2, P3, P4, P5
and SQLite source seams. Its conservative negative paths preserve unknown and
incomplete evidence and prohibit accounting or SQLite from granting lifecycle,
approval, activation, qualification, trust, deletion or filesystem authority.

The Package B checker and its eight pure regression tests were executed against
the committed source checkpoint with no errors. This is source consistency
evidence only; it is not runtime qualification. Packages C–F and Q remain
deferred, and overall R01-001, R01-016 and R01-026 remain open.

## P5 Stage 1C — R01-001-C through F source implementation continuation

This is the current source-only continuation after the historical A/B
sections. Package C authored actual producer/coordinator integration source
and exact reservation identity binding; Package D authored current external
proof, signed package review, read-only migration fencing and evidence
preservation; Package E authored native identity/allocated-byte, overlap,
pressure and bounded convergence source; and Package F reconciled the complete
requirement/finding/source/regression graph.

The canonical records are the C–F audit files under
`contracts/dev-storage/audit/r01-001-c/` through `r01-001-f/`, with reports in
the package C, D, E and F implementation documents. The Package Q handover is
`docs/development/developer-storage-r01-package-q-qualification-handover.md`
and remains `PREPARED — DEFERRED — NOT EXECUTED — SEPARATE USER AUTHORIZATION REQUIRED`.

The parent requirement table retains Partial/Bounded semantics wherever
independent qualification is required. C–F regression source is authored but
not executed; no product test, producer workload, external trust provisioning,
native filesystem qualification, maintenance operation, Server Phone access,
operational database access, CI intervention, release or deployment occurred.

## Historical R01-001 Package QL-I partial source checkpoint

See [Package QL-I partial source implementation](developer-storage-r01-package-ql-i-implementation.md).
The source-status task and pure producer planning helper do not establish live
qualification, independent authority or execution readiness. Historical Q/Q-R
evidence remains unchanged. The current QL-I source disposition is recorded in
the final continuation below.

## P5 Stage 1C — Package QL-I current source lifecycle continuation

Package QL-I source implementation is complete for the authorized local source
boundary; independent qualification remains deferred and unvalidated. This
status does not close R01 historical qualification, operational activation,
release, production, Server Phone or merge authority.

The lifecycle owner is the existing QL-I coordinator and not a competing
storage manager:

```text
protected policy -> host/egress/C3 observation -> ephemeral machine bootstrap
-> persisted OPA admission -> run-scoped evidence authority -> Q4-005/Q4-006
Enhanced generation and independent review -> current C3 readback -> existing
release grant/worker -> native checkpoint -> C3 transition -> independent
promotion or recovery authority (protected runtime readback of checkpoint,
journal and state) -> native owner -> convergence/readback ->
terminal revocation -> run-owned cleanup
```

Current source owners are `run-r01-live-qualification.py`,
`qualification_ql_i.py`, `qualification_machine_controller.py`,
`qualification_independent_authority.py`, `qualification_anchor.py`,
`qualification_egress.py`, `qualification_host_setup.py`,
`qualification_credentials.py`, `qualification_runtime_readback.py`, the
existing P4/C3/native owners and backend
schema/service `0070_qli_independent_run_state.sql` /
`lite_qli_run_state.py`. The source contracts and the individual QLI-G01
through QLI-G30 ledger are under `contracts/dev-storage/qli-*`.
Host readiness now observes the purpose-limited signer socket, independent
runtime-observer socket and protected ledger through
`qualification_independent_authority.discover`; the signer asks the separate
observer for policy-derived checkpoint, journal and state readback before
runtime authority. Neither path reads or provisions executor-visible private
keys.

The future QL-I storage lifecycle preserves active reservations, current
checkpoints, recovery journals, independent keys, signed receipts, historical
Q/Q-R/R01 evidence, unknown artifacts and operational state. Only the existing
developer-storage lifecycle may classify and dispose of eligible run-owned
materials. This implementation session performed no removal and no archive
publication; the existing authorized NAS destination was inspected read-only.

The CAC continuation executed only bounded, unprivileged source and behavioral
regression selectors; it did not execute a qualification workload, operational
service, privileged host change, credential operation or device operation.
Schema syntax and the protected-bundle dependency closure were checked
locally, while protected runtime/readiness remains deferred. Use the
[Package QL-I implementation report](developer-storage-r01-package-ql-i-implementation.md)
and [QL-V handover](developer-storage-r01-package-ql-v-qualification-handover.md)
for the exact source boundary, current session evidence, future commands,
retention requirements, recovery rules and rollback guidance.

## QTC storage and retention boundary

The Autonomous Qualification Trust Capsule reuses this lifecycle rather than
creating a second storage manager. Protected QTC software versions retain one
reviewed rollback version as needed; the active pointer, standing policy,
service keys, signer/C3/custody ledgers, active transactions, reservations,
recovery journals, signed receipts and historical qualification evidence are
protected assets. QTC installation rollback never rewinds those ledgers.

Candidate and run state remain bounded and run-owned. Reconciliation uses
atomic markers and preserves uncertain effects. Ordinary inactive development
logs or scratch files may be removed only after ownership, open-handle,
transaction, reference and retention checks. Unknown or unresolved artifacts
remain in place. Private keys, plaintext credentials, operational SQLite/NATS
state and protected evidence are not ordinary NAS development archives.

QTC emits sanitized identity/digest/status observations instead of repeating
raw paths or secrets. NAS archive publication, local deletion and any future
retention action must use the existing authorized `Pocket-Lab-Lite-Dev`
lifecycle and must first verify the intended mount and destination; an absent
or ambiguous NAS leaves protected artifacts local.

## CAC residual continuation — evidence and owner boundary

The current source campaign keeps private assurance reports and the Owner
review package outside Git. The package is a bounded, unprivileged preparation
artifact; it is not protected staging, an Owner authorization, enrollment or
qualification evidence. Its digest ledger binds the exact plan, bundle,
staging template, dependency inventory and supported invocation. A future
Owner-controlled workflow must verify those values before protected staging,
then invoke the fixed no-argument enrollment entrypoint. Interrupted or
unknown state remains preserved for reconciliation.

The QL-I coordinator's status path reads durable state without creating a lock
or changing a terminal record. Stage-limited execution is source-fenced and
reports a non-qualification disposition. The original QL-V01–QL-V06 purposes
remain the authoritative future sequence; no fixture or local source result is
operational qualification.

---

## P5 Stage 1C R03 — Phase A shared interrupted-producer recovery (source; unvalidated)

R03 addresses the gap between the producer's durable terminal evidence and the
P5 single-slot completion callback. PR #668 established serialized admission
and R01 current managed-allocation accounting. That accepted bounded R01
ledger is unchanged. R03 is **developer-only**, under the trusted-host
single-Owner Dev/Test model. It is not a new lifecycle authority, cleanup
mechanism, daemon, storage database, or production capability.

### A0–A2: durable binding and read-only recovery

The P5 slot remains `.pocketlab-dev/storage-p5/admission/reservation.json`.
The existing v1 schema accepts an optional recovery descriptor. New managed
browser reservations opt in explicitly; the remaining producer routes and
old slots have no descriptor and are not eligible for R03 settlement. The
descriptor binds the exact run, code-owned owner adapter, boot and wrapper
PID/start identity. Before launching the producer, the browser owner publishes
its existing P4 owner record and the admission gate binds its digest and
native run-root identity into the same slot. The existing scope/path hashes,
workspace, source commit/tree, policy and filesystem identities are retained.
No user-selectable evidence path or terminal hash is accepted.

The browser route locates only its private, registered run namespace,
reuses the no-follow/same-mount/private-owner and single-link receipt readers,
and verifies the P4 owner, terminal and v2 subreaper drain chain. The additional
owner-local `p5-recovery-ready.json` is a small immutable finalization receipt:
it binds the reservation ID and digest of all immutable slot fields, the
original terminal digest and the original success/failure outcome. It is
published only after the original owner has finished its terminal/finalization
attempts. Existing optional retained-report and summary/report-tree publication
failures remain protected under P4; R03 never retries them or declares their
effects successful. A crash before the finalization receipt is not eligible
for automatic settlement, even if a producer terminal already exists.

Normal flow:

```mermaid
flowchart LR
    A[Existing P5 admission] --> B[Active reservation and run locator]
    B --> C[P4 owner publication and exact binding]
    C --> D[Original producer and child drain]
    D --> E[Original terminal and owner finalization receipt]
    E --> F[Existing P5 completion under admission gate]
    F --> G[Completed original slot]
```

The bounded status command uses the exact slot only. It does not create
state, run the producer, scan historical storage or terminate processes.
A live exact wrapper is reported as active, not as proof that the child
is making progress. A missing wrapper is insufficient: a stopped-incomplete
disposition requires durable v2 child-drain proof. A reused wrapper PID, changed
boot, changed source/policy, changed owner/root, missing or malformed receipts,
unsupported route or uncertain publication fail closed. Native mount identity
changes, including after reboot, can require owner review; cross-boot recovery
is not claimed.

```mermaid
flowchart TD
    A[Inspect exact P5 slot] --> B{Supported bound descriptor?}
    B -->|No| U[Unresolved: preserve reservation]
    B -->|Yes| C{Exact wrapper active?}
    C -->|Yes| L[Wait; no settlement]
    C -->|Identity uncertain| U
    C -->|Stopped| D{Owner and drain verified?}
    D -->|No| U
    D -->|Yes| E{Finalization and terminal verified?}
    E -->|Missing finalization| I[Stopped incomplete: owner review]
    E -->|Conflict| U
    E -->|Yes| T[Terminal ready: explicit reconciliation]
```

### A3–A5: exact replay, crash behavior and integration

An explicit reconciliation accepts only the exact reservation ID returned by
status. It takes the existing P5 gate, checks the P3 recovery interlock, and
acquires the existing producer run lease. It reopens and checks the owner
receipts, source/policy and the named native roots before settling the original
slot. The normal managed-browser callback also uses the same verifier, but
only the original live wrapper may perform that callback. The restart route
requires the wrapper to be stopped. Failed producer outcomes remain failed.

```mermaid
sequenceDiagram
    participant P as Original browser owner
    participant S as P5 slot
    participant E as P4 owner and drain evidence
    participant R as Explicit reconciliation
    P->>S: Reserve and bind exact owner
    P->>E: Publish original terminal and finalization receipt
    Note over P,S: Wrapper interrupted before settlement
    R->>S: Acquire admission gate and reopen slot
    R->>E: Reopen and verify under run lease
    E-->>R: Exact terminal, outcome, drain
    R->>S: Atomic settlement of original reservation
    R->>S: Replay checks same binding; no new transition
```

| Crash window | Source behavior |
| --- | --- |
| Before owner binding or before finalization | Active reservation preserved; missing proof is unresolved or stopped incomplete. |
| After finalization, before settlement | Exact owner replay can settle once; no workload or derivative replay. |
| During slot publication | A fully written `.next-reservation` is reusable only when it exactly equals the independently verified completed candidate. Conflicting candidates, partial temporary files and interrupted initial/binding publications remain blocked and preserved. |
| After replacement, before acknowledgement | Same ID and owner evidence can be replayed; matching completed slot is not changed and its directory is synced. Changed/overwritten slot or conflicting terminal is rejected. |

```mermaid
flowchart LR
    P[P5 admission gate] --> F[P3 recovery fence]
    F --> O[P4 existing producer run lease]
    O --> V[Owner-specific terminal verifier]
    V --> S[Original P5 slot settlement]
    V --> D[R01 ordinary dirty hints]
    D --> A[Fresh observation by existing coordinator]
    Q[P4 independent case-runner reservation] -. separate authority .-> Q
```

R03 does not settle P4 Standard/Enhanced qualification reservations. The
existing admission transport continues to return a separate qualification
reservation ID and no P5 token. Recovery additionally rejects active P4
qualification context/transport. Ordinary R01 hints target browser,
browser-summaries and browser-report-trees; they are best-effort through the
existing notifier and may be coalesced or retried. They are not allocation
evidence, new reclaimed bytes, a maintenance run, or a lifecycle effect.
A completed-slot replay does not send a new hint.

Only the currently retained slot is replayable; replacing a completed slot
with a subsequent authorized reservation intentionally ends that replay
window. No additional history journal is introduced. Legacy and unsupported
reservations cannot be reconstructed from historical timestamps or paths.
Source rollback is safe only before creating new-format reservations or
after resolving them through their exact compatible owner path; do not
downgrade the schema under an active new descriptor or manually clear files.

### Operator and qualification interfaces (authored, not executed)

Use the existing Taskfile from a trusted Dev/Test checkout:

```bash
task lite:dev:storage:p5:r03:status
# Only when terminal_ready and separately authorized by the Owner:
task lite:dev:storage:p5:r03:reconcile -- --reservation <exact-id-from-status>
```

Status emits only sanitized state, stable reservation/producer IDs, reason
codes, next action and (when verified) the original producer outcome. It
does not emit boot/process identity, raw paths or raw evidence. R03 reason
families include `P5_R03_LEGACY_OR_UNSUPPORTED`, `P5_R03_WRAPPER_ACTIVE`,
`P5_R03_TERMINAL_VERIFIED`, `P5_R03_FINALIZATION_MISSING`,
`P5_R03_SOURCE_OR_POLICY_CHANGED`, `P5_R03_OWNER_CHANGED`,
`P5_R03_TERMINAL_CONFLICT`, `P5_R03_PENDING_PUBLICATION_UNCERTAIN`,
`P5_R03_P4_OWNER_REQUIRED`, `P5_R03_SETTLED` and
`P5_R03_ALREADY_SETTLED`; existing P3/P4 filesystem, lock and receipt errors
remain authoritative when encountered. Missing, inaccessible, malformed and other I/O evidence use the bounded
`P5_R03_EVIDENCE_MISSING`, `P5_R03_EVIDENCE_ACCESS_BLOCKED`,
`P5_R03_EVIDENCE_MALFORMED` and `P5_R03_IO_UNCERTAIN` reason codes.
Unknown errors remain unresolved. The new P5-specific recovery module is
separate from the original P3 `dev_storage_recovery.py`. The developer-only
`p5-r03-recovery-status.schema.json` defines sanitized output and the R03
reason-code registry, without extending the application HTTP reason registry.
Fixture regressions enforce the source-to-contract reason inventory.

Phase A tests are fixture-only and use isolated temporary roots, simulated
capacity/process evidence and explicit before/after-publication fault windows.
They do not prove actual subprocess drain or production effects. The existing
P5 regression task (consumed by lite-quality CI) now includes the R03 fixture.
In a separate Codex qualification/finalization session, resolve the exact
draft head/tree, use a disposable native ext4 WSL2 clone and run:

```bash
task lite:dev:storage:p5:r03:regression
task lite:dev:storage:p5:regression
task lite:dev:storage:p4:regression
task lite:docs:generate
task lite:docs:check
task lite:check
```

Inspect resulting source/contract/documentation drift, CI evidence and exact
head readback. Exercise actual killed-wrapper/descendant-drain, mount
substitution, lock contention and interruption at fsync boundaries only in a
separately authorized disposable qualification environment. Do not use a live
admission slot, run cleanup, start the scheduler, or modify QTC/C3 for these
fixtures. Generated docs and CI results are deliberately not manufactured here.

### Phase B and C boundary

The minimal managed mocked-browser owner route is source-authored only.
Documentation, source packaging, cache generation, qualification controller,
coordinated runtime and release dry-run adapters, plus producer-specific
incomplete-run recovery, remain Phase B work. Actual native/producer recovery
qualification is Phase C. No production, R02, R04, R05, QL-V or QTC activation
is authorized by this source. R01's previously accepted bounded qualification
and historical 27 PASS / 3 PARTIAL ledger are not reopened.


## P5 R03 Phase B — producer integration continuation (source only)

Phase A above is historical and retained unchanged. Phase B extends the
same exact P5 slot, descriptor and owner verification protocol; it does not
introduce an execution owner, reservation history, cleanup scheduler or
accounting engine. All seven producer families have adapter source, but
coverage remains bounded and **unvalidated**. In particular, the complete
native controller lifecycle is not closed.

| Producer | Exact owner and terminal | Authored replay boundary |
| --- | --- | --- |
| Browser | Existing P4 browser owner, child v2 drain, terminal | Phase A ready replay; explicit interrupted receipt marker only |
| Documentation | P1A manifest stable ownership snapshot, native scratch, cleanup receipt and v2 drain | Original success or preserved failure/interruption; explicit marker-only completion for original failed/interrupted receipt |
| Source package | P4 package owner, archive/provenance/SBOM terminal, reference and dependency publication | Completed artifact only; offline readback on reconcile |
| Cache generation | P4 generation owner, GitHub or PyPI payload owner and verified terminal | Verified generation only; offline readback on reconcile |
| Release dry-run | Exact version, original shell boot/PID/start, claim, checksums, source provenance and SBOM | Completed output and canonical dist checksums only |
| Coordinated runtime | P4 run provenance, exact scratch locator, report, quiescence and component publication | Default report, isolated preflight terminal only; no cutover or recovery |
| Qualification controller | Canonical run owner, invocation lease, manifest, finalizer identity, cleanup and component source | Retained canonical pre-cutover cleanup only; native intent or removed root remains blocked |

```mermaid
flowchart LR
    B[Browser] --> R[Closed R03 dispatcher]
    D[Documentation] --> R
    P[Source package] --> R
    C[Cache generation] --> R
    L[Release dry-run] --> R
    T[Runtime preflight] --> R
    Q[Qualification controller] --> R
    R --> V[Exact owner terminal verifier]
    V --> S[Existing P5 slot]
```

```mermaid
sequenceDiagram
    participant O as Producer owner
    participant E as Existing owner evidence
    participant S as P5 reservation
    participant R as Explicit reconcile
    O->>S: Reserve and bind
    O->>E: Publish original terminal and finalization
    Note over O,S: Wrapper interrupted before settlement
    R->>S: Verify exact ID and interlocks
    R->>E: Reopen bounded custody and receipts
    R->>S: Atomically settle or preserve active slot
```

```mermaid
flowchart TD
    A[Stopped exact wrapper] --> B{Owner terminal and proof}
    B -->|Missing or conflicting| X[Preserve active reservation]
    B -->|Ready| S[Explicit reconcile]
    B -->|Interrupted browser or finalized docs failure| F[Explicit marker-only finalization]
    F --> S
    S --> C{All owner fences pass}
    C -->|Yes| D[Settle original slot]
    C -->|No| X
```

```mermaid
flowchart LR
    P5[P5 admission gate] --> P3[P3 recovery fence]
    P3 --> P4[P4 owner and run lease]
    P4 --> V[Bound terminal readback]
    V --> S[P5 settlement]
    V --> H[Ordinary dirty hints]
    H --> R01[R01 next observation]
    P4Q[P4 qualification reservation] -. separate .-> P4
```

```mermaid
flowchart TD
    Q[Controller invocation] --> M[Manifest and native intent fence]
    M -->|Pre-cutover retained cleanup proven| R[R03 terminal candidate]
    M -->|Native effect or removed root| B[Blocked: original owner review]
    T[Isolated runtime preflight] --> P[P4 report and component provenance]
    P -->|Exact terminal and quiescence| R
    P -->|Cutover or missing proof| B
    R --> S[Storage settlement only]
```

### Safety and rollout boundaries

* Missing owner, changed source/policy, changed boot or PID reuse, changed
  native custody, uncertain publication and non-finalized artifacts remain
  active. No age-based or force-clear fallback exists.
* Status is a bounded metadata candidate check, not a full offline archive,
  payload or dependency verification. Explicit reconcile repeats additional
  owner readback where implemented. The private runtime locator binds the
  original scratch path and native parent identity; no recovery path is
  supplied by the operator and no raw path is emitted.
* Controller invocations are multi-process and use a nonblocking exact
  invocation lease under admission; stage rechecks can take admission while
  holding the invocation lease, so recovery must not wait for that lease.
  A native resume/cutover/recover intent deliberately blocks storage replay.
  Ordinary controller completion after native actions or root removal needs
  further source closure; do not interpret this as qualification-only work.
* A marker-only finalization never creates a terminal, removes scratch,
  releases a report reference or rewrites a lifecycle manifest. A missing
  original docs terminal, missing descendant drain, partial package/cache,
  interrupted release generation and uncertain native runtime effects need
  their actual owner; no safe generic incomplete recovery is claimed.
* Custom controller roots/evidence and runtime report destinations remain
  outside the authored R03 route. Old slots cannot be retroactively bound.
  Do not downgrade the schema with an active R03 reservation. No P4 case
  reservation, R01 allocation, production, scheduler, QTC or C3 authority changes.

### Deferred qualification and exact owner review

Authored fixtures extend route dispatch, browser marker-only replay, docs
failed cleanup marker, package and both cache variants' incomplete fence,
release checksum/claim replay, controller native-intent and runtime missing
terminal fences. They do not prove actual producer processes, and positive
package/cache/controller/runtime terminal replay and broader crash-window
fixtures still need completion. The current branch is **not merge-ready**.

Run only in separately authorized disposable native WSL2/ext4 qualification,
after source closure and exact candidate head/tree pinning:

```bash
task lite:dev:storage:p5:r03:phase-b
task lite:dev:storage:p5:r03:regression
task lite:dev:storage:p5:regression
task lite:dev:storage:p4:regression
task lite:docs:generate
task lite:docs:check
task lite:check
```

Inspect status first; a separately authorized operator can reconcile the exact
ID. The additional explicit option is limited to supported already-existing
browser/docs terminal evidence; it does not run a producer or cleanup:

```bash
task lite:dev:storage:p5:r03:status
task lite:dev:storage:p5:r03:reconcile -- --reservation <exact-id>
task lite:dev:storage:p5:r03:reconcile -- --reservation <exact-id> --finalize-incomplete
```

No task, test, schema validation, build, documentation generation, CI
remediation, producer execution or recovery command was run during this
implementation continuation. Phase C remains deferred and is not a substitute
for the unresolved Phase B source gaps above.


## P5 R03 Phase B — residual source continuation (partial; unvalidated)

The Phase A and initial Phase B descriptions above are historical. This
increment adds bounded owner-specific continuation; it is **not source-complete
or merge-ready**. It has not been executed or qualified.

| Route | Residual change | Remaining boundary |
| --- | --- | --- |
| Controller | Exact invocation context, shared metadata status, native grant intent and activation lineage, terminal journal cross-check, pre-removal projection and original P4 cleanup source | Full native lifecycle and crash windows before cleanup-source publication remain unqualified; one native grant per opted-in run; incomplete cleanup remains protected |
| Browser | Explicit interrupted terminal from exact original v2 drain with no conflicting terminal, derivative or partial evidence | Actual descendant/drain and crash qualification deferred |
| Docs | Missing readiness marker for independently verified original success/failure/interruption terminal | Missing original lifecycle terminal still requires the original owner |
| Source package | Existing completed artifact replay preserved | Partial package finalization not implemented |
| GitHub / PyPI cache | Existing completed generation replay preserved | Incomplete generation finalization not implemented |
| Release dry-run | Existing completed output replay preserved | Interrupted release finalization not implemented |
| Runtime | Explicit readiness marker for original default preflight terminal and P4 publication, exact root disposition | Missing original terminal or native effects remain blocked; custom destinations not implemented |

The original controller cleanup owner captures a bounded, immutable
pre-removal projection before its existing explicit removal. It binds the
reservation, owner, native parent, quiescence, component observations,
original outcome and original finalizer. Settlement reconstructs the cleanup
projection only after confirming absence in the same parent, then requires
the existing P4 cleanup-source digest and component publication. It does not
recreate the removed root. If removal or publication stops before those proofs
exist, the reservation remains active. Retained roots still require original
manifest and fresh quiescence readback. Native journal acknowledgement alone
does not manufacture a successful qualification outcome.

No new runtime authority is granted: R03 cannot invoke native promotion or
recovery, issue grants, bypass newer-write checks, or start/stop services.
Custom routes, legacy reservations, uncertain custody and incomplete
publication remain fail-closed. R01 allocation and P4 qualification authority
are unchanged.

### Deferred Codex handover

After further source closure, pin the exact final draft revision and tree in
an isolated WSL2/ext4 workspace. First run the newly authored fixture selector,
then the existing Phase B and full regression tasks:

```bash
task lite:dev:storage:p5:r03:residual
task lite:dev:storage:p5:r03:phase-b
task lite:dev:storage:p5:r03:regression
task lite:dev:storage:p5:regression
task lite:dev:storage:p4:regression
```

The residual fixtures cover browser missing terminal and conflict cases,
controller invocation substitution, native journal disposition, and removed
root projection/replay with isolated P4 component-readback substitution.
They do not establish native runtime or P4 publication qualification.
Finish the missing producer-specific source paths, positive end-to-end
fixtures and actual isolated qualification harness before claiming Phase B
source closure. Qualification, documentation generation/checks, broad Lite
checks and CI repair are deliberately deferred. Preserve the previous R01
qualification evidence; do not reopen it or activate operational maintenance.


## P5 R03 Phase B — producer checkpoint continuation (source only)

This continuation reuses the existing owner leases, immutable receipt writer,
P4 publication functions and single P5 admission slot. It adds no scheduler,
cleanup authority or production execution path. It is not a qualification
result. Earlier Phase A/B text is retained as historical scope.

| Original producer | Newly authored recoverable publication boundary |
| --- | --- |
| Source package | Exact successful terminal checkpoint; original archive/SBOM readback and deterministic reference/dependency publication |
| GitHub and PyPI cache | Terminal checkpoint only after managed-generation exit, original payload and dependency readback |
| Release dry-run | Original authorized shell completion callback, exact output/canonical checksums and readiness replay |
| Docs | Original P1A cleanup checkpoint; exact receipt/manifest publication only, original child drain and scratch custody required |
| Controller | Post-cleanup checkpoint, exact retained/removed root and original native proof; absent P4 source/component publication |
| Coordinated runtime | Original default report and terminal checkpoint; absent deterministic component publication |
| Browser | Existing exact child-drain recovery retained; native killed-wrapper fixture added |

A checkpoint is not a new successful outcome or an execution grant. Before
the original native completion boundary, incomplete or conflicting payloads,
missing drain, partial component directories and unresolved native journal
effects remain protected. No build, download, installer, server stop, restore
or cleanup is replayed by the recovery command. Custom destinations remain
outside the current canonical controller/runtime route.

Deferred fixture selector:

```bash
task lite:dev:storage:p5:r03:producer-qualification
```

The selector includes the earlier R03 fixture file and a new isolated
producer fixture file: actual tracked archive/SBOM (local Syft prerequisite),
actual GitHub payload readback with fixture-only transport, local PyPI wheel
and offline pip/venv verification, and a Linux subreaper/owned-wrapper death
case. Controller and runtime fixtures exercise real P4 component/dependency
publication with simulated service shutdown; release uses exact fixture
checksums, not a real full release build. Native host qualification and full
controller promotion/recovery still require separately authorized execution.
No tests, builds, checks, documentation generation or native producer
execution were performed in this implementation session.


## P5 R02 — Producer peak measurement and stage-aware admission

**Disposition: P5 R02 — BOUNDED QUALIFICATION PARTIAL / BLOCKED.** The R02
source layer, contract, producer hook integration and synthetic regression
fixtures are present on this feature branch. Focused tests have run in the
native WSL2 checkout. Native producer execution, CI qualification, and
operational activation remain **UNVALIDATED** and are not implied by the
measurement records or by the existing R01/R03 history.

R02 adds a bounded sampled transition observer without changing the immutable
P5 reservation schema or R03 settlement binding. The observer is implemented
in `scripts/dev/lite/dev_storage_r02_measurement.py`; its private mutable
record is `.pocketlab-dev/storage-p5/r02-measurements/latest.json`. The P5
admission slot remains `.pocketlab-dev/storage-p5/admission/reservation.json`.
R02 never writes the admission slot, settles a reservation, authorizes
execution, or uses a sampled value to claim reclaimable bytes.

```mermaid
flowchart LR
  P0[P0 source and trust contracts] --> P1[P1 producer ownership]
  P1 --> P2[P2 declarative lifecycle policy]
  P2 --> P3[P3 private evidence and custody]
  P3 --> P4[P4 producer accounting and qualification]
  P4 --> P5[P5 serialized admission]
  P5 --> R01[R01 sampled allocation accounting]
  P5 --> R02[R02 sampled producer peak measurement]
  P5 --> R03[R03 interrupted-producer recovery]
  R02 -. advisory measurement .-> R02A[Stage-aware guest admission]
  R02A -. never changes .-> R03
  R03 --> S[Exact owner settlement]
```

### Measurement and admission workflow

Each managed invocation supplies its exact reservation binding to the shared
admission helper. R02 derives a canonical run root from the producer family
and run scope; it never recursively discovers a workspace, `/tmp`, a home
directory, or a shared tool cache. A missing root is recorded as unknown, not
as zero. The observer uses no-follow descriptor traversal, mount/device
closure, bounded entry/depth/time budgets, hard-link and symlink detection,
and shared-object de-duplication. It records apparent bytes, allocated bytes,
unique inodes, root/filesystem identities, sample coverage and limitations.

```mermaid
sequenceDiagram
  participant Producer
  participant Admission as P5 admission helper
  participant R02 as R02 private observer
  participant Slot as Immutable reservation slot
  participant R03 as R03 owner binding
  Producer->>Admission: require / recheck / terminal callback
  Admission->>R02: exact reservation + canonical stage
  R02->>R02: bounded run-root sample
  R02-->>Admission: record or conservative fallback
  Admission->>Slot: existing immutable source/capacity recheck
  Admission->>R03: unchanged owner binding and settlement path
  Slot-->>Producer: proceed, warning, or blocked
```

The seven source-owned producer families are represented by the shared hooks:
documentation, browser, source package, GitHub cache, PyPI cache,
qualification controller, coordinated runtime, and release dry-run. GitHub
and PyPI cache generation share the canonical `cache-generation` admission
family but have separate closed stage identifiers. The source-package, cache,
browser and documentation final publication calls pass explicit stage IDs;
controller and coordinated-runtime stages remain conservative fallback stages
because their current run roots are not replayable at the exact admission
boundary. Release dry-run has a closed publication stage for the CLI path.

### Stage envelopes and fallback

Stage identifiers and envelope bytes/inodes are code-owned constants. The
caller cannot provide a peak, envelope, route assertion or arbitrary stage
name. R02 samples are advisory evidence, not proof of a guaranteed future
allocation. A smaller demand is therefore valid only when the closed
source-owned stage envelope itself is a demonstrable bound and the current
record has the exact reservation/R03 binding, matching stage, two complete
fresh samples, complete baseline/current coverage, and no overlap, mount,
hard-link, symlink or other uncertainty reason. Stale, incomplete, overlapping
or mismatched telemetry returns the original full peak. A failed advisory
observation is passed to the existing R03 path as no measurement, so a valid
settlement can continue through full-peak admission rather than being
stranded by telemetry. When the checks pass, demand is the observed
incremental high-water plus the fixed source-owned transition envelope,
capped at the original full peak; it never subtracts observed bytes from the
reservation.

```mermaid
flowchart TD
  A[Stage recheck] --> B{Closed source-owned stage?}
  B -- no --> F[Full original peak
  P5_R02_STAGE_UNKNOWN]
  B -- controller/runtime --> N[Full original peak
  P5_R02_STAGE_NOT_REPLAYABLE]
  B -- yes --> C{Exact binding and two complete samples?}
  C -- no --> I[Full original peak
  P5_R02_MEASUREMENT_INCOMPLETE or BINDING_CHANGED]
  C -- yes --> D[Incremental sampled high-water + fixed envelope]
  D --> E[Min(original peak, stage demand)]
  E --> G[Guest/filesystem admission]
  H[Physical backing] --> P[Always full original peak]
```

The original protected reserve class and inode floor are unchanged and are
calculated from the original full peak. On WSL2, physical backing capacity is
observed separately from guest filesystem capacity and is never added to it;
physical admission continues to require the full original peak. R02 records
guest and physical observations as separate sanitized rows and never stores
raw Windows/VHDX paths or volume letters.

```mermaid
flowchart LR
  G[WSL2 guest ext4 capacity] --> GF[Guest free bytes/inodes
  protected reserve]
  H[Windows backing-volume observation] --> HF[Physical free bytes
  full peak only]
  G -. not summed with .-> H
  GF --> D[Admission decision]
  HF --> D
```

### Telemetry custody and R03 compatibility

R02 telemetry is private, mutable, bounded and replaceable only within its
own domain. A malformed or uncertain R02 record produces a sanitized refusal
or full-peak fallback; it cannot clear an active reservation. The immutable
P5 slot retains its existing strict schema and original `peak_bytes` and
`peak_inodes`. When an R03 descriptor exists, the R02 record carries its
binding digest for readback only; it does not duplicate or mutate the R03
descriptor. R03 remains the sole exact-owner settlement mechanism.

```mermaid
flowchart TD
  R[Reservation slot] -->|immutable source, scope, peak| A[Admission recheck]
  R -->|R03 descriptor| O[Exact owner recovery]
  A --> M[R02 measurement record]
  M -->|read-only digest linkage| O
  O -->|owner terminal and custody proof| S[Settlement]
  M -. never .-> S
```

Known limitations are intentional: sampling is not continuous; external
writers are not excluded; open-but-unlinked allocations are not observed;
shared filesystem extents cannot be attributed to one producer; a transition
between samples can be missed; hard links, symlinks, mount changes and
measurement limits make the sample incomplete; and coordinated-runtime's
temporary root is intentionally not guessed after cleanup. These conditions
fall back conservatively and never establish operational trust.

### R02 source and bounded qualification entry points

| Area | Current branch evidence | Status |
| --- | --- | --- |
| Measurement observer and schema | `dev_storage_r02_measurement.py`, `p5-r02-measurement.schema.json` | **VERIFIED** by focused fixtures |
| Immutable reservation compatibility | `dev_storage_reservation.py`, existing P5 reservation schema | **VERIFIED** by admission/R03 fixtures |
| Shared producer hooks | `dev_storage_admission.py` plus docs/browser/package/cache callbacks | **VERIFIED** by compilation and focused tests; native effects **UNVALIDATED** |
| Stage policy | Closed stage IDs, source-owned envelopes, full-peak fallback | **VERIFIED** by R02 fixtures |
| Task entry points | `lite:dev:storage:p5:r02:measurement`, `r02:admission`, `r02:status` | **VERIFIED** by Taskfile source inspection |
| Native producer peak runs | Docs/browser/package/cache/controller/runtime/release | **UNVALIDATED**; not executed in this continuation |
| CI/physical host qualification | CI, host allocation, production activation | **UNVALIDATED** and out of scope |

Focused bounded commands:

```bash
task lite:dev:storage:p5:r02:measurement
task lite:dev:storage:p5:r02:admission
task lite:dev:storage:p5:r02:status
```

The R02 fixtures are synthetic and do not launch producers. They verify sparse
file apparent-versus-allocated accounting, unique inode accounting, hard-link
and symlink refusal, overlap detection, missing-root unknown semantics,
private telemetry placement, R03 digest preservation, stage-envelope
application, full-peak fallback, protected reserve preservation, and separate
guest/physical reporting. No NAS archive, merge, release, deployment,
activation or destructive cleanup is authorized by this change.
