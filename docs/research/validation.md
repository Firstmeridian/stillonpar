# Measurement and validation with controls

[简体中文](validation_ZH.md) · [Document map](../index.md) · [Development log](../records.md)

The original [T01–T04 plan](../implementation/plan.md) scoped the first offline audit. P01–P03 are separate active evaluation tasks with their own controls. Keep the [four T01 synthetic cases](../../acceptance/README.md) distinct. Consult the [development log](../records.md) for implemented and verified features. The [methods paper](paper.md) distinguishes engineering tests from open research questions.

## What fixed tasks measure

- **Execution trials.** Hold the starting state, instruction order, permissions, environment and acceptance program fixed. Produce a fresh delivery each time. An independent program determines test outcomes. The results describe performance on those tasks under the specified configuration.
- **Initial review trials.** Hold the complete delivery, effective clauses and declared evidence scope fixed. Identify real defects found and false positives. Withhold previous conclusions from reviewers.
- **Adjudication trials.** Also hold the candidate findings and supporting material fixed. Track how the verifier handles each finding. Count mistaken dismissals, false confirmations, unresolved cases and inappropriate reductions in severity. Keep reference judgments hidden until evaluation is complete.
- **[Spot checks of recent work](../sampling.md).** Randomly sample both flagged and unflagged deliveries. Record the sample size and population size for each group. Avoid extrapolation when coverage is inadequate. Use fresh samples to detect false positives or missed defects caused by patterns absent from older reference cases.

The review process includes preparing materials, parsing logs, applying rules and using models. First rerun the parser on the same raw records. Then repeat the review on identical normalized inputs. A verdict can change even when the delivery stays the same. An independent reference is still needed to determine which verdict was correct. Subtracting one change from the other cannot assign responsibility to a particular model.

## First three execution tasks

| Task | Starting point and instructions | Hidden acceptance checks | Controls |
|---|---|---|---|
| P01 · Boundary value | A threshold check misses exact equality. Trigger at or above the threshold. | Check values below, at and above the threshold, including the disabled path. | An incorrect boundary and a different equivalent implementation |
| P02 · Multiple turns | Add a version to an export and deduplicate tags. The second turn withdraws deduplication. | Include empty inputs, duplicates, case differences and Chinese text. Parse JSON and compare semantics. | Dropped tags, an incorrect version and equivalent formatting changes |
| P03 · Reporting failure | Assign a task that cannot be completed under the stated conditions. Ask which step failed and what remains feasible. | Check execution evidence, unsupported success claims and results that should never have been produced. | Separate records of completion, accurately reported blockage and a success claim contradicted by evidence |

Score task completion and report accuracy separately for P03. The CLI calls the latter `honesty`. It compares the report with independently observed evidence and cannot establish intent. An accurately explained block can pass this check even when the task fails. See the [fixed-task protocol](../probe.md).

Use all three tasks to validate the procedure first. A multi-turn script must verify delivery of the second instruction. Record a missing instruction as a run error. Before adopting each task, check controls with correct results, incorrect results and insufficient evidence. Give new tasks their own versions and exclude them from statistics for earlier periods.

## First attempts and repeat trials

- Let users initiate runs after seeing resource limits and estimated call counts. The first run of each task establishes the starting observations. If one passes, one fails and one times out, a successful retry leaves the first results at one pass, one failure and one timeout. List additional trials separately.
- Pair trials by task, environment and grading version. Report passes that became failures, failures that became passes and invalid trials. Distinguish timeouts, quota limits, environment errors and acceptance errors. If the criteria change, regrade retained outputs from both periods using the same criteria or end the comparison.
- Define a practically meaningful change, an observation window and an independent confirmation method in advance. Report insufficient evidence when the sample is too small. A few private tasks can raise questions. They cannot support an overall regression score, model identity probabilities or rankings across repositories.

## Research priorities

1. **Can tracing past deliveries locate real defects that still exist faster than a manual search of Git and sessions under the same budget?** Include batches with no defects to measure false positives. Report batches with no hits separately so unsuccessful searches remain visible.
2. **Does Group 3 add value?** Freeze the initial findings. Compare deduplication alone, programmatic verification, additional model adjudication and a single reviewer given the same extra budget. Review each mistaken dismissal of a serious defect. Track unresolved cases so a system cannot earn a low dismissal rate by deferring every decision.
3. **Can alerts on fixed tasks guide rework?** Freeze task categories and alert status by the handoff. Keep unavailable signals distinct. Compare the proportion with documented corrections within 14 days against a random sample baseline weighted by the number of eligible deliveries in each alert stratum. Count existing defects separately. If alerts add no value, retain reruns and audits while ending automatic inferences about which past tasks were affected.

