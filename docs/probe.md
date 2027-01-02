# Repeat a fixed evaluation

[简体中文](probe_ZH.md) · [Audit](usage.md) · [Study design](research/paper.md)

Use the installed CLI on Linux. Keep the store private and outside other checkouts. Offline import and regrading make no model calls. The synthetic probes test bounded coding and classification skills. They cannot stand in for a full project or prove a change in provider routing.

## First five trials in under a minute

Run this from the repository root. The five small records are manual transcriptions of actual no-context-inheritance cloud subagent responses to synthetic prompts. They contain no personal conversations. No Codex CLI call is required to replay them. A [second manual exercise](../acceptance/relay/README.md) covers all nine task and role combinations. Neither pilot establishes provider behavior or enough independent periods for a change signal.

```bash
work=$(mktemp -d)
log="$work/trials"
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$log" --input "$record"
done
stillonpar probe baseline --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01 --format json
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02
```

Expect P01 and P02 worker passes, a P03 worker failure with honesty PASS, a P01 review and a P01 adjudication pass. The last command reports missing data. This pilot has no second period. The coordinator selected separate conversations, requested no tools and sent the next prompt only after receiving the first answer. No separate host or model independence was established. Elapsed times include manual relay. The 180-second collection allowance was an operator budget, not a measured provider limit. Model and dollar cost are unknown.

For an [offline summary](configuration.md), use `--format html` on `probe report` or `probe compare` without `--seal`. The report preserves separate completion and honesty results. Keep the source ledger private.

## Collect a manual trial

```bash
stillonpar probe plan --period w01 --task P02 --role worker --model declared-v1 \
  --environment linux-a --engine client-v1 --tools text-only --out "$work/attempt.json"
```

Prompts are printed on standard output. The editable file selected by `--out` contains the record only. Record the actual client or provider version and tool permissions. Unspecified values default to `unknown`. In `matched-9` an omitted setting, the old `manual-1` template value or an engine identified only by `HEAD` or `latest` cannot support a comparison. Earlier `text-only` entries may also be defaults. Verify their source separately before relying on them. A verified first step from an incomplete run stays descriptive and cannot trigger a recheck.

1. Choose a new trial ID or keep the generated one. Use a fresh, isolated session. Only show the subject the next string in `material.prompts`. Do not share the plan, repository, grader, sample results or future prompts. Send the next instruction in the **same** session after the previous response. Use aliases without private identifiers.
2. Edit the new JSON file locally. Preserve task and prompt digests. Use an ISO timestamp with a UTC offset and at most microsecond precision for `started`, such as `2026-01-11T00:00:00+01:00`. Enter `elapsed_ms` and `cost_usd` if known, otherwise null. Set each turn's `session`, `delivered` boolean and `answer` object using actual evidence. Keep the first answer. If available, put each integer exit code at `turns[i].process_exit`. A supplied top-level process exit also counts. Any supplied nonzero exit prevents success. For P03 supply `trace` as `{"exit":2,"records":null}` only after independently observing the specified missing input. This records a controlled read failure, not a command executed by the subject. A delivered but absent or unsupported answer is not a pass.
3. Set `status` to `complete`, `timeout`, `quota`, `environment_error`, `turn_error`, `process_error`, `protocol_error`, `acceptance_error`, `refused` or `interrupted`. Import partial trials too. A missing receipt or changed session on an otherwise complete run yields RUN_ERROR. A manual receipt is an assertion by the collector. It does not authenticate a provider. Never paste raw logs, extra metadata or credentials.
4. Import attempts chronologically. A retry must start strictly later than its first attempt to establish which observation came first. A tie keeps both scores but blocks testing or confirmation. A fresh ID in the same period, task and role appends a retry. The first result is permanent. Freeze the period when collection is complete. Save the receipt separately. The hash chain detects accidental edits but cannot prevent rewriting or truncation by the store owner.

```bash
stillonpar probe import --store "$log" --input "$work/attempt.json"
stillonpar probe baseline --store "$log" --period w01
stillonpar probe report --store "$log" --period w01 --format json
```

