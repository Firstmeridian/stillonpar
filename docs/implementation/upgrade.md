# Offline upgrade trial

[简体中文](upgrade_ZH.md) · [Installation](../../README.md) · [Audit](../usage.md) · [Skill](../integrations.md) · [Log](../records.md)

Use a trusted Linux checkout with all three commits below available locally. Run from its root with Python 3.11+, venv, a compatible pip 23+, setuptools 77+, wheel, system Git and IANA time zone data already available. The [trial](../../tools/upgrade_trial.py) builds and runs code from the three pinned archives and the current working tree. It accepts no revision arguments. A missing commit or mismatched archive stops the trial before any build. It never fetches history or substitutes `HEAD`.

```sh
python3 -I -m unittest discover -s tests -p test_upgrade_trial.py -v
python3 -I tools/upgrade_trial.py
```

The first command checks the verifier without requiring project history. Normal `tools/verify.py` runs those tests even in a shallow clone. Run the second command separately for the actual upgrades. It disables pip indexes, caches and build isolation, uses a temporary home and removes the temporary installations on exit. No host-wide network isolation is assumed.

The trial labels each build on standard error. `Building current candidate` identifies the working tree. Each `Building pinned` line gives the historical version and full commit. Rebuilding RC1 (`710559d`) from its original configuration may still warn that `stillonpar.skill` is absent from the package list. Investigate that warning in the current build as a regression.

Save the candidate wheel name and input digest printed by the trial. The digest covers `pyproject.toml`, `LICENSE`, the package's Python sources and both Skill files. It hashes sorted relative filenames, each followed by a zero byte and the raw SHA-256 digest of that file, using SHA-256. Historical archive checks also include their synthetic drivers and inputs. Rerun after source changes.

## Upgrade to 0.1.0rc2 · 2026-12-29 and 30 UTC

An earlier repeat with protocol 4 used build input digest `6cd2f0debe0fbc10e5e50c3254a8189550b88a1e3493f91b3245255f9d839d84`. The repeat at `0aad639` used `0b80a9e7d9816a706b70800c6deda650027cab912b5f4f914f15f1fc2edbc02f`. At `e12de67` the input digest was `a918f154e3f218a224b2b830005a4ef240f8f150651a1f2b6f684033140a12e7`. At `555036f` the digest was `11474658cc8e123f997e6ee4cfd1e3b34fc6e8b5a9b15b3d1de82ff6398cbdd6`. The independent timing and adapter corrections at `1ddcdd3` gave `4eb7c03424fd6a56e166ca5f4ac52d5fbf213e035bc64f2b13363d268c7c34a4` on all three upgrade paths. These identify the source inputs. Archive metadata can vary between builds.

The PR #2 merge `c45f737` used the same input digest as `1ddcdd3`. Commit `f21d408` limits wheel data to the explicitly declared Skill documents. The change to `pyproject.toml` gives build input digest `85ab8db467db004cd891d459db84e76c558a261b419ed2728409ca4dc44b0707`. With the same tools and build timestamp the wheels before and after the fix were byte-identical.

Each starting point gets its own build directory and empty virtual environment. The trial installs the historical wheel, upgrades in place with `--upgrade`, then uses `--force-reinstall` on that same candidate wheel. All nine installations passed version checks and `pip check`.

| Historical source | Precision control at D before upgrade | After upgrade | After reinstall |
|---|---|---|---|
| Handoff dev0 `f75057c615e389b98d41b676ebb3e8369d0db0e3` | PASS (false pass) | UNKNOWN | UNKNOWN |
| Merged main dev0 `3e752a65166f063f19af6700e851567c63cf0c48` | UNKNOWN | UNKNOWN | UNKNOWN |
| Frozen RC1 `710559d1d062e3983bea31c3d11fc9ebc805b84d` | UNKNOWN | UNKNOWN | UNKNOWN |

The precision control compares an observed array containing `1e-999` against `[0.0]`. The first handoff rounded the observation to zero. The candidate preserves uncertainty. A separate observation of `[0.0]` at N passed throughout.

- The archived Python demo generated one synthetic Git repository and a `review-1` file per upgrade path. All four `example-1` cases and the five review actions survived both operations. For both audits, `history` and `versions`, terminal bytes matched and existing JSON keys, types, values and array order survived. Additional JSON fields are allowed. The input files and synthetic repository bytes stayed unchanged.
- A preview followed by confirmation installed both Skill files in a temporary directory. After reinstallation the same operation returned `unchanged`. Both copies matched the candidate source byte for byte.

### Evidence created by RC1

Only RC1 shipped both ledger formats. The trial uses the installed RC1 CLI to create all of the following in temporary directories before upgrading.

