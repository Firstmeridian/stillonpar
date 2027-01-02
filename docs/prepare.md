# Prepare evidence for a past delivery

[简体中文](prepare_ZH.md) · [Audit contract](usage.md) · [Evidence rules](evidence.md) · [Install](../README.md)

Start with `python3 -I tools/wsl_trial.py` in this checkout for an offline synthetic check. To prepare an actual review, use installed `stillonpar prepare` with explicitly selected local files. The workflow needs no account or recorder. It makes no request to a provider, follows no paths from a transcript, and runs no target program. Saved page indexes can name sibling page files.

## 1. Select material

Use a private Linux directory outside the target checkout. Keep drafts, outputs and raw material local. Use sanitized copies when possible. Supply only authorized files and never a session directory. Omit unused options. An empty date, search term, session, turn or task is rejected to prevent accidental changes of scope. Each `--index` accepts one of the following.

* An uncompressed Codex rollout ending in `.jsonl` with a `session_meta` header. A file containing only command history, such as `history.jsonl`, is insufficient.
* A StillOnPar index and saved `thread/turns/list` result bodies. Use the [example structure](../acceptance/synthetic/codex/index.json) with `"format":"stillonpar-codex-pages-1"` in place of `fixture`. Set `source` to the actual CLI version. Keep the original thread ID, sort direction, requested `itemsView`, cursor and response `nextCursor`. Use separate indexes for distinct threads or branches. The synthetic envelope remains readable.

```bash
stillonpar prepare list --index selected.jsonl --index other/index.json --repo repo
stillonpar prepare list --index selected.jsonl --since 2026-12-29 --until 2026-12-30 \
  --timezone Asia/Taipei --contains export --format json
```

The table uses a short session handle and a revision-pinned turn token. Add `--session HANDLE` to focus on one thread and branch. Repeat it to keep several. Dates and `--contains` select matches within those sessions. Add `--context` to see other turns there, including earlier instructions from another selected session. Only matches receive text previews and anchor Git ranking. Context rows do not establish links. Unknown session handles fail. A changed turn revision invalidates its token, so relist when the source changes.

Use `--include-text` only for pre-sanitized previews. Text filtering is local and case insensitive on displayable messages. `candidate_at` is the UTC candidate end. `candidate_local` shows the offset in the requested zone. The date interval includes `--since` and excludes `--until`. Only declared delivery times determine the audit window. A full page must come from the pinned version. A complete copy from another version cannot complete a partial one.

Include earlier instructions. Repeat `--turn TOKEN` in start order for supporting turns, then put the delivery source last. If session A stayed open while session B supplied a clarification, and A delivered the result, use `--turn "$B" --turn "$A"` with their respective turn tokens. The aliases follow your selection, so B is `U1` and A is `U2`. Use `--all-turns` only when every supplied turn belongs to the same scope. If another session could have ended at the same time as the proposed source or later, including when an end is missing, select the turns explicitly. Setting `--at` alone cannot identify the source.

For overlapping exports in one session, a shared turn with the same time bounds connects the two cursor sequences. Copies retain their individual locations. Revisions with different content stay separate. Contradictory pagination or times leave an order gap. With several turns, bulk selection needs an uncontested chain leading to the source or strictly earlier ends for turns outside that chain. On conflict, inspect the selected exports and repeat `--turn` explicitly. Display order alone cannot establish which instruction came later.

With `--repo`, up to five candidates are ranked by absolute commit-time distance from the latest matching end or proposed delivery. The search covers at most 5,000 commits reachable from the selected checkout's HEAD. A negative offset means earlier. Other branches, clock skew and uncommitted changes can defeat this heuristic. No candidate assigns a mapping or establishes authorship. Supply verified full IDs with `--map B=...`, `--map T=...`, `--map D=...` and `--map N=...`. Leave unsupported stages out. A `START..END` interval stays uncertain. For a selected snapshot, use its `sha256:...` ID and repeat `--snapshot FILE` at each stage that resolves versions.

## 2. Draft, inspect and confirm

The following Bash exercise needs the installed candidate, a disposable directory with private permissions and hard-link support, and the checkout for `acceptance/demo.py`. Only the demo driver runs its own fixed synthetic programs. The short Python block separates its pre-collected raw checks and version IDs. For real work, use the IDs and files from your independent checks instead. Keep shell arguments free of sensitive values. Shell history and process lists can retain them.

