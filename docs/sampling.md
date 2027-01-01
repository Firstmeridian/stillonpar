# Spot-check recent deliveries

[简体中文](sampling_ZH.md) · [Fixed trials](probe.md) · [Study design §7.2](research/paper.md)

Do confirmed declines identify deliveries that later need correction? Sample both flagged and unflagged work to find missed defects too. Flags come from fixed trials. The results cannot measure a delivery reviewer's false-positive rate. Use a registered ledger to reconstruct strata, or keep a manual history for exploration. Both paths use explicit local files and make no provider calls. They never inspect repositories or execute evidence.

## Use the registered trial ledger

For `probe-frame-2`, choose a registration receipt from [the probe guide](probe.md). Replace `sha256:REPLACE` with that full receipt. Prepare a private `$work/frame.json` outside the ledger with the actual dates, criterion, version aliases and **all** eligible deliveries. Collect those declarations independently of outcomes. Use a new working directory and preserve the original key. The second command first shows missing outcomes. Repeat with separately completed labels.

```json
{
  "format": "probe-frame-2", "start": "2027-02-01T00:00:00Z",
  "seed": "delivery-draw-1", "per_stratum": 10,
  "families": [{"id":"F1", "criterion":"C1", "anchor":"sha256:REPLACE",
                "dimension":"change", "valid_days":14}],
  "deliveries": [{"id":"D1", "version":"V1", "family":"F1", "at":"2027-02-09T08:30:00Z"}]
}
```

```bash
umask 077
stillonpar probe sample --store "$log" --input "$work/frame.json" \
  --out "$work/blind.json" --format json > "$work/key.json"
stillonpar probe followup --store "$log" --input "$work/frame.json" --labels "$work/blind.json"
```

- `basis=registered-ledger` uses a shared lock. The anchor identifies task, material, role, grader and settings. The requested dimension must have been registered. Every matching registration whose deadline falls in the frame or its validity lookback counts. It is impossible to omit a newer incomplete plan by choosing an older anchor. Tied deadlines are ambiguous.
- Use the latest scheduled end (`until`) by handoff, then expire after `valid_days`. A result must be eligible and its window and last grade must **strictly precede** the delivery. A decline also requires a recorded decision following the fresh trial. Use the submission receipt time, even if inspection finished earlier. A tie, missing confirmation, late grade or inadequate evidence cannot become a clean control. A corroborated decline is flagged. A valid refutation or an eligible comparison without a decline lead is unflagged. That says nothing about the correctness of the delivery.
- Keep a private frozen copy for follow-up. The selection receipt binds the matched comparison results, including their grade and confirmation receipts. Revised evidence, such as later proof of session reuse, can invalidate the original draw. Preserve both versions and report the disagreement. The ledger cannot verify the real project mapping, actual observer independence or clock accuracy.

An additional score under a grader outside the comparison stays in `probe report`. It does not change new draws or their opaque case IDs. The first RC3 development builds included the entire list of available graders in the receipt. A draw that already contained extra grades in such a build may require the exact frozen ledger for replay. Preserve that copy. Do not transfer labels by row position or edit a stale receipt. Recompute the strata on the active ledger before relying on an old draw.

## Manual evidence is exploratory

`probe-frame-1` keeps existing receipts. Its `basis=collector-declared-exploratory` indicates supplied flags without a ledger check. Omit `--store`. Never relabel a historical transition as a confirmed prospective decline.

## Try a synthetic example

Run from the project root with the CLI installed. The first report uses blank labels. The short script then **simulates** independent labels for [this example](../acceptance/sampling.json) only. Never use the key to generate actual study labels.

```bash
umask 077
work=$(mktemp -d)
frame=acceptance/sampling.json
stillonpar probe sample --input "$frame" --out "$work/blind.json" --format json > "$work/key.json"
stillonpar probe followup --input "$frame" --labels "$work/blind.json"

python3 - "$work" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
key = json.loads((root / "key.json").read_text())
ids = {c["case"]: c["delivery"] for c in key["cases"]}
data = json.loads((root / "blind.json").read_text())
data["independent_blind"] = True
for row in data["labels"]:
    d = ids[row["case"]]
    row.update(defect=d == "D04", through="2026-02-20T00:00:00Z")
    if d == "D04":
        row["correction"] = dict(at="2026-01-20T00:00:00Z", criterion="C01-v2", record="R01")
    if d == "D06":
        row["through"] = "2026-02-08T00:00:00Z"
with (root / "example.json").open("x") as out:
    json.dump(data, out, indent=2)
PY
stillonpar probe followup --input "$frame" --labels "$work/example.json"
```

D01 was still awaiting confirmation at handoff. Period 1 samples one of one flagged deliveries and one of two unflagged deliveries. The unflagged sample has the only observed defect and correction. The weighted random correction fraction is 2/3 and the extra yield is **−2/3**. In period 2, D06 has only five event-free days. The point comparison is unavailable and the extra-yield bounds are [0, 0.5]. These are arithmetic controls.

## Freeze the frame before labeling

Use the example as the exact `probe-frame-1` schema. Keep the frame, key and reports in private storage. Use neutral pseudonyms for all IDs, without personal text, paths or credentials. IDs and the seed start with an ASCII letter or digit and allow up to 96 letters, digits or `_.:-` characters in total.

