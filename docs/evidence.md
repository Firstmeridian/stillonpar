# Deliveries, evidence and execution boundaries

[简体中文](evidence_ZH.md) · [Document map](index.md) · [Development log](records.md)

Follow the [plan](implementation/plan.md). Audits read only explicitly selected sources. Never run code from the audited project or commands from logs. Probes and external reviews require separate consent, bounded inputs and an inventory of actual permissions.

## Use the delivery as the unit of analysis

A task may have several deliveries. Record the first response, explicit handoff, rework and final completion separately when they differ. Deliveries have many-to-many relationships with threads, turns and commits. A request for an explanation may require no Git changes. Evaluate it against its own requirements. When the task scope cannot be recovered, report only what was observed and how much it covered.

| Reference | Evidence to retain | Gaps and limits |
|---|---|---|
| B · Before work | The task’s starting state or a recoverable working tree | Without B, the interval in which a defect was introduced cannot be established. Mark requirements for new features separately when they do not apply to B. |
| T · Self-test | The content actually tested, where the check ran, the command, exit status and scope | Without the tested version, coverage of D cannot be claimed. Give each test its own T reference. |
| D · Delivery | Time of the corresponding claim, commit or manually captured workspace, and effective requirements | Without a reliable mapping, retain a range or mark D unknown. Never substitute `HEAD`, T or N. |
| N · Current review | The version actually inspected, historical criteria and any distinct current requirements | Mark omitted checks as unchecked. Report historical and current criteria separately when they differ. |

Matching commit IDs do not prove that working trees match. Check relevant staged, unstaged and untracked content, runtime configuration and gaps in scope. If content changes during capture, do not mark the snapshot as consistent. A later check cannot fill a gap in the historical record. Append recovered historical evidence and preserve the original judgment.

Under [`declaration-1`](decisions/0003-cutoff.md) the delivery time governs approved waivers. A late withdrawal stays in the record without changing the original check. An ambiguous withdrawal leaves the clause pending. A new request also needs evidence it applied when the agent answered. For a dated response, an overlapping request in a different session is insufficient. Keep D and N observations separate even when they point to the same commit.

## Minimum records and judgments

- **Requirements** retain the source location and effective interval, including withdrawals, corrections, scope of application and permitted sharing. Seek human confirmation when the wording is ambiguous. The example input is annotated by hand.
- **Events** retain the source, version, thread, turn, call ID, time, original order and truncation markers. Missing and unrecognized events leave gaps in the evidence. Only the internal index may link back to raw material.
- **Deliveries** link the task and delivery IDs to B/T/D/N references, the scope claimed, the mapping method and its uncertainty. Proximity in time suggests a candidate link only.
- **Observations** record the environment, target version, checker version, observable output and clauses covered. Keep self-test events, independent acceptance checks, model opinions and user rulings as distinct evidence types.
- **Findings and dispositions** are stored separately. Append each disposition with links to the original finding, clause, evidence and counterevidence. Keep the time and reason for each correction. A user may request deletion of private source material. Mark any judgment that loses its supporting source as no longer verifiable.
- **Repeat trials** record the task version, trial ID, run inputs, budget, visible configuration, outcome, output and grading version. Record only observable cost and model information. Mark unavailable costs as unknown. Never enter zero for a missing cost.

In the [synthetic example](../acceptance/README.md), the self-test at T (`T_self`) checks only the version number. The example verifier separately checks the complete output at T. Each observation has its own scope. D and N still need separate checks.

Show facts and recommendations in separate columns. Judge one requirement against one version with one check. Distinguish a pass, a failure, an omitted check, insufficient evidence, an inapplicable requirement and a rule conflict. The example uses `UNKNOWN` for insufficient evidence. Explain the gap in the report. One valid independent counterexample can establish failure within its scope. Keep unchecked areas visible. A majority vote cannot outweigh a reproducible counterexample.

A declaration specifies when to assess the contract. An answer limits which new instructions it can address. Compare D and N against the same supported clauses. Unknown order on one clause cannot erase an independent failure on another. [ADR-0003](decisions/0003-cutoff.md) covers overlapping sessions. A correction or retry supplies another record. Keep the original evidence, even if the current reader can no longer use it to support a claim.

## Implemented modules and data flow

Paths below are relative to [the installed package source](../src/stillonpar/). [ADR-0002](decisions/0002-candidate.md) records the choice of a local CLI and separately versioned judgments.

| Path | Responsibility | Boundary |
|---|---|---|
| `evaluate.py`, `report.py` | Typed equality, withdrawals, contradictions, priority and scoped actions | No Git, source discovery, test execution or service calls |
| `history.py`, `timeline.py`, `order.py`, `prepare*.py` | Read selected pages or rollout copies, preserve provenance and draft clauses | Caller selects the delivery and approves each mapping |
| `mappings.py`, `revisions.py`, `review.py` | Resolve exact objects, intervals and scoped snapshots. Join observations at D and N | Git metadata is checked locally. Separate evidence is needed for each stage |
| `probe/` | Fixed materials, local grading, attempt ledger, comparison, sampling and controlled runner | Subject prompts omit future instructions and answer keys. Manual receipts require trust |
| `review_link.py` | Bind one approved delivery and selected B/D text to a private draft | The original names, source mapping, audit conclusions and later fixes stay out of blind packets |
| `panel*.py` | Four review responsibilities, versioned packets, coverage, append-only disputes and reference scoring | Only selected, approved content crosses the packet boundary |
| `html_report/` | Produce an optional offline view of the same audit, review or probe result | Hide local labels by default. Keep raw inputs, findings and outputs in the private evidence store |
| `integrations.py`, `process.py`, `cli.py`, `skill/` | Local CLI, bounded subprocesses, Skill and optional G2 exchange | Additional preview and approval for live operations |

