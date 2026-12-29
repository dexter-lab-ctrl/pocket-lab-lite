# Console, Doctor and preflight

Use the Console to browse and Doctor to find the first condition that needs attention. Neither a view nor a suggested next command authorizes a producer.

=== "Console"

    ```bash
    task lite:dev:storage
    ```

    Use arrows and Enter on a supported Rich terminal, or a number and Enter. **01** is cached, **02** previews, **06** inspects recovery, **07** checks coordination and **10** searches the catalog. **12** opens Doctor and **13** offers preflight. **14** and **15** separate alerts from desktop capability.

=== "Plain text"

    ```bash
    task lite:dev:storage:doctor -- --format text
    task lite:dev:storage:maintenance:status -- --format text
    ```

    Prefer this on narrow terminals. Missing Rich, disabled color or a noninteractive stream should never be interpreted as missing storage evidence.

=== "Machine consumer"

    ```bash
    task lite:dev:storage:doctor -- --json
    task lite:dev:storage:preflight -- --producer source-packaging --format json
    ```

    Inspect `status` and `findings`, then `next_command` if present. A suggestion is text for review. Never pipe it into a shell.

## Read the result

Doctor prioritizes recovery, blocked and unknown conditions ahead of lesser warnings. A disabled optional destination can coexist with healthy local work. The advisory preflight considers full peak demand and leaves `reservation_created` false. Producer admission happens later with fresh evidence.

Place Task's `--` before handler arguments. Quote a search phrase as one value, for example `--search "source packaging"`. Use a single output selector. Productivity commands default to JSON off a terminal, except completion, which emits shell text. Some older Task wrappers preserve text on pipes. Use explicit JSON only on routes that declare it. Interactive review is a separate capability.

The [storage reference](../../generated/development/storage/everyday.md) includes internal boundaries that the user-facing catalog can omit. For saved reports, the terminal summary reads one UTF-8 JSON object up to 512 KiB on stdin. Its projection does not verify the report.
