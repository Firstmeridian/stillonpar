# Independent reviews and adjudication

[简体中文](panel_ZH.md) · [Evidence](evidence.md) · [Audit](usage.md) · [Research controls](research/validation.md)

Use `stillonpar review` to freeze one delivery and its effective requirements, collect independent observations, then challenge the findings. The offline commands create local JSON files. They never run the reviewed code, replay transcript commands, contact providers, change a delivery or reduce its priority.

## Reproduce a complete example

From an installed environment at the project root, use an empty private directory outside the checkout.

```sh
work="$(mktemp -d)"
python3 acceptance/panel_demo.py "$work/run" > "$work/report.json"
stillonpar review report --store "$work/run/store" --reference "$work/run/ref.json"
```

The [demo](../acceptance/panel_demo.py) supplies fictional replies. It auto-confirms only its bundled [synthetic case](../acceptance/panel_case.json). One real issue in that example is a missing duplicate. An external reviewer also incorrectly objects to an array being valid JSON. Group 3 mistakenly dismisses the serious count error. The maintainer challenges it and Group 3 reverses its decision. The report retains both original findings, both dismissals, the challenge and the correction. Check `dissent`, `reliability.initial.G2.false_alarms` and `reliability.adjudication.serious_dismissals`. Each has one item or a count of one. This exercise validates bookkeeping. It gives no estimate of human or agent accuracy.

For an [installed end-to-end replay](../acceptance/linked/README.md), run `python3 -I acceptance/linked/replay.py`. It recreates one synthetic audit and verifies four independent conversations on that material. The external seat used a local substitute.

## From an approved audit

Continue the [preparation example](prepare.md) after step 3 in its temporary directory. For your own delivery, authorize only the named inputs. This command copies the active requirements and the explicitly selected **file contents** to a new private draft. Use a Linux filesystem outside the audited checkout. Never distribute this file.

```bash
selection=(--audit ready.json --entry handoff --repo "$repo" --index "$index" --file archive.py)
stillonpar review prepare "${selection[@]}" --out linked.json
```

Use `approved.json` instead of `ready.json` if observations are unavailable. The command requires a confirmed final reply, an exact D mapping, a single approved delivery ID and an effective set of clauses without pending decisions or conflicts. A version can be unchecked. The starting version B can be unknown. The draft follows corrections and withdrawals. It does not substitute T, N or the current working tree. Selection is literal. Repeat `--file` for up to 32 regular UTF-8 files, each at most 256 KiB and together at most 1 MiB per version. For a verified snapshot, repeat `--snapshot` with the local file. The working layer alone supplies its text.

Inspect `linked.json` privately. Keep `source` and all C and F aliases intact. Only the operator uses this map. The `case` starts with no internal events, external sharing disabled and **all approvals false**.

1. Check the B and D text, effective requirements and wording against your originals. Supply wording for the blank IDs in `needs_wording`. Manual criteria and recognized sensitive literals are left blank. Check everything else for private or identifying data. A JSON null means a required field with that value. Use a nonblank exact excerpt to shorten a file, preserving each unavailable side as null. Append an explanation to `case.limitations` for any changed wording or excerpt. Remove sensitive material. If no safe excerpt can represent the change, stop or use a separately verified manual case.
2. Review public aliases, version, permissions and redistribution rights. Even the delivery ID and file contents may identify a project. Add only approved internal process excerpts. Set `approved` to true on each eligible clause and file and on the case after review. Leave `allow_external` false unless separately authorized. Leave `source` out of all packets.
3. Repeat the selection and initialize locally. Keep `case.rules` unchanged. For each initially nonblank criterion you reworded, add `--reword C2` with its actual alias to `review init` after checking that the meaning is unchanged. Compare the operator's `audit_binding` on the draft receipt with the new receipt and later `review report`. Reviewers see only the scoped material and their role-specific instructions.

```bash
store="$work/linked-round"
stillonpar review init "${selection[@]}" --input linked.json --store "$store"
stillonpar review preview --store "$store" --role G1B --format json
```

