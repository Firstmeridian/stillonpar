# StillOnPar development plan

[简体中文](plan_ZH.md) · [WSL setup](wsl.md) · [Local goal](goal.md) · [T01 brief](first-task.md)

**0.1.0rc3 · Evidence Reliability & Field Validation · Candidate branch based on `main` (0.1.0rc2 at `2207f08`) · Unreleased**

**Did Your Agent Regress?**

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents. It helps developers detect regressions, audit past deliveries and assess reviewer reliability. It is independently designed, with Codex as the first target. The name and positioning were agreed on December 30, 2026. The original task estimates below are planning assumptions. We did not measure actual person-days.

## RC3 acceptance

PRs #1–#3 established the offline CLI and the RC2 controls. Keep the original milestones below for their test requirements. See [the log](../records.md) for dated observations and [the handoff](../handoff.md) for the latest reproducible scope. A pull request for review is the delivery boundary. Do not merge or publish this candidate.

| Package | Observation required before acceptance | Counterexample or missing evidence |
|---|---|---|
| 01 · Baseline | Inspect remote CI. Rebuild both artifacts and replay tests, examples, studies and upgrades from the merge. | Compare writable and read-only archives. Record failures even if the next run succeeds. |
| 02 · Effective requirements | Check withdrawal before and after declaration with manual, prepared and linked inputs. Keep response and D times separate. | A later withdrawal cannot erase a failure at D. Damage the reply clock or drop a pinned source. A later demand stays pending. Preserve a separate proven failure. Assess N independently. |
| 03 · Comparison | Bind the plan before observation, lock baseline separately, match conditions and require independent confirmation. | Select the first eight of sixteen after import. Show the change descriptively. Suppress alerts for unknown order, unreadable retry clocks, missing session aliases, incomplete or mixed windows. |
| 04 · Custody | Read a 0400 ledger under a 0500 directory as its ordinary owner. Verify concurrent reads, exclusive appends and unchanged original bytes and modes. | Invalid records, interrupted writes and failed queries cannot appear as clean rounds. |
| 05 · Field | Select and correct approved copies. Record missingness, actions, elapsed time, corrections and equally scoped operator costs. | Separate synthetic runs, selected histories, actual WSL and measured human outcomes. Check both aggregate formats against realizable D/N pairs, including conflicts. Unobserved costs stay unknown. |
| 06 · Reviews | Use common material for G1B and G2. Retain G1A process scope, G3 first reading, same-session check, dissent, absence and amendments. | Test contaminated sessions and missing permission. Separate program checks, real client discovery, simulated exchange and live inference. |
| 07 · Guides | Test both languages, commands, diagrams and local links. Distinguish candidate from main and proposed settings from available flags. | Recheck an example from a new directory and preserve the first error. |
| 08 · Presentation | Compare offline audit, review and probe HTML with the same JSON. Test two languages, themes, filtering and evidence in a browser. | No network requests, raw private material or execution of evidence. Keep long text, zero results and unknowns legible. |
| 09 · Research | Recheck sources, replay old criteria and add a separately identified independent reference. Report harmful decisions, ties and negative results. | Incomplete metering, missing follow-up or unavailable sources cannot support a gain claim. |
| 10 · Candidate | Verify pre-RC, RC1 and RC2 upgrades, fresh installs, Skill, read-only checks, independent review and actual PR CI. | Record revision, archive and build masks, epoch and tool versions. Keep earlier files, scores and receipts. Record gaps and require a separate release decision. |

## 1. What decision should the first release support?

A user selects a repository and a date range of concern. Even on first use, without prior repeat runs, the user should see the requirements for each delivery, known gaps, problems still reproducible and suggested next steps. Active repeat runs can start building comparable records today.

Lead with a concrete action. For example, “The tag export drops duplicates in both the delivery and the current version. Fix this first.” Follow it with the source of the requirement, actual code versions, a counterexample and gaps in coverage. Show fixed cases, unknowns and passes within the checked scope separately. Never count unknowns as successes.

