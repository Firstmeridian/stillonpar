# Spot-check recent deliveries

[简体中文](sampling_ZH.md) · [Fixed trials](probe.md) · [Study design §7.2](research/paper.md)

Do confirmed declines identify deliveries that later need correction? Sample both flagged and unflagged work to find missed defects too. Flags come from fixed trials. The results cannot measure a delivery reviewer's false-positive rate. These commands read explicit local JSON files. They do not inspect repositories, execute evidence, call a provider or need a trial store.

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
