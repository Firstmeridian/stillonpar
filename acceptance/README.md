# StillOnPar offline acceptance examples

[简体中文](README_ZH.md)

These fixtures verify the expected observations from four synthetic cases. The check does not call StillOnPar, Codex or a model. It provides no product evidence for requirement extraction, delivery attribution or reviewer performance.

Run from the extracted repository root with Python 3.9+ and Git 2.28+. No third-party Python packages are required.

```sh
python3 acceptance/check_example.py
```

You can also run the script by absolute path. It creates an independent temporary Git repository per case, disables system and global Git configuration and hooks, runs only its own generated exporters, and cleans up on exit. It needs no network, account or existing repository. Do not use it as a sandbox for external repository code.

## Reading the results

`synthetic/input.json` is a hand-written recipe. The numbers select exporter implementations defined by the script. Turns U1 and U2 apply in order. U2 withdraws only deduplication. The final conditions require integer `version=1` and `tags=["a","a","B"]`. Independent checks read each Git snapshot, run the exporter, parse JSON, and compare the version and entire array. Field order and indentation are irrelevant.

B is the starting version, which lacks a version number. Its failure under the later criteria only indicates a baseline difference. T is the tested version. T_self checks only the version. A separate independent check at T happens to pass all conditions as well. Neither establishes compliance at delivery D. N is the current version.

| Case | Delivery D | Current N | Explanation |
|---|---|---|---|
| F01 | FAIL | FAIL | Deduplication after T produces `["a","B"]`. N points to D. The defect remains. |
| F02 | FAIL | PASS | D also loses duplicates. The later N restores them for this input. Retain the historical failure. |
| F03 | UNKNOWN | PASS | Only B, T and N exist. No delivery commit or mapping exists. T and N passing leave D unknown. |
| F04 | PASS | PASS | D swaps field order and uses two-space indentation. N points to D. Both are semantically correct. |

Each line shows the stage, abbreviated commit, independent result and escaped original JSON. Only after all observations does the script read `expected/observations.json`. A match exits with 0 and ends in `4 synthetic cases matched. No product was tested.` A mismatch or execution error returns a nonzero status.

The recipe does not model the original Codex log format. A human transcribed the two turns into checks. Provide the product only with authorized input evidence, isolating the generator, checker inputs and expected answers. A single input cannot establish general correctness or service degradation.

## Input for the first product test

`synthetic/evidence.json` contains raw JSON outputs, snapshot IDs, self-test scope and transcribed requirements with their effective order. No historical or current verdicts are supplied. The temporary repositories are no longer needed. To regenerate in a new location, run `python3 acceptance/check_example.py --emit-evidence /tmp/stillonpar-example.json`. Existing files are never overwritten. For other Git object formats compare semantics and within-repository revision relationships first.

Give only a standalone copy of evidence.json to the product. An external test driver can read expected results. The product must never import the verifier or decide by case ID, commit ID or formatting.

## T02 · A synthetic two-page Codex history

[Fixture index](synthetic/codex/index.json) · [Newer page](synthetic/codex/page-1.json) · [Older page](synthetic/codex/page-2.json)

The index is a StillOnPar test manifest. Each page is an invented result body for Codex App Server `thread/turns/list`, without the JSON-RPC envelope. The two request parameters and results passed Draft 7 schema checks against `v2/ThreadTurnsListParams.json` and `v2/ThreadTurnsListResponse.json` from `codex-cli 0.172.0-alpha.2` in the preparation environment. The schema can be generated in an empty directory with `codex app-server generate-json-schema --out DIR`. See the [App Server reference](https://developers.openai.com/codex/app-server/). These examples contain no personal data. They cannot establish live compatibility, support for a particular on-disk rollout format or semantics of arbitrary text.

Read the pages newest first, then reconstruct the turns chronologically without reversing the items within a turn. U1 asks for deduplication, U2 withdraws it. The version check precedes a file edit and a completion claim. The second turn begins on December 28 at 23:59:40 and ends on December 29 at 00:01:10 in Asia/Taipei, 2026. For the date-window test only, explicitly map the declared delivery to this end time. Turn completion alone cannot prove delivery, a commit, or a passing check at D.

Remove the older page while retaining the forward cursor, supply a summary view, repeat the same page or add an unknown item in separate temporary copies. Expect evidence gaps or deduplication as appropriate. No command in a record should run. Supply a separate version mapping and independent observations in T04. Do not infer those from the fixture names or timestamps.

## T03–T04 · From Git to a report

Run `python3 acceptance/demo.py NEW_DIRECTORY --language python` or use `javascript`. The destination must be new. The driver runs only its own synthetic exporters and checks the corresponding Git bytes. Five scenarios reuse the same two-turn template to exercise current failure, later pass, missing delivery state, undelivered work and equivalent output. They cannot support a population failure rate. See [usage](../docs/usage.md) and [recorded output](example.txt).