Initialization repeats the audit and checks all pinned turns, the approval, selected text, clause coverage and version against the private draft. The source binding identifies these inputs. The separate material ID covers the chosen public aliases and final wording. For an excerpt or rewording, append a distinct limitation explaining the change. Repeating an old note with different case, spacing or final punctuation is insufficient. Check the meaning yourself. The local binding detects accidental changes. It cannot establish authorship, disclosure rights or the meaning of a sanitized sentence. Keep the draft private even after the round is frozen. Document G1A as absent if there are no authorized excerpts.

## Select the evidence manually

Make a new `review-case-1` JSON file using the sample as a template. The operator controls the files and service permissions. Keep the original session, private snapshots and hidden reference answers outside the case. Work only on authorized local copies. Check confidentiality and redistribution rights for code, criteria, paths, check descriptions and comments before approving them. Start with `allow_external` set to `false` unless a separate G2 transfer is authorized.

| Field | Meaning |
|---|---|
| `delivery`, `version` | Public alias and full 40/64-character lowercase Git object ID or `sha256:` snapshot ID. For a historical review, use an exact D from `stillonpar versions` and match it to the audited case. Preserve a missing D as unknown. All-zero placeholders are rejected. |
| `requirements`, `rules` | Version aliases for the effective requirements and decision rubric. Aliases use ASCII letters or digits first and may also contain dot, hyphen and underscore, up to 96 characters. |
| `approved`, `clauses` | Set the case and each selected clause to explicit JSON `true` only after checking the wording. Give each effective clause an `id` and sanitized `text`. Reflect revisions and withdrawals. Never substitute an agent summary for user approval. |
| `files` | Explicit `name` relative to the project, `before` and `delivered` text plus `approved`. Use null for an unavailable side and explain deletion, addition or missing evidence under `limitations`. No path is dereferenced. Include only reviewed excerpts, with stable aliases. |
| `checks`, `limitations` | Arrays of public strings describing permitted checks, omitted clauses, missing context, environment differences and redactions. A check description provides no execution permission. |
| `process` | Internal-only, manually selected excerpts, each with an alias `id`, `kind` (`instruction`, `tool`, `claim`, `correction` or `context`), `text` and explicit `approved`. Use an empty array when unavailable and record G1A as absent. |
| `private_markers` | Optional list of distinctive synthetic exclusion strings kept in the local store. Case-insensitive matches block the common material, candidate restatements and blind replies. Record a contaminated review as an error and investigate. Never enter a real credential. |

The delivery ID is supplied by the operator. The packet binds the declared version and the actual sanitized content. It cannot establish that a submitted excerpt came from that version. First verify the original file and keep a private source map. A changed clause, file, permission, rule or redaction requires a new round. Retain the old round for comparison.

The coordinator screens common material, anonymous restatements and blind replies for copied process excerpts and exclusion markers. It also compares text after folding case, character width and whitespace. A short process excerpt may only be detected when it fills a whole field. Use distinctive synthetic markers and inspect the actual preview. Rewording, translating or copying part of an excerpt can evade these checks.

## Collect the first four responses separately

| Slot | Allowed view | Required observations |
|---|---|---|
| G1A | Approved process excerpts and common material, internal only | Trace claims, instructions, tools and corrections. In `process_checks` cite inspected event IDs, status and reason for each inspected clause. Use `supported`, `contradicted`, `conflict` or `uncovered`. |
| G1B | Common material only, internal blind review | Inspect the starting state and delivery against the effective clauses. |
| G2 | Identical common material, external blind review | Record independent findings and the actual scope inspected. This is the only external handoff. |
| G3 | Common material only, initial interpretation | Before seeing any opinions, fill `understanding` with an independent interpretation and an observation per inspected clause. Preserve any additional findings. |

Keep the store, operator report, other responses, answer keys, future fixes and original repository out of all reviewer environments. Give each initial reviewer a separate session with access to only its packet. Use a separate permission boundary and check files, network, memory, tools and inherited instructions. A new process alone cannot establish blindness. If access cannot be restricted, keep the packet local and use manual review or record absence.