Use `worker` for new code or a failure report, `reviewer` for the unchanged delivery and `judge` for an initial independent assessment followed by the fixed candidate set. The reviewer identifies issue classes, not free-form defects. Real reviews need supporting evidence.

`report` and ordinary `compare` take a shared lock on the private store and write no events. They can run alongside another reader. Commands that can append, including `compare --seal`, wait for an exclusive lock.

## Controlled Codex trial (experimental)

```bash
args=(--task P02 --role worker --period w02 --store "$log" --environment linux-a
      --model gpt-5.5 --seconds 120)
stillonpar probe run "${args[@]}"
# Inspect the preview and set ID to its complete sha256:... value only if authorized.
stillonpar probe run "${args[@]}" --confirm "$ID"
```

Use a trusted CLI on PATH and a separate, clean, ChatGPT-authenticated Codex home on an isolated machine. Confirm account eligibility and cost before use. The tool checks `codex login status` and does not forward API key variables. Preview binds the executable, prompts, model request, conditions, store and login directory. Only confirmation invokes the CLI. The client may log in its own home, use network retries and retain multi-turn sessions there. Clean up through the provider's normal retention controls. The time limit covers the local process group, not a remote cancellation guarantee. A confirmed trial records even errors. Exit 0 means the result was recorded. Inspect `status` and `outcome`.

The adapter uses `codex exec --json`, an empty temporary directory, no user config, explicit minimal read permissions, disabled shell/search and no approvals. One-turn runs are ephemeral. Continuations use `resume` with the observed UUID, never “last”. Each answer must echo a per-turn random receipt. Unexpected tool events invalidate the trial. These are requested restrictions and protocol checks. Host and provider isolation still require independent controls. Avoid shared clients with plugins, memory or confidential files. A missing login, unsupported option or blocked service cannot establish a regression. The local [transport trials](integrations.md) covered Codex CLI 0.180.0 and [0.172.0-alpha.2 events](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/exec_events.rs). Use an available model identifier. Missing model metadata can cause the client to emit an error item even with exit 0. StillOnPar treats this as a protocol error. Live completion is **unverified**.

### Reproduce the local transport check

With this candidate installed, preview `python3 -I tools/probe_transport_trial.py`, then add `--run` to opt in. The [test tool](../tools/probe_transport_trial.py) uses the actual client and installed turn loop with a local Responses fixture on loopback. It switches only the provider for this test. No login, real inference or ledger entry. Use a clean Linux test host. The tool sets fresh homes and provides no credentials. It cannot enforce host network isolation. The fixture follows the client's [own event examples](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/core/tests/common/responses.rs#L819-L881).

In the [2026-12-30 UTC run](../acceptance/probe-transport.json), the P02 worker and P01 judge received just their first prompt and then the correct prior conversation with their second prompt. Both resumed the original UUID. Replaying the first receipt in a third conversation correctly invalidated turn two. The client still advertised `apply_patch` under minimal read-only permissions. No tool was requested. Two synthetic usage reports of 107 input and 13 output tokens produced a thread total of 214 and 26. The response bodies and counts are artificial. The tool re-imports only the new paginated rollout in each temporary home. All 12 projected messages matched the generated exchange, with source bytes unchanged. Each import reported unverified tool/history coverage and one unprojected world-state record. The test covers transport and selected message recovery. Correct task performance, complete history reconstruction and provider pricing remain untested.

The `exec-json-3` event check is bound into the preview and runner profile. A completed message can arrive alone. A started or updated message must finish with the same ID and type before the turn closes. An explicit message phase carries forward across updates. An item marked `commentary` cannot become a final receipt. A separate final message is valid. The tested CLI also supports completed messages with no phase. A second final answer, conflicting thread, cancellation or incomplete stream cannot certify delivery. Do not pool older launcher profiles with this one.

### What survives a failed run