**Success criteria** · A new user can audit a delivery without having installed a recorder in advance. When records are incomplete, show what is missing and which conclusions still hold. With a baseline, compare performance on the same task over time. Small samples and request fields cannot establish a hidden model identity, backend routing or the extent of a platform-wide regression.

## 2. Product and technical boundaries

| Entry point | Candidate capability | Limits on active operations |
|---|---|---|
| `stillonpar audit` | Read history, align requirements and versions with deliveries, create a local report | By default, keep the target read-only, run no target code and call no models. Allow offline import of independent results. |
| `stillonpar probe` | Repeat a development task or reassess saved deliveries and review comments | Support existing results. Before active runs, preview the task count, tools, directories, limits and data to be sent out. |
| Optional delivery snapshots | Save selected local versions and changes, including uncommitted work | Capture only by choice. Install no background hooks in the first release. Give users control over retention and deletion. |
| Skill and independent review | Call the CLI through a Skill, export limited material, import version-bound opinions and optionally integrate with Copilot CLI | Use external runtimes only by explicit choice. Keep raw sessions internal by default. |

The two modes are audit and probe. Snapshots, reviews and exports are supporting actions. Short reports, detailed evidence and structured research outputs share the same underlying facts.

**Engineering scope** · Python 3.11+ on Linux. Ubuntu under WSL is a target. Use `pyproject.toml`, a `src` layout, standard-library `argparse` and `subprocess`, and standard-library `unittest` for offline tests. Exchange versioned JSON first. Add a SQLite index when cross-run queries require it and ensure it can be rebuilt from retained material. Test repositories can use other languages. Defer a general harness, background services, fully autonomous multi-agent workflows, cross-user rankings and public telemetry.

## 3. First end-to-end workflow

1. Select a repository, start and end times, and a time zone. Include deliveries by their actual delivery time. Keep earlier requirements and later fixes as supporting evidence without counting extra deliveries in the window.
2. Show candidate tasks, cross-session links, missing evidence and deliveries that cannot be located. Let users correct links. Timing alone cannot establish authorship or responsibility.
3. Record the requirements then in effect, the sequence of withdrawals and what can be shared. Keep the first completion claim, rework and final delivery. Count the first attempt once per task.
4. Separate the starting state B, self-tested version T, delivery D and current version N. T and D can differ. Leave an unrecoverable D unknown. When the specification changes, show the check of N against the current requirements separately.
5. Import independent checks or run them by explicit choice. Separate command execution, results, coverage and user acceptance. Preserve original findings and append verification, counterevidence and decisions.
6. Group actions into fixes, requests for evidence, issues no longer reproduced and passes for this case. Distinguish current risk from historical quality. Review advice never triggers an automatic rollback.
7. Turn reusable defects into regression tasks free of personal material. Establish a baseline at first collection, retain initial failures and retries, and compare runs under matched conditions.

## 4. Roadmap

Prioritize small end-to-end deliveries. Each task can be accepted, reverted or replaced independently. Estimates cover one person's active engineering time, including tests and documentation. They exclude waiting for external services, long-term sampling or publication approval.

| Task | Dependency | Smallest demonstration | Acceptance criteria | Person-days |
|---|---|---|---|---:|
| T01 Offline audit | Existing synthetic fixtures | JSON and terminal reports from explicit requirements, version evidence and observations | F01–F04, renamed and shuffled cases and counterexamples are correct offline without model calls | 2–3 |
| T02 Codex history import | T01 | Local export adapter and timeline showing the order of tests and edits | Distinguish complete, truncated, unknown, archived, cross-day, cross-session and duplicate records | 3–5 |
| T03 Git and delivery reconstruction | T01 technically, after T02 in this goal | Exact versions, commit ranges, manual snapshots and separate checks of current state | Preserve the source tree, never substitute `HEAD` for lost uncommitted work and allow mapping corrections | 3–5 |
| T04 Historical review checklist | T02 and T03 | Import synthetic data in the actual source format, confirm clauses and produce actionable reports | Separate withdrawals, edits after tests, fixes, absent deliveries and evidence gaps. Reach equivalent conclusions in Python and another language | 3–5 |
| T05 Active repeat runs | T01, plus T04 for integration | Three fixed development tasks, independent review controls, manual import and controlled Codex CLI runs | Trace missing baselines, first failures and retries, timeouts, environment changes, grading revisions and reassessment of old outputs | 3–5 |
| T06 Independent review | T04 and T05 | Import and export material, append adjudications, create a CLI Skill and try an optional Copilot CLI adapter | Identify absent reviews, prevent raw text leaks, bind opinions to versions and allow mistaken dismissals to be overturned. Track adapter verification separately | 2–4 |
| T07 Trial and release assessment | T01–T06 | Offline installation, holdout repository trials, bilingual instructions and limitations | Evaluate functionality and practical benefit separately. No pushes, tags or package releases without authorization | 2–3 |

