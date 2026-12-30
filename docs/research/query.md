# Cost of assembling a report from raw inputs

[简体中文](query_ZH.md) · [Original holdout](holdout.md) · [Initial results](results.md)

## Follow-up protocol · 2026-12-30 UTC

The first operators classified prepared displays. Would completing the queries themselves change coverage or cost? Reuse X and Z in the [public template selection](../../acceptance/holdout/selection.json) with [RC2](https://github.com/Firstmeridian/stillonpar/commit/210597c974ae3b23c89054b7205baa7d19ff324b), product tree `a45b790cb25af708bac8fd716c4865bfa443a75b`, and the original scoring rules. The coordinator already knows these cases. Treat this as a usability follow-up on exposed material. No new independent projects or general speed claim.

For each batch provide the same ten paths, anonymized case handles, immutable upstream IDs and exact public template text at D and N. Include a two-message **synthetic** instruction history for each path. The final target is the one frozen for the original trial. Rotate between replacing an earlier target, withdrawing an unrelated requirement, and keeping a target unchanged. No reference judgments, scripts, query results or fixes beyond the two supplied versions. These histories permit a retrieval task without attributing claims to real users. Shared preparation and installation fall outside the timed work.

Run three fresh, non-inheriting agent conversations per batch, one per method. Give each its own folder, the same data and reporting instructions, and a short method-specific guide. Run X first in Git, pathspec, StillOnPar dispatch order, then Z in StillOnPar, Git, pathspec order. Trials within a batch may overlap. This is contextual separation on a shared host. It does not establish independent models or permissions.

- **Git** uses `git check-ignore --no-index` with the supplied template as the only exclusion file in a fresh empty repository. Disable system and user configuration.
- **pathspec** uses `GitIgnoreSpec` from version 1.1.1 on the same text.
- **StillOnPar** collects Git observations by the same procedure as the Git arm, transcribes the applicable requirements and submits the observations to the installed `stillonpar audit` using `example-1`. Use the resulting recommendations and report order.

Operators may write local scripts. Do not run downloaded code. Do not access other repositories, results, conversations or network services. Supply one requested task per operator, with no retry or coaching. Include requirements recovery, queries, code writing, errors and report assembly. Charge from the coordinator's pre-dispatch clock through the first completed report file using local UTC milliseconds. The cap is 600 seconds. A report arrives as a batch. Time to first hit is submission time when any current issue is verified. Keep timeouts, incomplete answers and negative outcomes. Classify a missing or invalid submission as no verified hits. Measure wall time and one-time setup separately. Record human time, charges and tokens as unknown. Do not compare these times to the prepared-display times.

Apply [the frozen metrics](../../tools/holdout_metrics.py) to the operator's actual row order. Require agreement on case, target, N version and value for a verified current hit. Count exact complete rows separately, including D and its version, and inspect nonalarms. Report first hit, top five, false positives, misses and positive batches without a hit. No dismissal stage. The original human study is still required. No product tuning from these outputs.

## First submissions and input fault

Protocol [a334eb2](https://github.com/Firstmeridian/stillonpar/commit/a334eb207d01b34d4fcf67d90ea1cf8f221243ef) preceded all six dispatches. [First reports](../../acceptance/holdout/queries.json) retain row order, times and the digest of each packet and guide together. Shared generation took 603 ms. The elapsed times include scheduling. Each arm returned all ten rows within budget.

| Batch | Git (ms) | pathspec (ms) | StillOnPar + Git (ms) | Same outcome in all three arms |
|---|---:|---:|---:|---|
| X | 31,418 | 22,433 | 44,001 | Four alarms, three verified in the first five, one false alarm, no misses. Nine exact rows |
| Z | 30,065 | 29,533 | 42,534 | No alarms, ten exact rows. D and N identical |

For X each time is also the time to first verified issue. No positive batch lacked a hit. For Z a first hit is undefined. Inspecting all alarms and nonalarms exposed a coordinator error. In commit `daddfe224d8a370ccd1cf153fab31c28fab239e8`, `Rails.gitignore` before a fix and `OCaml.gitignore` after a different fix coexist. Keying text only by commit sent Rails bytes at N for both OCaml rows. `parser.conflicts` produced a false alarm in place of `NOT_REPRODUCED`. `parser.mly` matched `PASS` by coincidence. Only **eight** rows had correct input at both stages. An independent path-by-path check against Git blob IDs and SHA-256 found 18/20 correct exposures per X packet and 20/20 per Z packet. The fault was identified after dispatching X. Z was already generated and was checked separately. The original machine and prepared-display trials used the correct per-file digests.

A shared input error can survive agreement between independent contexts and different matchers. No original report is replaced. Treat these times as descriptions of the supplied inputs, with no comparative inference.

## One packet correction, frozen before redispatch

Repeat X once with three new agents in the same dispatch order. Generate with `python3 -I tools/query_trial.py --batch X --arm git --out packet` and equivalent fresh destinations for the other methods. Keep upstream versions in reports. Index the supplied text by SHA-256, verify all twenty exposures against the selected paths, Git blob IDs and digests **before dispatch** and ask each operator to verify file digests. The file check is included in operator time. Otherwise keep the protocol, product, metrics, batches, order and budget unchanged. Retain the three additional reports separately, including any errors. No further attempts. Z had correct inputs and will not be repeated. This diagnostic follows inspection of the first outcomes.

## Correction results · 2026-12-30 UTC

[6518304](https://github.com/Firstmeridian/stillonpar/commit/65183044e6f88898d8a3d416701fcf2e4bf5b302) preceded all three new dispatches. Packet generation took 366 ms. All three data files had SHA-256 `f350b090f5a9b864d9c9bffb594001f252feb828e54823ba884309e78a35cec3`, and all twenty exposures matched the respective Git blob and digest. All operators reported checking the digests. [Additional first submissions](../../acceptance/holdout/queries-recheck.json) had these observed results.

| X recheck | Submission and first hit (ms) | Current hits | Hits in first five | False alarms / misses | Exact rows |
|---|---:|---:|---:|---:|---:|
| Git | 35,978 | 3/3 | 3 | 0 / 0 | 10/10 |
| pathspec | 21,531 | 3/3 | 3 | 0 / 0 | 10/10 |
| StillOnPar + Git | 46,846 | 3/3 | 3 | 0 / 0 | 10/10 |

All three recovered the four revised targets, preserved the targets after three annotation withdrawals and kept the other three requirements. Each identified two corrected historical issues and five passes. Zero positive batches without a hit. No unsupported alarms. The StillOnPar operator reported correcting a check of an omitted `actual` field on success before submission. That time is included. No report was edited. We did not measure every keystroke, independent model identity, human effort or severe dismissals. Same cap, different actual time, single attempt per cell and shared inputs. The observations do not establish savings or superiority. Run `python3 -I tools/query_trial.py` for all nine scores.

## Additional report checks · 2026-12-30 UTC

An offline control earned a hit despite a text value in the delivery observation. A missing report also interrupted replay. The [replay tool](../../tools/query_trial.py) now checks the submitted rows before applying the frozen metrics. Each case must appear once with its assigned path, the requested fields, nonblank version strings, a boolean target and one of the four permitted actions. Each observation must be a boolean or `null`. A missing, incomplete or malformed report earns zero hits. Its elapsed time stays in the record.

A missing D observation still allows a verified current hit when N shows a mismatch. A wrong D version prevents an exact row match. A wrong N version also prevents a verified hit. All nine retained reports passed the added checks. The original inputs, scores and times are unchanged, including the shared false alarm in X.