```bash
umask 077
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/demo"
cd "$work"
repo=demo/repo
index=demo/codex/index.json
stillonpar prepare list --index "$index" --repo "$repo" --include-text \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei --context
stillonpar prepare list --index "$index" --include-text
python3 - <<'PY' > sample-values
import json
from pathlib import Path
entries = json.loads(Path("demo/review.json").read_text())["entries"]
entry = next(row for row in entries if row["id"] == "archive")
print(entry["versions"]["D"]["id"])
for stage in "DN":
    evidence = entry["observations"][stage]
    print(evidence["version"])
    Path(stage + ".json").write_bytes(evidence["output_json"].encode("utf-8"))
print(evidence["checker"])
print(evidence["environment"])
PY
mapfile -t sample < sample-values
provisional="${sample[0]}"
d="${sample[1]}"
n="${sample[2]}"
stillonpar prepare draft --index "$index" --repo "$repo" --all-turns --id handoff \
  --expect U1 version 1 --manual U1..U2 tags --expect U2 tags '["a","a","B"]' \
  --map "D=$provisional" --map "N=$n" --test U2:2 --assertion version_equals_1 \
  --out initial.json
stillonpar prepare correct --repo "$repo" --input initial.json --map "D=$d" \
  --reason "The handoff named the later export commit." --at 2026-12-29T01:00:00+08:00 \
  --out draft.json
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json --include-text
```

The first turn is context before local midnight. The second is the handoff. A demonstration mapping initially points to T. The correction appends the actual D link and explanation in a new file. Verify the source token, both clauses still in force, the withdrawal of deduplication and both exact IDs. The confirmation digest covers the review, including source revisions, corrections and computed checks. Approval declares the deliveries and confirms **all** transcribed clauses. Enter the displayed ID only after reviewing the private draft and the complete original messages.

```bash
read -r -p "Confirmation ID: " confirmation
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json \
  --confirm "$confirmation" --out approved.json
stillonpar prepare template --input approved.json --repo "$repo" --out checks.json
```

### Applying this to selected copies

* Use `--turn` with explicit tokens when selecting a subset. `--all-turns` uses every turn from the given indexes, including turns outside an earlier listing filter. Check the proposed `at` against the actual handoff. Set `--at` to a documented offset timestamp if needed. Reuse `--task` across rework with a fresh `--id`. The optional `--test U2:2` selects a command at one-based item position 2 in U2. `--assertion` describes the limited self-check. T still needs a separate mapping.
* Repeat `--expect U1 ready true` for typed top-level equalities. Supply exact JSON, including quotes on strings, for example `--expect U1 label '"Blue"'`. Integers and ordered arrays use their dedicated checks. Other values, including `null`, use `json_equals`. A null field must exist. `--manual U1 external` keeps an unsupported active condition unknown. `U1..U2` names one instruction source and one withdrawal source. Effectiveness depends on actual item order and the declared delivery. It is never an instruction to select all intervening turns.
* Alternatively, use `--suggest` for tentative integers, arrays, booleans and nulls such as `size=1`, `tags=["a","a"]` or `ready=true`. Proposals retain Unicode in arrays. Review ambiguous wording, negations, masked text, hyphenated names and omitted clauses yourself. A standalone `withdraw size` or `撤回 size` at the start of a message can propose closing one earlier rule. End the statement there or with a full stop. `withdraw size-extra`, a question or a condition requires review. Filtering cannot guarantee removal of secrets.
* For private values use pre-transcribed arrays via `--rules original.json --rules changes.json`. Files are combined in order and each clause needs a unique ID. For each draft choose between inline transcriptions, suggestions and files. With none, fill the manual placeholders. Resolve every empty placeholder before approval. See the [clause contract](usage.md) for `id`, `from`, `until`, `field`, `check` and `value`.
* Leave unknown maps absent or use `--missing D 'lost workspace edits'`. To correct a single candidate later, use `prepare correct` as above. `--map D=unknown` keeps the reason as a gap. The timestamp defaults to current UTC. Supply `--at` for a recorded correction and append in order. Keep the originals, including old approvals. Change a turn selection or clause by preparing a new candidate. Always preview and approve again after changes. Repeat `--input` during approval to combine distinct candidates.

## 3. Import independent observations

The template lists one request per exact, still unobserved D and N. Compare each reported version to the one actually checked. Leave the template unchanged when using `--result ENTRY STAGE VERSION FILE`. The following synthetic example uses the same checker and environment for both files. Each file must contain the literal UTF-8 JSON object emitted by its own check.

