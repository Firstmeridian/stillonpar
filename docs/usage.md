# Audit a past delivery

[简体中文](usage_ZH.md) · [Installation](../README.md) · [Example output](../acceptance/example.txt) · [Contract](evidence.md)

Supply single-value options only once. The CLI stops before reading or writing evidence if a later option would replace a previous value. Repeat `--index` for separate sessions. Use [preparation](prepare.md) to combine rules, approved entries and separate observations. When a command takes a single `review-1`, keep all relevant entries together in that document.

## Start with a synthetic case

Install the CLI as described in the README. Start in the StillOnPar checkout and keep the same shell. Save its path before switching to the disposable example directory. Use `--language javascript` to generate the same scenarios in Node.js instead.

```bash
checkout="$PWD"
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/sample" --language python
cd "$work/sample"
stillonpar history --index codex/index.json --format json
stillonpar history --index codex/index.json --links review.json --include-text
stillonpar versions --repo repo --input review.json
stillonpar audit --repo repo --index codex/index.json --input review.json \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei --format json
```

Inspect `review.json` and the two exported pages side by side. In the catalog example, the author tested only the version number, then edited the exporter. R3 still requires two copies of the same tag. The independent output contains only one. Removing the D mapping from this entry leaves D unknown while the failure at N remains actionable. Change only temporary copies when trying variants.

The example driver supplies observations by executing its own fixed synthetic programs after checking their bytes against Git. The auditor never starts those programs. It checks local object identity and compares submitted results, so its conclusions depend on who collected the evidence and how.

## Audit commands

Use [prepare](prepare.md) for a guided first audit. It lists selected sessions, drafts clauses, requires approval and imports independent observations. The manual contract below also supports existing records.

| Command | Required inputs | Behavior |
|---|---|---|
| `history` | One or more `--index` paths | Assemble turn order and display gaps. Add `--links review.json` to show explicit declarations. |
| `versions` | `--repo` and `--input review.json` | Resolve mappings, ranges and corrections. Repeat `--snapshot FILE` to allow specific snapshot files. |
| `snapshot` | `--repo` and one or more `--file` paths | Preview selected paths. Save only with both `--confirm` and `--out`. |
| `audit` | `--input`, plus `--index` and `--repo` for `review-1` | Present a prioritized report. Repeat `--index` for more threads, `--snapshot` for more saved files. |

All commands support `--format text` (default) or `--format json`. For a private, self-contained summary, use [`audit --format html`](configuration.md). Exit 0 means the operation completed, even with findings. Exit 2 indicates invalid inputs or usage. Exit 1 indicates an internal failure. Inspect report counts before making decisions. No command edits the audited sources or rolls back code.

## Prepare evidence

### 1. Select page exports

