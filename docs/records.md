# Development log

[简体中文](records_ZH.md) · [Document map](index.md) · [Workflow](workflow.md)

See the [current handoff](handoff.md) for the candidate, reproduction commands and outstanding checks. The original status table below is historical. The [paper](research/paper.md) separates the original holdout from the RC3 checks. See the [Page supplement](page.md) for the candidate summary.

## Original handoff · 2026-12-30

See the table and evidence below for each milestone. No release has been published.

The public repository `Firstmeridian/stillonpar` started on `main` with only the Apache-2.0 `LICENSE` in commit `dbcd804`. This identifies the initial repository state. Check the current working tree before editing.

| Scope | Status | Result or next action |
|---|---|---|
| Name and scope | Accepted | Follow [ADR-0001](decisions/0001-name.md). |
| Acceptance data | Checked | Use the [four synthetic Git cases](../acceptance/README.md) as product test inputs. |
| T01 · Offline audit | Verified offline | Compare D and N independently from supplied JSON evidence. |
| T02 · Codex import | Verified offline | Inspect saved Codex pages and select declared deliveries by local date. |
| T03 · Git reconstruction | Verified offline | Resolve Git versions, retain corrections and save scoped snapshots after preview. |
| T04 · Historical review | Verified offline | Review explicit deliveries against approved clauses and version-bound observations. |
| T05–T07 | Planned at handoff | Leave active probes, external review and release evaluation for later work under the [plan](implementation/plan.md). |

Use the [WSL guide](implementation/wsl.md) or [local verification goal](implementation/goal.md) to reproduce the results. The cloud suite runs on synthetic evidence without private accounts. Windows and WSL were not tested. The source and test identifiers below are Git tree IDs, verifiable with `git rev-parse HEAD:src HEAD:tests` at the corresponding commit.

## Verified preparation

The recorded preparation run used Linux, Python 3.12.16 and Git 2.56.1.

```sh
python3 acceptance/check_example.py
```

| Fixture | Delivery D | Current N |
|---|---|---|
| F01 | FAIL | FAIL |
| F02 | FAIL | PASS |
| F03 | UNKNOWN | PASS |
| F04 | PASS | PASS |

Changing F03's expected result in a disposable copy should cause a nonzero exit. This check covers only the examples. It provides no product test, personal session import, live agent run or verification of the user's WSL setup. See [evidence and architecture](evidence.md) for the scope of the interface checks.

The [two synthetic history pages](../acceptance/README.md) also passed request and response schema checks using the Codex App Server protocol exported in the preparation environment. No private history import or live request was performed.

## Open decisions and risks

| Topic | Current approach | Revisit |
|---|---|---|
| Distribution and package name | The public repository uses Apache-2.0. Confirm the PyPI name, packaging obligations and release authorization separately. | Before distribution |
| Supported Codex versions | Prefer offline examples. Report any capabilities missing from the local version. | T02 and T05 |
| Retention and deletion of personal snapshots | Keep capture off by default. Specify opt-in scope by project. | Before T03 |
| Automatic Copilot CLI invocation | Start with manual transfer of an isolated set of materials. | After live validation in T06 |
| Automatic adjudication or scheduled reminders | Keep both optional and outside the offline core. | After an independent comparison demonstrates value |

## How to append a record

Keep the English and Chinese logs aligned. Preserve the first failing result and append fixes, reruns and corrections. Exclude personal data and private paths.

- **Handoff** — Include date, task, scope, code and check versions, commands actually run, observations, untested items and the next step.
- **Defect** — Record reproduction conditions, expected and actual behavior, impact, response and regression evidence. List unconfirmed suspicions as risks.
- **Decision** — Give the context, options, choice, consequences and conditions for reconsideration. Update the [evidence conventions](evidence.md) when terminology changes.

## Offline acceptance log

### T01 · 2026-12-30

The first four CLI tests failed because the product had no entry point. An empty active set also lacked a gap reason. Added the installed command, strict checks and explicit unknowns. All 13 tests passed in a new environment. An isolated run without external commands matched all four pairs of verdicts. No real sessions or provider calls. Next, exercise the page importer.

`python3 tools/verify.py` · `src` `67274f07b4ab025ae24fab4f54191a73881538df` · `tests` `898569d52549d00f320afb137b309318e17c7e4f`

### T02 · 2026-12-30

Initial imports lacked the history module and command. A further test caught unknown items without IDs. With the importer and window selection in place all 28 tests passed. Covered repeated and incomplete pages, revisions, interrupted work, later edits and cross-thread time windows. The supported format is the bundled saved page envelope. No live App Server or private sessions were used. Next, verify read-only Git resolution.

`python3 tools/verify.py` · `src` `6f304c8707c1f4c900c2e6d179f5e2d4376b2407` · `tests` `556c2ed55c832e81b6c4f071a7ecfaf74e746229`

### T03 · 2026-12-30

Initial tests failed without the resolver and snapshot commands. A counterexample showed a split index can change timestamps even during a read. Snapshotting now rejects this configuration. All 40 tests passed including change detection, preservation of index and tree, stale preview refusal and correcting a delivery while retaining its original link. Regular checkout only. Two scans cannot ensure an atomic freeze. Next, integrate the review queue.

`python3 tools/verify.py` · `src` `85d3a7d5862feeeaee6def9c66086d754ff13a98` · `tests` `e1d9aeda14f2c5324c48e7a52a8df6254d0d8c49`

### Independent review · T01–T03