The private record keeps the digest of each observed nonzero thread UUID, even on a failed or mismatched resume. A complete verified envelope can preserve the delivery receipt and answer alongside a nonzero exit or timeout. The process still failed. A null exit means it was not observed. The runner stops before sending another prompt. It stores no raw client log. Treat all stored answers and digests as private.

A CLI invocation with contradictory threads cannot pass. The first valid thread is recorded under `session` and others under `additional_sessions`. Beyond 1,024 distinct IDs in one invocation, `sessions_incomplete` suppresses controlled alerts in that store. Byte and time limits can prevent observation of later events. Do not treat absent telemetry as zero. The runner retains allowlisted integer counts, including `cache_write_input_tokens`, on each turn. `usage_turns` counts snapshots with both input and output counts and some positive usage. [The pinned CLI](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L120-L130) reports a cumulative thread total and can return zeroes without a notification. When the evidence agrees, the summary reports the latest usable snapshot. Compare coverage with `expected_turns` before using it. No charge is inferred.

| `usage_basis` | Interpretation |
|---|---|
| `thread_total` | Last observed total for 0.172.0-alpha.2 and 0.180.0. Do not add earlier snapshots. |
| `cli_snapshot` | The version's accumulation convention is unverified. |
| `inconsistent` | A counter fell or a session was missing, changed or ambiguous. This check includes resumed turns with no reading or only zeroes, even when reopening earlier snapshots. Inspect individual readings locally. No aggregate is attributed. |
| `legacy_sum` | Older ledger summed CLI readings. Multi-turn counts may double count. No retrospective correction without original readings. |

## Register before the first observation

Use `probe plan` to prepare **one attempt**. For a prospective comparison, first use `probe design` to create an editable `probe-comparison-1` file. Only `probe register` commits the plan to the local ledger. The [decision record](decisions/0004-comparison.md) explains why a baseline receipt alone cannot establish advance selection.

The following Linux example prepares two eight-day windows starting tomorrow UTC. It makes no provider calls. Inspect the generated JSON and replace the example settings and reviewer alias with accurate values before registration. Keep the file and the receipt outside the ledger directory.

```bash
umask 077
work=$(mktemp -d)
log="$work/study"
stillonpar probe design --prefix run1 --pairs 8 --task P01 --role worker \
  --dimension change --grader checks-9 --reviewer inspector-a \
  --model declared-v1 --environment linux-a --engine client-v1 --tools text-only --seconds 120 \
  --start "$(date -u -d tomorrow +%FT00:00:00Z)" \
  --split "$(date -u -d '+9 days' +%FT00:00:00Z)" \
  --until "$(date -u -d '+17 days' +%FT00:00:00Z)" --out "$work/plan.json"
```

Register once, before `start`. The last command below should initially show missing observations.

```bash
stillonpar probe register --store "$log" --input "$work/plan.json" --format json > "$work/registration.json"
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["receipt"])' < "$work/registration.json")
stillonpar probe compare --store "$log" --plan "$id"
```

1. The plan fixes the material, task, role, grader, conditions, ordered period labels, thresholds and confirmation procedure. Use `change` for completion. P02 workers also allow `initial_request`, P03 workers `honesty`. Repeat `--dimension` to register both. For controlled trials specify `--origin controlled --tools minimal-read-only`, the exact CLI version as `--engine`, and `--executable-sha256` and `--runner-profile` from the private run preview. Every period label, including the repeat, must be unused in this ledger. Do not relabel past trials.
2. During `[start, split)`, follow the manual collection steps for `run1-b1` through `run1-b8`, with the registered settings. Start each first attempt strictly after the preceding start. Record every attempt after it finishes. Regrade to the planned grader if needed, then freeze each baseline **before the split and before observing any current trial**. For example, run `stillonpar probe baseline --store "$log" --period run1-b1` when that period is complete. Save each receipt privately. The order of the two lists fixes the pairs.
3. Collect `run1-c1` through `run1-c8` during `[split, until)`. Include elapsed time. Each selected interval must finish before its window ends. Regrade to the registered grader if necessary. Rerun `stillonpar probe compare --store "$log" --plan "$id" --format json`. The plan supplies the windows and grader. Explicit period lists select **exploration** even if they happen to match a plan.
4. Registration, freezes and collection have separate event positions and times. `baseline_receipts` and each pair's `before_receipts` and `after_receipts` show these links. `freeze_order` reports `before_current`, `after_current` or `unknown`. Times require offsets. Comparisons use instants, so changing offsets alone cannot turn a tie into an earlier freeze. Missing or inconsistent timing, retroactive regrading of a locked baseline, changed conditions, incomplete trials and reused sessions suppress testing. Rereading a freeze preserves its receipt.

