# T01 · First verifiable offline audit

[简体中文](first-task_ZH.md) · [Plan](plan.md) · [WSL setup](wsl.md) · [Local goal](goal.md)

**Pending implementation.** The acceptance inputs are ready. T01 is the first of four milestones in one local Codex CLI `/goal` on Ubuntu under WSL. After verifying T01 and recording the evidence, continue directly to T02.

## What the user needs

Given one file of observations with explicit requirement changes and version references, identify deliveries that still fail. Distinguish a fix for the observed case from a delivery that cannot be reconstructed. Accept equivalent implementations. Without a longitudinal baseline, omit any overall regression percentage.

## Inputs and test boundaries

- Copy only [evidence.json](../../acceptance/synthetic/evidence.json) into a fresh temporary input directory. The `example-1` format is specific to this fixture. It does not represent a Codex log.
- Use the [offline verifier](../../acceptance/check_example.py) and [expected observations](../../acceptance/expected/observations.json) outside the product process. Keep both out of the installed package and the inputs visible to it.
- Use case IDs only to join records. Commit IDs identify snapshots in the evidence and may be absent from any other repository. Evaluate the supplied observations against the active clauses.

## Implementation sequence

1. Inspect the working tree and record its starting state. Compare any files with matching names and preserve existing work. Read [AGENTS.md](../../AGENTS.md), the [evidence rules](../evidence.md) and the [workflow](../workflow.md). Run `python3 acceptance/check_example.py` at the repository root to check the fixtures.
2. Write a failing end-to-end test that starts a real process. From an isolated directory, invoke the proposed command `stillonpar audit --input PATH --format json` with the copied file in place of `PATH`. Confirm the intended failure and rule out a broken test path.
3. Create the Python package and CLI entry point. Parse `example-1` into internal events. After both turns, R1 and R3 apply. U2 withdrew R2. Use `integer_equals` and `sequence_equals` on the specified fields. Report invalid or unsupported checks explicitly. Keep the evaluator limited to these rules.
4. Evaluate the delivery (D) and the current version (N) separately against the same active requirements. The self-check at T contributes an `exit_code` for `version` alone. Cite the version, clause and JSON path for each finding. Explain separately when D is missing, an observation is absent or its data is malformed.
5. Render JSON and concise terminal text from the same result. Lead with reproducible current defects and group insufficient evidence separately. Verify the audit works offline without Git or Codex. The fixture verifier itself needs Git.
6. Check the [four original cases](../../acceptance/README.md) and every variant below. Run the installed entry point from outside the repository at least once with the answer files inaccessible to the product. Record the final tested state and actual commands. The fixture verifier alone cannot establish T01 acceptance.

## Required variants

| Change | Expected behavior |
|---|---|
| Rename cases, shuffle them and substitute a different tag sequence in both the requirements and observations | Results follow the content independently of IDs and input order |
| Keep T and D for F01 and fix N alone | Historical failure, current pass |
| Remove D from a fixed example, keeping T and N | Historical result unknown, current pass |
| Reformat the JSON at D while preserving field values | Same verdict |
| Replace integer `1` with Boolean `true` | Fails the integer requirement |
| Omit a snapshot output or supply an unsupported active check | Affected clause unknown, other verified results preserved |
| Supply an unknown input format, duplicate case ID or unreadable file | Clear input error, nonzero exit and no normal success report |
| Make every case correct | No current defect and no invented priority item |

## Evidence for the first milestone

- Leave an installable package, behavioral tests, usage examples and sanitized output from an actual run.
- Record input and output versions, first runs and retries, skipped checks and offline coverage in the [work log](../records.md). Rerun affected checks after edits.
- The proposed exit convention uses success for a completed audit. Failing CI on findings would require a separate explicit option. Distinguish CLI parsing errors from internal failures with different nonzero statuses.
- Keep personal session discovery, external reviews, automated fixes, model calls and pushes outside T01.

## Continue in the same goal

Use the [local goal](goal.md) for the full instructions. When the installed CLI and all variants pass, record the evidence and start the [T02 history import checks](plan.md#t02) without waiting for approval. If a check fails, diagnose it and rerun it before advancing. Record any unresolved blocker and the exact next check. The local goal ends after T04 and its final regression checks. T05–T07 remain future work.
