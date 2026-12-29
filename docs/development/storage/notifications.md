# Configure optional desktop notifications

Keep CLI alerts available first. A desktop channel is a current-user choice that can send messages after later Observe publications. Choose **one** adapter. Setup is separate from merely reading the handbook.

```bash
task lite:dev:storage:alerts
task lite:dev:storage:notifications:status
```

## Choose a channel

- **Linux desktop** needs trusted system `gdbus` and `notify-send`, the same user's local session bus and a responding notification server. With consent, the enable route takes `--adapter linux`. A headless shell should stay CLI-only.
- **WSL2** can use a Windows helper with interop. The steps below assume a trusted local Windows installation and a supported Linux checkout.
- **macOS** has a signed-helper path and needs current-user permission. Qualification remains deferred. No helper establishes native P5 filesystem support.

## Prepare Windows and WSL2

1. In a disposable build checkout review the [project and dependency pins](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage-watch/windows/PocketLab.StorageWatch.csproj), .NET 10 SDK and matching Windows App SDK. Select `win-x64` with `x64` or `win-arm64` with `ARM64`. Use the [Windows setup steps](../developer-storage-lifecycle.md#windows-setup-and-wsl2-reuse) for build syntax.
2. Review the **complete publish directory**. Record hashes and provenance for all dependencies separately. Restrict replacement of files and parent directories. Keep the installation together. A hash of the executable alone cannot attest its libraries.
3. Verify the parser contract with the approved executable. In the intended non-elevated Windows session, authorize `<REVIEWED_HELPER> register` once, inspect `<REVIEWED_HELPER> status` and confirm OS notification permissions. Read the returned status even if the process exits successfully.
4. Map the local executable into WSL2 with `wslpath -u`. Require the exact absolute non-aliased path ending in `PocketLab.StorageWatch.exe` and an active `WSL_INTEROP` socket. Supply `POCKETLAB_WATCH_HELPER` and `POCKETLAB_WATCH_SHA256` through the trusted launcher. The digest must independently match the reviewed lowercase SHA-256.
5. With approval, use `task lite:dev:storage:notifications:enable -- --adapter windows --helper <EXACT_MAPPING> --sha256 <REVIEWED_DIGEST>`. Quote the path as one option value. The stored path and digest must match the independent pins on each invocation.
6. Check the existing user service's environment separately. A shell export is insufficient evidence for a future scheduled session. Preserve the same approved pins through the existing service configuration, without copying a stale socket, adding a timer or increasing frequency.

## Verify one layer at a time

Choose warning or critical minimum. Cooldown is 60–86400 seconds, default 900. Attempts are 1–3 total, default 2. Recovery messages require `--recovery`. Re-read capability and settings before any test.

With **separate consent for one submission**, `task lite:dev:storage:notifications:test` requests a synthetic notification. Record adapter acceptance, a visible Notification Center entry and a transient banner separately. If uncertain, stop. Do not keep sending. [PR #680 evidence](../../generated/development/storage/evidence.md) covers one user. A real scheduled transition still needs its own evidence.

## Roll back

Disable with `task lite:dev:storage:notifications:disable`. Waiting attempts are cancelled. An in-flight submission can finish. Verify disabled status, then invoke `<SAME_REVIEWED_HELPER> unregister` as the same Windows user if retiring the helper. Remove only your added pins from the shell and existing service. Preserve the Observe schedule and alert history. Re-review the entire installation after any change.