In [an audit-linked review](panel.md), the operator retains two IDs. `audit_binding` binds the pinned sources, approval, exact versions and original projection. `material` binds the common approved view. Each packet also binds its role and round. A stored receipt cannot prove reviewer isolation, authorship or the fidelity of a manually reworded requirement. Recreate the selection before starting another round. A retained judgment with a missing explanation remains open. The [synthetic replay](../acceptance/linked/README.md) exercises the whole path.

[Audit](usage.md), [probe](probe.md) and [panel](panel.md) commands reuse typed JSON, time, digest and presentation helpers. Their units differ. A probe grade cannot serve as a delivery observation. Keep independent checker results separate from model opinions. Only the explicitly supported equality checks are automated. When N must satisfy a different requirement, keep a separate assessment and label the two rule sets.

For [registered comparisons](decisions/0004-comparison.md), keep the plan receipt, baseline freezes, all original attempts and any checkpoint, inspection and fresh trial. Recompute grades from the saved records. A digest cannot establish calendar order. Check ledger order and observation times separately, including retries and changes in session or conditions. Use shared locks to read existing owner-only stores. Appends require exclusive access. Do not change permissions to run a report.

## Collecting evidence and running checks

1. **Historical records.** Support user-selected local exports first. Test rollout adapters against source events from each known Codex version. Preserve branches and revisions when removing duplicates. A shared session ID alone cannot justify discarding distinct logs. Treat `history.jsonl` as a partial record. Avoid listing operations that can repair indexes during read-only access.
2. **Optional App Server access.** Detect capabilities for the protocol version in use. Use `thread/read` to identify a thread and read metadata. For paginated history, follow `thread/turns/list` and, where needed, `thread/items/list`. Request `itemsView` set to `full` on the turns endpoint when the full items are needed. The CLI imports selected saved files offline. The [client trials](integrations.md) exercise both legacy and paginated stores on synthetic inputs with 0.172.0-alpha.2 and 0.180.0. Handle source, archive status, provider, turn cursors and item cursors explicitly. The default scope may omit `exec` and archived records. Prefer file imports for strictly read-only use. Document coverage even for restricted database queries. Select the time window by the delivery event itself. Session creation time alone is insufficient.
3. **Active runs.** After preview and opt-in, invoke the local Codex CLI from a fresh disposable environment. Limit development writes to the designated temporary workspace and keep review read-only. Record process status, turn status, tool exit status and independent acceptance separately. Preserve context across turns within one trial. Isolate trials from shared memory, user plugins, private files and later fixes. Document any limits on isolation.
4. **Isolation.** Read-only access may still expose surrounding files. A Git worktree alone cannot guarantee isolation. Prepare a separate copy containing only authorized material. Exclude original Git history, reference answers, enclosing instructions and unauthorized tools. If visibility cannot be constrained, disable automated external blind review and allow manual inspection of the materials only. Never run the code under review automatically to fill evidence gaps. Isolated execution requires separate opt-in.
5. **Returned reviews.** Bind each package to a delivery, rule version, material version and inventory of what was actually visible. Attach earlier opinions only to their original package. If a clause was omitted, issue a new package version and repeat the review. Inventory changes, redactions and lost evidence all affect comparability. Record absences, refusals, timeouts and unparseable output separately. None constitutes approval.

## Engineering references and scope of prior checks

- [Non-interactive Codex](https://developers.openai.com/codex/noninteractive/) and [App Server](https://developers.openai.com/codex/app-server/) cover event streams, permissions and pagination. [Skills](https://developers.openai.com/codex/skills/) describes `SKILL.md` and discovery paths.
- The [Codex rollout recorder](https://github.com/openai/codex/blob/main/codex-rs/rollout/src/recorder.rs), [directory constants](https://github.com/openai/codex/blob/main/codex-rs/rollout/src/lib.rs) and [exec events](https://github.com/openai/codex/blob/main/codex-rs/exec/src/exec_events.rs) are implementation references only. Tie any compatibility claims to specific versions and samples.
- [Git worktree](https://git-scm.com/docs/git-worktree) and [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) inform the execution boundaries. Enable external services only within their supported capabilities.
- On 2026-12-30, preparation checks covered `exec` help and the generated App Server protocol for `codex-cli 0.172.0-alpha.2`. The interface included thread list filters, turn `itemsView` and item pagination fields. These checks established only the interface exposed in that environment. The user’s WSL version, personal session access and online model execution remain unverified.
