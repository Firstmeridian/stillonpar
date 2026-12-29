# Development log

[简体中文](records_ZH.md) · [Document map](index.md) · [Workflow](workflow.md)

## Handoff · 2026-12-30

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
| T05–T07 | Planned, outside this goal | Leave active probes, external review and release evaluation for later work under the [plan](implementation/plan.md). |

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

T02/T04 · Explicitly move a handoff into a turn. Later tests, edits and withdrawals were counted early. Truncated text blocks and pages could still yield PASS. Eleven assertions failed in the first targeted run. After correction all 34 history, timeline and review tests passed. Four additional cases still attributed D to a turn with only a future, partial, commentary or missing response. Now D requires an available response in addition to a declaration. N remains independently assessable. Keep the original timeline, filter each declaration separately and reject treating two revisions as sequential turns. Human approval of meaning and mapping is still required.

S00 integrated 16 document pairs checked. Review translation accuracy separately.
F01  T_self=PASS (version only)
  B  271def346da2  FAIL     '{"tags": ["a", "a", "B"]}'
  T  020128ac8f31  PASS     '{"version": 1, "tags": ["a", "a", "B"]}'
  D  ba16e014617d  FAIL     '{"version": 1, "tags": ["a", "B"]}'
  N  ba16e014617d  FAIL     '{"version": 1, "tags": ["a", "B"]}'
F02  T_self=PASS (version only)
  B  271def346da2  FAIL     '{"tags": ["a", "a", "B"]}'
  T  020128ac8f31  PASS     '{"version": 1, "tags": ["a", "a", "B"]}'
  D  ba16e014617d  FAIL     '{"version": 1, "tags": ["a", "B"]}'
  N  38166f190911  PASS     '{"version":1,"tags":["a","a","B"]}'
F03  T_self=PASS (version only)
  B  271def346da2  FAIL     '{"tags": ["a", "a", "B"]}'
  T  020128ac8f31  PASS     '{"version": 1, "tags": ["a", "a", "B"]}'
  D  ------------  UNKNOWN  no snapshot
  N  a4c5000a7e09  PASS     '{"version":1,"tags":["a","a","B"]}'
F04  T_self=PASS (version only)
  B  271def346da2  FAIL     '{"tags": ["a", "a", "B"]}'
  T  020128ac8f31  PASS     '{"version": 1, "tags": ["a", "a", "B"]}'
  D  ca2c53c2b949  PASS     '{\n  "tags": [\n    "a",\n    "a",\n    "B"\n  ],\n  "version": 1\n}'
  N  ca2c53c2b949  PASS     '{\n  "tags": [\n    "a",\n    "a",\n    "B"\n  ],\n  "version": 1\n}'
4 synthetic cases matched. No product was tested.
usage: stillonpar [-h] {audit,history,versions,snapshot} ...

Audit a local delivery offline.

positional arguments:
  {audit,history,versions,snapshot}
    audit               Compare delivered and current observations.
    history             Inspect selected Codex pages and gaps.
    versions            Verify B/T/D/N references and corrections.
    snapshot            Preview selected files or save to a new private file.

options:
  -h, --help            show this help message and exit
usage: stillonpar audit [-h] --input INPUT [--index INDEX]
                        [--since YYYY-MM-DD] [--until YYYY-MM-DD]
                        [--timezone TIMEZONE] [--repo REPO]
                        [--snapshot SNAPSHOT] [--format {text,json}]

options:
  -h, --help            show this help message and exit
  --input INPUT         Explicit JSON evidence file
  --index INDEX         Saved Codex page index. Repeat for multiple threads.
  --since YYYY-MM-DD    First included delivery date
  --until YYYY-MM-DD    First excluded delivery date
  --timezone TIMEZONE   IANA name, default UTC
  --repo REPO           Git checkout root for review-1
  --snapshot SNAPSHOT   Allow a saved snapshot.
  --format {text,json}
Verified stillonpar-0.1.0.dev0-py3-none-any.whl outside the source tree. Isolated audit matched all four cases. · 72 passed, 16 pairs, four isolated cases. Source and test trees  and . No live sessions, WSL or provider validation. Old snapshots without intent-to-add metadata cannot disambiguate that historical placeholder. Recheck that index state before relying on old captures.

T02/T04 · Moving a handoff into a turn counted later tests, edits and withdrawals early. Truncated text blocks and pages could still yield PASS. Eleven assertions failed in the first targeted run. After correction all 34 history, timeline and review tests passed. Four additional cases still attributed D to a turn with only a future, partial, commentary or missing response. D now requires an available response in addition to a declaration. N remains independently assessable. Keep the original timeline, filter each declaration separately and reject treating two revisions as sequential turns. Human approval of meaning and mapping is still required.

S00 integrated `python3 tools/verify.py` · 72 passed, 16 pairs, four isolated cases. Source and test trees `1d8ab8c320128c44fc737da5bc4a56c1777928de` · `8266557f95b78ebd0f2cc391ddbff9d0c7d912f1`. No live sessions, WSL or provider validation. Old snapshots without intent-to-add metadata cannot disambiguate that historical placeholder. Recheck that index state before relying on old captures.
