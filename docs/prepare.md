# Prepare evidence for a past delivery

[简体中文](prepare_ZH.md) · [Audit contract](usage.md) · [Evidence rules](evidence.md) · [Install](../README.md)

Start with `python3 -I tools/wsl_trial.py` in this checkout for an offline synthetic check. To prepare an actual review, use installed `stillonpar prepare` with explicitly selected local files. The workflow needs no account or recorder. It makes no request to a provider, follows no paths from a transcript, and runs no target program. Saved page indexes can name sibling page files.

## 1. Select material

Use a private Linux directory outside the target checkout. Keep drafts, outputs and raw material local. Use sanitized copies when possible. Supply only authorized files and never a session directory. Each `--index` accepts one of the following.

* An uncompressed Codex rollout ending in `.jsonl` with a `session_meta` header. A file containing only command history, such as `history.jsonl`, is insufficient.
* A StillOnPar index and saved `thread/turns/list` result bodies. Use the [example structure](../acceptance/synthetic/codex/index.json) with `"format":"stillonpar-codex-pages-1"` in place of `fixture`. Set `source` to the actual CLI version. Keep the original thread ID, sort direction, requested `itemsView`, cursor and response `nextCursor`. Use separate indexes for distinct threads or branches. The synthetic envelope remains readable.

```bash
stillonpar prepare list --index selected.jsonl --index other/index.json --repo repo
stillonpar prepare list --index selected.jsonl --since 2026-12-29 --until 2026-12-30 \
  --timezone Asia/Taipei --contains export --format json
```

The result lists session and turn handles, counts, command positions and candidate end times. Use `--include-text` only for pre-sanitized previews. Filtering is local, case insensitive and applied to displayable messages. Candidate dates filter turn ends at the recorded precision, up to microseconds. Only declared delivery times determine the audit window. Tokens pin the thread, branch, source version and turn revision. A complete page must come from the pinned version. A full copy from a different version cannot complete a partial one. Relist after changes.

Include earlier instructions. Repeat `--turn TOKEN` in start order for supporting turns, then put the delivery source last. If session A stayed open while session B supplied a clarification, and A delivered the result, use `--turn "$B" --turn "$A"` with their respective turn tokens. The aliases follow your selection, so B is `U1` and A is `U2`. Use `--all-turns` only when every supplied turn belongs to the same scope. If another session could have ended at the same time as the proposed source or later, including when an end is missing, select the turns explicitly. Setting `--at` alone cannot identify the source.

For overlapping exports in one session, a shared turn with the same time bounds connects the two cursor sequences. Copies retain their individual locations. Revisions with different content stay separate. Contradictory pagination or times leave an order gap. With several turns, bulk selection needs an uncontested chain leading to the source or strictly earlier ends for turns outside that chain. On conflict, inspect the selected exports and repeat `--turn` explicitly. Display order alone cannot establish which instruction came later.

With `--repo`, up to five candidates are ranked by absolute commit-time distance from the latest listed end or proposed delivery. The search covers at most 5,000 commits reachable from the selected checkout's HEAD. A negative offset means earlier. Other branches, clock skew and uncommitted changes can defeat this heuristic. No candidate assigns a mapping or establishes authorship. Supply verified full IDs with `--map B=...`, `--map T=...`, `--map D=...` and `--map N=...`. Leave unsupported stages out. A `START..END` interval stays uncertain. For a selected snapshot, use its `sha256:...` ID and repeat `--snapshot FILE` at each stage that resolves versions.

## 2. Draft, inspect and confirm

The following exercise uses only the repository's generated demo. Run the first commands at the checkout root. Use a new directory on a filesystem supporting hard links and private permissions. The demo helper runs its own fixed synthetic programs. It supplies independently collected outputs with a known correction to D.

```bash
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/demo"
cd "$work"
repo=demo/repo
index=demo/codex/index.json
stillonpar prepare list --index "$index" --repo "$repo" --include-text
python3 - <<'PY'
import json
from pathlib import Path
data = json.loads(Path("demo/review.json").read_text())
entry = next(e for e in data["entries"] if e["id"] == "archive")
Path("clauses.json").write_text(json.dumps(entry["requirements"]))
obs = entry["observations"]
Path("versions.txt").write_text(obs["D"]["version"] + " " + obs["N"]["version"] + "\n")
PY
read -r d n <versions.txt
stillonpar prepare draft --index "$index" --repo "$repo" --all-turns --id handoff \
  --rules clauses.json --map "D=$d" --map "N=$n" --test U2:2 \
  --assertion version_equals_1 --out draft.json
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json --include-text
```