Use [the example index](../acceptance/synthetic/codex/index.json) as a template. This is a StillOnPar envelope for saved [Codex App Server](https://developers.openai.com/codex/app-server/) `thread/turns/list` result bodies. Each page is a separate sibling file without the JSON-RPC envelope. Use one index per thread and sort direction. Retain the exact source version, thread ID, cursors and `itemsView` from the request and response. Add `archived` (boolean) or `branch` (identifier) where applicable. Supply only selected, sanitized local copies.

Local App Server checks used Codex CLI `0.172.0-alpha.2` and `0.180.0` on synthetic legacy and newly recorded paginated threads. [Source coverage](prepare.md) differs by history format. Other client versions are flagged. For the experimental rollout adapter, specify one selected uncompressed `.jsonl` with a `session_meta` header per `--index`. See [source limitations](prepare.md) first. The audit never opens an account or discovers histories. Command-only `history.jsonl` is insufficient. It preserves source positions for identical occurrences and flags divergent revisions. Unknown, truncated or partial items limit coverage. Text and command bodies are hidden by default. `--include-text` is for pre-sanitized exports only. Simple display filtering cannot guarantee removal of sensitive data.

### 2. Declare work and confirm requirements

The generated `review.json` is the complete editable example. Its top level is `{"format":"review-1","entries":[...]}`. One entry describes one declared event. Duplicate entry IDs are rejected.

| Field | Meaning |
|---|---|
| `id`, `task`, `kind` | Unique event ID, stable task ID, and `delivery`, `candidate`, `not_delivered`, `cancelled` or `interrupted`. Reuse a task ID for rework. Only explicit deliveries count. |
| `at` | Supply an offset timestamp such as `2026-12-29T00:01:10.123456+08:00` or use `Z` for UTC. Offsets require hours and minutes in range. Preserve at most microseconds of precision. The same checks apply to mapping corrections. The window runs from `--since` inclusive to `--until` exclusive in `--timezone` (default UTC). Linked earlier and later events remain context. |
| `turns` and `source` | List supporting turns in start order as `{id, thread, turn}`. When sessions overlap, the delivery turn may have started earlier. If its end is missing, supply an explicit handoff time. A complete final reply dated after supporting turns started and by handoff can establish overlap. A reliable end or complete dated event can bound a supporting start recorded only to the second. The final reply does not date other items. Each `id` is an alias within this entry. Add `branch` or `revision` from the history JSON to disambiguate. End with the turn identified by `source`. Timing alone supports only a candidate. |
| `requirements` | Human-transcribed clauses with an ID, `from` alias, optional `until` alias for a later withdrawal, `field`, `check`, `value` and `approved`. Verify the exact source, withdrawal and when they took effect. Set `approved` to the JSON boolean true only after review. |
| `test` | Optional `{source, item, assertion}` identifies one historical command and its claimed scope. The exit code cannot replace an independent check. |
| `versions` | Map B, T, D and N separately. Each declared reference follows the version rules below. |
| `corrections` | Append `{stage, ref, at, reason}` to correct a mapping in chronological order. The report retains both mappings. Keep the original file for provenance. |
| `observations` | D and N each take `{version, checker, environment, output_json}`. Use a versioned checker description, the observed environment and the raw JSON output as a string. The version must exactly match the effective reference. A placeholder checker or environment such as `not_run` supplies no observation for that stage. A separate clause conflict can still be visible. In a prepared template, leave all three result fields null until these details are known. |

A confirmed clause looks like this.

```json
{"id":"R3","from":"U2","approved":true,"field":"tags","check":"sequence_equals","value":["a","a","B"]}
```

The checker compares a literal top-level field with an integer (`integer_equals`), an ordered JSON array (`sequence_equals`) or a typed JSON value (`json_equals`). An explicit `null` requires the field to exist. Omitting the expected `value` is invalid. Types are exact. Objects ignore key order and arrays preserve order, case and multiplicity. Unknown rules and missing or unconfirmed instructions leave gaps. Conflicting equalities are flagged. A failed check at another field remains valid. D and N both use requirements in force at the delivery. For changed current requirements, run a separate labeled assessment and retain both reports.

The smaller `example-1` [observation file](../acceptance/synthetic/evidence.json) contains pre-transcribed turns, requirements and cases. It uses supplied version labels without consulting Git. Review input `review-1` adds approval, source resolution, version checks and evidence provenance.

#### Check withdrawal timing

Keep `until` even if the withdrawal came later. Its turn is independent context and need not overlap a dated response when the source turn has no end. Include its turn before the final `source` reference, including when that turn started after delivery. With `prepare draft`, select the turns explicitly using `--turn` and supply the actual handoff with `--at`. The audit checks the full user messages and their order. An alias identifies a whole turn. A later alias alone cannot establish a later instruction.

Suppose the original requirement was `items=3`, the answer came at 5 seconds and delivery was declared at 6 seconds.

| Withdrawal | Effect on the check |
|---|---|
| 5.5 seconds | The approved waiver applies at delivery. The report records that it came after the answer. This does not prove the agent saw it. A new demand after the answer stays pending. |
| 6 seconds in another session, or an interval crossing 6 seconds | Order is uncertain. Review the evidence before approval. |
| 8 seconds | The historical clause stays active for both D and N. Observing 2 at D fails. If N yields 2, the action is `FIX`. If N yields 3, it is `NOT_REPRODUCED`. |

In audit JSON and the approval preview, `withdrawal_cutoff` identifies the [decision rule](decisions/0003-cutoff.md) as `declaration-1`. Each `withdrawal_evidence` row identifies the clause and aliases, its `status` (`active`, `withdrawn` or `pending`) and the timing of the withdrawal. Read `at_delivery` and `relative_to_response` separately. Each can be `before`, `after` or `uncertain`. A tied or overlapping new demand from another turn cannot establish a failure against a dated response. Incomplete or unordered evidence needs review. Keep the original files. If an old approval needs refreshing, inspect the original draft and repeat approval and observation collection.

### 3. Bind versions

Use `{"kind":"commit","id":"FULL_OBJECT_ID"}` for an exact commit, `{"kind":"range","start":"FULL_ID","end":"FULL_ID"}` for an ancestry interval, or `{"kind":"unknown","reason":"lost workspace edits"}` for a gap. Replace the placeholders with immutable local object IDs. A range, dirty commit, missing commit object or unverifiable snapshot never produces an exact version. Resolution checks the commit identity. A partial clone can contain that commit while lacking a referenced tree or file blob. Obtain the independent observation from a complete, matching checkout, and document missing files as gaps. N is the version supplied for review. It is not implicitly today's HEAD.

To retain selected uncommitted files, preview first. Inspect its scope, then set `ID` to the exact `sha256:...` preview identifier before the second command.

```bash
stillonpar snapshot --repo repo --file catalog.py --format json
stillonpar snapshot --repo repo --file catalog.py --confirm "$ID" --out capture.json
stillonpar versions --repo repo --input review.json --snapshot capture.json
```

To use this capture, supply `{"kind":"snapshot","id":"sha256:..."}` for the corresponding stage, supply separately bound observations, and pass `--snapshot capture.json`. The example manifest initially has no such mapping. The auditor ignores paths embedded in mappings.

A capture includes selected paths, base blob IDs, index bytes and working bytes. Keep this private file outside the repository. Remove it when no longer needed. A changed preview or a difference between scans cancels capture. This cannot provide an atomic filesystem freeze. Only ordinary Git roots with an existing commit and selected regular files are supported. Snapshot capture excludes linked worktrees, split indexes, intent-to-add placeholders, symlinks, submodules and conflicts. Selected index entries marked `skip-worktree` or `assume-unchanged` require a separate account of their state. The command refuses those selections. Earlier captures did not record these flags. Files outside the scope remain unverified.

## Interpret the result

`stillonpar-report-1` separates facts from recommendations. `FIX` indicates a present counterexample. `NOT_REPRODUCED` preserves an earlier failure with a pass now. `RECOVER` calls for better evidence, `CONFLICT` for resolving incompatible rules, and `NOT_DELIVERED` keeps unfinished cases separate. `PASS` is scoped to these inputs. A known version with no independent check can be `UNCHECKED`. Missing or unreliable evidence is `UNKNOWN`. A pending task has no applicable current check. Check global and per-entry gaps even when one clause passes.

Reports may include compared values, IDs, file names and supplied reasons. Inspect them before sharing. There is no service-wide quality estimate or model-routing inference. Run [fixed trials](probe.md) or organize [independent review](panel.md) separately.

A declared handoff must have a complete agent response (final or without a phase) available at the declaration. Commentary alone cannot anchor D. An explicit completion time can be coarse. Its latest possible instant must be at or before the handoff. For an item without a completion stamp, verify the [listed turn end](prepare.md) against the handoff. If that end is missing, inconsistent or later, supply better evidence. The full timeline stays visible. JSON decimals that would silently change value during parsing are unsupported.

For a disputed cross-session request, read `active`, `pending` and `delivery_confirmed` together. A bad answer clock can prevent attribution to D. An approved instruction proven earlier than the source turn can still fail at N. If the turn has several matching revisions, inspect `timing_candidates` and pin the actual branch and revision. Those alternatives constrain time only. They cannot supply D, a self-check or an approved text. Keep an old approval for comparison and [prepare](prepare.md) a new one after correcting the evidence.

## Compare scoped observations without a conversation

Use `example-1` for a transcribed contract, including a public specification with no agent attribution. Assign each dated source a short alias in `turns` and keep an independent source map. A `commit` in this input is a supplied opaque version label. Use distinct, traceable labels. Empty evidence markers such as `unknown`, `not_collected`, `N/A` and all-zero object IDs cannot support a finding, even when an output is present. The audit does not verify its existence or prove who delivered it. For Git verification and Codex history use one `review-1` with separate entries.

```json
{"format":"example-1","turns":[{"id":"policy-v1"}],
 "requirements":[{"id":"public-only","from":"policy-v1","field":"hidden","check":"json_equals","value":true}],
 "cases":[{"id":"draft","snapshots":{"D":{"commit":"v1","output_json":"{\"hidden\":false}"},
                                     "N":{"commit":"v2","output_json":"{\"hidden\":true}"}}}]}
```

Save as `policy.json`. Run `stillonpar audit --input policy.json --input "$checkout/acceptance/synthetic/evidence.json" --format json`. Repeated inputs use their own clauses and must have distinct case IDs. The combined report prioritizes current failures. The draft is a historical failure fixed at N. Reports using `json_equals` show `field-checks-2`. Other comparisons retain `field-checks-1`. Use `stillonpar --version` to check the installed package.