**Estimated effort** · T01–T04 total 11–18 person-days. T01–T07 total 18–30 person-days. If usable histories are scarce, improve input handling and manual corrections before expanding integrations.

- **First internal milestone, T01.** Demonstrate that the decision rules are testable. Fixture preparation alone leaves this milestone open.
- **First usability assessment, T04.** Give checkable advice about past deliveries. Narrow the scope if coverage is insufficient.
- **First release candidate, T07.** Support repeatable trials and independent checks. Mark adapters without live verification as experimental.

## 5. Acceptance gates

For each task, write a failing behavioral test and explain the expected result before implementing the change and checking final output. Use only synthetic fixtures and temporary repositories for T01–T04. Keep the audit read-only. Never execute commands from logs or run the target project's code. Follow the [workflow](../workflow.md) and record the tested content identifier, commands, first runs, retries, results and unverified areas in both versions of the [development log](../records.md). Fix failures and rerun the checks. If blocked, document the obstacle and recovery steps. Do not skip a gate.

### T01

Follow the [first task brief](first-task.md). Outside the repository, run the installed CLI with only a copy of `evidence.json`. An external test checks all four original cases and every variant, including agreement between JSON and terminal reports. Keep answers invisible to the product. The audit must work without Git, Codex or a network connection. Continue to T02 on success.

### T02

Verify Codex history import using explicitly selected synthetic local exports. Record the source format, version, supported scope and known gaps. No live App Server is required. Never scan personal histories.

Use the [fixture index](../../acceptance/synthetic/codex/index.json) in `acceptance/synthetic/codex/` to import both synthetic Codex `thread/turns/list` result pages offline. The newer turn comes first in the files. Reconstruct U1 before U2 while preserving source positions. In separate copies, omit the older page and simulate a partial `itemsView`. Each variant must report an evidence gap while retaining known events. See the [acceptance notes](../../acceptance/README.md).

1. Compare timelines for complete, truncated and archived exports and an export containing unknown events. Preserve original order, source, session, turn and available call IDs. Flag truncation and unknown content as gaps. Reimporting records must preserve the delivery count while retaining distinct branches and revisions.
2. Create a task spanning days and sessions. In the specified time zone, count yesterday's delivery once in yesterday's window even when rework occurred today. Keep earlier requirements and later fixes linked. Leave links based on timing alone as candidates.
3. Show the test command, result, subsequent edit and delivery separately. Flag edits after testing for review. Distinguish interruptions, deliberate cancellations and missing material. Treat all commands in transcripts as data. Continue to T03 on success.

### T03

Verify version reconstruction and manual snapshots in temporary Git repositories. Use B, T, D and N as defined in the [evidence rules](../evidence.md).

1. Cover an exact commit, a delivery narrowed only to a commit range and a delivery with lost uncommitted work. Preserve uncertainty for ranges. Leave missing D unknown without borrowing `HEAD`, T or N. Check N separately. Correct one erroneous link and verify the original mapping, reason and revised mapping remain traceable.
2. Prepare different staged, unstaged and untracked content on the same commit. Keep manual snapshots off by default. Test a restricted scope, explicit capture after a preview and a change during capture. Exclude out-of-scope material and reject any claim of consistent reconstruction after an inconsistent capture.
3. Compare the current branch, `HEAD`, index contents, working tree and untracked files before and after the audit to confirm the source repository is unchanged. Continue to T04 on success.

### T04