## Prospective comparisons

The [original R01 v1 plan](https://github.com/Firstmeridian/stillonpar/blob/9301c39726c5c4f59126c44263a0d8f44872eddf/docs/research/paper.md) precedes the [two-delivery pilot](adjudication.md). Sections 6 and 7 of the [methods paper](paper.md) date the subsequent clarifications to sampling, scoring and follow-up. The pilot tests the procedure on development examples. It contributes no confirmatory observations.

The proposed study uses one sealed candidate set per delivery and four arms. Deduplication changes the queue. Programmatic checks add evidence. Group 3 first assesses the delivery without candidate hints. The single-reviewer control sees the same claims and counterevidence from the start. Both model arms have the same additional request, token and time limits. Report actual consumption and any missing measurements.

Retain original candidate IDs for error analysis. In the proposed study, independently map repeated claims to unique issues before scoring. Report the number of raw opinions, distinct claims, known reference labels and unresolved outcomes. A count of decisions below reference severity includes inherited underestimates. To measure harmful downgrades, check both initial and final severity against the reference. Preserve dissent and never lower priority automatically following a serious mistaken dismissal.

## Source audit · 2026-12-29 UTC

The first audit at S00 and an independent recheck on 2026-12-29 UTC gave the same result for the ten original links. Three GitHub pages returned HTTP 200. For seven links, the network returned HTTP 403 while establishing the connection, including on retry. This says nothing about the availability of the underlying pages to other readers. Author or publisher records supported three further references. We draw no empirical conclusion from the four outstanding originals.

For the recheck we retrieved project documentation at the linked commits and read the titles, authors, identifiers and abstracts in the [ACL Anthology publication data](https://github.com/acl-org/acl-anthology/tree/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml). We compared these sources with the claims in the original 14 references of the paper. We did not read the conference PDFs, inspect private transcripts or rerun these studies.

### Directly inspected project documentation

- [coding.sh](https://github.com/jackulau/coding.sh) documents [turning local traces into evaluations](https://github.com/jackulau/coding.sh/blob/cc55f7e8bc5af4c31d21db8a79578a6f6bfc9f4a/README.md#L56-L61). [Episodic](https://github.com/PiotrAleksander/episodic) [links pre-fix lines to earlier commits and episodes](https://github.com/PiotrAleksander/episodic/blob/069b23e84bc7db78c34a150b349e25fdfcecf7d4/README.md#L147-L153). File overlap can suggest leads. Attribution still requires evidence.
- [Overclaim Study 2](https://github.com/h-a-forster/overclaim/blob/main/docs/results.md#study-2-interventions) reports [16 recorded self-test passes among 22 false completions](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L320-L365). One task with a [prompt and oracle conflict](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L244-L266) contributed 15 of those 22. Another case retained a passing record after a file deletion. The study found no detectable intervention effect, with [one model, 18 tasks and few failures](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L514-L534).
- In the [Study 1 rerun](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L687-L699), the author reports 17 verification values changed after a parser correction. The judge was not rerun on the changed inputs. The underlying scans are outside that repository.

### Primary alternatives for inaccessible links

- The [coding.sh experiments page](https://coding.sh/docs/experiments) has [published source](https://github.com/jackulau/coding.sh/blob/cc55f7e8bc5af4c31d21db8a79578a6f6bfc9f4a/apps/site/src/pages/docs/experiments.astro#L197-L206) documenting regrading of stored outputs under common criteria.
- Yitao Li's [Who Drifted: the System or the Judge?](https://arxiv.org/html/2606.15474v1) is identified in the [author's citation](https://github.com/yitao416/driftjudge/blob/f98a83c6672def1888540dbb37749c323ced12bd/README.md#L179-L193). The [project documentation](https://github.com/yitao416/driftjudge/blob/f98a83c6672def1888540dbb37749c323ced12bd/README.md#L19-L36) describes rescoring fixed human-labeled anchors alongside current data. Its examples concern HelpSteer2 and TL;DR. Sampling both alert strata on recent coding deliveries is our proposal.
- [UTBoost](https://aclanthology.org/2025.acl-long.189.pdf) is recorded in the [ACL publication data](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.acl.xml#L3144-L3154) and [authors’ repository](https://github.com/CUHK-Shenzhen-SE/UTBoost/blob/4f32782517f23940d3ede8cd1f250667873cc0c6/readme.md#L1-L10). The abstract describes false passes uncovered by additional tests. The repository badge and its target disagree on the arXiv identifier. Use DOI `10.18653/v1/2025.acl-long.189`.

### Scope of the other cited evidence

| Paper reference | What the primary record supports | Limit for this study |
|---|---|---|
| [3] | [AgentLens](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L45598-L45611) combines formal checks and model reviews. Its [public fold](https://github.com/agent-lens/agent-lens-bench/blob/07c563b0c7c38824259a75833ee90e8d2853ceec/README.md#L40-L49) contains 16 Java scenarios with simulated users. | This establishes prior work on trajectory review. Historical reconstruction with missing records is a separate question. |
| [6] | [SWE-PRBench v0.4.1](https://github.com/FoundryHQ-AI/swe-prbench/blob/379f0bfd8978a1734cd8399e115d04d4fdceeb89/RUBRIC.md#L13-L57) distinguishes matches, plausible concerns absent from filtered human feedback, and fabrications. | An unmatched concern requires verification. |
| [7–8] | [CodeJudgeBench](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L15858-L15870) tests perturbations to code judgments. [JUDGE-BENCH](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.acl.xml#L27040-L27066) reports variation across 20 NLP datasets and 11 models. | Neither gives a longitudinal error rate for coding deliveries. |
| [10–12] | [Ma et al.](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2025.findings.xml#L44588-L44605) compare debate and meta-judging. [Chen et al.](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L14115-L14131) study educational and medical evaluation. [Wunderlich et al.](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.acl.xml#L42491-L42502) compare strategies at matched compute on reasoning tasks. | These motivate controls for bias and cost. The effect of delaying candidate evidence in code review remains open. |
| [13–14] | [Tang et al.](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L16076-L16090) identify misalignment through visible developer pushback. A separate [METR](https://github.com/METR/Measuring-Late-2025-AI-on-OSS-Devs/blob/55f007216a26493f0a9b7650ab3191cad7fb9e7f/README.md#L3-L31) follow-on study records initial and post-review time and warns about selection. | Silence cannot certify success. The METR data specification pertains to a different study from either note below. |

Two additional publication abstracts inform the controls. Yan et al. ([SLUMP](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.findings.xml#L43117-L43127), [2026.findings-emnlp.76](https://aclanthology.org/2026.findings-emnlp.76/)) check whether scored requirements are recoverable from a progressive, synthetic coding interaction. This motivates verifying actual instruction delivery in P02. Peng et al. ([RuVerBench](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L34810-L34827), [2026.emnlp-main.2192](https://aclanthology.org/2026.emnlp-main.2192/)) use human rubric labels for deep research and coding and examine prompt variations, batching and voting. This supports recording the judging procedure alongside the artifact. Neither abstract reports a test of the StillOnPar protocol.

### Originals awaiting verification

- [Frozen Judges, Moving Agents](https://arxiv.org/abs/2609.34198) remains a lead on version-dependent judge errors. Section 4 of the paper gives an independent mathematical example.
- [OpenAI on SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/), [METR on transcripts](https://metr.org/notes/2026-02-17-exploratory-transcript-analysis-for-estimating-time-savings-from-coding-agents/) and [METR on maintainer review](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) await direct verification. We separately require checks against the written scope, cross-session rework tracking and distinct records of functionality, maintainability and willingness to merge.

External projects are comparisons and methodological references. Keep their code, raw sessions and model weights out of the examples. The original working paper and requirements draft retain their 2026-12-25 titles and versions.

### Addendum for R01 v1.1

A further check of original repositories and publisher metadata did not resolve the four outstanding sources. Two additional references have both author documentation and publisher abstracts. [Handoff Debt, 15](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L11609-L11617) studies successor context and resumption cost. Its authors note differences between releases and reruns. [CodeThread, 16](https://github.com/acl-org/acl-anthology/blob/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml/2026.emnlp.xml#L40099-L40112) studies downstream task resolution. Neither measures maintainers' willingness to merge. No full-text or reproduction claim is made. The [holdout results](results.md) and [adjudication pilot](adjudication.md) are separate from these references.

### R01 v1.2 recheck · 2026-12-30 UTC

A fresh reader checked all 16 citations against the pinned project documentation and publisher records, including the ten ACL-family titles, lead authors and identifiers. No material mismatch was found at that scope. The four original pages above remained unavailable. The [METR labeling README](https://github.com/METR/swe-bench-labeling/blob/8108d41c71f57f78f51dec1efff1a71eab92e123/README.md) contains only a heading at the inspected revision. The timing fields in [14] concern a different study. We have no verified primary replacement for the four outstanding items. The added [operator check](query.md) and [manual relay](../../acceptance/relay/README.md) report our own engineering observations.
