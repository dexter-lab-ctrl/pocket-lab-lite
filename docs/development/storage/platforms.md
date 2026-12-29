# Platforms and prerequisites

Use the Linux checkout that owns the work. A second checkout, user or filesystem can have different evidence and a different admission decision.

| Environment | What you can rely on | What needs separate proof |
| --- | --- | --- |
| Linux Dev-PC | Source supports private directories, descriptor-based custody, locks and SQLite. | Actual filesystem, tools and producer coverage on that machine. |
| WSL2 | Use the distribution's Linux filesystem for the repo and scratch. Measure the backing host separately. | Windows free space, interop and desktop settings. |
| Windows desktop | A reviewed current-user helper can display messages for WSL2. | No native Windows P5 filesystem claim. |
| macOS | Helper source exists. | Native qualification deferred. |
| Termux / ARM64 runtime | The app remains an edge-first deployment. | Dev-PC storage tasks and qualification are outside the server phone workflow. |
| CI or headless session | Use isolated fixtures and supported machine output. | No borrowed desktop session or privileged setup. |

## Before the first command

1. Start with [developer onboarding](../../generated/development/index.md) and the [repository setup guide](../../generated/development/repository-setup.md). Use Git, Task v3, the project Python virtual environment and locked dependencies. A prepared environment is enough for inspection.
2. Work from the repository root as its owning user. Keep `.pocketlab-dev` private. Never route it through a symlink, shared Windows folder or another checkout. The scratch prerequisite can create directories when invoked by a producer.
3. Check the extra tools for your job. Packaging needs the verified Syft candidate and an acceptable temporary directory. Browser work needs the project Playwright setup. Rich display, a graphical session and systemd user timers are optional.
4. Keep independent capacity for the Linux filesystem, any backing volume and a configured destination. A destination can legitimately be disabled. Do not point at a live share to make a diagnostic turn green.

See [topology and custody](../../generated/development/storage/trust.md) and the [scoped assurance record](../../generated/development/storage/evidence.md).