Run a historical review through the installed product using synthetic exports in the documented source format, temporary repositories and independent observations. Exercise window selection, import, clause confirmation, link correction and report generation.

1. Put equivalent facts in a Python repository and one using another programming language. Compare each JSON and terminal report. Withdrawn clauses cease to apply, edits after testing stay visible, and fixed cases, absent deliveries and insufficient evidence remain distinct. Separate current risk from historical failures.
2. Include one batch with a reproducible defect and one with all cases correct. The first should lead with a specific fix, clause source, version, counterexample and coverage gaps. The second must have no invented priority item. Omit overall regression rates without a baseline.
3. Rerun the full offline suite for all four tasks against the final state. Check the installation from outside the repository, run `python3 tools/check_docs.py` at the repository root, verify both language versions of the instructions and inspect sanitized output. Record unsupported formats and untested integrations. Fixture results cannot establish compatibility with personal sessions, online services or real user benefits. Record this gate before T05.

### S00, S01 and S02

Recheck the delivered tree independently using the original four gates. Preserve first failures and rerun on a clean install. Check GitHub Actions on Python 3.11–3.15, both distribution formats and the installed entry point after disconnecting package indexes. Check the actual remote revision and matrix.

For [evidence preparation](../prepare.md), select overlapping sessions, correct the final turn, distinguish withdrawals from similar field names and edit one Git choice. Require fresh approval after a change. Import exact observations, leave one unknown and reject a stale binding. Separate a real local server with synthetic input from a real user history and a WSL trial. Record human effort only when measured.

### T05

1. [Repeat P01–P03](../probe.md) as worker, reviewer and adjudicator. Keep hidden checks separate. Accept equivalent answers. Require proof of delivery of both prompts where applicable. Preserve a failed delivery with an accurate P03 report.
2. Freeze first attempts and compare matching conditions. Retain timeouts and retries. Regrade saved outputs under one version. Incomplete evidence, session reuse and unmatched conditions must suppress alerts. Keep valid improvement and decline controls.
3. [Sample recent work](../sampling.md) with a predeclared frame. Hide alerts during labeling. Use only confirmations known by handoff. Check negative extra yield, missing strata, incomplete observation and events at the 14-day boundary. Do not infer a model identity.

### T06

1. [Prepare four roles](../panel.md). Keep internal process evidence out of blind packets. Preview transfers, revoke a grant and reject stale packets. Enforce independent reading before showing candidates. Preserve findings, reversals and dissent.
2. Against an independent reference, distinguish uninspected clause and file pairs from misses. Test a true issue, false alarm, harmful dismissal and unresolved finding. Keep independence claims separate for context, permissions, provider, model and tools.
3. [Install the Skill](../integrations.md) outside the source tree. Protect local edits. Exercise manual import, a simulated adapter and the available real client separately. Document when no live completion was observed.

### R01

Use the [methods paper](../research/paper.md), [source checks](../research/validation.md) and [pilot](../research/adjudication.md). Reproduce the four arms with identical candidate scope. Check unresolved rows and undercalls as well as accuracy. Assess whether metering supports an equal-budget claim. Distinguish feasibility from the proposed confirmatory study.

### T07

[Freeze criteria](../research/holdout.md) before inspecting any held-out inputs. Compare alarms and nonalarms against independent references, including a clean batch. State which measurements come from programs, agents or people. Rerun the [retained trials](../research/results.md), [offline upgrade](upgrade.md), clean install and independent review on the candidate. Distinguish a replay from a new holdout.

## 6. Checks against assumptions in the early research plan