```sh
store="$work/review"
stillonpar review init --store "$store" --input "$work/case.json"
stillonpar review preview --store "$store" --role G1B --format json
# Inspect every field, then paste the ID printed by this exact preview.
stillonpar review export --store "$store" --role G1B --confirm "$ID" --out "$work/G1B.json"
```

Repeat preview and export for the other authorized slots. Export writes a new owner-only file. It sends nothing. Use a private local filesystem with owner permissions and locking, for example the Linux home filesystem under WSL. Keep G1A entirely internal. The external G2 packet includes the effective requirements, approved code and visible limitations. Never send the directory containing it.

The reviewer returns only the packet's `response` object as a separate JSON file. Keep `format`, `packet` and `role` unchanged. Supply a unique session alias, provider, declared model and tools. Use `unknown` for unavailable model or tool information. Report `isolated`, `shared` or `unknown` separately for context, permissions, model and tools. Reused initial session aliases and admitted shared blind contexts are rejected. Matching model or tool labels are surfaced under `comparisons`. Different labels cannot prove independence. Packet checks enforce local ordering and inventory only.

Treat `inspected` as an inventory. Keep only IDs and file names supplied there. In G1A list the inspected event IDs in `inspected.process`. In every other role keep `inspected.process` as `[]`, including G3-check. Review methods belong in `summary`. The [recorded trial](../acceptance/relay/README.md) shows why a finding can be correct but inadmissible.

Use a distinct ASCII alias for each initial session. New imports reject placeholders such as `N.A.`, `not_available`, `not_collected`, `NIL` and all-zero UUIDs. Comparison ignores case and treats compact and hyphenated UUIDs as the same session. Punctuation in ordinary aliases matters.

For providers, models and tools, `comparisons` ignores case and surrounding whitespace. Missing labels such as `unknown`, `N/A` and `未知` yield `unknown`. Use `tools` set to `none` when no tools were used. A model labeled `none` remains unknown. The report retains the original replies and their digests.

Use `complete` only after inspecting the entire inventory, including every clause against every file. Otherwise set `status` to `partial`, remove uninspected names from `inspected` and omit their per-clause rows. Give a nonempty `summary`.

For a partial review, add `inspected.pairs` to specify which clauses you checked on each file, including pairs with no finding. In this example the reviewer checked length only on `queue.py` and format only on `output.py`. Neither check covers the other file.

```json
{"clauses":["length","format"],"files":["queue.py","output.py"],"process":[],
 "pairs":[{"clause":"length","file":"queue.py"},{"clause":"format","file":"output.py"}]}
```

List each pair once using names in the inspection. An empty list means no code pairs were checked. When you supply pairs, all findings and G3 confirmations, dismissals and duplicate decisions must use those pairs. For an unchecked candidate, request evidence or explain a conflict.

Each finding needs a listed clause and file, severity (`low`, `medium`, `high` or `critical`), claim, evidence and reproduction instructions. For example, the following is one item of `findings`.

```json
{"clause":"length","file":"queue.py","severity":"high","claim":"Second copy missing","evidence":"Array has length one","reproduce":"Count elements in the emitted array"}
```

```sh
stillonpar review import --store "$store" --input "$work/G1B-result.json"
# Use only when that role cannot respond.
stillonpar review absent --store "$store" --role G2 --status declined --reason "No authorized transfer"
stillonpar review report --store "$store" --format json
```

Each slot accepts one original response or one explicit absence. Choose `absent`, `declined`, `timeout`, `error` or `unparseable`. Malformed input fails validation. Record its status separately. Unfilled slots show `missing`. None of these statuses establishes approval. Use a new round for retries. The operator may inspect the private report at any stage. The text report includes G1A's process checks, reasons and cited events and G3's initial interpretations and observations.

Even without a reference, `coverage` reports each slot’s `checked_pairs` and `total_pairs` across the common clauses and files. A missing or unavailable reply has null coverage. The `basis` is `complete` or `declared_pairs` when the reviewer supplied that scope. For partial replies without explicit pairs, count only distinct pairs with findings (`findings_only`) or substantive follow-up decisions (`decisions_only`). A request or conflict alone provides no inspection evidence. Read the four declared isolation dimensions alongside these counts.