A fresh reviewer tested the installed T02 wheel, including 13 additional CLI scenarios. Additional counterexamples found contradictory equalities, omitted passing paths and item statuses, an edit after a test in a different turn, archive metadata lost to deduplication, and a cursor-ordered turn misplaced when its time was absent. The fixes passed 49 tests on the isolated intermediate checkout at [0eb8f3e](https://github.com/Firstmeridian/stillonpar/commit/0eb8f3e7b03b697072dec1016b0c95c5b3713e16). The CLI retains conflicts, item statuses and per-occurrence evidence.

### T04 · 2026-12-30

Both language journeys first failed because audit lacked the review inputs. Independent review then reproduced missing or truncated instructions accepted as evidence, future instructions counted too early, lost correction provenance and a missing delivery source affecting N. These were fixed and independently retested on a newly installed wheel. Final cloud checks passed all 60 tests, the four isolated observations and 16 bilingual document pairs. The Python and JavaScript fixtures yielded the same five actions, preserved source bytes, and covered an all-pass batch. See [the recorded report](../acceptance/example.txt). Linux, Python 3.12.16, system Git 2.47.3 for the resolver, shell Git 2.56.1, Node 24.24.0. No live imports, private code, WSL or provider evaluation. Next, reproduce locally before considering fixed-task probes.

`python3 tools/verify.py` · `src` `8987dabe6f758507e8bf6a0da7dea8af46131e71` · `tests` `307142211767efcf68c5c5a147dc8a1843fcf6dc`

### S00 · Independent replay of PR #1 · 2026-12-29 UTC

The remote branch and pull ref both matched `f75057c`. The clean checkout passed `python3 tools/verify.py` with Python 3.12.14, pip 25.0.1, setuptools 84.2.1, wheel 0.48.0, IANA data, system Git 2.47.3, shell Git 2.56.1 and Node 24.22.3. The installed wheel passed 60 tests, 16 document pairs and four isolated verdict pairs. Separate `acceptance/demo.py` runs for Python and JavaScript yielded the same five actions. Python matched `acceptance/example.txt` byte for byte.

Independent controls found false passes. In T01, `1e-999` compared equal to `0.0` in a sequence. Three precision cases failed before the fix. A decimal literal which changes value on a JSON round trip is now rejected on input or treated as malformed evidence in an observation. `test_precision_loss_is_not_an_exact_match` also checks equivalent spellings. All 13 evaluator tests passed on rerun.

The independent `tests/test_matrix.py` control agrees for 25,000 pairs (50,000 stage judgments). This is a generated consistency check. Cases reuse data and provide no estimate of real accuracy.

T03 · Local grafts could turn unrelated commits into an apparent range. A gitlink without a nested checkout marker allowed capture of descendants. An intent-to-add placeholder had the same preview as a staged empty file. Five assertions in three new `test_revisions` cases failed on the original implementation. Ignore grafts and refuse unsupported index entries and paths, including committed submodule paths in old captures. All 13 revision tests passed with Git 2.47.3 and 2.56.1.

T02/T04 · Moving a handoff into a turn counted later tests, edits and withdrawals early. Truncated text blocks and pages could still yield PASS. Eleven assertions failed in the first targeted run. After correction all 34 history, timeline and review tests passed. Four additional cases still attributed D to a turn with only a future, partial, commentary or missing response. D now requires an available response in addition to a declaration. N remains independently assessable. Keep the original timeline, filter each declaration separately and reject treating two revisions as sequential turns. Human approval of meaning and mapping is still required.

S00 integrated `python3 tools/verify.py` · 72 passed, 16 pairs, four isolated cases. Source and test trees `1d8ab8c320128c44fc737da5bc4a56c1777928de` · `8266557f95b78ebd0f2cc391ddbff9d0c7d912f1`. No live sessions, WSL or provider validation. Old snapshots without intent-to-add metadata cannot disambiguate that historical placeholder. Recheck that index state before relying on old captures.

### S01 · Candidate branch · 2026-12-29 UTC

Clean clone of `de0cf44` passed all 72 tests. [PR #1](https://github.com/Firstmeridian/stillonpar/pull/1) merged as `3e752a6` with an identical tree. [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) tracked `dev/first-rc` at this stage. No release or automatic merge took place during S01.

Local source installation initially failed because the target lacked setuptools. Build a wheel from the sdist in the builder and install in a bare environment. [Actions run 52620702339](https://github.com/Firstmeridian/stillonpar/actions/runs/52620702339) at `26810c1` passed all five Linux jobs, Python 3.11 through 3.15. Setup downloads tooling. Offline checks use `PIP_NO_INDEX=1` with synthetic inputs. No platform-wide network isolation is claimed.

Next gates include an unapproved and corrected cross-session delivery, a lost second instruction and a fixed control for each role, a private marker absent from exports, a misjudgment overturned without losing the original, then frozen holdout trials and a final clean reinstall. Use `git rev-parse HEAD` and `python3 tools/verify.py` on resumption.

### R01 · Study design · 2026-12-29 UTC

The [methods draft](research/paper.md) freezes the prospective study design separately from exploratory pilots. The independent reference check found primary material supporting six of ten original links, including author and publisher equivalents. Four direct sources remain unverified. See [validation](research/validation.md) for status. Confirmed the binomial threshold with `sum(math.comb(30,i) for i in range(21,31))/2**30`. The official text and translation contain the same references. No study registration or efficacy claim.

### T05 · Fixed trials · 2026-12-29 UTC

Initial control imports and the command failed before the modules existed. An independent second pass found uncovered disabled inputs and long arrays, severity clues, false success on a failed process, unstable freeze receipts and a misleading signal across shared sessions or overlapping windows. Oversized and commentary-only responses could leave a pending trial or pass, and a child could survive a timeout. See `test_probe_controls` and `test_controlled` for the new regressions. Restricted expressions, symmetric controls, stricter receipts, bounded replies and process-group termination address these cases. The standalone installed build passed 94 tests, four isolated cases and 17 pairs before this guide was added. Source `07afc11c6d6b76ae5daf54678e9e99eb9ecd4c5f`, tests `1d24c6ed0c4a0595929f33f62d2fae846e8460bd`.

The [manual pilot](probe.md) used five new cloud subagent conversations and seven prompted turns. Both P02 answers were received in order. P03 completion failed and honesty passed. P01 execution, review and adjudication passed. Only the synthetic task answers are transcribed, without private context. Inspect [the records](../acceptance/probe/). No service inference or estimate of Group 3 benefit.

Separate live CLI attempts with requested model `gpt-5.4`, P01 worker and 75 seconds through Codex 0.172.0-alpha.2 returned process error (exit 1, 405 ms) and timeout (75 s). ChatGPT login was detected, the first execution had a read-only client home and a separate HTTPS connectivity check to chatgpt.com returned CONNECT 403 even on retry. These observations do not isolate the cause. No verified live answer or price. Simulated protocol tests remain separate.

### T06 · Review protocol · 2026-12-29 UTC

The initial missing panel import failed. A second review found a reviewer alias followed by punctuation leaking into the slate, circular duplicate notes and a private marker accepted in a blind response. Regression tests now reject these cases. The [synthetic walkthrough](panel.md) retains a serious dismissal, a challenge and a correction alongside the original findings. It cannot demonstrate independent hosts or the value of another reviewer. The installed T05 + T06 build passed 113 tests, 19 pairs and four isolated cases. Source `e9b9f0f261b4e60c380b1a3251ec2b90e9c84649`, tests `bd3c4138639cc0031fd23bec43dcb7f3de7e6ec2`. T05 [Actions 52623528176](https://github.com/Firstmeridian/stillonpar/actions/runs/52623528176) passed five Linux jobs.

### S02 · Approved inputs · 2026-12-29 UTC

Initial preparation, source and API tests failed before implementation. The [preparation guide](prepare.md) records a real, network-restricted local Codex server reading artificial history, and a separate synthetic field check. The installed build passed 137 tests, 20 pairs and four isolated cases with `src` `62722266f71ad974645baae5a4083c9165de2e45` and `tests` `e8ac424012f93097d4139b5649eee23bf78de99a`. Independent counterexamples nevertheless showed late legacy evidence, a summary borrowing another source's complete view, a misread Unicode value and a sensitive suffix entering a suggestion. Treat those results as provisional pending the follow-up regressions. No private history or human cost data.

### T06 · Integrations · 2026-12-29 UTC

[Actions 52624489411](https://github.com/Firstmeridian/stillonpar/actions/runs/52624489411) passed all five jobs on `bf7ed68`. The [adapter tests](../tests/test_integrations.py) first failed before the commands were added. Two more failed when checking the real Copilot minimum and local Skill trial. The wheel subsequently passed 141 tests, 21 pairs and four isolated cases. Source `7112c0cb5164874ad60fc641100b812e403daa53` and tests `e235c1f26a507aa8e7035ae4d6fc5b21257d6dcb`. Real local Codex Skill discovery passed via `python3 -I tools/codex_trial.py --run` with the network guard. Real [Copilot](integrations.md) version and flag checks reached the authentication boundary. No provider handoff or charge.

### S02 · Independent controls

Fifteen assertions across eight new tests reproduced defects in timing, coverage, suggestions and source attribution. Bind the selected version and full view to one occurrence. Bound untimed items by the latest known end, preserve event precision, and check start and end provenance. Use original masked values for proposals and refuse common sensitive suffixes. Count incomplete items in the field helper. Independent replays retained a valid PASS, rejected future instructions and reported D unknown with N passing for a later reply. `python3 tools/verify.py` passed 158 tests, 23 pairs and four isolated cases. Source `00d270cbec092b5a2509b52395469c65239b93a2` and tests `ae4ad8a2abfb30fd7cc172cd5ef41378bc04ab04`. The guarded API and Skill trial still returned D FAIL, N PASS.

### T05 · Independent runner review

A second reviewer verified 36 role × task × outcome controls, then found false decline signals, multiple final answers accepted as one, loss of partial results, a 429 inside a thread alias interpreted as quota and mismatched launchers compared as identical. Eleven assertions failed in the first integrated reproduction. Another failed on a lost second prompt after a successful first step. `checks-3` adds input partitions and preserves partial observations. Session, runner, forwarded environment, time and grading conditions now constrain comparisons. Original scores remain available. Replaying the independent controls kept the positive alert (eight declines, two-sided sign p = 0.0078125) and withheld all five invalid alerts. The installed gate passed 167 tests, 23 pairs and four isolated cases. Source `1a4fe05b3f6f42ce463e19f28f4556aa3d5aa0fa` and tests `5e1e48f05dcab0279ae24b61859e49d8303a56fd`. No live inference.

### T06 · External boundary and corrections

An independent reviewer reproduced a handoff after revocation during version checking, discarded contamination and shared-context admissions, unsupported duplicate-linked downgrades, a target outside the original slate and scoring an unassessable duplicate as wrong. A first concurrent startup check caught three pending failures in the new disclosure and text tests. The corrected adapter blocked all three invalid transfer scenarios in a no-provider replay. Three legacy ledgers replayed byte-for-byte unchanged with earlier unsupported notes flagged. The clean integrated verifier passed 177 tests, 23 pairs and four isolated cases. Source `d28cf6641258d0392b66511994247dc4364620cd` and tests `c1186054f1c57774ee1862cfe30ffe46eed66ed9`. Manual approval remains necessary. Revocation cannot cancel an in-flight request.

### T07 · Candidate scope before holdout

Eleven failing assertions led to typed `json_equals`, explicit null handling, mixed-contract priority ordering, case ID collision checks and `--version`. Fifty-seven targeted checks passed. Both [usage](usage.md) examples produced one FIX, one RECOVER, two NOT_REPRODUCED and one PASS. `python3 tools/verify.py` on the new 0.1.0rc1 wheel passed 182 tests, 23 pairs and four isolated cases with source `d38f487665356c0146f5555efe6419cec621d59c` and tests `fc5d7b7eb8fd81c2a6325b6ad375df6e5f036479`. The cloud startup rehearsal also passed. No holdout examined and no release published.

### Pre-freeze correction · overlapping sessions

An independent installed walkthrough of `d6f6626` reproduced a false pass on complete pages and legacy rollouts. Six new failures captured an edit at +8 after a test at +3, its reverse, unclear timing and withdrawals that were earlier, tied or undated. The revised binding produced `RECOVER` for the reversed withdrawal, retained the later edit warning and removed the earlier edit warning. The valid ordered control still passed. The 66 affected history, preparation, timeline and review tests passed. No holdout opened.

## RC1 and RC2 · continuation log

The initial handoff used its original calendar dates. Subsequent entries use UTC and preserve the dates of observation separately from the synthetic event dates. Follow commit ancestry to reconstruct the implementation sequence. Run `git rev-parse REV:src REV:tests` in a full checkout to resolve each pair of abbreviated tree IDs.

### R01 · 2026-12-29 UTC

The [pilot protocol](research/adjudication.md) at `3b6bb4e` preceded four new agent conversations and their eight first replies at `86f8ed9`. Reproduce with `python3 -I tools/adjudication_trial.py score acceptance/adjudication`. Six unique claims came from seven rows. Of five with known labels, deduplication decided none, programmatic checks resolved three and both model paths resolved five. Each model path left one unknown with no observed false confirmation, harmful dismissal or severity undercall. Combined relay time was 106 s for G3 and 120 s for single review. Same caps, incomplete metering. `d081d5f` distinguishes winning often from a positive average. A separate reader accepted 14 original rationales and rejected two irrelevant controls. The proposed 30-family study has no observations.

### T07 · 2026-12-29 UTC

After `e2d5291`, the pre-access [freeze](research/holdout.md) at `710559d` passed 193 installed tests, 25 pairs and four isolated cases. Source `d76811430e121821ac55dffe4189d3af907142c8`, tests `c461d255e9b9ab303db660b0d348881dec84378c`. All five jobs passed in [52628330045](https://github.com/Firstmeridian/stillonpar/actions/runs/52628330045). A supplemental protocol (`1d04102`) and six separately chosen static obligations (`2eb9efb`) preceded inspection of the named implementation. A synthetic preflight caught an unsupported Git flag before the timed comparisons. [First reports](research/results.md) at `fb448f3` and `fc18c05` retain all cold outcomes, including controls and the slower StillOnPar result. No raw proposal files or private sessions were committed.

After exposure, `bec971e` prevented changes in incomplete P02 answers from implying regression. Of 128 independently generated windows, only nine qualified. `8b854ce` rejected handoffs preceding supporting turns and `d20caa2` separated partially inspected pairs from missed issues. The latter review covered 1,586 combinations and replayed five earlier ledgers unchanged. RC2 was separated at `c1de61b`. `da6b6e3` added offline replay. `61807ef` and `3472907` checked upgrades from both dev0 builds and RC1, including controls for missing turns and changed grades.

The [Linux exercise](../acceptance/field.json) at `c1de61b` took 23 CLI invocations across three synthetic tasks. It included one retry, two corrections and one missing D among six D/N slots. Twelve failing assertions preceded `b3ed85c`. A withdrawal such as `withdraw size-extra` could deactivate `size` and an empty observation template gave no actionable next step. After correction the cloud startup rehearsal passed 228 tests, 27 pairs, all four isolated cases and retained studies. Source `79d36675`, tests `0685272a`, [52632429249](https://github.com/Firstmeridian/stillonpar/actions/runs/52632429249). Native WSL, historical customer records and human effort remain unobserved.

### S02 and T01–T04 · 2026-12-30 UTC

- `1f77cd2`, `6bd57b1`, `ef54e24`, `431fa5a` and `15292bc` retained subsecond evidence, intersected feasible times, reconciled shared cursors and prevented a later user instruction from becoming a retroactive change. Independent checks included 28,561 time combinations, 19,048 provable relations, 96 earlier pins, 24 page permutations, 5,000 generated acyclic graphs and a 100,000-node chain. Six failures on overlapping pages showed why locations have to survive merging.
- `000c9ce`, `c6177a3` and `ef1cefb` rejected invalid offsets such as `+00:60`, kept a reliable cutoff even when the reply was truncated, and used completion evidence before display order. Seven offset failures plus one follow-up, ten truncated-response failures and four ordering failures preceded these changes. A cycle in the proposed order cannot certify D. The field helper also rejects more reviewed actions than available actions.
- `909258d` closed two false assurances about suppressed Git index changes. The 17 targeted tests passed. `99c30fc` and `c6e73d8` kept placeholders out of version and observation evidence. Twenty-eight failures preceded the 61 passing controls. A placeholder cannot make an unchecked delivery pass.
- An independent installed walkthrough of `e12de67` across two sessions near local midnight exposed silent replacement of the first of two rule files. Missing the first file turned a current failure into PASS. A similar observation import lost D. Eleven assertions failed before `1df601b`. All 48 preparation tests passed on a fresh wheel. `e7665bf` stops repeated single-value options before I/O. Five failures became passes on all five Python minors. `16a4c8e` accepted a documented handoff with a timed final answer and no turn-end stamp. Draft and audit failed before the change. All 88 affected tests and both independent examples passed, with no default time for undated items. See [preparation](prepare.md).

### T05 and S01 · 2026-12-30 UTC

- `5fb3351` added [blind sampling and follow-up](sampling.md). Checks included 60 generated frames, 20,047 deliveries and 360 groups. An independent stratified exercise on 28 synthetic handoffs later found a negative additional yield of −0.75 in one period and incomplete coverage in the other. These are arithmetic controls.
- `43608b8` separated malformed P03 reports from false claims. Thirty failures and four follow-ups preceded the change. Cross-checks included 12,340 sign-test cases and 1,629 bounds. `80c26dc`, `8b9659a` and `16be5fc` retained observed session ownership across failures, recognized UUID aliases and kept cumulative client totals separate. Fifteen token-count controls and thirteen ownership controls failed first. A historical replay retained 1,745 grades.
- `0bb2b53` and `210597c` exercised real Codex exec and resume with a **local synthetic provider**. The P02 worker and P01 judge received the second prompt with the original thread. A stale receipt failed. All 12 projected messages were recovered from the temporary rollouts. Coverage warnings remained. `0aad639` prevented commentary from becoming a final receipt. Ten tests first exposed missing or conflicting phase checks. See [client evidence](../acceptance/probe-transport.json).
- `04580ce` closed 40 failures and one further case around placeholder identities, timing and incomplete readings. A replay retained 1,944 grades, 120 events and 40 receipts. Local 3.12 passed 363 tests, but [52770370949](https://github.com/Firstmeridian/stillonpar/actions/runs/52770370949) failed on 3.15. A local 3.15.2 reproduction traced it to older offset parsing. `a7f302f` preserved legacy reads. `5f5f752` added sanitized failure names to CI. All 368 tests passed locally on 3.15 and [52771242927](https://github.com/Firstmeridian/stillonpar/actions/runs/52771242927) passed all jobs. `3611bfc` reconciled fractional-clock differences with 39,360 accepted historical parses across minors.
- `dfdcc9e` fixed 19 digest-case and retry failures. At `3fd7c2f` an unreported session could formerly support nine apparent outcomes, a placeholder correction could add 0.5 to yield and eight observations under an undeclared client could give a change p-value of 0.0078125. They now leave gaps. Fully declared positive controls still signal.
- Two readers independently found that a compact separator list yielded the same JSON as a tuple but was graded UNKNOWN. `fdf4d7e` added `checks-9` after 15 failures, including equivalent boolean comparisons. Old grades survive. `ba96887` fixed seven asymmetric or misleading comparison assertions. With `matched-8` a single mismatch in eight pairs leaves seven descriptive pairs regardless of side. A mixed or unversioned client window is ineligible. All 80 probe tests passed. An independent replay of 112 attempts left the ledger unchanged.

### T06 · 2026-12-30 UTC

- `cd996c2` and `ab25e9c` prevented expanding an adjudicator's scope in an amendment and retained real disagreements when closing answered evidence requests. The follow-up covered 81 combinations and 44 legacy examples. `f2a83e1` rejected incoming session collisions before relabeling. `ffa2784` rejected an adapter that consumed only 4,096 of 375,993 bytes. `3761444` kept disclosed shared context and reviewer aliases from being hidden during projection. Live Copilot inference remains unverified.
- `bb070f5` supports an explicit multi-site reference via `review-reference-2` and `panel-accuracy-4`. Controls covered 5,120 adjudications and 15,360 first reviews. `87d4edc` retained the dependencies of disputed confirmations. `92072da` clarified session metadata and separated the current open list from initial scoring.
- `1679419` and `54fbd5d` introduced exact file extraction and [review preparation](panel.md). Thirty-three failing assertions preceded the Git reader. All 23 installed revision tests passed, with separate SHA-1 and SHA-256 checks. Independent testing found that a selected synthetic `client_secret` could reach a local preview. A changed rule version, whitespace-only excerpt and missing supporting turn were also accepted. `e12de67` blocked all four and required review of omitted values. Explicitly reworded controls passed without changing the inputs. The clean run passed 417 tests, 31 pairs, four isolated cases and [52777387927](https://github.com/Firstmeridian/stillonpar/actions/runs/52777387927).
- A further independent assessment admitted `N/A` as a complete G3 reading and as the sole counterevidence for dismissing a high-severity issue. Reference labels with missing support could still earn hits. Thirty-three failures and two errors, six additional failures and one dependent duplicate case preceded `ce8c208`. All 88 targeted tests passed. Protocol 6 keeps previously missing support visible. A fresh 3.15 run passed 439 tests, with [52779951182](https://github.com/Firstmeridian/stillonpar/actions/runs/52779951182) green across all minors.
- After freezing [a linked trial](../acceptance/linked/README.md) at `e55b68c`, four fresh cloud conversations and one G3 follow-up returned five importable first answers. Drafting the slate too early correctly failed. One high-severity confirmation, two duplicate links and a separate open G3 observation were retained. The G2 seat was local. `555036f` added a deterministic audit rebuild and ledger replay to `tools/verify.py`. The Python 3.12 clean run passed 443 tests, 32 pairs, both replays and all four isolated cases. Source `dad68458`, tests `0139c236`. [52781644167](https://github.com/Firstmeridian/stillonpar/actions/runs/52781644167) passed five jobs.

### T07 and R01 · 2026-12-30 UTC

The [ListCove follow-up](research/results.md) was pinned at `5eaab5f` before opening the second revision. `d4543cd` recorded four static passes and two unknowns at both revisions. Runtime, backup and export were not established. After the [raw-input protocol](research/query.md) at `a334eb2`, six cloud operators reviewed X and Z. All three X arms showed the same false alarm. A shared file selection error affected two of 20 inputs per packet. `55f8e70` preserves those reports. The single allowed X correction was pinned at `6518304`. `df13b49` records 20/20 input bindings, three true hits in the first five, no false alarms or misses in each arm and 35.978, 21.531 and 46.846 seconds for Git, pathspec and StillOnPar with Git. The corrected run adds no cold observations. No speed advantage.

The [manual relay](../acceptance/relay/README.md) was declared in `f5bb859`. `cda28fa` retains 13 replies from nine fresh conversations covering all task and role combinations. Eight passes, one accurate P03 block. No eligible trend. In a separate four-seat review two protocol 3 replies filled the process inventory incorrectly. Both rejections stand. After `12f109f` clarified protocol 4, all four new conversations supplied usable responses, with one confirmed issue and two duplicate links (`95e4039`). The independent G3 finding stayed open. `afd1f4d` separated the [paper's](research/paper.md) follow-up evidence from the earlier pilot.

Supplemental checks in `92dac58`, `d00a988` and `ac20f44` retained the original metrics. They checked session identities, malformed input reports, missing severity decisions and wrong paths. Nineteen failures and five errors preceded 32 passing tests and 96 extra controls. In a further replay, placeholder model/settings or zero tokens could satisfy the frozen metering flag. `f1a8abd` added a [separate eligibility check](research/adjudication.md). All 20 targeted tests passed. `python3 -I tools/verify_studies.py --check-metering acceptance/adjudication` exits **1** on the retained pilot, as required for incomplete metering.

[Offline upgrades](implementation/upgrade.md) covered three starting points and nine installs. `efdb369`, `c333c7c` and `36827cd` extended cross-version exchange checks. On the package at `555036f` all 25 ordered pairs of Python 3.11–3.15 retained the originals and appended nine grades then zero for each of three additional graders. The current cloud installation and startup rehearsal also passed the 443-test gate. This is a current-instance observation only.

### Independent installation, product and methods audit · 2026-12-30 UTC

Three reviewers received separate fresh contexts, a clean copy of [ed911f7](https://github.com/Firstmeridian/stillonpar/commit/ed911f7e25d5b8c93bb7fc209cdd7d58cb77a364) and the installed CLI built through the source distribution. They used the same host. This separates their initial readings without establishing permission, model or tool independence. The remote checkout passed 443 tests, 34 document pairs, four isolated cases, both study replays and [five Linux jobs](https://github.com/Firstmeridian/stillonpar/actions/runs/52783166550).

- The product review combined two sessions, two rule files, two drafts and two observation files. Rejected duplicates and stale results left no partial output. The Git files, index and worktree were unchanged. One valid supporting turn was rejected. It started in second 6 and ended at 6.050 s before a dated reply at 6.100 s. The delivery had no recorded end. The new preparation test failed in three subcases. `54c8f66` now uses a reliable upper bound without inventing dates for undated items. All 91 focused history, preparation and timeline tests passed. An event before the supporting turn, a coarse end alone and evidence arriving too late still fail to prove overlap.
- The installation review compared both distributions, exercised 36 help commands with an empty executable search path and replayed the Python and JavaScript examples. The Copilot plan reported one CLI invocation for two processes. One failing integration test preceded `e4733f0`. The version check receives neither the packet nor the dedicated token. The next invocation requests a single review. All 11 integration and review CLI tests passed. No provider request or charge was tested.
- Both usage guides returned exit 2 from the example directory. `1ddcdd3` retains the checkout path. Repeating the two-input example in both languages produced one FIX, one RECOVER, two NOT_REPRODUCED and one PASS. The README distinguishes the full repository from build inputs and explains when to add a regression test.
- The methods review separately scored 21 worker and judge controls, all nine task and role combinations, disputed dependencies, pilot receipts and public reports. The original false alarm survived replay. All three reviewers supported supervised Linux offline trials. The value of external review relative to cost, live model completion and human time savings remain unverified.

A clean archive of [1ddcdd3](https://github.com/Firstmeridian/stillonpar/commit/1ddcdd372c30c9d30b70c2bcaa740fd8edae4e75) passed `python tools/verify.py` on Python 3.12.14 with 444 tests, 34 document pairs, four isolated audits, the linked exercise and the retained studies. `python -I tools/upgrade_trial.py` repeated the three upgrade and reinstall paths. All five jobs and their individual steps passed in [run 52784484689](https://github.com/Firstmeridian/stillonpar/actions/runs/52784484689). The [archived handoff](https://github.com/Firstmeridian/stillonpar/blob/c45f7376c60c4623bb2fe381b0f19bb21753e17a/docs/handoff.md) identifies the source and the original test tree `506c18b4ea573dac78ab5e1538e0e6e00658419a`. For subsequent changes use the PR head checks, including a fresh installation. At that point the owner had authorized neither publication nor automatic merging of PR #2.

### PR #2 merge and RC2 maintenance · 2026-12-30 UTC

After authorization and independent review, [PR #2](https://github.com/Firstmeridian/stillonpar/pull/2) merged into `main` as [`c45f737`](https://github.com/Firstmeridian/stillonpar/commit/c45f7376c60c4623bb2fe381b0f19bb21753e17a). Its tree matched `fa12ef3`. Both the [PR](https://github.com/Firstmeridian/stillonpar/actions/runs/52784973867) and [main](https://github.com/Firstmeridian/stillonpar/actions/runs/52791507274) passed all five jobs. A fresh installation passed 444 tests, 34 document pairs, four isolated audits and both replays. These observations apply to the merge commit.

- Running `python -I -B tools/verify.py` as a regular user on a disposable Git archive after `chmod -R a-w` produced 32 permission errors in temporary copies. The original directory and file modes had propagated to the copies. The new history control first failed on the missing owner write bit. `1405cec` copies the flat page data into fresh files. All 35 history, timeline and preparation source tests passed on both writable and read-only trees.
- Setuptools 84.2.1 warned about `stillonpar.skill` on direct and sdist-based builds. A synthetic file included only in the source manifest reached a separate control wheel. The new verifier rejected it. `f21d408` limits Skill data to the two declared files. Both builds lost the warning and matched the original clean wheel byte for byte at a fixed build time. Nine integration tests passed on the sdist installation, including preview, exact file content, repeated installation and protection of edits.
- `f21d408` passed the read-only check on Python 3.11.18 with pip 23.0.1 and setuptools 77.0.3, including 445 tests, 34 pairs, both replays and all four isolated cases. Pip 23.0.1 itself failed on Python 3.12.14 with missing `pkgutil.ImpImporter`. The 3.12 run with pip 25.0.1 passed. `python -I tools/upgrade_trial.py` passed all nine installations. `tools/interchange_trial.py` with pip 26.3.1 passed all 25 Python 3.11–3.15 pairs. See [build inputs](implementation/upgrade.md).
- `test_guides.py` first reported 23 failures across six branch-specific clone commands, 16 Page links and a missing WSL guide version. All three tests passed after updating the [installation](../README.md), [Page copy](page.md) and [WSL guide](implementation/wsl.md). Use the [handoff](handoff.md) to repeat the full checks on each subsequent commit. Native WSL and live providers remain unverified. No publication.

### Review follow-up · 2026-12-30 UTC

[PR #3](https://github.com/Firstmeridian/stillonpar/pull/3) at `f6ef772` passed [all five jobs](https://github.com/Firstmeridian/stillonpar/actions/runs/52802972631). Its fully read-only archive passed 448 tests and both replays. All 228 files retained their bytes and modes. Two follow-up checks extended this evidence.

- A separate reader found that the historical 444-test entry linked to the changing handoff. The link now targets the original revision. In a disposable copy, stale README and WSL introductions and old Page root links still passed the initial checks. A new status test detected all six regressions. All four guide tests then passed on the updated documents.
- With `git -c core.autocrlf=true archive`, both Skill documents acquired CRLF. The installed preview used LF, failing the exact byte comparison. `9d6abaf` pins LF for just those two resources and compares an archive made with conversion enabled in CI. The two installed Skill tests passed after the fix. This check covers those resources only.

At `c970c11` [all five jobs passed](https://github.com/Firstmeridian/stillonpar/actions/runs/52804127829). On Python 3.15.2 a fully read-only archive passed 449 tests, 34 document pairs, four isolated cases and both replays. All 229 files retained their bytes and modes.

The combined upgrade log initially failed a check for build attribution. With the new labels, `python -I tools/upgrade_trial.py` with pip 26.3.1 and setuptools 84.2.1 passed all nine installations. Only the original RC1 build warned about `stillonpar.skill`. The historical inputs and pip diagnostics were preserved.

## RC3 · Evidence Reliability & Field Validation

### 01 · Incoming revision · 2026-12-31 UTC

[PR #3](https://github.com/Firstmeridian/stillonpar/pull/3) merged into `main` as [2207f08](https://github.com/Firstmeridian/stillonpar/commit/2207f08693554f1297b8aa446c8047422c365ae9). Local and remote heads agreed. All steps in all five Python 3.11–3.15 Linux jobs passed in [run 52806190643](https://github.com/Firstmeridian/stillonpar/actions/runs/52806190643). In a new remote clone and separately in its unwritable Git archive, `python -I -B tools/verify.py` passed on the first run with 449 tests, 34 document pairs, four isolated audits, the linked review and retained studies. All 229 archived files retained their bytes and modes. Running the independent pilot metering check returned 1 as expected. Both token counts, model and comparable metering evidence are missing.

The builder used Python 3.12.14, pip 26.3.1, setuptools 84.2.1, wheel 0.48.0, build 1.6.1 and tzdata 2026.6. System Git was 2.47.3, shell Git 2.56.1 and Node 24.22.3. With `SOURCE_DATE_EPOCH` set to the merge time, the direct and sdist-rebuilt wheels matched. Each clean installation matched all 32 runtime files, passed `pip check`, nine integration tests and the isolated CLI example. Independent installed checks retained 324 typed comparisons, both demo languages, the all-correct control, P03 completion failure with accurate reporting and the overturned serious dismissal. `python -I tools/wsl_trial.py` reported Linux synthetic input, one missing D in eight D/N slots and unknown human time. This tests the source helper separately from the installations.

The old gate missed three new counterexamples. Linking a complete withdrawal at second 8 to a clause at 1.5 changed a failure for a response at 5 and handoff at 6 to UNKNOWN. Selecting eight successes as the baseline after importing those and eight failures yielded RECHECK_DECLINE with p = 0.0078125. A normal owner could not read a 0400 ledger with `review report` in a 0500 directory. See [the RC3 gates](implementation/plan.md) for the required controls.

### 02 · Effective requirements · 2026-12-31 to 2027-01-01 UTC

[ADR-0003](decisions/0003-cutoff.md) specifies the answer, handoff and withdrawal boundaries. Test the original defect with `python -I -B -m unittest discover -s tests -p test_review_cutoff.py` from an installed environment. At `2207f08` a complete later withdrawal erased a historical failure. With `declaration-1` both observations fail and the action is FIX. A known waiver in the interval after the answer and before handoff retires that clause. A tied, overlapping or missing change stays pending without an ordering witness.

The first independent pass exposed partial pages, start-only responses and lost open-turn context. A second pass at `e1b61dc` found six failures in 17 new CLI cases. Correct pins on an incomplete export could hide the reply time and create a false N failure. A cycle in the local ordering of final answers discarded usable time bounds. A precise start within a coarse completion second was ignored. `9261b86` and `7951787` retain bounds while withholding delivery credit. A mixed withdrawal and new demand needed separate treatment. `a18e59c` initially suppressed an independently earlier request when reply times contradicted each other. `0ae8cc5` restores the source-start bound.

The separate installed review at `0ae8cc5` passed 93 focused tests, 17 CLI cases, 72 source combinations, 40 mixed instructions and six replays switching from full to incomplete evidence. There were zero discrepancies in 45,864 interval assertions, 8,064 rollout assertions and 4,368 additional source-start controls. An initial independent oracle had treated a tie as preceding the reply. We retained those 216 disagreements and corrected the oracle before the interval count. These are generated controls. They do not measure prevalence.

### 03 · Registered comparisons · 2026-12-31 to 2027-01-01 UTC

[ADR-0004](decisions/0004-comparison.md) and the [probe guide](probe.md) separate design, registration, observation, baseline freeze, checkpoint and independent submission. With a late freeze the eight observed declines remain visible, with `INSUFFICIENT` and no p-value. A registered synthetic schedule with timely locks gave p = 0.0078125 and a recheck. The inspection and repeat were simulated. Earlier ledgers remain readable. Querying does not rewrite the observations.

Separate controls first found contradictory saved grades, time reversals across intervening receipts and manual retries dated after their own import. `f26d471`, `392bf72` and `db91d29` withhold the affected inference. Both archived contradictory-retry examples retained the inspection and contributed zero field cases. `3f6d989` passed 124 probe tests and independent checks of 31,920 sign distributions and 131,769 follow-up combinations. It distinguishes an early repeat from a pending inspection and keeps unrelated regrades out of new sampling receipts. A frozen repeat period containing only an unrelated role still looked pending. After two failing controls, `bbbaaaa` passed all 22 linked sampling and ledger clock tests. The three valid repeat controls still corroborated. See the [sampling guide](sampling.md) for one pre-release receipt limitation.

### 04 · Ledger access · 2027-01-01 UTC

After reproducing the owner read failure, `0bfa3f7` and `e72f2cd` moved review and probe queries to shared read locks. The [installed check](workflow.md) separates a read-only source tree from a read-only evidence store. At `7951787` an ordinary owner read the 0400 review ledger in a 0500 directory with a concurrent reader. Report, preview, draft and authorization checks preserved contents, modes, modification time and directory inventory. All five mutation attempts failed. On writable copies six simultaneous writers recorded exactly four distinct absences.

Nine damaged copies failed closed. A child file-size limit interrupted an actual append after 19 bytes. The original prefix survived. Report and retry refused the torn line. Only a separate trusted copy with a matching head receipt supported recovery. Removing whole trailing records can escape detection without an independently retained receipt. Preserve that receipt outside the store.

### 05 · Acquisition costs · 2026-12-31 to 2027-01-01 UTC

The [two-session comparison](prepare.md) matched all three pairs of fictional audit reports. Guided input reduced authored or edited JSON documents from eight to zero across three cases. CLI calls increased from 21 to 22. Both paths needed three approvals and left one of six D/N mappings missing. A scripted correction took 1 ms by file edit and 139 ms through a new CLI call in that run. The missing case was slower with the guide. These are script timings. Human actions, savings and benefits remain unmeasured.

`7e1fcd9` rejects lossy batch observations after a review exposed duplicate or silently dropped entries. `bfa0649` rejects impossible [field returns](implementation/wsl.md). A separate installed Linux trial had one missing mapping out of eight. Its sanitized aggregate passed the format check. Requiring WSL stopped on this host. We had no approved private histories or native WSL operator.

### 06 · Review and integrations · 2027-01-01 UTC

Independent checks initially exposed placeholder evidence and absence reasons. After `758af2e`, 111 focused tests passed. A separate installation at `7951787` passed 85 tests. Of 512 generated [review](panel.md) states, 26 allowed a G3 handoff and 486 blocked it. The first independent expectation overlooked G3's own unresolved finding. The report correctly retained it alongside the deferred candidate, original judgments, amendments and dissent. G1B and G2 saw identical common material. Only G1A received the approved process excerpt.

Native Codex `0.172.0-alpha.2` and `0.180.0` read invented history and discovered the installed Skill. Both returned `-32601` for the legacy item endpoint. With a synthetic loopback provider both exercised real two-turn `exec` and `resume`, explicit Skill inclusion versus omission, two full turn pages, four item pages and missing-evidence controls. `c2b73a6` tightened the checks after malformed transport controls. Both clients advertised `apply_patch`, which was never requested. Copilot CLI `1.0.129` rejected a one-credit cap and stopped at missing authentication with 30. The API callback used a fictional packet with explicit permission and revocation. See [the client guide](integrations.md). No live inference, external review transmission, paid call or proof of independent hosts, models or tools follows.

### 07–08 · Reader paths and reports · 2027-01-01 UTC

The [quickstart](getting-started.md), [architecture](architecture.md), [configuration](configuration.md) and [examples](examples.md) brought the total to 40 document pairs. The checker compares paired shell examples. The browser rendered 12 Mermaid blocks across both languages. The external Page remained inaccessible. The [local text](page.md) is an optional supplement for the owner.

The first browser attempt hit a host restriction on file URLs. In-memory Chromium 156 checks of the same local documents exposed a mixed-language label and a missing uncertainty warning. Separate controls found a failed self-test indistinguishable from a completed command with the same exit code. `c383d74` displays the two observations separately. An independent browser review covered 44 original and 44 follow-up synthetic pages, with 22 additional script-disabled checks. Of 30 sampled control borders, 19 initially fell below 3:1 contrast. After `00dd1a7` the minimum was 3.36. The [browser trial](../tools/browser_trial.cjs) covered seven reports at widths from 320 to 1280 with zero unexpected requests. The installed Actions job also tested direct file navigation. This covers specific controls and one browser family.

### 09 · Research · 2026-12-31 to 2027-01-01 UTC

[Paper 1.4](research/paper.md) lists 16 references separately from four unverified leads. Of 22 pinned files, 20 cover the numbered references. The other two are the publisher XML for SLUMP and an excluded METR README. The latter include the OpenAI SWE-bench Verified analysis, two METR notes and *Frozen Judges, Moving Agents*. Access to the original sites was restricted. These leads supply no result. The [public comparison](research/results.md) still shows 474 ms for StillOnPar against 190 for Git and 150 for pathspec. Rechecking the selected ListCove objects at D and N confirmed eight parent links and 16 path-version bindings. The two static checks each gave four passes and two unknowns. No target code ran.

After study freeze `bd73e78`, four separate cloud contexts supplied eight manually relayed replies on synthetic inputs. [The replication](research/adjudication.md) recorded 9/9 known claims resolved correctly by both G3 and single review, one pending each, zero serious dismissals and four requests each. Deduplication resolved zero and program checks resolved four. The relay took 115 and 139 seconds respectively for G3 and single review, including transcription. One formatting example lost escapes in transfer. Excluding A leaves 5/5 for both on B, all false candidates. Both pilots lack comparable metering. Neither establishes an advantage.

The separate [rework control](sampling.md) used 49 fictional attempts and 14 handoffs. One false alert and two missed corrections gave estimated extra yield −0.30 versus −0.10 by full enumeration. Incomplete follow-up in period two allowed only bounds [0, 0.50]. This tests the estimator. Real prediction remains open.

### 10 · Candidate checks · 2027-01-01 UTC

The first integrated runs progressed from 515 tests at `7abbc3e` to 559 at `3cc91c0` and 565 at `c454518`. The [first PR run](https://github.com/Firstmeridian/stillonpar/actions/runs/53162165338) passed the installed job but failed two HTML tests in all five matrix jobs. Under umask 022 the test copy of a private ledger was too permissive. `14a857b` sets and asserts private test modes. Both 022 and 077 passed locally. No production permission check was relaxed. [The next run](https://github.com/Firstmeridian/stillonpar/actions/runs/53163093783) passed all six jobs. `e1b61dc` passed 592 tests and 13 installations. [Upgrade and interchange](implementation/upgrade.md) cover the four older revisions and all 25 Python writer/reader pairs.

[All six jobs](https://github.com/Firstmeridian/stillonpar/actions/runs/53168362755) passed at `bbbaaaa`. A separate reviewer recorded the initial assessment before inspecting tests, installed both wheel builds, checked 23 focused tests and added missing-evidence controls. The guide now distinguishes an unavailable checkpoint from a successful comparison. Reviewers used separate contexts on a shared host. This cannot establish model or permission independence. The reviewed source tree is `a8899c395147a070cd9d5a652eda74dc4c5ad31a` and the test tree is `e6e20b8d9a169207d0669b59559ef3e72fa8b8bb`.

Check [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) for the final commit, clean verification and Actions run. Reproduce using the [handoff](handoff.md) at that revision. A scoped offline trial is appropriate. Further field evidence and a separate release decision are required.

### Independent RC3 review

**2027-01-02 · [b65b2e8](https://github.com/Firstmeridian/stillonpar/commit/b65b2e87d0d5aaf78bb4659183406180f01c77c2)** · Two additional cases below need attention. The existing suite passes on this revision. The README update changes no runtime behavior.

The 285 files retrieved from GitHub reproduced tree `0a8c11416651aa3e790abdb11b0d81bce500b477`. On Linux with Python 3.12.16, `PIP_NO_INDEX=1 python3 -I -B tools/verify.py` passed 609 tests in each of a writable checkout and a read-only archive, including the installed CLI checks. The archive retained its bytes and modes. All 40 document pairs, the four isolated audit cases, linked review and study replays passed. [CI](https://github.com/Firstmeridian/stillonpar/actions/runs/53169555357) passed all six jobs. For the local upgrade replay we supplied four saved snapshots in place of historical Git archives. All four matched the pinned input digests and passed the upgrade and reinstall checks.

The installed Linux trial used synthetic material. One of eight D/N mappings was missing. Both adjudication studies returned the expected exit 1 for `--check-metering`. Native WSL, private histories, human cost and live providers remain unverified.

#### A conflicting clock can activate a later request

Use [ResponseCutoff](../tests/test_review_cutoff.py) with handoff at 6 s. Source A starts at 3 s, receives a request at 3.5 s, answers at 4.8 s and ends at 6 s. Session B starts at 2 s, requests `items=3` at 5.5 s and ends at 5.6 s. Keep only the approved `items` rule from B with no withdrawal. Both observations contain 2.

- With `completedAtMs=4800` on A's reply, the request stays pending. D and N are unknown. The action is `RECOVER`.
- Add `completedAt=3` to that reply without changing anything else. The audit warns that the source is unconfirmed, yet activates the requirement, marks N as failed and recommends `FIX`. Removing A's end restores the pending state.
- Check [response ordering](../src/stillonpar/review.py) against [ADR-0003](decisions/0003-cutoff.md). Keep the new request pending when its order cannot be established. Keep the earlier control at 2.4 s usable for N. Until corrected, verify the original reply time before acting on this recommendation.

#### A field summary can pass with incompatible counts

Start with the [installed synthetic trial](getting-started.md). Keep one delivery, one available action, a missing D and a mapped N without an observation. Set `mode=selected`, `mapping_corrections=0`, `missing_version_fraction=0.5`, `missing_observations=1` and `missing_observation_fraction=1.0`. With one unchecked verdict, [the field validator](../tools/wsl_trial.py) accepts both zero and one unknown verdict. In this case N is unchecked, so D must be unknown. A shared criterion conflict would affect both. Treat `schema_only` as a structural check and compare aggregates with the individual results.

### RC3 evidence fixes

**2027-01-02 UTC** · Started from [PR #5](https://github.com/Firstmeridian/stillonpar/pull/5) at `d47c495`, a documentation-only child of `b65b2e8`. Preserved the independent review above and all four SVGs. The starting Git tree was `065d683c946d5c7cb0a86a1db1a9e4b3d993cb73`, source `a8899c395147a070cd9d5a652eda74dc4c5ad31a` and tests `e6e20b8d9a169207d0669b59559ef3e72fa8b8bb`. Both PRs had six successful jobs on those revisions ([#4](https://github.com/Firstmeridian/stillonpar/actions/runs/53169555357), [#5](https://github.com/Firstmeridian/stillonpar/actions/runs/53271091985)).

A fresh Linux environment used Python 3.12.14, Git 2.56.1 (system Git 2.47.3), Node 24.22.3, pip 26.3.1, setuptools 84.2.1, wheel 0.48.0, build 1.6.1, packaging 26.4, pyproject_hooks 1.3.3, tzdata 2026.6 and `umask 077`. First run of `PIP_NO_INDEX=1 python3 -I -B tools/verify.py` at `d47c495` passed 609 tests in a writable checkout (273.179 s) and 609 in a read-only Git archive (276.535 s). All 289 files retained their hashes and 0400 modes. The 30 directories stayed 0500. Both runs included four synthetic audits and 40 document pairs.

#### Reproduce the two failures

1. **P1 · [Response order](../tests/test_review_cutoff.py).** Before editing the implementation, the extended seven-test subset produced 23 failures including subtests against both source and installed code. The order check used the source end when a contradictory completion had lost its usable time. Preview and confirmation succeeded, then the old CLI reported `FIX` at N with unconfirmed D. `81d8fd2` separated reply identity from reliable bounds. Its first wider installed run lost an early instruction when a turn ended before it began. `ff151e6` restored independent early evidence. At 5.5 s the disputed request now stays pending with no active clause, two `UNKNOWN` verdicts and `RECOVER`, with or without the end. Preview and confirmation return 2 without writing approval. The 2.4 s control can still fail at N. A separate proven failure survives a pending clause. See [ADR-0003](decisions/0003-cutoff.md).
2. **P2 · [Field consistency](../tests/test_wsl_coverage.py).** Both impossible edits of an installed synthetic summary passed `--check` before `0d659dd`. Separate slot totals allowed an apparent conflict at just one endpoint. We now reserve room for whole D/N conflict pairs and count unavoidable unknowns on each side. For one delivery, a missing D with an unchecked N and zero unknowns, or two missing versions with one unknown, each exits 2. Two missing versions with a shared conflict remain possible. The older format supplies fewer bounds. See [Section 8.11](research/paper.md) for the enumeration and limits. `schema_only` checks structure, arithmetic and necessary relationships. It cannot authenticate a report.

#### Additional counterexamples and controls

- **P1 · Time and selection.** A partial copy could select a convenient revision, a lost pin could make a demand active, and conflicting clocks filtered from a summary could strengthen a conclusion. `3330052`, `e7a4f10` and `8a44455` require support across the actual candidates. `0985404` keeps an instruction that precedes every possible local reply. We corrected one test that had accepted a demand after an unresolved source and now check both input orders and both verdicts. `7e36b6d` flags reliance on a complete legacy turn's end during approval and audit. Compare that convention with the user's handoff before acting.
- **P1 · A second reply across handoff.** Both runs at `7e36b6d` passed 643 tests, yet a fresh review found that a second reply recorded only in second 6 could move an earlier 4.8 s boundary beyond a 5.5 s request. The legacy case had a valid first reply. With a conflicting first reply and an open turn, this was a new regression. Three new tests reproduced seven subcase failures in both source and wheel. A first repair then lost a local tie and a proven waiver. `3c0da33` covers both directions, including two replies with only start times. A separate check of 15,498 synthetic timelines with one to three replies found no difference from enumerating possible completion orders.
- **P1 · Undated and filtered events.** The first correction passed 649 tests in each checkout but allowed two undated, excluded replies to act as a closed turn. New cases caught four failures in source and wheel. `f45e6c3` requires closure by handoff. Filtering a later reply, note, command or edit could then move a 6.5 s candidate end back to 6 s. `30af51a` keeps the original bound. Ten more failures involved a local instruction between or after several excluded replies. `e39d975` requires the instruction to precede every remaining candidate. A complete turn with its end verified by the operator still uses the last available reply.
- **P1 · Observations.** A selected snapshot, including a hard link, could stand in for independent output (`49fe37c`). Missing checker or environment labels could also support a verdict (`ad47aed`). The import now stops. A missing checker in an old observation leaves its own endpoint unknown. Equal contents in different files alone cannot establish common origin.
- **P1 · Probe and sampling.** An unreadable retry clock or a session made of omission markers could allow a confirmed decline and a follow-up sample (`a2553a7`, `0b8cdce`). In three old missing-session ledgers the eight observed declines remain inspectable. Current eligibility yields `INSUFFICIENT`, no p-value and no sample. A distinct named session still allowed confirmation and one sample. Replays preserved six stores and 178 original files.
- **P1 · Review.** A correction reusing normalized internal notes or a list of missing-value markers could keep a serious finding dismissed. `4ba3785`, `3b60a22`, `472eb82` and `14104b1` check the supplied evidence and reopen affected decisions and dependent duplicates. Keep original findings, amendments and dissent. G1A's process notes stay internal. G1B and authorized G2 share the same blind material. G3 saves its first read before the same session can check anonymous candidates. Agreement alone cannot settle a finding.
- **P2 · Disclosure and measurement.** `dabda64` requires a new limitation for edited blind material. Punctuation alone cannot explain an omission. `8ac5411` separates the frozen pilot flag from current eligibility. A compound missing model or settings label still fails `--check-metering`. Neither historical pilot has complete metering. Matching known omission markers cannot establish that a free-text claim is true.

Reviewers formed separate expectations in independent contexts on the same host and model. One checked 163 synthetic timelines, including 80 disagreements with the earlier build. Another replayed 257 prior CLI cases, then compared 140 disputed cases at `8a44455`. Twenty changed from `FIX` to `RECOVER` as expected and 120 were unchanged. A review of 71 panel cases and 144 retry scenarios also checked historical evidence. A suspected amendment mismatch came from selecting a candidate by list order. Selecting by its recorded ID resolved it. A second reliably timed reply can independently bound a demand. An initial expectation that any bad clock should block that demand was too broad. The [handoff](handoff.md) lists outstanding field and provider evidence.

The reviewer who found the multiple-reply issue then checked `e39d975` against 1,536 reply intervals, 3,360 combinations of full and partial sources, 300 source and omission cases, 24 subsecond controls, 45 local orders and 11 approval or replay flows. Of 82 retained comparisons, one changed against the original expectation. The only answer and the turn end were both after handoff. We retained the new pending outcome because the earlier handoff could use neither. Replaying the prior approval preserved N's observation without restoring an unsupported failure. No open blocking disagreement remained in this offline review.

#### Reproduction control

At `b65b2e8`, `SOURCE_DATE_EPOCH=1798822674` and the [recorded toolchain](workflow.md#reproduce-a-wheel), all 45 member contents matched. The final column counts mode changes relative to 077/077. Only disposable build paths varied.

| Extraction | Build | Earlier wheel SHA-256 | Different modes |
|---|---|---|---:|
| 077 | 077 | `efde89588bc6df96f74ac3ddd850979f8994248ca9528388a761920ec8f863ce` | 0 |
| 022 | 077 | `dbeb5bbaa84e70fad70a797dd77362b0bb0989534f4c77132be05a49d17a7716` | 3 |
| 077 | 022 | `063a5565a557e70144548b4997e1f4e717572f2a007dc569bd415bab47f3a47d` | 40 |
| 022 | 022 | `be8dd7dac0acb7217d004b3e7730245f343d8a50baa12de08e1c25ebf3a34e99` | 43 |

#### Candidate gate

At `e39d975` the [source and test trees](handoff.md) passed the same offline verifier in a fresh checkout (654 tests, 368.437 s) and immutable archive (654 tests, 366.972 s). The archive's bytes and modes were unchanged. Both paths covered the isolated audits, linked reviews, studies and 40 document pairs. The direct wheel matched the wheel rebuilt from its sdist byte for byte. Both clean installations passed `pip check` and nine integration tests each. Source, direct wheel and rebuilt wheel agreed on the five order controls and on re-reading older approved evidence. Of 45 field CLI cases, all 33 feasible examples passed and all 12 impossible edits were rejected. The installed Python and JavaScript examples, read-only ledgers, synthetic confirmations and dissent controls passed.

At [`ac8f4cc`](https://github.com/Firstmeridian/stillonpar/commit/ac8f4cc6066c55a21426ac8461006159f07e423d), the two Linux paths and the Python 3.13 source ZIP each passed 654 tests. [Six CI jobs](https://github.com/Firstmeridian/stillonpar/actions/runs/53286263395) passed. A delivery review raised a wording ambiguity. The two impossible count examples assume **one** delivery. We generated two valid reports with the same missing and uncertain counts spread across two deliveries and clarified [the paper](research/paper.md). The calculation and tests are unchanged.

Documentation changes follow this code check. Use [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) for the exact final head, hashes from that head and its Actions run. Recheck after any further commit. The version remains `0.1.0rc3`. The historical hashes above identify only the earlier builds.

### Reading the RC3 audit report

**2027-01-02** · Independent check of [4967978](https://github.com/Firstmeridian/stillonpar/commit/49679781e26f03d59c1ef1b71d86db0523b19043) for the [illustrated quickstart](../README.md). All 289 blobs and the full Git tree matched the candidate. In a Linux workspace with Python 3.12.16, Node 24 and no package index, `python3 -I -B tools/verify.py` passed 654 tests in a writable copy and 654 in a read-only copy. File contents and modes were unchanged in the latter. Both runs checked 40 document pairs and replayed the linked review and studies. Four upgrade paths passed using retained snapshots with the original digest checks in place of a full history checkout. The [six CI jobs](https://github.com/Firstmeridian/stillonpar/actions/runs/53287631935) include full-history upgrades and browser tests. The local Chromium launcher lacked its executable.

The direct and sdist-rebuilt wheels matched the candidate SHA-256 `6ba95c4b03e7e0fda28976f7a28cb714cb5d7d61c04ab7f0c0c8f3d5ec0a34f2` using the setuptools backend, epoch 1798887389 and mask 077. The fresh installation passed `pip check`. An independent replay of the [two original failures](#independent-rc3-review) confirmed both fixes. A late request with a conflicting response clock stayed pending. Moving it to 2.4 s preserved the failure at N. Both impossible single-delivery summaries returned 2. The shared-conflict control remained admissible. These are synthetic checks on Linux. Human effort, native WSL and independent live providers remain unmeasured.

The earlier guides omitted the two entry paths, the HTML key and the reviewer example. The new diagrams distinguish ready-made evidence from approval and import, then relate the actual CLI, JSON and HTML outputs. The installed CLI produced F01, F03, F02 and F04 in that order. Both language reports put F02 at 03 and R3 at C2, with FAIL at D and PASS at N. The alert illustration uses the hypothetical inputs in [§4.1](research/paper.md). Rendered the six new SVGs with Inkscape. Recheck aliases and figures when the example or report changes.
