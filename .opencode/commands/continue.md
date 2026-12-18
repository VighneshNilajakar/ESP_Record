# OpenCode V2 Command: Continue ESP_Record Development

## Command Format

`opencode run --continue .` (or equivalent V2 format)

## Purpose

Resume ESP_Record development from the latest recorded project state. This command must use the Build agent and follow the autonomous development policy defined in AGENTS.md.

## Instructions

When this command executes, OpenCode must:

### 1. Read project instruction files

- **AGENTS.md** — Read the root AGENTS.md at the repository root. This is the primary source of all project constraints, architectural invariants, and development policy. Do not proceed if AGENTS.md is missing or contradictory.

- **ROADMAP.md** — Read the development roadmap. Identify the current phase and the next incomplete task. Use the roadmap's phase structure and acceptance criteria to guide work.

- **PROGRESS.md** — Read the persistent execution state. Understand what has been completed, what is outstanding, and what blockers exist. Update progress after each meaningful milestone.

- **DECISIONS.md** — Review existing engineering decisions. New decisions must follow the established log format. Decisions that change fundamental project behaviour must be documented here and may require user review.

### 2. Inspect actual repository state

- **Git status** — Inspect `git -C <repo> status` to understand the current working tree. Preserve pre-existing working-tree modifications. Do not commit, push, force-push, reset, or clean.

- **File listing** — Verify which source files exist and their current state. Check that no application source files were inadvertently modified.

- **Test results** — Record the last known test outcomes (Python: 31/31 pass; native C++ host test status; PlatformIO compile status).

### 3. Identify the next incomplete task

- Consult ROADMAP.md to determine the current phase.
- Within the current phase, identify the highest-priority incomplete task.
- If all tasks in the current phase are complete, advance to the next phase.
- If no phase has incomplete tasks, the roadmap is complete.

### 4. Complete the task independently

- Read the existing implementation thoroughly. Do not assume; verify.
- Plan the engineering solution based on the existing architecture and AGENTS.md constraints.
- Implement the change. Prefer conservative decisions that preserve existing functionality.
- **Do not require user approval for routine technical decisions.** If a decision is within the established architecture and reversible, use engineering judgement.

### 5. Add or update tests

- Add regression tests for functional changes.
- Test failure paths as well as success paths.
- Never delete existing tests to obtain a passing build.
- Never weaken existing assertions.
- Preserve `-Wall -Wextra -Werror` host compilation.

### 6. Execute relevant verification

- Run Python tests: `python -m unittest discover -s tests -p "test_*.py" -v`
- Run native C++ host tests (if applicable): `g++ -std=c++17 -Wall -Wextra -Werror ... -o build/test_adr && ./build/test_adr`
- Run PlatformIO compile checks (if applicable): `pio run -e <environment>`
- Verify build artifacts are not committed to the repository.

### 7. Diagnose and fix implementation-related failures

- If tests fail, investigate the actual cause.
- Try up to three meaningfully different correction approaches.
- Record unresolved failures accurately in PROGRESS.md under "Outstanding issues."
- Never hide failing tests; never fabricate results.

### 8. Review changes

- Review the diff carefully. Confirm that only the intended changes were made.
- Verify that no application source files were modified outside the task scope.
- Check that existing invariants are preserved (audio invariants, resource management, label/filename grammar, etc.).
- If using `replaceAll` in edits, ensure the change is unambiguous and safe.

### 9. Update progress and decision documentation

- **PROGRESS.md** — Update the "Overall status," "Current task," "Completed work," "Outstanding issues," and "Next action" sections.
- **DECISIONS.md** — If a new significant decision was made, add it to the decision log following the established format. Document the decision ID, date, context, problem, chosen approach, alternatives considered, technical reasoning, files affected, and compatibility implications.
- If a decision changes fundamental project behaviour or conflicts with existing architecture, mark it as requiring user review.

### 10. Continue with the next eligible task

- After completing the current task and updating documentation, proceed to the next incomplete task.
- If all roadmap tasks are complete, the development workflow is finished for this session.
- If blocked by physical hardware or missing external access, record the blocker in PROGRESS.md under "Human action items" and continue independent software work. Do not stop the entire roadmap because one hardware validation task is outstanding.

## Command Arguments

### Optional phase specification

`opencode run --continue . phase-2`

When a phase is specified, the command focuses on completing the highest-priority incomplete task within that phase before advancing. If the phase is already complete, the command reports status and suggests the next phase.

### Without arguments

`opencode run --continue .`

The command resumes the next incomplete roadmap task, starting from the current phase in PROGRESS.md.

## Safety Rules (from AGENTS.md)

The command must respect these human-intervention boundaries:

- **Physical hardware validation** — Requires user action; record blocker and continue independent work.
- **Firmware flashing or uploading** — Requires user action.
- **Missing credentials** — Requires user provision.
- **Destructive operations** — Requires explicit user authorisation; do not perform automatically.
- **Fundamental, unresolved architectural choices** — Require user review; document in DECISIONS.md.

The command must not repeatedly ask for approval of routine technical decisions. For ordinary development work, OpenCode should behave as an autonomous engineering agent within the approved project scope.

## Example Execution Flow

```markdown
1. Read AGENTS.md → confirm project constraints and invariants
2. Read ROADMAP.md → identify current phase (e.g., PHASE 1)
3. Read PROGRESS.md → understand current task and blockers
4. Inspect git status → verify no unexpected modifications
5. Identify next task: "Verify resource lifecycle invariants"
6. Read existing implementation (RecorderController.cpp, test_controller.cpp)
7. Plan solution: add writer lifecycle test for streaming failure path
8. Implement test and verify existing behaviour
9. Run Python tests: 31/31 pass; native C++ tests pass
10. Review diff → only intended changes made
11. Update PROGRESS.md: completed work, next action
12. Continue with next eligible task
```