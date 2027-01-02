# ADR-0004 · Register a comparison separately from freezing its baseline

[简体中文](0004-comparison_ZH.md) · [Probe guide](../probe.md) · [Evidence rules](../evidence.md) · [ADR-0002](0002-candidate.md)

**RC3 implementation · 2026-12-31 UTC**

## Problem

In the [sixteen-import control](../../tests/test_probe_registration.py), all eight earlier trials pass and all eight later trials fail. Freezing the earlier records after seeing both sets let `matched-8` request a decline recheck with two-sided sign p = 0.0078125. That number assumes a fixed comparison. Choosing the split, outcome or grading rule after seeing the answers breaks the assumption.

Checking just file timestamps would conflate import with observation. Requiring one declaration of intent at comparison time would still allow choice after collection. Disabling all analysis of old records would lose useful descriptive evidence.

## Decision

1. `probe-comparison-1` fixes one task and role, material, ordered periods within two time windows, grader, conditions, outcomes, thresholds, multiplicity rule and confirmation procedure. The local ledger records registration before collection. Each baseline freeze receives a separate receipt. Subsequent trials bind the plan and the ordered baseline receipts available when recorded.
2. `matched-9` checks event positions and offset-aware observation, import, finish, grade and freeze times. A retrospective selection and an unknown freeze order have distinct labels. Both retain transitions, exclusions and net change. Neither can issue a recheck or a test probability. Regrading never replaces a saved score or moves a receipt earlier.
3. Test the complete declared roster once. Rereading the same first attempts adds no observations. Use two-sided exact conditional sign tests on discordant pairs, at least eight complete pairs, and absolute net change of at least 25 percentage points. Number plans from one in each ledger. Allocate the kth plan a fraction `1/(k(k+1))` of 0.05 and divide it equally across its declared dimensions. The fractions sum to one by telescoping. Bonferroni bounds the probability of any false rejection in that ledger if the individual tests are valid. Dropped plans keep their share. No adjustment spans separate stores.
4. A recheck is a lead. A local checkpoint binds the exact lead and grade receipts before independent inspection and a fresh matched trial. `probe-confirmation-1` records a named reviewer's declaration, an evidence reference and the inspection time. After the repeat, the confirmation event binds that form to the first repeat's grade receipt. A result in the expected direction and a supporting inspection can corroborate the lead. Neither changes its original p-value.

For a registered test and its first repeat, recompute the declared grade from the retained prompts, delivery receipts, answers and process evidence. Require agreement with the saved score. A contradictory answer can coexist with a consistent chain of checksums. Keep the original score visible, withhold the test or confirmation and investigate the discrepancy. A malformed score cannot provide trial metadata or arbitrary fields for display.

For each selected receipt, compare its timestamp with the latest dated receipt **anywhere earlier in the same ledger**. A retry does not enter the sign test, but its receipt can contradict a later event. Reject a backdated registration, checkpoint or independent submission before writing. Read older ledgers without modifying them. A backdated baseline lock cannot establish its order. If only a confirmation receipt is affected, retain the original lead and withhold corroboration. This prevents a later submission from flagging a delivery that predates it.

A retry can also contradict its own receipt even when the ledger clock never goes backwards. In the selected periods a recorded start cannot follow the opening receipt. If duration is known, the resulting end cannot follow the import or finish receipt. A contradiction in the repeat period blocks confirmation only. Keep even contradictory older checkpoints readable. Append no new decision on that evidence. A repeat collected before the checkpoint permanently prevents confirmation of this lead. Mark it insufficient and plan a separate comparison.

**Eligibility on replay · 2027-01-02 UTC.** An absent or unreadable collection clock cannot prove the order of a retry. Lists of omissions such as `N/A, TBD` cannot identify sessions or establish matching conditions, reviewer identity or an inspection reference. Check historical receipts against their original prefix before applying today's evidence checks. A stored grade, checkpoint or confirmation remains in the record even if it no longer qualifies. Use current eligibility for [sampling](../sampling.md). The task grader and sign test are unchanged.

## Consequences

Original ledgers remain readable. A new registration adds event kinds earlier clients do not understand. Retain a private copy before appending and use the matching client for replay. An unsupported or corrupt chain must be investigated from saved receipts. Do not repair it by reconstructing dates or replacing missing attempts.

Independent pairs, authentic clocks, complete imports and reviewer isolation remain collector responsibilities. A private hash chain cannot authenticate a writer or rule out a rewritten or truncated store. Several tasks or aliases can share a provider or error source. One repeat provides a check on the lead and cannot establish a population change. Revisit these choices before spanning ledgers, permitting interim tests or automating recommendations. The [longitudinal study](../research/paper.md) still requires independent field evidence.
