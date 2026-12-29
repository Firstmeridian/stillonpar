# StillOnPar contributor instructions

[简体中文](AGENTS_ZH.md)

Read the relevant task in [the plan](docs/implementation/plan.md), its acceptance checks, [the handoff](docs/records.md) and the current working tree before editing. For the first WSL run, use [the T01–T04 goal](docs/implementation/goal.md) and [the T01 brief](docs/implementation/first-task.md). Verify each milestone before moving to the next. Keep changes attributable to one task at a time.

## Product boundaries

- Use StillOnPar for display, stillonpar for identifiers, and STILLONPAR_ for environment variables. Keep the earlier working title only in provenance notes.
- Keep the project independently buildable and testable. Keep personal repositories, vendor agents, live accounts and test-runner conventions outside the core.
- Keep audit sources read-only. Never execute commands copied from transcripts. Use explicit scope and a preview before opt-in runs or external transfers. Keep raw histories, private paths, tokens and private snapshots out of commits, exports and examples.
- Track the tested content separately from delivery and current checkout. Never fill missing evidence with HEAD. Distinguish a completed turn, a successful process and a verified requirement.
- Preserve original findings and first attempts. Append dispositions, corrections and retries. Mark missing evidence explicitly. Record requirement and grading versions. Never infer a hidden model identity from observed performance.
- Test offline using fixtures. Keep answer keys and future fixes outside the evaluated process. Do not import acceptance/check_example.py into the product. Do not branch on fixture IDs, exact commit IDs or output formatting.

## Evidence and handoff

Add a failing behavioral test, implement the smallest coherent change, then verify at the final working state. State commands, results, skipped checks and the tested revision or working-tree contents. Rerun affected checks after further changes. The fixture verifier alone cannot complete a product task.

Keep English `*.md` and Simplified Chinese `*_ZH.md` in sync for every development document, including this file, both READMEs, handoff records, decision records and user-visible changelogs. The English `AGENTS.md` is the instruction entry point. Run `python3 tools/check_docs.py` and review meaning, commands and status in both languages. Keep one copy of machine-readable evidence.

Preserve unrelated work and the existing LICENSE. Never auto-revert the audited project. Do not publish, push, tag, transfer private inputs or change remote resources without authorization.