```bash
stillonpar prepare observe --input approved.json --repo "$repo" --observations checks.json \
  --result handoff D "$d" D.json --result handoff N "$n" N.json \
  --checker "${sample[3]}" --environment "${sample[4]}" --out ready.json
stillonpar audit --input ready.json --repo "$repo" --index "$index"
```

Expect `NOT_REPRODUCED` with D failing and N passing. B and T remain unmapped. Missing versions yield `UNKNOWN`. An absent check at a known version can yield `UNCHECKED`. On zero template requests, audit the approved file directly. Use a new template to add more observations to a partially filled file. For the next [linked review example](panel.md), keep the same shell open.

The direct route checks the template bindings, stage, entry and actual supplied version before reading results. It preserves whitespace and rejects symbolic links, reuse of the same file in one batch, invalid objects and stale templates. The approved review, blank template and every selected `--snapshot` are inputs. Their paths and hard links cannot double as results. Provide a real checker and environment on both import routes. Leave an unperformed check blank. For different checkers or environments, import one batch at a time with a fresh template. Never reuse a passing output just because IDs match. A seal detects ordinary changes. It cannot prove authorship, accurate labeling or that an independent check actually ran.

The editable route still accepts `checker`, `environment` and a literal `output_json` string, or a structured `output` object in place of `output_json`. Structured input is recorded as re-encoded. Both import routes require exactly one JSON object per result. Nested duplicate keys, lossy numbers, malformed text and top-level arrays invalidate the whole batch. Keep the original approval to retry an import. If an earlier receipt contains a bad observation, retain it and start a new observed copy from the original approval. Leave all three fields null on unperformed rows. Import with `prepare observe --observations delivery.json --observations current.json` and the approved input, repository and output options above. Preserve request fields and bindings. Separate templates must come from the same approval. Each request may occur once per file and have at most one filled result across the batch. Invalid or repeated evidence stops the whole import. Old unbound `review-1` files retain their previous checks.

## 4. Run a local field trial

In the checkout, use [the WSL helper](../tools/wsl_trial.py) with Python 3.11+ and Git. The first pair previews and exercises the checkout on generated inputs. For the second pair, activate the [clean wheel environment](implementation/wsl.md), select an authorized copy and run on the WSL host. Preview opens no evidence. No Codex, credentials or provider access is required.

```bash
python3 -I tools/wsl_trial.py --preview
python3 -I tools/wsl_trial.py
python3 -I tools/wsl_trial.py --installed --require-wsl --index "$SELECTED_COPY" --preview
python3 -I tools/wsl_trial.py --installed --require-wsl --index "$SELECTED_COPY"
```

`--installed` requires an isolated venv interpreter and checks the installed Python sources against the local wheel `RECORD`. It refuses an editable install or a changed source. The local record cannot establish package authenticity. `--require-wsl` stops before a run without the Microsoft Linux kernel marker. A marker alone cannot establish where the history came from. `mode=selected` means only that files were selected. Even selecting demo pages produces this mode.

To add an audit, set the local shell variables below. Repeat `--index` and `--snapshot` as needed. Omit unused date options entirely. The helper rejects blank arguments, including an unset target path. Keep source and results outside the audited checkout.

```bash
umask 077
trial=(--installed --require-wsl --index "$SELECTED_COPY" --repo "$TARGET" --input "$REVIEW"
       --since "$FIRST_DATE" --until "$END_DATE" --timezone "$ZONE")
python3 -I tools/wsl_trial.py "${trial[@]}" --preview
```

Remove `--preview` to run. To measure effort, start before selecting material. Count deliberate preparation operations including retries and corrections. Stop the preparation clock at approval. Record correction time inside preparation. Time assisted review separately through independent checks and verification of recommendations. For a comparison, arrange a fresh manual review with the same cases and budget, without answer reuse. Include unfinished cases and clean controls. Review both arms against independent evidence. Count each case once per arm. Keep unresolved cases separate from useful recommendations and false alarms.

Only use the following optional form when you have those human observations. Set variables to measured whole numbers. Omit any unknown option. `--operator` also accepts `agent` or `script`. Use `--independent-control` only with all three times and the independent comparison above.