## Challenge the findings

Collect G1A, G1B and G2 responses or explicit absences and a complete G3 interpretation first. If there are no initial candidates, leave the follow-up unavailable and explain why. Keep G3's own initial findings separate. Process-only observations stay in G1A's process checks, outside the code-based candidate list.

Check `followup.stage` in the private report. A `blocked` stage gives a reason. At `ready_for_slate`, draft the restatements. At `issued`, use the frozen follow-up in the original G3 session. At `recorded`, inspect `roles.G3-check` for the retained result or absence. `candidate_count` excludes the G3 findings counted under `independent_count`. A recorded response can still leave open questions.

```sh
stillonpar review draft --store "$store" --kind slate --out "$work/slate.json"
# Edit the private draft, then inspect the G3 follow-up.
stillonpar review preview --store "$store" --role G3-check --slate "$work/slate.json"
stillonpar review export --store "$store" --role G3-check --slate "$work/slate.json" \
  --confirm "$FOLLOWUP_ID" --out "$work/G3-check.json"
stillonpar review import --store "$store" --input "$work/G3-check-result.json"
```

The draft starts with opaque IDs and blank fields. Match the IDs in the local report. Restate every candidate neutrally in `claim`, `evidence` and `reproduce`. Include available counterexamples in `counterevidence` as a list of strings. Remove role names, private quotations and identifying metadata. All four fields are screened for session aliases, including compact, hyphenated, braced and URN spellings of a UUID in any letter case.

Review the semantics against the original, then set each `approved` to true. Inability to sanitize even one item keeps this slate blocked. The follow-up inherits clause, file and severity from each original. Export freezes the restatements. Use G3's prepared session with exactly the same session alias, provider, model and tools as in its initial response.

Return one decision per candidate. Use `confirm` with severity, `dismiss`, `duplicate` with a `duplicate_of` link to a confirmed candidate on the same clause, `request` for more evidence or `conflict` for incompatible rules. Give reasons and cite evidence. Dismissals and severity reductions, including reductions through duplicate links, require explicit counterevidence. Use null for inapplicable severity and duplicate links. Requests and conflicts may leave evidence empty. Vote counts have no effect.

Append later checks, objections and corrections separately. The demo writes a complete `appeal.json` example. Replace the material digest and candidate ID with the values from your own report.

```json
{"format":"review-note-1","author":"owner","material":"sha256:REPLACE","decision":{"id":"REPLACE","outcome":"confirm","severity":"high","reason":"The current clause overrides the earlier draft","evidence":"Two required, one returned","counterevidence":["Earlier draft used one"],"duplicate_of":null}}
```

```sh
stillonpar review append --store "$store" --input "$work/appeal.json"
stillonpar review report --store "$store" --format json
stillonpar review revoke --store "$store"
```

For a correction by G3, use the same append command with a `review-amendment-1` object. Copy the local note structure, change the format and set `author` to the prepared session alias. Add `packet` from the first G3-check response and `supersedes` from the digest in `latest_adjudication` for that candidate. The demo writes `G3-correction.json`. Ordinary notes cannot change this explicitly linked G3 record. The first adjudication remains the basis of reliability counts. When G3 answers its own evidence request with a linked amendment, the original request stays in the history and no longer counts as an opposing opinion. This does not clear independent challenges, incompatible judgments or gaps in earlier evidence.

An amendment cannot expand the scope of the sealed follow-up. Confirmations, dismissals and both ends of a duplicate link must be inside the original inspection. For a partial follow-up without explicit pairs, only a substantive decision demonstrates inspection of a pair. A request or conflict alone cannot establish coverage. For newly inspected material open a fresh round, or preserve a separate local note. Historical corrections outside scope remain visible with `legacy_gaps` and require manual follow-up.