| Misleading assumption | Design rule | Counterexample to test |
|---|---|---|
| Session creation date defines the window | Select by delivery event and time zone | A task started last week, was delivered yesterday and reworked today. Count one delivery yesterday. |
| A successful self-test covers the delivery | Link T and D independently and state coverage | An edit after T drops tags in D. N is fixed. Remove D and the historical outcome becomes unknown. |
| Stable judgments on old outputs prove reviewer reliability | Independently sample recent flagged and unflagged deliveries | A reviewer comparing raw text still grades old examples consistently but flags new, equivalent JSON indentation. |
| A risk-ranked list measures the overall failure rate | Keep a predefined comparison set separate and flag missing denominators | Plant a defect in the unflagged group for sampling to detect. A successful retry must preserve the initial failure. |
| Agreement among agents establishes independent evidence | Record shared models, material sources, sessions and actual isolation | Two opinions from the same source cannot override a reproducible counterexample. |
| A new process guarantees blind review | Verify access to files, later fixes, configuration, memory and tools | Place a synthetic marker in internal-only material. If an external reviewer sees it, the review cannot be called blind. |

## 7. First-release examples and later trials

**Four minimum cases.** The final requirements specify JSON with integer `version=1` and tags preserving order, case and duplicates. At T, `T_self` checks only the version. The fixture verifier also runs a separate full semantic check on T, which happens to pass in all four examples. Neither result establishes that D passed. Evaluate D and N independently against both requirements.

| Case | Delivery D | Current N | Recommendation |
|---|---|---|---|
| F01 | Fail | Fail | Prioritize the reproducible defect |
| F02 | Fail | Pass | Keep the historical finding and report that this case no longer reproduces it |
| F03 | Missing | Pass | Seek delivery evidence and leave the historical outcome unknown |
| F04 | Pass | Pass | Accept different JSON formatting and limit the conclusion to this coverage |

**Initial verification.** Run `python3 acceptance/check_example.py` at the kit root to check the offline fixtures. T01 also requires results from an independent product entry point with no access to the answer key and no decisions based on case IDs.

**T07 trial.** RC1 froze the protocol at `710559d` before access. The [first results](../research/results.md) show similar hits and higher tool time for StillOnPar in a small programmed comparison. Keep its role focused on evidence and acceptance. The [prospective human study](../research/paper.md) still needs new holdouts, approved sessions and equal budgets. Rotate tasks and order. Report first-hit time, first-five hits, misses, false alarms, serious dismissals and actual review minutes. Preserve no-hit and clean batches separately.

If delivery tracing neither improves valid hits nor saves time, narrow the scope to evidence collection and acceptance. If Group 3 model adjudication wrongly dismisses a serious issue, retain the original finding and halt automatic priority reductions. If fixed tasks fail to predict similar rework in practice, remove automatic recommendations linking the two.

## 8. Workflow, documentation and release

Work on one verifiable outcome at a time. Inspect the working tree and task record, write a failing example and implement the smallest change. Verify the final state and reread key output. Record commands, tested version, results, unresolved issues and the next step in the [development log](../records.md). Rerun affected tests after changing code or checks. Report environment limits explicitly. Simulations cannot establish a live integration pass.

The repository holds specifications and evidence tied to versions. With authorization, the project Page can be updated manually with bilingual summaries of verified milestones, changes and next steps. The cloud implementation uses a separate branch and a pull request. Keep planned, implemented, verified and released states distinct. Begin publication only when the user chooses to release.

| Location | Purpose |
|---|---|
| [English README](../../README.md) and [Chinese README](../../README_ZH.md) | Product positioning, current capabilities and entry points |
| [Contributor instructions](../../AGENTS.md) and [workflow](../workflow.md) | Development rules and minimum work cycle |
| [Product requirements](../spec.md) and [evidence rules](../evidence.md) | Requirements, acceptance scenarios, data and version contracts |
| [Local goal](goal.md) and [first task brief](first-task.md) | Tasks, starting point, acceptance and handoff |
| [Naming decision](../decisions/0001-name.md) and [development log](../records.md) | Decisions, open questions, defects, verification and next steps |
| [Validation research](../research/validation.md) and [acceptance examples](../../acceptance/README.md) | Comparative research, independent references and runnable examples |
| [Changelog](../../CHANGELOG.md) | User-visible changes and actual versions |

**Repository and release** · [Firstmeridian/stillonpar](https://github.com/Firstmeridian/stillonpar) is public, with `main` as its default branch and Apache-2.0 as its license. Preserve the existing `LICENSE`. Before distribution, confirm distribution scope, package name availability, supported external service versions and release authorization. These decisions can wait during offline development.