```bash
return_dir="$(mktemp -d)"
python3 -I tools/wsl_trial.py "${trial[@]}" --operator human --independent-control \
  --preparation-seconds "$PREP" --manual-steps "$STEPS" --corrections "$EDITS" \
  --correction-seconds "$CORRECTION" --review-seconds "$REVIEW_TIME" \
  --manual-total-seconds "$CONTROL_TIME" --reviewed-actions "$CHECKED" \
  --useful-actions "$USEFUL" --false-alarms "$FALSE" \
  --manual-reviewed-actions "$CONTROL_CHECKED" --manual-useful-actions "$CONTROL_USEFUL" \
  --manual-false-alarms "$CONTROL_FALSE" > "$return_dir/aggregate.json" &&
python3 -I tools/wsl_trial.py --check "$return_dir/aggregate.json"
```

Review the actual `aggregate.json` privately. Return only the aggregate with specific permission. `--check` validates the closed field list, types, arithmetic and necessary relationships between paired verdicts for `stillonpar-field-2` and legacy `stillonpar-field-1`. It reports `validation=schema_only`. Missing legacy provenance stays null. Counts can identify small cases. Keep all paths, IDs, transcripts, raw checks, snapshots, tokens and terminal logs local. The helper has no upload function.

| Field | Scope |
|---|---|
| `turns`, `sessions`, `incomplete_turns`, `history_gaps` | All supplied histories, including context. Count a turn with an incomplete item list or item only once. |
| `deliveries`, `available_actions` | Audit window only. Actions include unfinished cases. History-only runs leave audit counts null. |
| `missing_version_fraction`, `missing_reasons` | Missing exact D/N divided by twice the deliveries. Reasons count absent maps, declared gaps, ranges and unresolved references without copying explanations. |
| `missing_observation_fraction` | Missing, malformed or unattributable observations divided by exact D/N slots. Empty denominators stay null. Check unconfirmed deliveries, pending clauses, unknowns and unchecked outcomes separately. |
| `processing_ms`, `seconds_saved` | Processing excludes demo generation and human effort. Signed difference equals manual total minus assisted preparation and review. |
| `measurement_basis`, `useful_action_difference` | Entered measurements are self-reports. Assisted useful cases minus manual useful cases is shown only for a declared independent comparison with all available cases checked on both sides. Neither difference establishes a general benefit. |

Within a single delivery, if the D version is missing and N is `UNCHECKED`, D must be `UNKNOWN`. With both versions missing, a shared clause conflict can give two `CONFLICT` results. Exactly one unknown is impossible in that pair. Across deliveries the missing D and unchecked N can come from different pairs. The checker allows gaps to overlap and uses only the counts present in each format. `schema_only` does not verify any individual history, operator, platform or cost. Compare the aggregate with private per-delivery results before relying on it.

## 5. Compatibility and measured limits

