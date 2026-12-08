# Active context

## Current focus
Set up Cline instructions and a starter memory bank for Porter.

## Agreed workflow
- Inspect existing code and callers before editing; preserve unrelated behavior.
- Protect production data, secrets, existing migrations, and deployment configuration unless explicitly authorized.
- Example configuration files may be edited.
- Use targeted tests, not a mandatory full-suite run for every change.
- Do not create Git commits automatically.
- Propose new dependencies or architecture and obtain permission before implementation.
- Report files changed, test results, untested paths, and outstanding issues.
- Update this memory bank after significant changes.

## Verify when starting work
- Read the current relevant source files and dependency manifests.
- Check actual configuration filenames and test environment before running commands.
- Do not assume snapshot content is newer than the working tree.
