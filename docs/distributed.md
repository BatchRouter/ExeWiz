# Collect builds from separate machines

Use this route if one machine cannot export every desktop target. Start with one source revision, app version and build configuration. Use each engine's normal toolchain on the matching runner. Sign the native builds at the stage in the publisher's process required by the operating system.

1. Choose a fresh staging directory. On each machine, stage one target for the same revision. For source projects recognized by ExeWiz use `ewiz stage . -o stage --target linux-x64` (substitute the target). For Godot and Unity use the [engine helpers](engines.md). Each result looks like `stage/linux-x64/Game` and `stage/linux-x64.entry`.
2. Run `python integrations/stage_export.py archive --stage stage --target linux-x64 --output linux-x64.tar`. Repeat for each target. Tar preserves Unix executable permissions through transfer.
3. On a Unix collection machine, collect each artifact into one fresh stage with `python integrations/stage_export.py collect --stage combined --target linux-x64 --archive linux-x64.tar`. Use archives from your own controlled builds. Each target must be present exactly once.
4. Assemble and verify with `ewiz build combined -o Game.ewz --test --compression zipwiz --id org.studio.game --name "My Game" --version 1.0.0`. Then smoke-test the finished package on the real operating systems. `--test` verifies and extracts all six targets without running the game.

## Optional GitHub Actions template

[Copy this template](../integrations/github/universal.yml) into the game's `.github/workflows/` directory and copy [stage_export.py](../integrations/stage_export.py) to the game's `integrations/` directory. It only runs by manual dispatch on the default branch. It uses self-hosted runners and keeps the result for review. GitHub artifact storage still follows your plan and usage limits.

Install the intended ExeWiz CLI, Bash, Python 3.12+ as `python`, and the engine/tools in advance on the dedicated runners. Add `ewiz-build` and one matching target label to each available build runner. Allow more than one target label on a runner only if the installed toolchain can produce those targets. Give a Unix assembly runner the `ewiz-assemble` and `linux-x64` labels. Match the GitHub runner's version to the pinned actions' requirements. Restrict those runner groups to repositories and workflows you trust. Build scripts and game projects can execute code on those machines.

Do not attach these runners to a public repository. A pull request from a fork can include its own workflow that asks for the same labels, and the manual trigger and branch check in this template do not apply to that workflow. Keep the build in a private repository with no outside contributors. If a public repository is unavoidable, require approval for every outside contributor's workflow run and use single-use machines that hold no credentials. [GitHub self-hosted runner security](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions#hardening-for-self-hosted-runners)

Keep `ewiz stage` in the workflow for projects it can build. For Godot, replace it with `python integrations/stage_export.py godot --project . --stage "$stage" --target "$TARGET"`. For Unity, replace it with your Editor call documented in the [engine guide](engines.md). Pass the matrix's target and stage path through to your Editor script, and select the matching active build profile before the export. Upload only the staged outputs. Native signing credentials and engine licenses belong in your existing build infrastructure.

The assembly job only uses artifacts from its own workflow attempt. If one build fails, fix the cause and use **Re-run all jobs**. Assembly requires six targets and refuses a partial package. Artifact uploads have finite limits and may not suit multi-gigabyte games. For larger sets, transfer the same tar files through your existing artifact storage.