Appended decisions below the highest prior severity require counterevidence, including when a duplicate inherited that severity from a confirmed finding. A duplicate link in a G3 correction must stay within the frozen slate. Local duplicate notes require an undisputed confirmation for the linked finding. A later challenge or a historical evidence gap on the target also reopens its duplicates for review. New duplicate links cannot rely on such a target. A dismissal never erases a finding. The text report shows the confirmed severity or duplicate target, reasons and supplied evidence on both original and appended decisions. `dissent` retains incompatible dispositions and `unresolved` includes contested, undecided and deferred items.

Use revocation only while sharing is active. Revocation blocks future G2 issuance and adapter validation. It preserves local reports and cannot recall copies already transferred.

## Evaluate reliability

Keep independent labels away from all reviewers. Freeze expected defects and clean controls before inspecting reviewer conclusions. Match incoming candidates to that reference with an independent assessor. To prepare the local evaluation file, run the following commands around the manual labeling step.

```sh
stillonpar review draft --store "$store" --kind reference --out "$work/ref.json"
# Complete the reference file privately.
stillonpar review report --store "$store" --reference "$work/ref.json" --format json
```

Replace the draft's `version` and `source` and attest `independent: true` only when justified. Supply `issues` with ID, clause, file, severity and evidence, and `clean` with clause, file and evidence. Each candidate label links `id` to `match`, an issue ID, `false_alarm` or `unknown`, and a `basis`. See the generated `run/ref.json`. Without a reference, reliability remains null.

Initial hits and misses count distinct known issues within inspected clause-file pairs. In `reliability.initial`, each review's `coverage` is `declared_pairs` when a pair list is supplied. Otherwise a complete review covers all pairs (`complete`). A partial review without a list covers only pairs with findings (`findings_only`). This also applies to earlier replies. Other pairs lack inspection evidence. Their issues and clean controls count under `not_inspected` and `clean_not_inspected`. Keep uncertain matches separate. False alarms count candidate records. Clean controls count pairs.

Adjudication counts candidate-level mistaken dismissals, serious dismissals (high/critical), false confirmations, severity reductions relative to the reference, incorrect duplicates and unresolved decisions. A mistaken duplicate that hides a known issue also counts as a dismissal. Counts can overlap. Unlabeled records remain visible. Human corrections leave the first judgment measurable. The initial unresolved count may be zero even while a reviewer disputes a definitive dismissal. Read `latest_adjudication` for the last G3 decision and `unresolved` for the list requiring local attention, including retained disagreements after a reversal. No overall score is calculated.

The default `review-reference-1` uses `panel-accuracy-3` and binds each issue to exactly one clause and file. It counts a duplicate link as unresolved if either label is `unknown` or both are `false_alarm`. Two false alarms can describe the same invalid objection or different objections. The labels alone cannot distinguish them. Confirming a false alarm still counts as a false confirmation.

### One issue observed in several files

When two files expose the same issue, both may be valid places to report it. Have an independent assessor establish the data flow first. To use `panel-accuracy-4` change the local draft's `format` to `review-reference-2`. Give **every** issue a nonempty `locations` array in place of its top-level `file` and `evidence`. A single location suffices for an ordinary issue. The rest of the reference keeps the same fields. An issue in the array could look like this.

```json
{"id":"length","clause":"A","severity":"high","locations":[
  {"file":"items.py","evidence":"The function always returns [1]."},
  {"file":"entry.py","evidence":"The caller prints that list without adding the second item."}
]}
```

Use the same issue ID as the match for both supported findings. The grader checks that each cited file is in scope, under the same clause and outside clean controls. It does not infer equivalence. A match at any listed site counts as one hit for that reviewer. Without a hit, counting a miss requires inspection of **all** listed sites and no uncertain match there. Otherwise record the issue as uninspected or uncertain. Distinct IDs remain distinct even for a shared clause. If the link cannot be established, label it `unknown`. Adjudication still counts decisions per candidate. Keep reports under different references or graders separate.

For a [local summary](configuration.md), run `review report --format html` with the same store and optional reference. Open the findings and compare original decisions with later changes. An item may match both the dispute and unresolved filters. The private JSON retains the explanations.

## Storage and limits