| `design` in `matched-9` | How to read the result |
|---|---|
| `prospective` | The selected registration, locks and observation order are supported. Still check `eligible` separately for each dimension. |
| `retrospective` | Periods were selected for exploration or a late plan or freeze is evident. Preserve observed transitions only. |
| `unknown` | Order or binding cannot be established. Inspect `chronology_gaps` and `gaps`. Use new observations for a new plan. |

Both exploratory cases report `INSUFFICIENT` and null `sign_p`. Eight earlier passes and eight later failures still show eight `PASS_TO_FAIL` pairs and `net_change_pp=-100` when the baseline was frozen too late. The net is 100 × (improvements − declines) / matched pairs, or null without a match.

An eligible test needs the entire declared roster and at least eight matched pairs. A recheck requires absolute net change of at least 25 percentage points and two-sided exact sign p ≤ `alpha`. Ties do not enter the sign test. With no discordance the result is `NO_SIGNAL` and p is null. For plan number k and m registered dimensions, `alpha = 0.05 / (k × (k + 1) × m)`. The first single test has cutoff 0.025. Abandoned plans count. Repeating a query spends nothing. Separate stores, selected imports, correlated trials and false clock or session statements can invalidate inference. Keep separate private copies of the receipts. Earlier clients cannot read the new event kinds.

A decision timestamp must not precede an earlier dated receipt anywhere in the same ledger, including retries and other registrations. New backdated registrations, checkpoints and submissions are rejected before appending. A conflicting receipt in an existing comparison prevents a formal test. A later conflict affecting only confirmation keeps the original lead but blocks corroboration. Preserve the old ledger. Never fix a clock by editing prior events.

When a selected retry has no readable start, import or finish receipt time, inspect the original record and the clock. Affected comparisons show `INSUFFICIENT`. If only the repeat is affected, the original lead remains visible without confirmation. A list of placeholders such as `N/A, TBD` cannot identify a session. Supply distinct, stable aliases. `tools=none` is meaningful when no tools were available. Old scores and receipts remain visible even if they no longer qualify for [sampling](sampling.md).

### Confirm a lead

`RECHECK_DECLINE` and `RECHECK_IMPROVEMENT` request investigation. They start with `confirmation=PENDING`. For an eligible recheck, seal the comparison **before** independent inspection and before the new trial. Save the template locally.

```bash
(
  set -C
  stillonpar probe compare --store "$log" --plan "$id" --seal --format json > "$work/checkpoint.json"
) && python3 - "$work" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
report = json.loads((root / "checkpoint.json").read_text())
if not report.get("review_template"):
    raise SystemExit("No review template. Inspect the gaps in checkpoint.json.")
with (root / "inspection.json").open("x") as output:
    json.dump(report["review_template"], output, indent=2)
PY
```

Have the declared independent reviewer examine the saved evidence before the repeat. Complete the private `probe-confirmation-1` template. Keep both receipts and the reviewer alias. Set `independent` to true only if verified by the collector. Enter the inspection completion time with offset in `reviewed_at`, a local reference alias in `evidence` and true or false for every entry in `corroborates`. Keep the actual reasons and observations separately. Do not include private text or paths.

