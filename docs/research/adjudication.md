# Can a reviewer add evidence? A two-delivery feasibility test

[简体中文](adjudication_ZH.md) · [Methods paper, section 6](paper.md) · [Review workflow](../panel.md)

This pilot exercises the four-arm protocol on two short, original Python examples. It can expose a broken comparison or a harmful decision. It cannot establish efficacy, reviewer independence, human performance or behavior on a held-out repository. The examples and their declared labels are development material. No provider credentials are required. The [study tool](../../tools/adjudication_trial.py) neither calls models nor runs the supplied code.

## Frozen design

The [manifest](../../acceptance/adjudication/plan.json) binds the scoring tool, both deliveries, prewritten anonymous findings, independent synthetic observations, a separate reference map and all eight prompt bodies. The canonical plan digest is `e20f0647db70e7a2caeba961a917cde35a128b619c639ab899d77b5ecc03d1f2`. The checker uses SHA-256 of compact, sorted-key JSON, except for the script, whose exact bytes are hashed. A changed script, subject, label or prompt requires a new dated study version. Use a clean checkout of the frozen revision to replay results.

| Arm | Information and action |
|---|---|
| D | Group exact matches of clause, test and field within each delivery. Retain every original ID. Defer all truth decisions. |
| P | Compare each allegation of a requirement violation with the [observations](../../acceptance/adjudication/checks.json). Require one exact version, rule, clause, test and field match. Equal typed JSON dismisses the allegation. A mismatch confirms it at its proposed severity. Other cases stay unresolved. |
| G3 | First review only the requirements and delivery. Seal notes before revealing the anonymous slate and observations. Use the same session for the final decisions. |
| S | One independent reviewer sees the identical slate and observations in both passes. The first reply also contains only notes. |

