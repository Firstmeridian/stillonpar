# StillOnPar development plan

[简体中文](plan_ZH.md) · [WSL setup](wsl.md) · [Local goal](goal.md) · [T01 brief](first-task.md)

**2026-12-30 · Draft plan for the first release · Unreleased**

**Did Your Agent Regress?**

StillOnPar is a tool for continuous evaluation and retrospective auditing of AI coding agents. It helps developers detect regressions, audit past deliveries and assess reviewer reliability. It is independently designed, with Codex as the first target. The name and positioning were agreed on December 30, 2026. The technical choices, task breakdown and effort estimates below are proposals. Revisit the estimates after the first task.

**Current scope** · Run T01 → T02 → T03 → T04 in order within [one local `/goal`](goal.md) in Codex CLI on Ubuntu under WSL. Once each milestone passes and its evidence is recorded, proceed without waiting for approval. T05–T07 are on the future roadmap and outside this goal. The fixtures are ready. All four product milestones await implementation.

## 1. What decision should the first release support?

A user selects a repository and a date range of concern. Even on first use, without prior repeat runs, the user should see the requirements for each delivery, known gaps, problems still reproducible and suggested next steps. Active repeat runs can start building comparable records today.

Lead with a concrete action. For example, “The tag export drops duplicates in both the delivery and the current version. Fix this first.” Follow it with the source of the requirement, actual code versions, a counterexample and gaps in coverage. Show fixed cases, unknowns and passes within the checked scope separately. Never count unknowns as successes.

**Success criteria** · A new user can audit a delivery without having installed a recorder in advance. When records are incomplete, show what is missing and which conclusions still hold. With a baseline, compare performance on the same task over time. Small samples and request fields cannot establish a hidden model identity, backend routing or the extent of a platform-wide regression.

## 2. Product and technical boundaries

| Entry point | Proposed first-release capability | Limits on active operations |
|---|---|---|
| `stillonpar audit` | Read history, align requirements and versions with deliveries, create a local report | By default, keep the target read-only, run no target code and call no models. Allow offline import of independent results. |
| `stillonpar probe` | Repeat a development task or reassess saved deliveries and review comments | Support existing results. Before active runs, preview the task count, tools, directories, limits and data to be sent out. |
| Optional delivery snapshots | Save selected local versions and changes, including uncommitted work | Capture only by choice. Install no background hooks in the first release. Give users control over retention and deletion. |
| Skill and independent review | Call the CLI through a Skill, export limited material, import version-bound opinions and optionally integrate with Copilot CLI | Use external runtimes only by explicit choice. Keep raw sessions internal by default. |

The commands are proposed interfaces. The two modes are audit and probe. Snapshots, reviews and exports are supporting actions. Short reports, detailed evidence and structured research outputs share the same underlying facts.

**Engineering proposal** · Start with Python 3.11+ on Linux and Ubuntu under WSL. Use `pyproject.toml`, a `src` layout, standard-library `argparse` and `subprocess`, and `pytest` for development tests only. Exchange versioned JSON first. Add a SQLite index when cross-run queries require it and ensure it can be rebuilt from retained material. Test repositories can use other languages. Defer a general harness, background services, fully autonomous multi-agent workflows, cross-user rankings and public telemetry.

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

**Estimated effort** · T01–T04 total 11–18 person-days. T01–T07 total 18–30 person-days. Reassess after T01 using actual time, log formats and reconstruction difficulty. If usable histories are scarce, improve input handling and manual corrections before expanding integrations.

- **First internal milestone, T01.** Demonstrate that the decision rules are testable. Fixture preparation alone leaves this milestone open.
- **First usability assessment, T04.** Give checkable advice about past deliveries. Narrow the scope if coverage is insufficient.
- **First release candidate, T07.** Support repeatable trials and independent checks. Mark adapters without live verification as experimental.

## 5. Four acceptance gates for the local goal

For each task, write a failing behavioral test and explain the expected result before implementing the change and checking final output. Use only synthetic fixtures and temporary repositories for this goal. Keep the audit read-only. Never execute commands from logs or run the target project's code. Follow the [workflow](../workflow.md) and record the tested content identifier, commands, first runs, retries, results and unverified areas in both versions of the [development log](../records.md). Fix failures and rerun the checks. If blocked, document the obstacle and recovery steps. Do not skip a gate.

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
3. Rerun the full offline suite for all four tasks against the final state. Check the installation from outside the repository, run `python3 tools/check_docs.py` at the repository root, verify both language versions of the instructions and inspect sanitized output. Record unsupported formats and untested integrations. Fixture results cannot establish compatibility with personal sessions, online services or real user benefits. Finish the handoff and stop before T05.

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

**Later trial at T07.** Freeze the rules in advance. Mix cases across entire held-out repositories and subsequent time windows, including batches with no defects. ListCove may first be used at this stage. Compare against manual Git and session inspection and existing tools with equal time and call budgets. Rotate tasks and order. Measure time to the first true current issue, valid hits among the first five items, false alarms on fixes, serious findings wrongly dismissed and actual review minutes. For clean batches, report only false alarms and time. Avoid population-level conclusions from small samples.

If delivery tracing neither improves valid hits nor saves time, narrow the scope to evidence collection and acceptance. If Group 3 model adjudication wrongly dismisses a serious issue, retain the original finding and halt automatic priority reductions. If fixed tasks fail to predict similar rework in practice, remove automatic recommendations linking the two.

## 8. Workflow, documentation and release

Work on one verifiable outcome at a time. Inspect the working tree and task record, write a failing example and implement the smallest change. Verify the final state and reread key output. Record commands, tested version, results, unresolved issues and the next step in the [development log](../records.md). Rerun affected tests after changing code or checks. Report environment limits explicitly. Simulations cannot establish a live integration pass.

The repository holds specifications and evidence tied to versions. With authorization, the project Page can be updated manually with bilingual summaries of verified milestones, changes and next steps. This goal updates only the local repository. Keep planned, implemented, verified and released states distinct. Begin publication only when the user chooses to release.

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