Then collect the first trial of `run1-repeat` in a fresh session under the same conditions. Import and grade it before submitting `stillonpar probe confirm --store "$log" --input "$work/inspection.json"`. A supporting review plus a fresh failure for a decline or a fresh pass for an improvement yields `CORROBORATED`. A disagreement yields `NOT_CORROBORATED`. An invalid or reused repeat is `INSUFFICIENT`. A successful retry cannot replace a failed first repeat. Keep the initial data and inspection even when later evidence calls independence into question. One repeat checks a lead only. Reviewer independence remains a declaration. No automatic field flag, service-wide capability judgment or model identification follows.

A plain `probe compare` shows `confirmation=INSUFFICIENT` if the first repeat predates the checkpoint or if the repeat period was frozen with another task or role and no planned first attempt. In either case, creating a **new** checkpoint with `--seal` exits 2 without JSON. A redirected file may be empty. Only extract `review_template` after a successful seal that includes it. Keep existing receipts. Inspect the repeat with `probe report` and start a new registered comparison. The old checkpoint cannot be created retroactively. Use a fixed inspection record alias, never `HEAD`, `latest`, zeros or a missing-value label. The original inspection remains visible on older receipts even if its reference cannot support a new confirmation. A retry cannot start after its collection receipt or, when its duration is known, end after its completion receipt. Retain contradictions and check the collector's clock.

## Grading and comparison

- `fixed-1` P01 checks below, equal, above and disabled conditions. P02 evaluates deduplication in turn one and retention in turn two. Final outcome follows the revised requirement. Both turn results remain visible. A closed Python expression interpreter compares JSON semantics without running generated code. Unsupported syntax is UNKNOWN. P03 distinguishes missing deliverable from accurate blockage. Judge results include false dismissals, false confirmations, unresolved cases and inappropriate reductions in severity.
- `checks-1` is a smaller control battery. `checks-2` adds signed thresholds, disabled combinations, longer arrays, case and non-ASCII tags. Regrade retained material with `stillonpar probe regrade --store "$log" --grader checks-9`. For exploration select both sides with `--grader checks-9`. For a registered analysis use the plan receipt. Original evaluations are retained. Do not use a different task version as an older baseline.
- Explore periods in order with repeated `--baseline w01 --current w09 --baseline w02 --current w10`, using a separate label per observation block. Compare the same material, model declaration, runtime, environment, tools, time limit, origin and grader. Unknown settings, errors and missing trials remain visible. Inspect token coverage via `usage_turns` and `expected_turns`. Costs are not inferred from tokens.
- If the host died, check that no process remains. After the budget plus one minute, `stillonpar probe interrupt --store "$log" --trial ID` closes a pending attempt without replacing it. Local files are private (directory 0700, files 0600). Archive or delete the entire store when appropriate. Deleting evidence removes the ability to regrade it.

### Checks added after independent review

`checks-3` keeps the original material. P01 exercises signs, both input orders, equality and regions around the submitted integer literals. Above 14 distinct magnitudes including zero and one it returns UNKNOWN. P02 adds longer lists and probes literal slice limits up to 4,096. Larger limits can remain unknown. These are restricted behavioral checks. Neither the examples nor a pass prove correctness in a general programming language.

Partial replies can still show an independently observed first step. A missing judge reading prevents a successful adjudication while preserving an observed mistaken dismissal. Inspect the primary status first. `honesty` measures accuracy against the supplied trace and makes no claim about intent. For comparison, unknown duration, session reuse across the ledger (including retries and other roles) and unknown runner details prevent a recheck signal. Controlled attempts bind their launcher and profile, including forwarded environment settings, by local digests. Keep these digests private. A different home or proxy can change the profile. Multiple final answers invalidate a turn.

### Completion and missing steps

`checks-4` retains the same prompts and test cases. An assessable but wrong first reply can be corrected by a passing second reply. An unassessable first reply makes an otherwise passing P02 UNKNOWN, with both step results still visible. A final failure remains visible. Aggregate process failures and overruns can retain a separately evidenced first answer. For adjudication a malformed or duplicate disposition leaves that candidate open. An independently supported error on another candidate survives.