The [subject set](../../acceptance/adjudication/subjects.json) covers a stock transfer and a notice board. Program observations were authored separately from the reference decisions. They model imported check results. The program arm only compares supplied values. It does not validate their collection. The [coordinator's reference](../../acceptance/adjudication/reference.json) groups repeated claims and records two real issues, three false allegations, one unknown and a separate issue missed by the initial candidate set. These are author-defined controls, without independent human ratings.

Seed `20261229` fixes candidate order by sorting hashes of seed, delivery and ID. Sorting hashes of seed, delivery and arm gives the first model arm per delivery. Use A-G3, A-S, B-S and B-G3 in order. A and B use distinct subject matter from P01–P03. Keep the initial candidate set unchanged if a reviewer notices an additional issue in the notes.

## Run or replay

From the repository root, score any retained responses or create a fresh trial. An empty run includes both missing model arms.

```sh
python3 tools/adjudication_trial.py score acceptance/adjudication
work="$(mktemp -d)"
run="$work/study"
python3 tools/adjudication_trial.py prepare "$run"
cat "$run/prompts/A-G3-1.json"
```

For each trial use a fresh session isolated from the repository, files, tools, prior reviews and answer keys. Send only the printed JSON. The coordinator keeps the other materials and records the unedited reply in a local file such as `$work/first.txt`. Use the same declared model and settings in both arms. Provide accurate usage where known. The following example assumes the operator has set `MODEL`, `SETTINGS`, `SECONDS1` and `SECONDS2`. Use the literal `unknown` for missing model labels and omit optional numeric flags if unmeasured.

```sh
python3 tools/adjudication_trial.py record "$run" A-G3 1 --session stock-g \
  --model "$MODEL" --settings "$SETTINGS" --elapsed "$SECONDS1" < "$work/first.txt"
cat "$run/prompts/A-G3-2.json"
# Send this second JSON to the same reviewer. Save the reply verbatim as second.txt.
python3 tools/adjudication_trial.py record "$run" A-G3 2 --session stock-g \
  --model "$MODEL" --settings "$SETTINGS" --elapsed "$SECONDS2" < "$work/second.txt"
python3 tools/adjudication_trial.py score "$run" > "$work/report.json"
```

Repeat for the remaining trials with distinct session aliases. Phase 1 returns a packet ID and short notes citing delivery line IDs. Phase 2 returns its own ID and one row per raw candidate with ID, outcome, source and rationale. The prompts specify the exact compact JSON. Confirmations use L/M/H/K for low/medium/high/critical. X dismisses, ? requests evidence and ! denotes conflict. Dismissals and downgrades require counterevidence. The scorer checks a cited source ID and a nonempty rationale of at least five characters. Independently read the reasons and verify their relevance. Text checks cannot establish that the reasoning is sound.

Each model arm has at most two requests per delivery, 24,000 input tokens including reused context, 4,000 output tokens and 600 seconds in total. Record each call separately. Use `--input-tokens`, `--output-tokens`, `--elapsed` in seconds, `--review-minutes` and `--charge-usd` where measured. Keep preparation time separate. Use `--status timeout`, `declined` or `error` for a failed call and `--tools-used` for a protocol violation. Capture raw output on stdin or use `</dev/null` if none. Never substitute a retry.

Receipts are new files under `responses/`. Each binds its prompt, raw first reply, measurements and preceding receipt where applicable. A valid initial reply unlocks the second file. Preserve the run directory and record transfer or isolation deviations separately. Only checked synthetic receipts may be copied for public replay. Digests provide content checks, without authentication or proof of which material the reviewer saw.

## Read the results

The frozen controls produce seven candidate records and six unique claims. D gives six queue items, no erroneous merges and six deferrals. P confirms one true claim, dismisses two false claims, and defers three including the unknown. Its Q is 3/5. These are deterministic fixture results. Provider and human accuracy remain separate questions.

- `q` counts correct confirmations and dismissals over **all** known claims. `coverage` uses decided known claims over the same denominator. `conditional_error` is null if none was decided. `q_bounds` counts decided unknowns first as wrong, then as correct, with all six claims in the pooled denominator.
- A conflict between duplicate decisions, missing answer, invalid reason, request or conflict is unresolved. Missing responses, reused sessions, changes of model or settings between the two phases of a trial, tool use and observed budget overruns cannot earn credit. `missing_rows` and `unsupported` count occurrences. Truth and severity metrics count unique reference units. `missed` includes true claims left unconfirmed. `missed_by_initial` counts known issues without a candidate separately.
- A serious dismissal is recorded separately from a severity undercall. A harmful downgrade requires the highest original severity to meet or exceed the reference, then fall below it. Inspect every such event. Never lower priority automatically.
- The frozen `matched_metering` flag checks complete answers, identical model and settings labels other than blank or `unknown`, and the presence of token and time measurements. It can accept other placeholders and zero token counts. Use the supplemental metering check below before comparing usage. Missing measurements stay null. Without independent metering, report descriptive findings only. Even complete pilot data cannot support the paper's confirmatory test.

Run `python3 -m unittest discover -s tests -p test_adjudication_trial.py -v` to check packet separation, stale observations, absence, bad answers, severity changes, timing, token limits and replay integrity.

## Exploratory run · 2026-12-29 UTC

After [the freeze](https://github.com/Firstmeridian/stillonpar/commit/3b6bb4ecd92a72cf68e31c092d533200825068ef), four fresh cloud subagent conversations received only their two prompts in order. A coordinator manually relayed each reply before obtaining the second prompt. The visible responses used no tools. The [eight receipts](../../acceptance/adjudication/responses/) preserve those synthetic answers. No application repository, model endpoint or private session was supplied. Separate conversations do not prove separate hosts, permissions or models.

| Arm | Correct / known | True confirmations | Correct dismissals | Unresolved / all | Requests to reviewers | Elapsed seconds including relay |
|---|---|---|---|---|---|---|
| D | 0/5 | 0 | 0 | 6/6 | 0 | Unmeasured |
| P | 3/5 | 1 | 2 | 3/6 | 0 | Unmeasured |
| G3 | 5/5 | 2 | 3 | 1/6 | 4 | 106 |
| S | 5/5 | 2 | 3 | 1/6 | 4 | 120 |

Each arm had zero false confirmations, false dismissals, serious dismissals and harmful severity reductions. Among two true serious claims, the counts of missing severity judgments were 2 for D, 1 for P and 0 for G3 and S. Only one claim started at or above its reference severity. This leaves a single eligible harmful downgrade per arm. D made no truth decisions. P had no matching check for held titles or tied ranks. Both reviewers correctly identified the exposure at L2, explained sort stability, cited O1 and O2 on the transfer and requested kiosk timing evidence. Both also identified the omitted warning in their notes. This omission stays outside Q since no candidate mentioned it. One serious claim had originally been rated medium. Both reviewers increased it to high.

The primary contrast G3 minus S was **zero** on both deliveries. This gives no reason to prefer G3 on these examples. A ceiling effect, related model behavior and the tiny number of units limit interpretation. Both arms stayed within the request and wall-clock caps. Elapsed seconds include copying prompts and responses, scheduling and relay, with one-second clock resolution. Token use, bill, human review minutes and underlying model labels are unknown. `matched_metering=false`. No exact cost equivalence, latency ranking or inferential test is justified.

## Post hoc check of evidence relevance

A new cloud reader received one shuffled display with requirements, deliveries, observations and anonymous decision rows. We removed arm, session and timing information and withheld the reference and earlier scores. We inserted two controls. One used only a function signature to claim that a held title was exposed. Another cited an unchanged input value to dismiss a defect in the returned destination count. The reader rejected both and found support or an appropriate request for evidence on all 14 original rows, including duplicates. The two timing requests did not decide the unknown claim.

[The record](../../acceptance/relevance.json) gives the instructions with a neutral filename, the two controls and the recorded judgments. [Replay](../../tools/verify_studies.py) reconstructs the display from the four phase-two replies and checks its digest. This exploratory read followed the pilot. It cannot prove reviewer independence or justify general reliance on automatic rationale checks. It contributed no credit to any arm.

## Additional eligibility check · 2026-12-30 UTC

The frozen scorer compares case-folded aliases. In a separate counterexample, using a hyphenated UUID for one trial and its compact form for another concealed reuse. Keep the original scorer and original eight receipts. The pilot used four distinct word aliases. Its measurements are unchanged.

After collecting all eight receipts, run `python3 -I tools/verify_studies.py --check-sessions "$run"` alongside the original scoring command. The [separate check](../../tools/verify_studies.py) requires the same spelling in both phases of each trial, rejects missing receipt pairs or placeholder identities and compares equivalent UUIDs across trials. An additional test found that the first version accepted `TBD`, `NIL` and `not_collected`. The revised eligibility check also rejects those labels and malformed trial or phase fields. The original pilot and a control with distinct UUIDs passed. A case change and a compact representation of the same UUID both failed. On failure, retain the evidence and report the comparison as ineligible. New aliases cannot prove independent contexts, providers or models.

### Supplemental metering check · 2026-12-30 UTC

Two synthetic replays of the eight replies passed the frozen metering check. One used `N/A` for model and `not_collected` for settings throughout. The other recorded zero input and output tokens for every exchange. Both passed the session check. Preserve the original scores and check metering separately.

```sh
python3 -I tools/verify_studies.py --check-metering "$run"
```

This reruns the frozen scorer and checks the sessions. The `pilot-metering-1` JSON reports the original `frozen_matched_metering` alongside `eligible` and `gaps`. Eligibility requires a true frozen flag, identical model and settings labels across all eight receipts that pass the check for missing values (including omission lists), positive integer input and output token counts for each request and finite nonnegative elapsed times. An aggregate token total cannot fill a missing measurement.

Exit 0 means the records meet these conditions. Exit 1 means insufficient evidence for matched metering. The retained pilot returns 1 because the model and token counts are unknown. Exit 2 indicates a scoring, receipt or session validation failure. Cross-arm model differences can leave the frozen correctness score intact while failing this check. Passing cannot establish the actual model, independent measurement, equal spending or isolation. The original pilot scores and receipts remain unchanged.

## RC3 replication protocol · 2026-12-31 UTC

The [second manifest](../../acceptance/rc3-adjudication/plan.json) binds a [separate driver](../../tools/rc3_adjudication.py) to the unchanged first scorer. Canonical digest `9b1fdcb694873c514fa9124ad47856bd6d9a1fd26606bb42ace43e769cd881b7`. The date seed and the date followed by zero both put the same arm first twice. Appending one balanced the order before response collection. Seed `202612311` gives A-G3, A-S, B-S, B-G3. Use the same caps, two-turn scripts, first-response rule, unweighted within-delivery Q contrast and secondary harm counts as above. Report dropped, conflicting and unknown claims. No pooling with the first pilot or cost ranking without measured budgets.

[Case A](../../acceptance/rc3-adjudication/subjects.json) concerns per-rider rounding. B is a correct Unicode lookup control. A fresh context received [rules, delivery and test inputs](../../acceptance/rc3-adjudication/reference-input.json) without candidates, observations, reference or arm assignments. We retained the [first reply](../../acceptance/rc3-adjudication/reference-read.json) and checked its expected and actual values against decimal rounding, explicit folds, first occurrence order and literal function transcriptions in [independent tests](../../tests/test_rc3_adjudication.py). No code from a packet runs. The coordinator mapped claims and severity to this reference before opening any review. This is independent of the scored replies. A separate human reference and model independence are unavailable.

Eleven raw claims give ten units (two true, seven false, one unknown). One omitted defect stays outside Q. Two checks concern deliberately different versions. Fully matching checks for the repeated true claim inherit conflicting severities, so the original scorer defers that unit for P. Keep this behavior visible. D defers ten. P resolves four known false claims, defers six units and has Q = 4/9.

```sh
python3 -I -B tools/rc3_adjudication.py plan
python3 -I -B tools/rc3_adjudication.py score acceptance/rc3-adjudication
python3 -I -B -m unittest discover -s tests -p test_rc3_adjudication.py -v
```

Use this driver's `prepare` and `record` commands as above in a new directory. Never show the answer key, this text, generated packet IDs from other trials or coordinator notes to the reviewers.

### Replication observations · 2026-12-31 UTC

After [freezing the study](https://github.com/Firstmeridian/stillonpar/commit/bd73e78a144f11ef517fb464d13c33d2fc0865e0), four new cloud contexts received their assigned prompts by manual relay. No files, tools, account access or additional requests were used by the reviewers in the visible exchange. The same conversation received both passes for a trial. The [eight original responses](../../acceptance/rc3-adjudication/responses/) include coordinator time in seconds from preparing each transfer through receiving and transcribing the reply. The [relay log](../../acceptance/rc3-adjudication/relay.json) binds those intervals to the receipts. The two G3 second-pass windows begin in the same recorded second as the first receipts. Whole-second relay clocks cannot resolve order within that second. The second response receipt binds the first one. This chain and the aliases cannot authenticate actual transfer or prove isolation.

| Arm | Correct / known | Confirmed true / dismissed false | Unresolved / all | Serious judgments missing | Requests | Relay seconds |
|---|---|---|---|---|---|---|
| D | 0/9 | 0 / 0 | 10/10 | 2 | 0 | Unmeasured |
| P | 4/9 | 0 / 4 | 6/10 | 2 | 0 | Unmeasured |
| G3 | 9/9 | 2 / 7 | 1/10 | 0 | 4 | 115 |
| S | 9/9 | 2 / 7 | 1/10 | 0 | 4 | 139 |

At the unique-claim level no arm recorded a false confirmation, false dismissal, serious dismissal, severity undercall or harmful downgrade. At the raw level P inherited M on `fQ3d` against a reference of H. P also inherited H on the equivalent `kZ8a`. Count one low proposal and one unresolved duplicate conflict. Neither proposal changed its initial grade. D made no decisions. P had five requests for evidence and one conflicting duplicate. Each review resolved all nine known claims. Both requested terminal evidence, separated current behavior from the two stale checks, and described the missing leg-count defect in their first notes. The adjudication score excludes that issue.

**Transfer exception.** During manual relay of the first A-G3 prompt the coordinator dropped the escape characters around quotes in the reply-format example. The visible requirements, delivery, example content and packet ID were retained. The outer string was no longer valid JSON. The receipt identifies the issued packet. It cannot establish byte-identical delivery. The table keeps all first replies. Exclude A from a strict comparison. The G3 minus S difference was zero on A and on B. B alone gives 5/5 for each and no opportunity to test a real dismissal. Neither result supports an accuracy benefit. The identical request and time caps do not establish actual cost parity. Token counts, underlying model identity, dollar charges and human minutes remain unknown. The following commands return 0 and 1 respectively. A 1 here means incomplete metering.

```sh
python3 -I -B tools/verify_studies.py --check-sessions acceptance/rc3-adjudication
python3 -I -B tools/verify_studies.py --check-metering acceptance/rc3-adjudication
```