For your own case, replace the generated inputs with selected evidence. A draft is only a candidate. Review its `at` against the actual handoff or supply `--at` with an explicit offset. Link rework with a shared `--task` and distinct `--id` values. Command positions are one-based within each selected turn. An optional `--test U2:2` and `--assertion` annotate the self-check, independently of T's version and the acceptance observation.

* Without `--rules` or `--suggest`, fill the empty placeholders by hand. With `--suggest`, tentative integer and ordered JSON array equalities such as `size=1` or `tags=["a","a"]` can enter the private file. Suggestions preserve Unicode in array values. Transcribe hyphenated field names by hand. Start a message with the complete statement `withdraw size` or `撤回 size` to propose closing one earlier rule. End the statement there or with a full stop. A suffix, question, conditional or negation needs a manual decision. For example, `withdraw size-extra` leaves `size` active. Ambiguous language, negation, masked text and multiple clauses need manual review. Check for omissions even if several proposals look right. Filtering cannot guarantee removal of sensitive values.
* To combine transcribed clauses for one delivery, use `--rules original.json --rules changes.json` when drafting. Each file contains a JSON array. The draft keeps the clauses in file order and requires a unique clause ID across all files.
* Each rule names an `id`, its source alias `from`, a literal field, a check and any expected value. An optional `until` must point to a later instruction. Add missing rules and remove empty placeholders. Use `manual` with a named field to retain a criterion without an automated checker. It remains unknown. A withdrawn check needs no active implementation. Verify the source text, including withdrawals, independently.
* Append mapping corrections to the draft as described in [usage](usage.md). Keep previous files and reports. Repeat `--input` during approval to combine candidate drafts. Preview again after any change. Inspect literal values in the private file before confirming. The preview digest binds the proposed deliveries, clauses, turn revisions, version references and computed checks. Approval declares deliveries and confirms all transcribed clauses.

For the synthetic exercise, enter the displayed confirmation only after checking the preview.

```bash
read -r -p "Confirmation ID: " confirmation
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json \
  --confirm "$confirmation" --out approved.json
stillonpar prepare template --input approved.json --repo "$repo" --out checks.json
```

## 3. Import independent observations

A template contains one request per unobserved exact D and N. Preserve its entry, stage, version and binding. Fill `checker` (including its version), `environment` and the raw JSON string `output_json`. Alternatively replace `output_json` with a structured `output` object. The latter is recorded as re-encoded. Leave all three fields null for an unperformed check. Collect results independently. Never copy a passing result simply because two deliveries share a commit.

If D and N were checked separately, use `--observations delivery.json --observations current.json` with `prepare observe`. Use templates from the same approved review. You can split the records between files or leave unfilled rows blank in each copy. Each request may occur once per file and have only one filled result across all files. A duplicate result, invalid template or stale binding stops the entire import before any output file is written.

For the synthetic example only, transfer the two matching observations and inspect the result.

```bash
python3 - <<'PY'
import json
from pathlib import Path
demo = json.loads(Path("demo/review.json").read_text())
obs = next(e for e in demo["entries"] if e["id"] == "archive")["observations"]
path = Path("checks.json")
data = json.loads(path.read_text())
for request in data["records"]:
    evidence = obs[request["stage"]]
    if request["version"] != evidence["version"]:
        raise ValueError("wrong version")
    request.update(evidence)
path.write_text(json.dumps(data))
PY
stillonpar prepare observe --input approved.json --repo "$repo" \
  --observations checks.json --out ready.json
stillonpar audit --input ready.json --repo "$repo" --index "$index"
```

Expect `NOT_REPRODUCED` with D failing and N passing. B and T remain unmapped. Missing exact versions yield `UNKNOWN` and absent checks at known versions can yield `UNCHECKED`. Inspect gaps for incomplete evidence. A new template from a partially filled file can add remaining results. For corrections, retain the old files, revise the original draft, repeat approval and collect checks for the new bindings. Observation seals and approval digests detect ordinary edits, stale templates and misplaced records. They cannot authenticate a person or prove that a reported observation actually occurred. Pre-existing unbound `review-1` files retain their previous checks.

To request independent review of the archive exporter, keep this shell open and [prepare a linked private draft](panel.md). It checks D and the active clauses again and starts with all sharing disabled.

## 4. Run a local field trial

