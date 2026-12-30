# ADR-0002 · Version a finding with its evidence

[简体中文](0002-candidate_ZH.md) · [Naming and scope](0001-name.md) · [Implementation](../evidence.md)

**Accepted for 0.1.0rc2 · 2026-12-29 UTC**

## Problem

A passing test can predate the last edit. A historical defect can disappear before review. An initial reviewer's allegation and a later adjudication can both be wrong. Combining these events in a single current status obscures what needs checking and why a result changed.

## Decision

1. Keep one installable, standard-library CLI. Audit uses selected, immutable observations. Probe holds the challenge fixed while measuring an implementer, reviewer or adjudicator separately. The Skill orchestrates these same commands. No resident process, background recording or code execution from evidence.
2. Expose independent axes of uncertainty. A known revision without an observation is unchecked. A range, incomplete reply or lost working state limits attribution. A passing typed comparison is local to its contract. A changed current specification requires a separately labeled check.
3. Require an affirmative scope choice before capture, trial or transfer. Use a private coordinator and projected role packets. Anonymization removes source fields but cannot remove every identifying clue. Programmatic validation checks format and binding. Humans remain responsible for relevance, authority and disclosure.
4. Keep first attempts, old graders, original opinions and dissent. Append corrections. A statistically unusual transition requests rechecking under matched conditions. Never infer backend identity or automatically demote a serious issue.
5. Keep the [frozen pilot](../research/holdout.md) at RC1. RC2 fixes overlapping session selection, partial grading and partial reviewer coverage. Additional spot checking uses a separate declared frame. Record replays on exposed material separately from new evidence.

6. Rebuild a linked review from the audit before freezing it. A private source map connects aliases to selected B and D content. Include only effective, approved clauses. A corrected D can differ from both the test commit and the current checkout. An unchanged file name cannot prove the content. Keep code and conversation excerpts subject to explicit operator review. Any missing explanation in a historical adjudication must be visible without changing the earlier receipt.
7. Report the number of comparable pairs separately from whether their entire window can support a change test. One mismatched client in eight pairs still leaves seven observed comparisons. Mixing clients or silently excluding missing observations would make the test hard to interpret.

## Consequences

Offline installations have no runtime SDK dependency. Version corrections can be verified without running a service. The cost is explicit preparation, local custody and a need to check aliases, coverage and handoff times. The [first results](../research/results.md) showed no speed gain. The [four-arm pilot](../research/adjudication.md) gave no accuracy gain for staged adjudication over single review. Recommend direct, evidence-backed checks and manual escalation of ambiguous cases. Revisit a default model step only with independent benefit, safety and cost evidence.
