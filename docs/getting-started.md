# Your first local audit

[简体中文](getting-started_ZH.md) · [Install](../README.md) · [Examples](examples.md) · [Configuration](configuration.md)

Use the [README installation steps](../README.md) in a new Linux directory. Stay at the repository root with the virtual environment active. Check that `stillonpar --version` reports `0.1.0rc3`. The first exercise uses a transcribed contract with no Git or model invocation.

~~~bash
stillonpar --version
umask 077
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json
stillonpar audit --input acceptance/synthetic/evidence.json --format json > "$work/audit.json"
stillonpar audit --input acceptance/synthetic/evidence.json --format html --lang zh > "$work/audit.html"
printf '%s\n' "$work"
~~~

## Decide what to do

Open `audit.html` in the printed directory. Switch languages in the header and filter to `FIX`. Use the local terminal output to look up the original case ID. The default HTML withholds those labels.

| Case | Delivered D | Reviewed N | What to do |
|---|---|---|---|
| F01 | FAIL | FAIL | FIX · restore duplicate tags in order. |
| F03 | UNKNOWN | PASS | RECOVER · locate the missing delivery. Current success cannot reconstruct D. |
| F02 | FAIL | PASS | NOT_REPRODUCED · retain the historical failure and add a regression check. |
| F04 | PASS | PASS | PASS · accept the formatting change within this scope. |

## Check the installed tool against Git

Python and system Git are enough for this synthetic check. Inspect the preview before running the next two lines. The script runs only its bundled demonstration and collects a local aggregate. On WSL add `--require-wsl` to the run, as described in the [WSL guide](implementation/wsl.md).

~~~bash
python -I -B tools/wsl_trial.py --installed --preview
python -I -B tools/wsl_trial.py --installed > "$work/trial.json"
python -I -B tools/wsl_trial.py --check "$work/trial.json"
~~~

Expect four deliveries and one missing version among eight D/N mappings. The result measures the script on this host. It cannot establish user time saved. If a check fails, preserve the first error locally. Verify which Python and CLI you activated, available Git objects and time zone data. Do not send private logs.

## Move to your own evidence

1. Keep only authorized exports in a private directory outside the project. Follow [selection and approval](prepare.md) to link turns, map versions, inspect suggestions and record corrections.
2. Import independently collected outputs. A successful process cannot verify a clause by itself. Keep unknowns visible. Use [the audit guide](usage.md) to interpret conflicts.
3. For a dispute, first inspect the approved criteria and version excerpts. Then use [independent review](panel.md). For a repeatable comparison, start a separate [probe](probe.md) before collecting results.