From the StillOnPar checkout, use [the WSL helper](../tools/wsl_trial.py) with Python 3.11+ and Git. The commands are alternatives.

```bash
python3 -I tools/wsl_trial.py
python3 -I tools/wsl_trial.py --index "$SELECTED_COPY"
python3 -I tools/wsl_trial.py --index "$SELECTED_COPY" --repo "$TARGET" --input "$REVIEW"
```

The first runs only generated examples. The second measures source coverage. The third adds audit counts. Repeat `--index` and `--snapshot` if needed. No Codex process, credentials or model calls are required. These checks use the code in the checkout. Run `python3 tools/verify.py` separately for installed-wheel verification.

To measure effort, start a timer before selecting evidence. Count human preparation steps and edits. Stop at the confirmed input, then time assisted review including independent verification. Compare the same scope against a fresh manual review with the same budget. Avoid reusing answers. Report whole numbers with `--preparation-seconds`, `--manual-steps`, `--corrections`, `--correction-seconds` (included in preparation), `--review-seconds` and `--manual-total-seconds`. Supply `--reviewed-actions`, `--useful-actions` and `--false-alarms` only after checking the recommendations in a report. Count each case once, including unfinished work. `available_actions` is the maximum reviewable count. A history-only check has no report and leaves it null.

Return only the inspected `stillonpar-field-1` JSON if sharing is authorized. Keep raw files, paths, command output and terminal logs local. The helper has no upload function. It emits counts, timings and a WSL detection flag. Small aggregates may still identify a case. The mode `selected` cannot certify a real history. Unknown values stay null. `incomplete_turns` counts each turn with an incomplete item list or one or more incomplete items once. `missing_version_fraction` divides missing D and N mappings by twice the delivery count. `processing_ms` excludes demo generation and human effort. `seconds_saved` subtracts assisted preparation and review from manual total, preserving negative values.

## 5. Compatibility and measured limits

