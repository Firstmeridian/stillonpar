# Offline upgrade trial

[简体中文](upgrade_ZH.md) · [Installation](../../README.md) · [Audit](../usage.md) · [Skill](../integrations.md) · [Log](../records.md)

Use a trusted Linux checkout with all three commits below available locally. Run from its root with Python 3.11+, venv, pip 23+, setuptools 77+, wheel, system Git and IANA time zone data already available. The [trial](../../tools/upgrade_trial.py) builds and runs code from the three pinned archives and the current working tree. It accepts no revision arguments. A missing commit or mismatched archive stops the trial before any build. It never fetches history or substitutes `HEAD`.

```sh
python3 -I -m unittest discover -s tests -p test_upgrade_trial.py -v
python3 -I tools/upgrade_trial.py
```

The first command checks the verifier without requiring project history. Normal `tools/verify.py` runs those tests even in a shallow clone. Run the second command separately for the actual upgrades. It disables pip indexes, caches and build isolation, uses a temporary home and removes the temporary installations on exit. No host-wide network isolation is assumed.

Save the candidate wheel name and input digest printed by the trial. The digest covers `pyproject.toml`, `LICENSE`, the package's Python sources and both Skill files. It hashes sorted relative filenames, each followed by a zero byte and the raw SHA-256 digest of that file, using SHA-256. Historical archive checks also include their synthetic drivers and inputs. Rerun after source changes.

## Upgrade to 0.1.0rc2 · 2026-12-29 and 30 UTC

The repeat with protocol 4 used build input digest `6cd2f0debe0fbc10e5e50c3254a8189550b88a1e3493f91b3245255f9d839d84`. This identifies the source inputs. Archive metadata can vary between builds.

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

- **[Probe](../probe.md)** · A synthetic P02 worker supplies an empty object for the first answer and a correct revision for the second. A retry answers both instructions correctly. RC1 grades both attempts PASS with `checks-3`. It also saves `checks-1` and `checks-2` grades and freezes the period. RC2 reopens all three sets of grades and the same freeze receipt. Regrading with `checks-4`, `checks-5` and `checks-6` appends two records per grader. The first attempt becomes UNKNOWN (UNKNOWN, PASS) under each grader and the retry stays PASS (PASS, PASS). Repeating after reinstall appends zero records. Earlier ledger files remain byte-identical.
- **[Independent review](../panel.md)** · The archived fictional demo creates a protocol 2 round with two findings, a serious dismissal, a challenge, a correction and revoked sharing. After both operations the report retains protocol 2, packet IDs, replies, decisions and counts. The reliability grader changes from `panel-accuracy-2` to `panel-accuracy-3`. All files from the old round remain byte-identical. A new round uses protocol 4 and reopens after reinstall. A [separate RC2 trial](../../acceptance/relay/README.md) replays an earlier protocol 3 ledger unchanged.
- **[Skill](../integrations.md)** · The trial installs the RC1 Skill in two roots and adds a synthetic edit to one. A matching copy returns `unchanged`. A different bundle or a local edit must block confirmation and leave both files intact. The candidate is installed separately in a fresh root.

The four new verifier tests initially failed because RC1 coverage was absent. A further counterexample showed that the verifier accepted a missing second turn in the new report. It now checks both turns on both attempts. All seven verifier tests passed. On 2026-12-30 UTC the historical-grade test first rejected the enlarged grade list. After adding `checks-6`, it requires all three new grades and checks each independently. A separate installed CLI test regrades an all-null P03 report from FAIL to UNKNOWN for accuracy. The known task failure and original receipt survive.

## Earlier upgrade to 0.1.0rc1 · 2026-12-29 UTC

Both `0.1.0.dev0` starting points passed the original six installations and audit checks. Neither shipped probe or review ledgers. The first two verifier tests failed before the script existed. All three original tests then passed, including rejection of changed archives. The RC1 build input digest was `0269e2d305bdef361c97954b6ba0b31242df55ca21397654af145c21006a0e77`.

Both runs used Linux, Python 3.12.14, pip 25.0.1, setuptools 84.2.1, wheel 0.48.0 and system Git 2.47.3. No personal histories, user installations, live integrations, WSL or published packages were tested.