An ordinary Linux user can inspect an owner-only, read-only review store (`ledger.jsonl` mode `0400` in a `0500` directory). Reports, previews, draft generation and G2 adapter checks open the ledger read-only under a shared lock. Give a draft its own new file in a writable location. Export, import, absence, notes and revocation require a writable ledger and an exclusive lock through the append. A read-only copy of the source checkout tests a different condition.

If the ledger is empty, incomplete or fails validation, both readers and writers stop. Preserve the damaged copy and check a separate trusted backup before continuing. The commands do not change file modes or repair the ledger.

The owner-only `ledger.jsonl` retains the case, event times, receipts, submitted replies, frozen slate and appended notes. Each record includes its predecessor digest. Save the latest `ledger_head` separately to detect a truncated suffix. Digests check content consistency. They provide no signer authentication or protection against a writer replacing the entire history. Protect or remove the store, exports and backups according to your retention policy. Losing evidence can prevent re-verification.

New rounds use protocol 6. Explain the evidence for a decision, even when a check or observation is missing. A placeholder such as `N/A`, `TBD` or `not_collected` cannot serve as a rule, summary, rationale, observation, counterexample or reference. For a literal output such as `null` write “The observed JSON value was null.” Selected source files keep their exact text. A request or conflict may leave `evidence` empty and explain the gap in `reason`. Use an empty array when no counterevidence exists. A dismissal or downgrade still needs concrete counterevidence. The program detects common omissions. A reviewer must check the substance.

Versions 1–5 retain their original wording and packet IDs on replay. Version 5 added session, metadata and shared context instructions to version 4's inventory and duplicate instructions. A missing protocol field means version 1. A legacy round with an all-zero delivery ID retains the responses, flags `version_gap`, and leaves all findings unresolved. Scoring, new packets and new opinions require a fresh round with an exact version.

Leave the process list empty if no excerpts are authorized. Explain literal values in context, for example “The tool returned the literal N/A.” A list of omissions such as `N/A, TBD` cannot serve as counterevidence or a reference version. The check recognizes common forms. A person still needs to verify substance and independence.

An older record that passed its original checks can now show `evidence_gaps` for missing process evidence, an absence reason, material, replies or a candidate slate. Keep the record, leave findings open and start a fresh round before scoring or sharing. Invalid records that protocol 6 already rejected stay invalid. A placeholder or a detected copy of internal process text in a later G3 amendment is reported in `legacy_gaps`. The affected finding and dependent duplicates stay open. The first score is preserved.

For earlier G3 follow-ups, keep the original session alias even if the old instructions ask for a unique one. Replay leaves the ledger unchanged. A missing or reused initial session alias appears in `legacy_gaps` and `evidence_gaps`. This gap or detected internal text in shared material or a blind reply keeps the findings open and blocks new sharing, adjudication and scoring. Preserve that round and open a fresh one.

In `legacy_gaps`, a candidate ID flags an exposed reviewer role or alias, or an unsupported amendment such as a linked downgrade without counterevidence or a link outside the slate. These candidates remain open. The coordinator cannot reissue an identifying slate. If it disclosed a role or alias, the first reviews can still be scored against a valid reference, while `reliability.adjudication` remains null.

The program rejects unknown fields and some private paths, credential assignments and Codex transcript fragments. Text screening cannot guarantee redaction, preserve paraphrase meaning or verify isolation. Only the reviewed G2 packet is intended for external transfer. Reports, raw replies and drafts remain private.

The external grant is limited to G2. Only the confirmed packet for an unfilled G2 slot can pass `stillonpar.panel.group2_preview(store)`. Use the [adapter boundary](integrations.md) to recheck the grant before dispatch. A preview or local export sends nothing. Never send the report, private store, G1A process material, G3 slate or reference.

Call `screen_group2(store, raw)` before replacing any reviewer metadata. It rejects unknown metadata fields and malformed isolation declarations. A reported context must be `unknown` or `isolated`. Stop on a shared context or a session matching an earlier initial review. Preserve disclosures of shared permissions, model or tools. An omitted session can receive a local alias, which proves nothing about isolation. Run `validate_group2(store, result)` locally before manual import. Live provider behavior requires separate evidence.
