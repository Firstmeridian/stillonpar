# What did the first holdout show?

[简体中文](results_ZH.md) · [Frozen protocol](holdout.md) · [Data and replay](../../acceptance/holdout/README.md) · [Paper](paper.md)

**Decision** · Restrict the RC claim to organizing evidence and checking explicit contracts. On one enriched batch, Git, pathspec and StillOnPar each recovered all three current problems. StillOnPar took 474 ms including preparation, versus 190 and 150 ms. No measured gain in speed or hit count. The named project established static feasibility on four requirements. Runtime behavior and two other requirements remain unverified.

## Sequence and cost

Times on 2026-12-29 UTC. The [freeze at 710559d](https://github.com/Firstmeridian/stillonpar/commit/710559d1d062e3983bea31c3d11fc9ebc805b84d) was pushed and checked remotely before first access at 22:33:10. The local protocol and scorer fixed the products, sample size, comparisons and decision rule. No external registration. The default branch of the named project had two documentation commits. We added the [open proposal supplement](https://github.com/Firstmeridian/stillonpar/commit/1d04102) before reading implementation material. A separate context with only specification files nominated six obligations. [2eb9efb](https://github.com/Firstmeridian/stillonpar/commit/2eb9efb) froze them and the five template pairs before opening implementation files or running the comparisons.

The common selection interval was 125 s through 22:35:15 including network, coordination and transcription. Separate downloads of ten templates and eight proposal objects took 3,534 and 2,962 ms. A synthetic preflight caught a Git option unsupported by `check-ignore`. It was removed from the experiment driver before running held-out paths. The first timed comparisons started at 22:37:20 with Linux, Python 3.12.14, Git 2.47.3, pathspec 1.1.1 and the frozen 0.1.0rc1 installation. Timings exclude writing the harness, installation, reference checks and common retrieval. There was one cold process per method per batch. No model calls in these nine passes.

## Public corrections

[Listing tip](https://github.com/github/gitignore/commits/2dd7806f98e9d52e8568c52afe126c0721f38dcf/) · [Selected versions, object IDs and expectations](../../acceptance/holdout/selection.json)

Of 100 returned entries we stopped selection at number 12. Merges 1, 3, 4, 5 and 12 qualified. Entry 2 was [a new template](https://github.com/github/gitignore/pull/4804). Entries 6–11 were five side-branch commits of already counted or excluded changes and one synchronization merge. Four later descriptions were prefetched and excluded by position. We examined every alarm and nonalarm against the intent, changed rule and separate Git reference. V means visible, I ignored. The unchanged control has that behavior at both commits. X uses the parent at delivery and alternates parent and fixed revisions at review.

| Source and rule | Affected path | Parent → fixed | Unchanged control | X action on affected path |
|---|---|---|---|---|
| [Haskell #4960](https://github.com/github/gitignore/pull/4960) adds `*.p_o` first | `Main.p_o` | V → I | `Main.hs` V | FIX |
| [C #4959](https://github.com/github/gitignore/pull/4959) removes a config rule | `dkms.conf` | I → V | `Module.symvers` I | NOT_REPRODUCED |
| [Rails #4957](https://github.com/github/gitignore/pull/4957) limits the rule to local options | `.rspec` | I → V | `sample.rbc` I | FIX |
| [OCaml #4961](https://github.com/github/gitignore/pull/4961) adds `*.conflicts` | `parser.conflicts` | V → I | `parser.mly` V | NOT_REPRODUCED |
| [Syncthing #4954](https://github.com/github/gitignore/pull/4954) adds `.stfolder/` | `.stfolder/syncthing-folder-a1b2c3.txt` | V → I | `.stignore` V | FIX |

We used the example stems Main and parser, a literal sample for the stable Rails rule, and the Syncthing example in its PR. These are historical upstream corrections tested in isolation, with no assertion about current upstream quality or author identity. Selection on merged changes can make the contract easier to state than a historical request. Multiple commits and controls are shared.

## Triage outcomes

All methods had 600 seconds per batch and submitted the whole report at once. For X, elapsed time is also time to the first verified hit. In Y and Z this endpoint is inapplicable. Columns are milliseconds from the [cold reports](../../acceptance/holdout/machine.json). The reference used `git ls-files` in another temporary repository. The direct arm ran scripted `git check-ignore` queries. StillOnPar used the same observation method, with JSON conversion, invocation and sorting charged to its own arm. Git agreement is partly built into this comparison.

| Batch | Git | pathspec | StillOnPar | Reference | Actions per method |
|---|---:|---:|---:|---:|---|
| X mixed | 190 | 150 | 474 | 203 | 3 current, 2 historical only, 5 pass |
| Y all corrected by N | 176 | 125 | 332 | 247 | 5 historical only, 5 pass |
| Z correct throughout | 259 | 93 | 332 | 222 | 10 pass |

Each arm achieved 3/3 verified unique hits within the first five displayed rows (3/5), no false alarms on the other 7 X rows, no missed known defect, no unsupported alert and 0/1 positive batches without a hit. Across Y and Z each arm produced zero current alarms in 20 reviewed rows. Every D/N output also matched on individually checked negative controls. These results concern 10 paths, reused across three scenarios. There was no dismissal stage here. Serious false dismissal rate and human review time are unknown.

Six separate no-inheritance cloud conversations then classified X and Z. We supplied only each method's [display and instructions](../../acceptance/holdout/README.md). One requested answer per batch and arm. All six supplied ten valid IDs and matched all dispositions. X top-five and error counts were unchanged. Cold time plus coordinator relay through submission, in seconds, was Git 175.190, pathspec 22.150 and StillOnPar 20.474 for X, then 20.259, 21.093 and 21.332 respectively for Z. These totals combine millisecond process timings and whole-second relay clocks. The first relay includes a long context-management interruption. All include dispatch and transcription. **Do not rank the methods by these durations.** Context separation and a common cap do not ensure equal attention, exact budget consumption or model independence. No independent human, real private session or token metering was available. The operators classified prepared output. They did not search a repository for evidence.

## Named proposal

[ListCove PR 1](https://github.com/Firstmeridian/listcove/pull/1) was public and open. Use [the proposal as inspected](https://github.com/Firstmeridian/listcove/tree/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/) for both D and N. The public recursive tree had 243 files and was not truncated. Another reviewer inspected the specification and pinned files separately from the subject. The [projection](../../acceptance/holdout/static.json) and that reference agree on six of six classifications. This is one set of six, counted once. A direct JSON check using jq confirmed the types, license, versions and npm link. Reading the local objects, running the CLI and displaying results took about 0.16 s, excluding collection, transcription and reviewer time.

| Requirement | Evidence and scope | D and N |
|---|---|---|
| [Original license](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/specs/listcove-spec.md#L3) | [LICENSE](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/LICENSE#L1), [npm](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package.json#L6) and [desktop](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/src-tauri/Cargo.toml#L5) declare MIT. Third-party terms outside scope. | PASS |
| [Desktop](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/specs/listcove-spec.md#L35) | [Application dependency](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/src-tauri/Cargo.toml#L14), [resolved edge](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L2034) and [unique package](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L3704-L3705) identify Tauri 2.13.0. | PASS |
| [JSON export](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/02-data-sync-mcp.md#L122) | No identifiable production export to check the five required metadata fields. | UNKNOWN |
| [Backup](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/02-data-sync-mcp.md#L128) | No confirmed attachment scope or complete snapshot with manifest and linked files. | UNKNOWN |
| [Toolchains](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/01-implementation-guide.md#L28) | [Rust](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/rust-toolchain.toml#L2) 1.100.1, [Node](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/.nvmrc#L1) 24.23.0 and [npm](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package.json#L7-L11) 11.21.3 pinned. No installation. | PASS |
| [Lockfiles](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/01-implementation-guide.md#L51) | [Workspace](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.toml#L1-L2), [Cargo lock](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L3) format 4 and [npm lock](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package-lock.json#L2-L10) format 3 present. | PASS |

This supplement inspected no private records. No builds, runtime, actual linked SQLite version, synchronization correctness, author assignment, merge or acceptance inferred. No raw source was committed. Checks dependent on a missing export or backup yield RECOVER.

## Post-freeze changes

Independent counterexamples in multi-turn completion, session overlap and partial review coverage prompted [T05](https://github.com/Firstmeridian/stillonpar/commit/bec971e), [S02](https://github.com/Firstmeridian/stillonpar/commit/8b854ce) and [T06](https://github.com/Firstmeridian/stillonpar/commit/d20caa2) fixes. These are versioned separately from the RC1 pilot. The [RC2 replay](../../tools/verify_studies.py) rechecks the original labels, all three batches, projected static evidence and the prior pilot. All matched, including a separate pathspec rerun. This is regression on exposed data. No timing update, target-specific product rule or additional held-out success is claimed.

## A second reading of the same proposal · 2026-12-30 UTC

[The supplement](https://github.com/Firstmeridian/stillonpar/commit/5eaab5f820612e6a17fad57162db939cb4866eeb) pinned N before opening its objects. [N](https://github.com/Firstmeridian/listcove/tree/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f) is eight first-parent steps after D. [Object IDs](../../acceptance/holdout/temporal-objects.json) changed at only one of eight selected paths. The new [Cargo.lock](https://github.com/Firstmeridian/listcove/blob/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f/Cargo.lock#L2020-L2039) still links the application to [Tauri 2.13.0](https://github.com/Firstmeridian/listcove/blob/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f/Cargo.lock#L3704-L3708). Reading and checking the eight objects took 2,762 ms in the collector, excluding selection and independent review.

The [paired audit](../../acceptance/holdout/temporal.json) and [independent reading](../../acceptance/holdout/temporal-reference.json) agree on all six N statuses and both object digests for each file. Four PASS → PASS and two UNKNOWN → UNKNOWN. The export and backup remained unobserved in this selection. This shows why a changed file alone cannot establish regression. It adds no new repository or independent performance estimate.

## Raw inputs on exposed cases

[The operator follow-up](query.md) adds synthetic requirement changes and times actual queries by nine fresh agents. The first X packets bound two observations to the wrong file in a shared commit. All three methods made the same false alarm. The corrected recheck retained three hits with no false alarms or misses per arm. The first results remain visible. No additional holdout or human time saving follows from this exercise.

## RC3 check of known revisions · 2027-01-01 UTC

We revisited only the eight selected public paths at D and N. The commit records lead to trees `cb6d070d27c61fcd829578a8af5800c6d4d77663` and `7b74866b2b42241b402b50293de2e0a27fa4a746`. We retraced all eight first-parent links and checked the path, Git blob ID and SHA-256 at each revision. All 16 entries matched the frozen lists, with nine distinct objects. We did not install or execute that project.

With an installed RC3 CLI on `PATH`, place byte-exact copies in two separate directories. In each filename replace `/` with `--`, so `src-tauri/Cargo.toml` becomes `src-tauri--Cargo.toml`. The [original procedure](../../acceptance/holdout/README.md) describes the input sets. Keep the two roots separate.

```sh
python3 -I -B tools/static_trial.py --objects "$D_ROOT"
python3 -I -B tools/static_trial.py --followup --objects "$N_ROOT"
```

Both versions still supported the four static checks. The remaining gaps require evidence of an actual production export (format, schema version, time, scope and options) and a consistent backup containing the manifest and all referenced attachments from the same snapshot. Those two results remain unknown. A replay of the Git, pathspec and StillOnPar comparison agreed with the original classifications. These are checks on known data. We retain the original timing and holdout conclusions.
