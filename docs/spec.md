# Product requirements and acceptance criteria for the first release

[简体中文](spec_ZH.md) · [Document map](index.md) · [Development log](records.md)

[ADR-0001](decisions/0001-name.md) records the agreed name, three areas of work and limits on what the evidence can establish. [ADR-0002](decisions/0002-candidate.md) explains the separation of observations, trials and reviewer opinions in RC2. RC3 adds [delivery timing](decisions/0003-cutoff.md) and [comparison eligibility](decisions/0004-comparison.md). The [architecture](architecture.md) shows how one evidence core serves two modes and four responsibilities.

The Linux CLI can audit selected Codex history with independent observations, or run fixed probes without an audit. Offline [HTML reports](configuration.md) project the same judgments with private labels hidden by default. See [audit](usage.md), [fixed tasks](probe.md) and [independent reviews](panel.md) for the supported contracts. Check each [acceptance gate](implementation/plan.md) separately. Model integrations remain experimental.

## Who will use StillOnPar?

The first users are individual developers who regularly deliver software using Codex and Git locally. A short report leads with recommended actions. Maintainers can inspect the basis for each judgment. Researchers can export structured results for repeatable analysis. All three views use the same evidence. The [holdout report](research/results.md) covers public ListCove artifacts and two revisions of each of five public ignore templates. ListCove runtime behavior remains unverified.

| ID | User story | Acceptance criteria | Tasks |
|---|---|---|---|
| R01 | On first use, I can tell which past work to revisit. | Audit a delivery without a baseline. Separate current risks, historical failures, unknowns and passes within the checked scope. | T01, T04 |
| R02 | I can correct a mistaken link between a task and a version. | Allow tasks to span sessions and commits to cover several tasks. Show ranges and gaps. Preserve the original mapping when corrected. | T02–T04 |
| R03 | I can tell whether “tests passed” applies to the delivery. | Distinguish the execution event, tested version, clauses covered and independent checks. Flag changes after testing for verification. | T01–T04 |
| R04 | I can trace revisions, withdrawals, early stops and rework. | Check new demands against the answer and waivers against the declared handoff. Keep ambiguous changes pending. Distinguish interruptions, deliberate cancellations and missing material. | T02, T04 |
| R05 | I can choose to save an uncommitted delivery. | Keep capture off by default. Let me select and preview the scope. Allow later audits without a snapshot and mark unrecoverable states as unknown. | T03 |
| R06 | I can repeat a task under the same conditions. | Provide three fixed development tasks. Record first attempts, additional trials, resource use and environment changes. Allow imports. Only a prospective plan and a separately locked baseline can support an alert. | T05 |
| R07 | I can evaluate initial reviewers and Group 3. | Hold the delivery fixed for initial reviews. Also fix the candidate findings for adjudication. Only the evaluator sees the expected labels. | T05, T06 |
| R08 | I can choose what other tools may review. | Preview a limited set of materials, import results manually and optionally use Copilot CLI. Revoking permission to share leaves existing local reports intact. | T06 |
| R09 | I can find out why an opinion changed. | Preserve the initial finding. Append checks and counterevidence. Link duplicates to the original. Record missing reviews separately from completed reviews. | T06 |
| R10 | I can check whether the tool works across technology stacks. | Equivalent facts yield equivalent dispositions in temporary repositories using Python and a second language. No specific task template is required. | T04, T07 |

R01–R10 identify product requirements. R1, R2 and R3 identify clauses within the [synthetic example](../acceptance/README.md) only.

## Three review groups

| Responsibility | Visible material | Required output |
|---|---|---|
| Group 1A · Process review | Common material plus authorized excerpts covering activity and user corrections | Effective requirements, claims, evidence and uncovered clauses |
| Group 1B · Internal blind review | Acceptance criteria, starting state, delivery snapshot and permitted checks | Independent candidate findings, reproduction conditions and actual scope inspected |
| Group 2 · External blind review | Shareable material from the same version used by Group 1B | A separate independent review documenting actual isolation and missing items |
| Group 3 · Verification and adjudication | First save a blind reading of common material. Then inspect anonymous candidates and counterevidence in that same session. | Reasons for confirming a finding, ruling it out with counterevidence, requesting more evidence or identifying conflicting rules |

The groups describe responsibilities. Start by checking materials and versions programmatically and allow people to resolve disputes. Manual results can still be imported when permissions or model access are unavailable.

Giving a raw session to Codex may involve server processing. Reserve the offline label for work performed entirely on the local machine without network access. If adopted, the Copilot SDK belongs in an external runtime adapter. Groups 2 and 3 may use the same provider. Record actual context, model, permission and tool independence separately. G2 is the sole external packet route. A first reading requires a separate session from every other reviewer. Preserve both original findings and subsequent disputes.

## Limits on conclusions and actions

- An absent record cannot establish that an action never happened. A passing test covers only the requirements it checked.
- Failure to reproduce an old example today leaves other manifestations of the defect open. Attributing a later fix or identifying who wrote the code requires separate evidence.
- A score change cannot establish which verdict was correct. Review outcomes alone cannot establish a change in service capability, and observed behavior cannot establish backend routing.
- Reports never trigger code changes, rollbacks, unauthorized sharing or publication. Keep the target repository read-only for analysis requests.
