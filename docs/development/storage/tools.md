# Shell completions and VS Code

Discover tasks without remembering the entire namespace. You can use the CLI on its own.

=== "Bash"

    ```bash
    task lite:dev:storage:completion -- --shell bash
    ```

    Save the printed definition in a private file outside the checkout. Review its Task names and function body before sourcing that file in your current Bash session.

=== "Zsh"

    ```bash
    task lite:dev:storage:completion -- --shell zsh
    ```

    Initialize completion with `compinit` in a trusted Zsh session before loading the reviewed definition. If Zsh is unavailable, use Bash or the help search.

The definition replaces Task completion in that session. Open a fresh shell to return to your previous setup. Regenerate after Taskfile changes. Do not evaluate unreviewed output or automatically persist it in your profile.

## VS Code

Open the repository as a trusted workspace. Use **Tasks → Run Task** and choose a storage task from the [checked-in definitions](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json). For preflight, select the exact producer. The Observe entry writes evidence and can cause opted-in delivery. Check its effect before selecting it.

If the task picker is empty, check the workspace root and Task availability in that terminal. No storage extension is required.

```bash
task lite:dev:storage:help -- --search browser
```

[Back to the everyday workflow](everyday.md).