[Codex App Server](https://developers.openai.com/codex/app-server/) supports metadata via `thread/read` and cursor pages via `thread/turns/list`. The local schema for `codex-cli 0.172.0-alpha.2` and the [0.180.0 schema](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server-protocol/schema/json/v2/ThreadTurnsListParams.json#L54-L75) default to descending order and a summary. The [0.180.0 server](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server/src/request_processors/thread_processor.rs#L3626-L3707) distinguishes the paginated store from legacy history. Request `itemsView: "full"` explicitly. Follow every `nextCursor` until null. The [processor](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/src/request_processors/thread_processor.rs) describes full hydration as transitional. The [official protocol notes](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md) detail item anchors, optional millisecond timestamps and deferred outputs. Where supported, `thread/items/list` defaults to ascending order and can require its own pagination. StillOnPar flags deferred or partial records. It does not hydrate them or discover threads. Listing defaults can omit archived or exec threads and may update indexes. Older servers can ignore ID filters. Prefer selected files for read-only work.

The experimental rollout importer follows the [recorder](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/recorder.rs), [persistence policy](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/policy.rs) and [typed items](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/protocol/src/items.rs). It projects explicit turn boundaries, messages, command completions and file changes from `event_msg`, including `item_completed`. Duplicate model-context copies in `response_item` never supply user approval. A truncated start or a start naming a different thread leaves the turn incomplete. The recorder stamps each line when writing it. For an event without an explicit completion time, the importer uses that line's timestamp if present. The reference recorder writes milliseconds. The importer also preserves microseconds in selected copies. Finer nonzero fractions leave a gap. A delayed write that conflicts with the recorded turn boundaries also needs review.

The draft defaults to the end shown by `prepare list`. Check this time against the actual handoff. A complete item dated exactly at the handoff counts. A later item stays visible in history and cannot support that handoff. An item with only `startedAtMs` or with neither timestamp uses the listed turn end, including any known fraction of the last second. A missing or inconsistent end cannot establish its availability. A precise turn start can exclude earlier items. Check the gaps before approving.

An intact legacy export can lack a separate reply time. Check that the listed end of the original turn is at or before the handoff, even when some later items are absent from the audit. If the approval preview or audit says a clause `relies on the turn end`, check the original conversation before approving or acting on it. The operator's choice of handoff supplies the scope here. There is no independent reply timestamp to prove the order. Conflicting times, incomplete exports and an unresolved explicit source cannot use this convention.

Check new demands against the response and withdrawals against the declared handoff. A late or unorderable new demand cannot retroactively fail the delivery. A proven withdrawal before handoff may retire a clause even after the response. This gives no evidence about what the agent saw. A withdrawal proven after handoff leaves the clause active. A tie with handoff stays pending unless a same-turn instruction precedes a response already available at handoff. Never use display order across turns. An inconsistent reply time cannot use the turn end to establish that a new request came first. Refresh the original approval and dependent observations when the cutoff changes their interpretation. When a turn contains multiple final replies, completion times take priority. Within that turn, item order resolves ties and overlaps. If no reply follows all others under those rules, D stays unknown. A possible update spanning handoff cannot move an earlier answer past a new demand. Check [the two-reply example](decisions/0003-cutoff.md). A truncated reply cannot substantiate D, but its reliable time still limits which instructions apply. Without a usable reply time, the source turn's latest possible end can rule out later changes. A tie or overlapping interval across sessions cannot prove lateness. A named self-check completed after the reply stays visible with a warning. It cannot support the earlier claim. If approval fails, use the one-based entry, turn or clause position in the error to inspect the private draft. Check the full user message, source choice, time and revision. Keep later changes in a separate delivery under the same task. For an unresolved reference, a structured audit can retain the recognized original branch, revision and source version under `supplied`. A null resolved revision still means a gap.

A millisecond time can stand alone. If seconds are also supplied they must contain that instant. A rollout line time can bound a turn whose payload omits seconds. When comparing events, intersect a whole second with any finer start and end bounds. For an explicit item completion, even its latest compatible instant must be at or before the handoff. A reply started at `10.500` and completed in second `10` cannot support a handoff at `10.600` without a tighter upper bound. An exact turn end at `10.550` supplies that bound. If the interval crosses the handoff, D stays unknown and an overlapping demand from another turn stays pending at N too. A wholly undated item still uses the listed candidate end for compatibility. Verify that candidate against the original handoff, especially within the same second. Even an explicit source cannot precede a clarification whose turn started after the source had certainly ended.

Missing events, partial files, unrecognized versions and unsupported tools limit coverage. It cannot replay compressed, inherited or reverted histories, reconstruct missing tools, or infer archive status from a filename. Supply resolved page exports for such cases. A copied paginated rollout with ordinals but no materialized history returned metadata and zero turns or items in a local experiment. An empty result leaves coverage unknown. See [the projection code](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/thread-store/src/local/thread_history_materialization.rs).

The [optional local API trial](../tools/codex_trial.py) uses only a synthetic legacy rollout. Preview with `python3 -I tools/codex_trial.py`. Add `--run` to launch trusted `codex app-server --stdio` in temporary homes with a minimal environment. It requires Linux libseccomp.so.2 and refuses to launch without a working socket guard. The guard is limited to this experiment and does not establish general process isolation.

At integration `7abbc3e`, `python -I -B tools/codex_trial.py --installed --run` used the wheel in the selected isolated interpreter with each local client, `0.172.0-alpha.2` and `0.180.0`. Each real server returned two full pages for two synthetic legacy turns. There were zero page gaps, one direct rollout coverage gap and a `-32601` result for legacy `thread/items/list`. Both paths showed four Git candidates, three proposed clauses with one withdrawal, B and T unmapped, D failing and N passing. Other source versions are flagged. Neither exercise used personal history or live inference.

In one Linux run on 2026-12-29 UTC with Codex 0.172.0-alpha.2, the real local server returned metadata and two full pages for two invented turns. The legacy `thread/items/list` request returned `-32601`. The saved pages had no detected gaps, while direct rollout import recorded a tool-coverage gap. Four Git candidates and three proposed clauses included one withdrawal. D failed and N passed. Two of four mappings were missing by design (B and T). Fixture creation and API work took 617 ms and eight scripted CLI calls took 704 ms. A separate synthetic field run recorded one missing version out of eight D/N slots. Manual effort, practical benefit, private-history coverage, WSL and online model behavior remain unmeasured by these trials.

Handwritten clauses may also use `json_equals` with an explicit `value`. Tentative suggestions also cover boolean and null literals. See [criteria](usage.md).

When selected sessions overlap, turn start order does not establish command, edit or withdrawal order. The timeline compares event times and nonoverlapping bounds, using item position only inside a turn if timing cannot decide. A null edit flag with an order gap means the relation is unresolved. In `review-1`, a clause from `U2` may end at `U1` if the user messages prove that the withdrawal came later. Conflicting or overlapping instruction times require review and cannot silently remove a clause. A transcribed `example-1` file still requires the withdrawal to follow the clause in the supplied turn list.

If `prepare template` reports zero requests, run `stillonpar audit` directly on the same approved review with its original index and repository. The version mappings may be missing or the file may already contain every observation. Importing an empty template is an error. Recover missing evidence in a new draft and keep the previous record.

## 6. Independent first-use exercise

These are [recorded agent timings](../acceptance/field.json) from an isolated Linux checkout of `c1de61b` with the installed RC2 wheel, synthetic inputs and a Git fixture. Preparation runs from list to approval. Review includes generating observation requests, collecting data, importing and checking the result. CLI time is a subset of the two times. Generating input fixtures and installing the package were excluded.

| Scenario | CLI calls | Prepare / review / CLI (ms) | Missing D/N | Corrections | Observed D → N |
|---|---:|---|---|---|---|
| Original RC2 archive procedure | 7 | 7,619 / 314 / 628 | 0/2 | None | FAIL → PASS |
| Duplicate Unicode labels retained | 7 | 5,060 / 328 / 618 | 0/2 | None | PASS → PASS |
| Two sessions with the same end | 9 | 20,992 / 230 / 675 | 1/2 | One selection retry and two draft edits | UNKNOWN → PASS |

All three required one confirmation. The blocked case required naming the source last, transcribing `ready=true` and correcting the provisional commit to an unknown D. About 6.03 s elapsed between the rejected selection and retry, and 9.78 s between a rejected preview and the corrected preview. These intervals include coordination. Two expected command errors are included in the 23 calls. A separate no-map check yielded 2/2 missing. The exercise found a misleading prompt on zero requests and a prefix match on `withdraw lines-extra`. Approving the old proposal incorrectly cleared `lines=3` when the observed value was 2. The correction keeps that criterion active and asks for review. No operational savings, human minutes or WSL result can be estimated from this exercise.

## 7. Matched scripted rehearsal

Run `python -I tools/prepare_trial.py` for a preview, then `python -I tools/prepare_trial.py --run` in the clean wheel environment. The [script](../tools/prepare_trial.py) accepts only its own generated data. It divides the demo across two artificial sessions, alternates which route runs first and checks identical prepared records and audit reports. The template route transcribes a rules file, revises the draft if necessary and fills the observation template. The guided route uses the same facts with CLI options. The script checks the expected scope before confirming its fictional deliveries.

The 2026-12-31 Linux rerun used Python 3.12.14, intermediate source tree `c17b7bd` and script blob `b4b065d`. This development wheel still reported `0.1.0rc2`. Times below are script milliseconds from list through approval, then from template through audit. Fixture preparation and installation are excluded. The comparison of the two resulting records follows timing.

| D → N | Template preparation / review | Guided preparation / review | Template / guided CLI calls | Template / guided JSON documents authored or edited |
|---|---:|---:|---:|---:|
| FAIL → PASS | 653 / 572 | 679 / 405 | 7 / 8 | 3 / 0 |
| PASS → PASS | 637 / 446 | 450 / 310 | 7 / 7 | 2 / 0 |
| UNKNOWN → PASS | 396 / 382 | 513 / 488 | 7 / 7 | 3 / 0 |

Both routes required three confirmations and left one of six D/N versions missing. A single correction to D took 1 ms for a scripted file edit and 139 ms for a separate CLI call, included in preparation. The document count excludes generated outputs and raw checker files. Operators still have to select turns, supply IDs, check the clauses and obtain independent results. The guided route took longer on the missing case. These are repeated synthetic controls without a human comparator. No measured human step count, saved time, practical benefit, private-history coverage or native WSL result follows.