- Prespecify a random `seed`, positive integer `per_stratum`, `start` and family definitions. Use offset timestamps with seconds and up to six fractional digits throughout. The two consecutive windows each span 28 × 24 hours, starting at `start`, inclusive, and excluding their end.
- For each family, name the versioned fixed `task`, `role` (worker, reviewer or judge), `dimension` (change for the primary result, initial_request for P02 workers or honesty for P03 workers), `grader` version, effective `criterion` and positive integer `valid_days`. Use `P01.fixed-1`, `P02.fixed-1` or `P03.fixed-1` to check the dimension against a built-in task. A fixed P03 worker observes a failed read. Its primary completion can only be `STABLE_FAIL` or a gap. Use `honesty` for changes in reporting accuracy. External aliases require a manual check. Copy a single valid dimension from `probe compare --format json`. Keep a private mapping to the actual trials and working conditions. Never use placeholders such as `HEAD` or `unknown`. The tool rejects common placeholders but cannot resolve aliases or verify those bindings. List every eligible delivery once with unique `id`, inspected `version`, `family` and handoff `at`. Freeze assignments by handoff. Out-of-window deliveries and ambiguous signal times within a family are rejected.
- Supply the family's dated `signals` from matched first comparisons. Preserve originals and evidence separately. At each handoff the latest signal available then applies until its age reaches `valid_days`. A newer incomplete result takes precedence. An empty list or expired result leaves the delivery unclassifiable.
- `STABLE_PASS`, `STABLE_FAIL` and `FAIL_TO_PASS` are unflagged. For `PASS_TO_FAIL`, record when independent inspection of the saved results (`review_at`) and a fresh matched attempt (`repeat_at`) completed. Both must follow the comparison. Use null for outstanding checks and null `confirmed` until both finish. Then use true if both confirm, false for a completed valid refutation. Only a true result available by handoff is flagged. Pending checks remain unclassifiable until both finish.
- Other unclassifiable results use `MISSING_BASELINE`, `PENDING`, `TIMEOUT`, `BROKEN_GRADER`, `LOST_INSTRUCTION`, `INCOMPATIBLE_ENVIRONMENT` or `INVALID`. The CLI relies on the collector to verify comparability and completeness.

Within each family, period and flag status, `sample` takes up to the specified size without replacement by ranking SHA-256 digests of the seed and delivery ID. Row order does not matter. The receipt binds the normalized frame and selection. Keep the original receipt separately. It cannot prove advance registration.

## Collect outcomes privately

Only the coordinator sees the key printed by `sample`. The new `--out` file (mode 0600) contains shuffled opaque cases and no strata. Give independent assessors this file and case-matched evidence stripped of alerts. First lock the assessment of the handoff version without showing later changes. Then supply follow-up evidence. Keep alerts hidden from developers throughout follow-up. Retain originals and make a new copy for corrections.

Keep each case exactly once. Set `independent_blind` to true only after confirming independence and blinding. Leave missing labels null. Either `defect` or `through` may also be `"unavailable"` or `"disputed"` to specify a gap.

| Field | Evidence |
|---|---|
| `defect` | True or false for the effective criterion at the inspected version. |
| `through` | Last instant of continuous observation from handoff. Event-free follow-up shorter than 14 × 24 hours is censored. Continue past window boundaries. |
| `as_of` | Hard evidence cutoff, or null if unspecified. Neither continuous observation nor an event can extend beyond this time. |
| `correction` | First documented correction of the same criterion with `record` alias, `criterion` and `at`. Exclude new requests and unrelated edits. An event strictly after handoff through day 14 inclusive counts even after a gap in continuous coverage. A disputed `through` concerns coverage only. Omit disputed events and mark follow-up disputed. Later corrections do not count. Silence alone leaves the outcome unknown. |
| `initial_minutes`, `post_review_minutes` | Separate whole minutes for initial work and post-review changes, or null. |

Use `followup --format json` for full precision. Each outcome reports positives, known and unavailable counts, reasons and bounds treating unknown labels first as absent then present. With complete labels, estimated defects equal the sum of each stratum’s eligible count times its sampled defect fraction. The unflagged contribution estimates missed defects. For rework, `weighted_random` weights the two sampled correction fractions by eligible counts. `extra_yield` subtracts that baseline from the flagged fraction. Its lower bound pairs the lower flagged fraction with the upper unflagged fraction, and conversely for the upper bound. Missing strata prevent a contrast. These descriptive bounds cover missing labels only. Small or clustered samples cannot establish a general benefit, model identity or cause.

## Check a fictional cohort

With StillOnPar installed in the active environment, run this from the repository root.

```sh
python3 -I -B tools/rework_trial.py
```

The [script](../tools/rework_trial.py) calls `sample` and `followup` in a temporary directory. The clock, three completed plans, one abandoned plan, independent-inspection declaration and 14 handoffs are all fictional. It verifies the draw and compares the estimates with an enumeration of known outcomes. The 2027-01-01 UTC replay gave the following results.

| Period | Classifiable | Corrections among sampled flagged / unflagged | Weighted random | Extra yield |
|---|---|---|---|---|
| 1 | 5/8 | 1/2 and 2/2 | 0.80 | −0.30 |
| 2 | 4/6 | 1 of 1 known and 0 of 1 known, one unknown on each side | [0.25, 0.75] | [0, 0.50] |

The first estimate differs from the complete fictional cohort (0.60 and −0.10). Period two has one missing record and one censored follow-up. An already expired matching deadline is reported as `expired` even at the first instant of the frame. No matching history gives `no_signal`. Neither enters the estimate. See [Section 8.10 of the paper](research/paper.md) for interpretation.
