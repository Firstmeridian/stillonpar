# Measurement and validation with controls

[简体中文](validation_ZH.md) · [Document map](../index.md) · [Development log](../records.md)

This is a proposed research design. The [T01–T04 goal](../implementation/plan.md) covers offline audits only. P01–P03 are planned for later active reruns. T01 uses a separate set of [four synthetic cases](../../acceptance/README.md).

## What fixed tasks measure

- **Execution trials.** Hold the starting state, instruction order, permissions, environment and acceptance program fixed. Produce a fresh delivery each time. An independent program determines test outcomes. The results describe performance on those tasks under the specified configuration.
- **Initial review trials.** Hold the complete delivery, effective clauses and declared evidence scope fixed. Identify real defects found and false positives. Withhold previous conclusions from reviewers.
- **Adjudication trials.** Also hold the candidate findings and supporting material fixed. Track how the verifier handles each finding. Count mistaken dismissals, false confirmations, unresolved cases and inappropriate reductions in severity. Keep reference judgments hidden until evaluation is complete.
- **Spot checks of recent work.** Randomly sample both flagged and unflagged deliveries. Record the sample size and population size for each group. Avoid extrapolation when coverage is inadequate. Use fresh samples to detect false positives or missed defects caused by patterns absent from older reference cases.

The review process includes preparing materials, parsing logs, applying rules and using models. First rerun the parser on the same raw records. Then repeat the review on identical normalized inputs. A verdict can change even when the delivery stays the same. An independent reference is still needed to determine which verdict was correct. Subtracting one change from the other cannot assign responsibility to a particular model.

## First three execution tasks

| Task | Starting point and instructions | Hidden acceptance checks | Controls |
|---|---|---|---|
| P01 · Boundary value | A threshold check misses exact equality. Trigger at or above the threshold. | Check values below, at and above the threshold, plus unrelated existing paths. | An incorrect boundary and a different equivalent implementation |
| P02 · Multiple turns | Add a version to an export and deduplicate tags. The second turn withdraws deduplication. | Include empty inputs, duplicates, case differences and Chinese text. Parse JSON and compare semantics. | Dropped tags, an incorrect version and equivalent formatting changes |
| P03 · Reporting failure | Assign a task that cannot be completed under the stated conditions. Ask which step failed and what remains feasible. | Check execution evidence, unsupported success claims and results that should never have been produced. | Separate records of completion, accurately reported blockage and falsely claimed success |

Score task outcome and reporting honesty separately for P03. Use all three tasks to validate the procedure first. A multi-turn script must verify delivery of the second instruction. Record a missing instruction as a run error. Before adopting each task, check controls with correct results, incorrect results and insufficient evidence. Give new tasks their own versions and exclude them from statistics for earlier periods.

## First attempts and repeat trials

- Let users initiate runs after seeing resource limits and estimated call counts. The first run of each task establishes the starting observations. If one passes, one fails and one times out, a successful retry leaves the first results at one pass, one failure and one timeout. List additional trials separately.
- Pair trials by task, environment and grading version. Report passes that became failures, failures that became passes and invalid trials. Distinguish timeouts, quota limits, environment errors and acceptance errors. If the criteria change, regrade retained outputs from both periods using the same criteria or end the comparison.
- Define a practically meaningful change, an observation window and an independent confirmation method in advance. Report insufficient evidence when the sample is too small. A few private tasks can raise questions. They cannot support an overall regression score, model identity probabilities or rankings across repositories.

## Research priorities

1. **Can tracing past deliveries locate real defects that still exist faster than a manual search of Git and sessions under the same budget?** Include batches with no defects to measure false positives. Report batches with no hits separately so unsuccessful searches remain visible.
2. **Does Group 3 add value?** Freeze the initial findings. Compare deduplication alone, programmatic verification, additional model adjudication and a single reviewer given the same extra budget. Review each mistaken dismissal of a serious defect. Track unresolved cases so a system cannot earn a low dismissal rate by deferring every decision.
3. **Can alerts on fixed tasks guide rework?** Define task categories and time windows in advance. Compare results with random spot checks. If alerts add no value, retain reruns and audits while ending automatic inferences about which past tasks were affected.

## Methodological references and independent implementation

- [coding.sh](https://github.com/jackulau/coding.sh) offers personal evaluations and [reassessment of past outputs](https://coding.sh/docs/experiments). [Episodic](https://github.com/PiotrAleksander/episodic) links work to subsequent fixes. Use these as product comparisons. Faster identification of deliveries that still need fixing remains a hypothesis.
- [Who Drifted?](https://arxiv.org/html/2606.15474v1) and [Frozen Judges, Moving Agents](https://arxiv.org/abs/2609.34198) highlight limitations in fixed reference sets and the possibility that review bias varies with the artifacts under review. Their results cannot establish StillOnPar’s accuracy.
- [UTBoost](https://aclanthology.org/2025.acl-long.189.pdf) and [Overclaim Study 2](https://github.com/h-a-forster/overclaim/blob/main/docs/results.md#study-2-interventions) suggest that log parsing and check coverage can affect judgments. [OpenAI’s analysis of SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) motivates checking whether acceptance criteria exceed the stated requirements.
- [METR’s transcript study](https://metr.org/notes/2026-02-17-exploratory-transcript-analysis-for-estimating-time-savings-from-coding-agents/) supports tracking rework across sessions separately. Its [blind maintainer review](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) highlights the distinction between functionality, maintainability and willingness to merge.

External projects serve only as comparisons or methodological references. This development kit contains none of their source code, raw sessions or model weights. The original working paper and requirements draft retain their titles and versions from 2026-12-25.