[Codex App Server](https://developers.openai.com/codex/app-server/) supports metadata via `thread/read` and cursor pages via `thread/turns/list`. The locally generated schema for `codex-cli 0.172.0-alpha.2` defaults to descending order and a summary. Request `itemsView: "full"` explicitly. Follow every `nextCursor` until null. The [processor](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/src/request_processors/thread_processor.rs) describes full hydration as transitional. The [official protocol notes](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md) detail item anchors, optional millisecond timestamps and deferred outputs. Where supported, `thread/items/list` defaults to ascending order and can require its own pagination. StillOnPar flags deferred or partial records. It does not hydrate them or discover threads. Listing defaults can omit archived or exec threads and may update indexes. Older servers can ignore ID filters. Prefer selected files for read-only work.

The experimental rollout importer follows the [recorder](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/recorder.rs), [persistence policy](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/policy.rs) and [typed items](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/protocol/src/items.rs). It projects explicit turn boundaries, messages, command completions and file changes from `event_msg`, including `item_completed`. Duplicate model-context copies in `response_item` never supply user approval. A truncated start or a start naming a different thread leaves the turn incomplete. The recorder stamps each line when writing it. For an event without an explicit completion time, the importer uses that line's timestamp if present. The reference recorder writes milliseconds. The importer also preserves microseconds in selected copies. Finer nonzero fractions leave a gap. A delayed write that conflicts with the recorded turn boundaries also needs review.

The draft defaults to the end shown by `prepare list`. Check this time against the actual handoff. A complete item dated exactly at the handoff counts. A later item stays visible in history and cannot support that handoff. An item with only `startedAtMs` or with neither timestamp uses the listed turn end, including any known fraction of the last second. A missing or inconsistent end cannot establish its availability. A precise turn start can exclude earlier items. Check the gaps before approving.

The effective instruction and any withdrawal must apply to this delivery. A clarification proven to follow the source's final response stays pending, even when `--at` is later. When a turn contains multiple final replies, completion times take priority. Within that turn, item order resolves ties and overlaps. If no reply follows all others under those rules, D stays unknown. A truncated reply cannot substantiate D, but its reliable time still limits which instructions apply. Without a usable reply time, the source turn's latest possible end can rule out later changes. A tie or overlapping interval across sessions cannot prove lateness. A named self-check completed after the reply stays visible with a warning. It cannot support the earlier claim. If approval fails, use the one-based entry, turn or clause position in the error to inspect the private draft. Check the full user message, source choice, time and revision. Keep later changes in a separate delivery under the same task. For an unresolved reference, a structured audit can retain the recognized original branch, revision and source version under `supplied`. A null resolved revision still means a gap.

A millisecond time can stand alone. If seconds are also supplied they must contain that instant. A rollout line time can bound a turn whose payload omits seconds. When comparing events, intersect a whole second with any finer start and end bounds. For the inclusive handoff check, use the earliest compatible instant for a recorded completion, as for a whole-second turn end. For example, a reply started at `10.500` and completed in second `10` cannot support a handoff at `10.499`. Within that second the exact finish is still unknown. Inspect finer evidence before relying on a subsecond cutoff. Even an explicit source cannot precede a clarification whose turn started after the source had certainly ended.

Missing events, partial files, unrecognized versions and unsupported tools limit coverage. It cannot replay compressed, inherited or reverted histories, reconstruct missing tools, or infer archive status from a filename. Supply resolved page exports for such cases. A copied paginated rollout with ordinals but no materialized history returned metadata and zero turns or items in a local experiment. An empty result leaves coverage unknown. See [the projection code](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/thread-store/src/local/thread_history_materialization.rs).

The [optional local API trial](../tools/codex_trial.py) uses only a synthetic legacy rollout. Preview with `python3 -I tools/codex_trial.py`. Add `--run` to launch trusted `codex app-server --stdio` in temporary homes with a minimal environment. It requires Linux libseccomp.so.2 and refuses to launch without a working socket guard. The guard is limited to this experiment and does not establish general process isolation.

In one Linux run on 2026-12-29 UTC with Codex 0.172.0-alpha.2, the real local server returned metadata and two full pages for two invented turns. The legacy `thread/items/list` request returned `-32601`. The saved pages had no detected gaps, while direct rollout import recorded a tool-coverage gap. Four Git candidates and three proposed clauses included one withdrawal. D failed and N passed. Two of four mappings were missing by design (B and T). Fixture creation and API work took 617 ms and eight scripted CLI calls took 704 ms. A separate synthetic field run recorded one missing version out of eight D/N slots. Manual effort, practical benefit, private-history coverage, WSL and online model behavior remain unmeasured by these trials.

Handwritten clauses may also use `json_equals` with an explicit `value`. Suggestions cover only integers and arrays. See [criteria](usage.md).

When selected sessions overlap, turn start order does not establish command, edit or withdrawal order. The timeline compares event times and nonoverlapping bounds, using item position only inside a turn if timing cannot decide. A null edit flag with an order gap means the relation is unresolved. In `review-1`, a clause from `U2` may end at `U1` if the user messages prove that the withdrawal came later. Conflicting or overlapping instruction times require review and cannot silently remove a clause. A transcribed `example-1` file still requires the withdrawal to follow the clause in the supplied turn list.

If `prepare template` reports zero requests, run `stillonpar audit` directly on the same approved review with its original index and repository. The version mappings may be missing or the file may already contain every observation. Importing an empty template is an error. Recover missing evidence in a new draft and keep the previous record.

## 6. Independent first-use exercise

These are [recorded agent timings](../acceptance/field.json) from an isolated Linux checkout of `c1de61b` with the installed RC2 wheel, synthetic inputs and a Git fixture. Preparation runs from list to approval. Review includes generating observation requests, collecting data, importing and checking the result. CLI time is a subset of the two times. Generating input fixtures and installing the package were excluded.

| Scenario | CLI calls | Prepare / review / CLI (ms) | Missing D/N | Corrections | Observed D → N |
|---|---:|---|---|---|---|
| Sections 2–3 above | 7 | 7,619 / 314 / 628 | 0/2 | None | FAIL → PASS |
| Duplicate Unicode labels retained | 7 | 5,060 / 328 / 618 | 0/2 | None | PASS → PASS |
| Two sessions with the same end | 9 | 20,992 / 230 / 675 | 1/2 | One selection retry and two draft edits | UNKNOWN → PASS |

All three required one confirmation. The blocked case required naming the source last, transcribing `ready=true` and correcting the provisional commit to an unknown D. About 6.03 s elapsed between the rejected selection and retry, and 9.78 s between a rejected preview and the corrected preview. These intervals include coordination. Two expected command errors are included in the 23 calls. A separate no-map check yielded 2/2 missing. The exercise found a misleading prompt on zero requests and a prefix match on `withdraw lines-extra`. Approving the old proposal incorrectly cleared `lines=3` when the observed value was 2. The correction keeps that criterion active and asks for review. No operational savings, human minutes or WSL result can be estimated from this exercise.