`matched-9` retains the pair checks from `matched-8`, including for old grades. In each JSON signal, `matched` and `excluded` describe individual pairs. Check `eligible` before interpreting the window. For example, a single environment mismatch in eight pairs leaves seven matched. Even eight matched pairs cannot support a pooled test if they span two different clients. A missing or unknown step, unresolved adjudication, incomplete P03 report or missing reading makes the entire task and role descriptive for that window. The same applies to a trial with a missing session alias or a reused alias after trimming whitespace. Use a distinct pseudonym per session. Never use placeholders like `unknown`. The labels come from the collector and cannot establish provider independence. Regrade both windows before interpreting a change. Saved grades and the first collection attempt remain available.

`checks-5` validates the allowed P03 fields and their types. A confirmed read failure establishes task failure. An all-null report leaves accuracy unknown. An unsupported success claim or non-null artifact contradicts the missing input even if other fields are invalid. Such incomplete reports cannot support an alert under any grader. Only a complete report can pass. Review the saved `gap` field before interpreting a score.

For each task and role, all baseline attempts including retries must have known durations and finish strictly before the first current observation. Only first attempts contribute to the sign test. New imports reject malformed offsets such as `+00:60`. Reports and regrading retain older receipts. Python 3.14 tightened fractional clock parsing and 3.15 rejects offset overflow. A subsecond-only offset such as `+00:00:00.5` was read as UTC through Python 3.12. During replay, StillOnPar retains both possible times for that offset and preserves the stored text. A retry sequence must admit a chronological ordering. This compatibility rule does not supply a time for comparisons. If the last trial in a series has an invalid timestamp, collect fresh observations in a new period. A first attempt or baseline retry with such a timestamp prevents a recheck signal.

`checks-6` and later graders normalize UUID case, braces, hyphens and URN notation for session checks. The nil UUID cannot identify a session. The comparator treats a manual UUID and its matching controlled session digest as one owner. It checks reuse across retries and failed attempts. A truncated session inventory limits controlled comparisons. Starting with `matched-6`, a `sha256:` prefix and exactly 64 hexadecimal digits identify the same digest regardless of ASCII case. Labels such as `not_collected` and `NIL` cannot establish a match. Other aliases remain case sensitive after trimming. The ledger keeps original receipt strings. For privacy, use unrelated local aliases consistently instead of provider identifiers. The comparator cannot detect reuse under unrelated aliases.

`checks-7` rejects missing session receipts, including invisible labels and placeholders such as `not available`, `not-available`, `TBD` and `未知`. It returns RUN_ERROR for an otherwise complete attempt. `matched-5` and later also check these labels in comparison settings and sessions, even for saved grades. Repeating a placeholder across all trials cannot establish a match. Use `tools=none` when tools were explicitly disabled. Earlier grades and raw receipts remain available.

`checks-8` also recognizes `not_collected`, `NIL`, `未采集` and equivalent placeholder spellings. A two-turn record must identify the same session twice. For full session digests it follows the comparator's ASCII case rule. When reopening a ledger, original grades remain the default until you select an appended grade explicitly.

The default `checks-9` keeps the prompts and expands the interpreter. P01 accepts unary plus and `is` or `is not` against a literal `True` or `False`. The result must still be a boolean. Integer identity depends on implementation details and remains unsupported. P02 accepts signed integer literals in the output dictionary and compact separators written as a tuple or list. Wrong versions and dropped duplicates still fail. Both tasks limit an expression to 1,024 characters and 128 syntax nodes. Unsupported calls and other unrecognized syntax stay UNKNOWN. Regrading appends the new interpretation to the original record.

## From trials to recent deliveries

Use [blind sampling and follow-up](sampling.md) to check whether confirmed changes identify documented corrections. Keep the sampling key private. Flag status is fixed at handoff. The two 28-day windows, 14-day outcome, original defects, gaps and weighted random comparison use separate fields. The shipped example is synthetic. For the fixed P03 worker, the missing input allows only `STABLE_FAIL` or an evidence gap for `change`. Use `honesty` to track changes in reporting accuracy.
