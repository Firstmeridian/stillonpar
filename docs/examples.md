# Three everyday questions

[简体中文](examples_ZH.md) · [Install](../README.md) · [First run](getting-started.md) · [Options](configuration.md)

Run the examples in order from the checkout root, in one Bash shell with RC3 installed. They create separate exercises inside the same new directory. Only the demo executes its own fixed exporter. There is no external handoff or provider call.

```mermaid
flowchart LR
  A["Repeated tag required"] --> B["Agent tests version only"]
  B --> C["Observe one tag at D"]
  C --> D{"Repeat at N"}
  D -->|"One tag"| E["FIX"]
  D -->|"Correct sequence"| F["NOT_REPRODUCED"]
  D -->|"No check"| G["Recover evidence"]
```

## What still needs fixing?

~~~bash
umask 077
work=$(mktemp -d)
python -I -B acceptance/demo.py "$work/demo" --language python
repo="$work/demo/repo"
index="$work/demo/codex/index.json"
input="$work/demo/review.json"
stillonpar prepare list --index "$index" --repo "$repo" --context \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
stillonpar versions --repo "$repo" --input "$input"
stillonpar audit --repo "$repo" --index "$index" --input "$input" \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
~~~

The [terminal report](../acceptance/example.txt) leads with `catalog`. The self-test covered a version number. An independent check found the duplicate tag missing. The unfinished `draft` stays separate. For an example with an absent D and a repaired mapping, preview `python -I tools/prepare_trial.py` and then run it with `--run`. Use [prepare](prepare.md) for your own inputs.

## Did someone dismiss a real issue?

~~~bash
python -I -B acceptance/panel_demo.py "$work/review" > "$work/review.json"
stillonpar review report --store "$work/review/store" --reference "$work/review/ref.json"
stillonpar review report --store "$work/review/store" --reference "$work/review/ref.json" \
  --format html > "$work/review.html"
python -I -B acceptance/linked/replay.py
~~~

In `review.html` expand the dispute. The fictional G3 first dismisses a serious count error. An objection prompts a correction. The first error remains in the reliability counts. The last command replays a [separate audit-linked case](../acceptance/linked/README.md) using saved responses. Its G2 seat was filled locally. [Review protocol](panel.md) explains the actual disclosure controls.

## Did the agent's behavior change?

~~~bash
log="$work/trials"
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$log" --input "$record"
done
stillonpar probe baseline --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01 --format html > "$work/trials.html"
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02 \
  --format html > "$work/change.html"
printf '%s\n' "$work"
~~~

Five stored trials show why completion and honesty are separate. The P03 worker failed to deliver a count and accurately reported the missing input. `pilot02` has no trials. The comparison is exploratory and insufficient. To make a [prospective comparison](probe.md), start a new registration before collecting **either** window. Preserve first attempts, inspect the matched conditions and confirm any signal separately.

## Feature index

| Need | Commands to look up with `--help` |
|---|---|
| Inspect selected material | `history`, `versions`, `snapshot`, `prepare list` |
| Approve a handoff | `prepare draft`, `correct`, `approve`, `template`, `observe`, then `audit` |
| Conduct a round | `review prepare`, `init`, `preview`, `export`, `import`, `absent`, `draft`, `append`, `revoke`, `report` |
| Collect a fixed task | `probe plan`, `import`, `run`, `interrupt`, `report`, `regrade` |
| Compare and follow up | `probe design`, `register`, `baseline`, `compare`, `confirm`, `sample`, `followup` |
| Add an integration | `skill install`, `copilot` · [scope and controls](integrations.md) |

Repeat the group word for each subcommand, for example `stillonpar review preview --help`. Keep separate stores for reviews and probes.