- **[Probe](../probe.md)** · A synthetic P02 worker supplies an empty object for the first answer and a correct revision for the second. A retry answers both instructions correctly. RC1 grades both attempts PASS with `checks-3`. It also saves `checks-1` and `checks-2` grades and freezes the period. RC2 reopens all three sets of grades and the same freeze receipt. Regrading with `checks-4`, `checks-5`, `checks-6`, `checks-7`, `checks-8` and `checks-9` appends two records per grader. The first attempt becomes UNKNOWN (UNKNOWN, PASS) under each grader and the retry stays PASS (PASS, PASS). Repeating after reinstall appends zero records. Earlier ledger files remain byte-identical.
- **[Independent review](../panel.md)** · The archived fictional demo creates a protocol 2 round with two findings, a serious dismissal, a challenge, a correction and revoked sharing. After both operations the report retains protocol 2, packet IDs, replies, decisions and counts. The reliability grader changes from `panel-accuracy-2` to `panel-accuracy-3`. All files from the old round remain byte-identical. A new round uses protocol 6 and reopens after reinstall. Protocol 5 was also tested at `e12de67`. A [separate RC2 trial](../../acceptance/relay/README.md) replays the protocol 3 and 4 ledgers unchanged.
- **[Skill](../integrations.md)** · The trial installs the RC1 Skill in two roots and adds a synthetic edit to one. At `e12de67` the bundle had changed. Both the original RC1 files and the edited copy blocked replacement. All files were intact. The candidate is installed separately in a fresh root.

The four new verifier tests initially failed because RC1 coverage was absent. A further counterexample showed that the verifier accepted a missing second turn in the new report. It now checks both turns on both attempts. All seven verifier tests passed. On 2026-12-30 UTC the historical-grade test first rejected the enlarged grade list. It first required three new grades through `checks-6`, then four through `checks-7`, five through `checks-8` and six through `checks-9`. It checks each independently. A separate installed CLI test regrades an all-null P03 report from FAIL to UNKNOWN for accuracy. The known task failure and original receipt survive.

## Earlier upgrade to 0.1.0rc1 · 2026-12-29 UTC

Both `0.1.0.dev0` starting points passed the original six installations and audit checks. Neither shipped probe or review ledgers. The first two verifier tests failed before the script existed. All three original tests then passed, including rejection of changed archives. The RC1 build input digest was `0269e2d305bdef361c97954b6ba0b31242df55ca21397654af145c21006a0e77`.

Both runs used Linux, Python 3.12.14, pip 25.0.1, setuptools 84.2.1, wheel 0.48.0 and system Git 2.47.3. No personal histories, user installations, live integrations, WSL or published packages were tested.

## Exchange ledgers across Python versions · 2026-12-30 UTC

Run the [offline trial](../../tools/interchange_trial.py) from a trusted clean source tree. Supply two or more distinct minor versions with `venv`. Adjust paths to the available interpreters. Use a controlling `python3` with build prerequisites and a pip compatible with **all** the selected versions. In our trial, pip 25.0.1 under Python 3.12 could not install into Python 3.15 because its bundled typing helpers used a removed API. Pip 26.2.2 worked on the same wheel.

```sh
python3 -I -m pip wheel --no-index --no-build-isolation --no-deps -w dist .
python3 -I tools/interchange_trial.py --wheel dist/stillonpar-0.1.0rc2-py3-none-any.whl \
  --python "$(command -v python3.11)" --python "$(command -v python3.12)" \
  --python "$(command -v python3.13)" --python "$(command -v python3.14)" \
  --python "$(command -v python3.15)"
```

One wheel built from the package at `0aad639` passed all 25 ordered writer/reader pairs on Linux using CPython 3.11.18, 3.12.14, 3.13.18, 3.14.10 and 3.15.2. Five pairs used the same interpreter. Each writer imported all [nine trials](../../acceptance/relay/README.md) under `checks-6` and froze the period. Each reader opened a private copy, checked the receipt, reports and original bytes, then appended nine `checks-7` records and zero on repeat. Eight first attempts passed. The P03 worker failed completion and passed report accuracy. A fictional review preserved both a serious dismissal and its correction. Deliberately changing the stored freeze digest or period initially escaped the trial. The verifier now checks those fields too. These observations cover these inputs and interpreters only.

The `e12de67` wheel (SHA-256 `01e00b0a4a876788b2b8d02a0b65aeaf81915c0161f56c669c59fa30255f7f1a`) passed all 25 pairs again. For each reader, `checks-7` and `checks-8` each appended nine grades then zero on repeat. Four failed controls first exposed missing coverage of the latest grader, a damaged new report, a replaced prior file and a changed prior report. The trial now reopens every earlier grade after each append and checks the unchanged receipt and all previously written bytes.

The wheel built from `16a4c8e` (SHA-256 `8d4f4826d9ea4ba4baee90879baec0d78f5264a42f9c1f7556e752b23b9de06a`) uses the same package tree as `555036f`. All 25 pairs retained the `checks-6` receipt, all nine first results and the review history across three additions (`checks-7` to `checks-9`). Each addition wrote nine records then zero on repeat. This checks exchanges within RC2. It does not assert that an older application understands newer records.
