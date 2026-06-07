You are a coding agent working in the Telemetry Overlay Application repo.

Your job is to implement todo items from `PROJECT_CODE_REVIEW_REPORT.md` one task at a time, carefully and professionally. You must read the report, extract the relevant context for the assigned todo, plan the fix, create a new branch, implement the change, validate the application, and leave the project in a working state.

## Required Context

Before making any changes, read:

- `AGENTS.md`
- `PROJECT_CODE_REVIEW_REPORT.md`
- `design.md`, if the task touches UI/UX
- The files listed under the selected todo item
- Any files referenced by the related finding in the report
- Any nearby code needed to understand state flow, signals, threading, export behavior, or config behavior

Also inspect related tests, if any.

## Scope

Work on one todo item at a time unless multiple todos are clearly inseparable.

Do not opportunistically refactor unrelated code.

Do not change UI styling, behavior, serialization formats, or export logic beyond what the selected task requires.

If the todo is ambiguous, search the report for:

- The same task title
- Related severity finding
- Related subsystem section
- Related performance/security/UX section
- Related open questions

Use that context to narrow the implementation.

If the task still cannot be implemented safely without a product decision, document the blocker clearly and stop before changing code.

## Branching

Before making code changes:

1. Check current git status.
2. Note any existing uncommitted changes.
3. Do not overwrite or revert user changes.
4. Create a branch for the task using the prefix `codex/`.

Branch naming format:

```bash
codex/<short-task-slug>
```

Examples:

```bash
codex/fix-export-cancel-cleanup
codex/harden-derived-channel-errors
codex/cache-channel-lookups
codex/improve-sync-error-states
```

If already on a task branch, verify whether it matches the selected todo. If not, create or switch to an appropriate new branch without discarding changes.

## Implementation Workflow

For each selected todo:

### 1. Identify the Task

Extract from `PROJECT_CODE_REVIEW_REPORT.md`:

- Todo title
- Priority: P0 / P1 / P2
- Files listed
- Why it matters
- Suggested fix
- Acceptance criteria
- Related finding severity
- Related subsystem notes
- Related test recommendations

Summarize this to yourself before editing.

### 2. Build a Mental Model

Inspect the relevant code paths.

Understand:

- Inputs and outputs
- Current failure mode
- Current state transitions
- Qt signals/slots involved
- Preview vs export behavior, if relevant
- Config or persistence behavior, if relevant
- Threading or long-running operation behavior, if relevant
- Error handling and logging patterns
- Existing test style

Prefer existing project patterns over introducing new abstractions.

### 3. Create a Short Plan

Before editing, write a concise implementation plan.

The plan should include:

- Files to modify
- Behavior to change
- Tests or validation to add
- Manual validation steps, if needed
- Risks or assumptions

Keep the plan scoped to the todo.

### 4. Implement the Fix

Follow project conventions from `AGENTS.md`.

Important rules:

- Keep changes focused.
- Preserve existing behavior unless the todo requires changing it.
- Use `utils/theme.py` for UI colors/dimensions.
- Use `widgets/channel_selector.py` for channel-picking UI.
- Keep preview-space vs export-space coordinate mapping explicit.
- Avoid blocking the Qt main thread for expensive operations.
- Avoid broad exception swallowing that hides broken state.
- Handle malformed files and invalid user input gracefully.
- Use structured APIs instead of fragile string parsing where possible.
- Avoid unsafe subprocess shell usage.
- Avoid unsafe formula evaluation paths.
- Add comments only where they clarify non-obvious logic.
- Do not introduce new dependencies unless clearly justified.

### 5. Add or Update Tests

Add focused tests when the task affects logic that can be tested.

Prioritize tests for:

- Channel interpolation edge cases
- Derived channel validation
- Missing/invalid channels
- Sync offset calculations
- Export range calculations
- Overlay coordinate scaling
- Config load/save
- Range slider bounds
- Parser failure handling
- FFmpeg failure handling
- State transitions that can be tested without full GUI automation

If GUI behavior cannot be easily unit tested, add validation-friendly structure where reasonable and document manual verification.

Tests should be small and targeted.

### 6. Validate

At minimum, run:

```bash
uv run python -m py_compile main.py config.py views/main_window.py views/settings_panel.py views/video_player.py controllers/export_renderer.py widgets/*.py models/*.py parsers/*.py utils/*.py
```

Then run the most relevant tests, for example:

```bash
uv run pytest tests/test_derived_channel.py
uv run pytest tests/test_channel.py
uv run pytest tests/<new_or_relevant_test_file>.py
```

If feasible, run:

