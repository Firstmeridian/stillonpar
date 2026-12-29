# Offline upgrade trial

[简体中文](upgrade_ZH.md) · [Installation](../../README.md) · [Audit](../usage.md) · [Skill](../integrations.md) · [Log](../records.md)

Use a trusted Linux checkout with the two local commits below. Run from its root with Python 3.11+, venv, pip 23+, setuptools 77+, wheel, system Git and IANA time zone data already available. The [trial](../../tools/upgrade_trial.py) builds and runs code from both pinned archives and the current working tree. It accepts no revision arguments. A missing commit or mismatched archive stops the trial before any build. It never fetches history or substitutes `HEAD`.

```sh
python3 -I -m unittest discover -s tests -p test_upgrade_trial.py -v
python3 -I tools/upgrade_trial.py
```

The first command checks the verifier without requiring project history. Normal `tools/verify.py` runs those tests even in a shallow clone. Run the second command separately for the actual upgrades. It disables pip indexes, caches and build isolation, uses a temporary home and removes the temporary installations on exit. No host-wide network isolation is assumed.

## Results · 2026-12-29 UTC

Both starting points use `0.1.0.dev0`. Each gets its own build directory and empty virtual environment. The trial installs the historical wheel, upgrades to the candidate wheel with `--upgrade`, then uses `--force-reinstall` on that same wheel. All six installations passed version checks and `pip check`.

| Historical source | Precision control at D before upgrade | After upgrade | After reinstall |
|---|---|---|---|
| Handoff `f75057c615e389b98d41b676ebb3e8369d0db0e3` | PASS (false pass) | UNKNOWN | UNKNOWN |
| Merged main `3e752a65166f063f19af6700e851567c63cf0c48` | UNKNOWN | UNKNOWN | UNKNOWN |

The precision control compares an observed array containing `1e-999` against `[0.0]`. The first handoff rounded the observation to zero. The candidate preserves uncertainty. A separate observation of `[0.0]` at N passed throughout.

- The archived Python demo generated one synthetic Git repository and a `review-1` file per upgrade path. All four `example-1` cases and the five review actions survived both operations. For both audits, `history` and `versions`, terminal bytes matched and existing JSON keys, types, values and array order survived. Additional JSON fields are allowed. The input files and synthetic repository bytes stayed unchanged.
- A preview followed by confirmation installed both Skill files in a temporary directory. After reinstallation the same operation returned `unchanged`. Both copies matched the candidate source byte for byte.

The first two verifier tests failed because the script was absent. All three now pass, including rejection of changed archive contents. The recorded run used Linux, Python 3.12.14, pip 25.0.1, setuptools 84.2.1, wheel 0.48.0 and system Git 2.47.3. The trial prints a SHA-256 digest over sorted relative filenames, each followed by a zero byte and the raw SHA-256 digest of that file. The `0.1.0rc1` build inputs for this run had digest `0269e2d305bdef361c97954b6ba0b31242df55ca21397654af145c21006a0e77`. Rerun after source changes.

These checks cover synthetic historical audits only. Neither starting point shipped probe or panel ledgers. No personal histories, in-place user installations, live integrations, WSL or published packages were tested.