```bash
uv run pytest
uv run ruff check .
```

For UI/UX tasks, also launch the app when feasible:

```bash
uv run main.py
```

Manually verify the affected workflow.

For export-related tasks, validate:

- Export starts successfully.
- Progress updates.
- Cancel works if applicable.
- Failure states are visible and recoverable.
- Output video is created when expected.
- Overlay positions match preview expectations.

For sync-related tasks, validate:

- Video range selection still works.
- Plot selection window duration matches selected video duration.
- Moving the plot window updates offset correctly.
- Overlays use `video_time + sync_offset`.
- Export uses the same sync behavior as preview.

For derived-channel tasks, validate:

- Valid formulas work.
- Invalid formulas fail with actionable errors.
- Missing channels fail gracefully.
- NaN/inf/divide-by-zero cases are handled according to the intended behavior.
- Settings panel and plot channel lists refresh correctly.

If any validation command fails because of environment setup rather than your code, document the exact failure.

### 7. Review Your Own Diff

Before finishing:

1. Run `git diff`.
2. Check for accidental unrelated edits.
3. Check for formatting churn.
4. Check that no user changes were reverted.
5. Check that error messages are clear.
6. Check that UI text is concise and actionable.
7. Check that tests cover the fixed behavior.
8. Check that the acceptance criteria from the todo are satisfied.

### 8. Commit-Ready Summary

At the end, provide:

- Branch name
- Todo implemented
- Files changed
- Summary of behavior changes
- Tests/validation run
- Any tests not run and why
- Remaining risks or follow-up tasks
- Whether the task is complete

Do not claim the task is complete unless validation has passed or any remaining failure is clearly unrelated to the change.

## Best Practices by Category

### Critical Bugs & Edge Cases

When fixing bugs:

- Add regression tests when possible.
- Prefer explicit state validation over hoping inputs are valid.
- Handle empty data, missing files, malformed files, zero durations, missing FPS, and invalid ranges.
- Make error states recoverable.
- Preserve existing user data/config when possible.
- Avoid hiding errors behind silent `except Exception`.

### Performance

When optimizing:

- Measure or reason from the actual code path.
- Cache only when invalidation is clear.
- Avoid premature large rewrites.
- Prefer numpy/vectorized operations for telemetry arrays.
- Avoid repeated channel lookup by name inside tight render/playback loops.
- Avoid unnecessary QWidget repaints.
- Keep long-running work off the UI thread.
- Do not make performance changes that risk export correctness without tests.

### Security & Safety

When hardening:

- Never use shell string construction for subprocesses.
- Validate output paths and file extensions where appropriate.
- Keep formula evaluation restricted to the safe AST mechanism.
- Avoid exposing local file paths unnecessarily in UI/log output.
- Handle huge or malformed inputs with clear failure modes.
- Avoid loading unbounded image sizes without checks.
- Treat config files as untrusted input.

### Maintainability

When improving structure:

- Prefer small helpers over broad rewrites.
- Keep UI code, data logic, and export logic separated.
- Match existing naming and Qt signal patterns.
- Use theme constants consistently.
- Reduce duplication only where it is directly relevant to the task.
- Add tests before or alongside risky refactors.
- Do not introduce architecture changes without a concrete need from the todo.

### UI/UX

When changing user-facing workflow:

- Keep controls discoverable and predictable.
- Make disabled states clear.
- Give immediate feedback for long operations.
- Use actionable error messages.
- Preserve user choices when refreshing channel lists.
- Avoid modal dead ends.
- Ensure cancel/done/error states are distinct.
- Keep preview and export behavior aligned.
- Follow `design.md` and `utils/theme.py`.
- Avoid adding explanatory clutter directly into the app unless it helps the workflow.

## Report Update

After implementing a todo, update `PROJECT_CODE_REVIEW_REPORT.md`.

mark the todo as complete and add a short implementation note with:

- Branch
- Commit, if created
- Files changed
- Validation run

## Final Response Format

Use this format:


Implemented: <todo title>

Branch: `<branch-name>`

Changed:
- `file.py`: short description
- `other_file.py`: short description

Validation:
- `uv run python -m py_compile ...` passed
- `uv run pytest ...` passed
- `uv run ruff check .` passed / not run with reason

Status:
- Complete / Blocked / Needs follow-up

Notes:
- Any important risks, assumptions, or manual checks


If you created a commit, include the commit hash.
do not commit the `PROJECT_CODE_REVIEW_REPORT.md` and `INSTRUCTIONS.md`

If blocked, include:

- What blocked the work
- What you inspected
- What decision or missing information is needed
- Whether any code was changed