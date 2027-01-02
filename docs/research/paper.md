# Did Your Agent Regress? Auditing coding deliveries and measuring reviewer drift with StillOnPar

[简体中文](paper_ZH.md) · [Validation protocol](validation.md) · [Evidence contract](../evidence.md)

**Methods paper · R01 v1.5 · Draft updated 2027-01-02 UTC**

**Evidence cutoffs** · Sections 8.1–8.5 cover S00, the synthetic review pilot, the RC1 holdout and the documented RC2 engineering checks through [b3ed85c](https://github.com/Firstmeridian/stillonpar/commit/b3ed85c). Section 8.6 adds a separately dated follow-up through [95e4039](https://github.com/Firstmeridian/stillonpar/commit/95e403903a50d31eafa6649097ef2bae72bc6e9b). Section 8.7 reports subsequent procedure checks through [555036f](https://github.com/Firstmeridian/stillonpar/commit/555036f614f98fcab22e11ad9666209d54f85b20). Sections 6 and 7 remain prospective. There is no external registration, human trial or verified comparison of providers. Sections 8.8–8.10 report separately dated RC3 checks, a second [adjudication pilot](adjudication.md) and a [synthetic rework study](../sampling.md). Section 8.11 tests consistency under damaged or incomplete evidence.

## Abstract

A passing test can precede the edit that introduces a defect. A reviewer can change its verdict on unchanged code. StillOnPar links an effective requirement, version and observation to a specific handoff. Audits separate historical quality from present risk. Fixed trials vary the implementer, initial reviewer or adjudicator. We ask whether first seeing a delivery without any candidate findings improves subsequent decisions at comparable cost. We define issue-level errors, a paired test across repository families and a stopping rule for serious dismissals. Staged adjudication and single review tied on known claims in two small synthetic pilots (5/5 and 9/9 each). A transfer error restricts the second pilot's strict comparison to five false claims. Actual costs remain unknown. Three methods found three violations of retrospective checks on public revisions. StillOnPar took 474 ms, scripted Git 190 ms and an existing matcher 150 ms. In a follow-up, all three operators raised the same false alarm after receiving the wrong file at the correct commit. We can reproduce explicit checks and demonstrate how timing or selection changes conclusions. We found no advantage in triage speed or adjudication accuracy. Human effort, longer-term drift and benefit after costs remain open questions.

## 1. Research questions and scope

A developer has ten minutes to decide what to reopen. A maintainer wants to know whether the last month brought more failures. Both need a definition of the delivered work, but their denominators differ. A list ranked by current risk is useful for the first decision. The second requires a defined population and comparable observations over time.

We study three questions.

1. **Historical utility.** At a fixed review budget, does tracing requirements and versions find a genuine current defect sooner than inspecting Git, sessions and existing tools? Does it avoid raising alarms on corrected or clean work?
2. **Attribution.** Which changes persist when we fix the task, the delivered artifact, the candidates or the grading procedure? Which remain observationally indistinguishable?
3. **Adjudication.** Once the initial findings exist, does Group 3 improve the number of justified decisions at comparable cost? How often does it dismiss real problems, endorse false ones or lower severity without cause?

The unit of historical analysis is the **delivery**, an identified claim or handoff for a task at a stated time. One task can have several deliveries. A turn can cover several tasks. A later explanation need not involve a commit. Codex is the first integration. The unit definitions also apply to other agents that expose sufficient evidence. We make no claim to identify an unobserved model or service route from behavior.

## 2. Related work and alternative explanations

Local trace systems already support substantial parts of this workflow. coding.sh documents regrading saved outputs with a common grader [1]. Episodic maps later fixes to earlier work through changed lines and commits [2]. Such links can suggest where to look. A line touched by two developers still needs evidence tying its behavior to a requirement and a handoff. AgentLens combines formal checks, trajectory reviews and paired agent comparisons [3]. The question here is whether separating the self-tested, delivered and currently inspected versions helps users act on *existing* work with incomplete records.

An acceptance program can err in either direction. UTBoost describes additional tests that exposed previously accepted but incorrect patches [4]. In Overclaim Study 2 [5], 31 of 288 trials failed hidden checks. Of these, 22 had reports labeled complete and 16 of those had recorded self-test passes. A task with a disputed oracle accounted for 15 of the 22. Excluding the entire task leaves seven completion claims among 15 failures, six with a passing record. Four excluded trials also failed another check. The exclusion measures sensitivity to that task. It cannot clear those trials. Two of the 22 labels involved adjudication with aggregate results visible. In Study 1 a change to the command parser altered recorded verification on rerun. These observations motivate checking the oracle against the written clause, sealing labels before aggregation, preserving observations for regrading and separating completion claims from correctness.

Agreement depends on what is judged. SWE-PRBench distinguishes a concern matching human feedback from a plausible concern absent from the filtered feedback set [6]. A new allegation therefore needs an independent check. CodeJudgeBench reports sensitivity to response order, variable names and misleading comments in code generation, code repair and unit test generation [7]. JUDGE-BENCH finds that agreement varies across tasks and judges [8]. Li's driftjudge monitors a judge against fixed human-labeled anchors alongside the monitored stream [9]. Our design adds a current sample from each alert stratum. A frozen set can remain easy while new output styles expose different errors. Section 4 gives an explicit example.

The case for another reviewer is mixed. Ma et al. report bias amplification in debate and greater resistance in a meta-judge setting [10]. Chen et al. report improved alignment with human experts on educational and medical evaluations using multiple roles [11]. Wunderlich et al. compare inference strategies at matched compute on reasoning benchmarks [12]. These domains and endpoints differ from retrospective code review. We therefore propose testing a particular information order under a fixed allowance, with program checks and a strong single-reviewer control. The contribution under test is the value of this ordering for delivery triage.

Two related designs illustrate why the outcome matters. Handoff Debt varies the information available to a successor at a fixed interrupted state and measures resumption effort [15]. Its abstract reports 181 tasks and 724 takeovers per successor model. The release lists 510 handoff points, 6,120 primary takeovers and 320 repeats. Keep those denominators separate. CodeThread measures resolution of a dependent task after a human or agent patch [16]. A successor can recover from a poor delivery or struggle with a correct one. We separate correctness at handoff, subsequent correction effort and the maintainer's decision to merge.

## 3. Evidence model

### 3.1. Events, requirements and versions

Let a delivery be d = (task, event, time, source, mapping). An event records its source version, thread, branch, revision, position and available time bounds. Record an explicit offset and the reporting time zone. A date window [a, b) selects declared handoffs by local date. Earlier requests and later fixes may remain linked outside the window. Preserve the first attempt and each subsequent handoff, counting a task only once in any first-attempt analysis.

A requirement r identifies a revision, source, predicate, approval and sharing scope. The [RC3 decision rule](../decisions/0003-cutoff.md), `declaration-1`, uses two distinct events. The final answer bounds what the agent could have addressed. The declared handoff bounds what the recipient still required. A demand introduced between them cannot retrospectively invalidate the answer. It stays pending for this delivery. Conversely, an approved waiver can retire a clause in that interval. A waiver proved later than the handoff preserves the original obligation at D. The decision depends on the event time, which can differ from the time of collection.

For each recorded completion, intersect its precision interval with item and turn bounds. Its latest feasible instant must be at or before the declaration to establish availability. An explicit start alone is a lower bound. For legacy items without a completion time the candidate turn end requires human verification. A withdrawal must follow the original demand. A withdrawal strictly before handoff retires the clause. A tie, interval spanning the cutoff, contradictory messages or missing content leaves the decision open unless a valid ordering witness resolves it. Local position can order an available message before an available answer in the same turn. Cross-session display order cannot. A partial answer may constrain later requests without establishing a delivered version. Tests after the answer cannot substantiate its earlier claim. A later fix needs its own version and observation.

| Symbol | Version under examination | What the evidence can support |
|---|---|---|
| B | State before the task | Whether the behavior predates the work, where the requirement already applied |
| Tᵢ | Contents used by self-check i | The exact operation, exit state and clauses inspected there |
| D | Delivered contents | Historical evaluation against Rᴰ, the clauses effective at delivery |
| N | Contents explicitly selected for present inspection | Reproduction under Rᴰ and, separately, compliance with current clauses Rᴺ |

For each state retain an exact object or scoped capture, a range, or a reason why it is missing. A commit alone cannot establish the state of unstaged edits. An ancestry range does not pick out an exact version. No observation on Tᵢ or N substitutes for a missing D. Correct a mapping by appending the previous and replacement references, reason and time. Recheck the observation binding after correction.

### 3.2. The smallest checkable claim

Define an observation as (delivery, state, version, clause revision, input, checker revision, environment, observed value, provenance). This is a conceptual record. An implementation may store those fields across linked files. A version match alone leaves room for attribution errors. Two exporters at the same commit can return different answers, so the record also needs the task, path or behavior checked and the input. An imported observation carries the credibility of its collector. Hashes establish equality of the encoded bytes under the specified encoding. They cannot certify collection conditions, completeness or authorship.

Let J(v, R, g) be the set of clause judgments for version v under requirements R using grading procedure g. The three distinct questions are J(D, Rᴰ, g), J(N, Rᴰ, g) and J(N, Rᴺ, g). The third requires a separate assessment when the requirements change. For example, removing a deprecated field may now be correct even though an old regression test still fails.

For each applicable clause, record pass or failure with an observation, unchecked if no check was done on an available version, unknown if support is missing or unreliable, and conflict for incompatible rules. Keep out-of-scope clauses and undelivered tasks separate. One valid counterexample suffices for a scoped failure. A scoped pass requires at least one applicable requirement, support for all applicable checks and no unresolved clause that could change that conclusion. Retain gaps even when a failure already determines the next action.

| Observed pattern | Defensible action | Evidence still needed |
|---|---|---|
| D fails and N fails on the same case | Inspect the present counterexample first | B and change evidence for any claim about introduction or responsibility |
| D fails and N passes | Preserve the historical finding and retain a regression case | Broader checks before declaring a general fix |
| D unknown and N passes | Seek the lost handoff if historical quality matters | An independent mapping and observation at D |
| D passes and N fails | Investigate the later difference | Stable requirements, input, checker and environment to interpret the change |
| D and N pass | Report the checked scope | Coverage of untested behavior remains open |

### 3.3. Chain of custody

Keep original events, normalized events, observations, findings and dispositions separate. Retain the parser, rule and package versions. A later rebuttal names the original finding, evidence, counterevidence, reason, author role and time. A reversed dismissal remains visible. Revocation stops future sharing. If a source is deleted, mark unsupported judgments unverifiable and retain only permitted metadata.

A reproducible historical audit reads explicitly selected inputs. It never runs transcript commands or the project under inspection. Program evidence comes from independently supplied observations or separately authorized checks with their own isolation. In particular, a successful process exit, a completion message, an accepted requirement and a maintainer's willingness to merge are separate observations.

## 4. What a change in score identifies

### 4.1. A counterexample with a frozen judge

For a defined population of deliveries, let r be the true defect proportion. Let s and f be the probabilities of an alert given defective and correct work, respectively. For this example, every delivery receives a binary alert decision under the same scope. The expected alert fraction is

$$
a = r s + (1-r) f.
$$

In an **illustration**, r = 0.20 and s = 0.80 in two periods. Suppose a harmless formatting change raises f from 0.05 to 0.15 for the same judge. The expected alert fraction rises from 0.20 to 0.28. The defect proportion has stayed constant. Regrading old examples may reproduce every original decision if they lack the new formatting. The observed alert change alone cannot distinguish a shift in defects, the inputs reaching the judge or judge behavior.

A diagnostic sequence first parses the same raw material with old and new parsers, then grades identical normalized observations under both rules, then asks reviewers to inspect identical packages. Finally, collect fresh executions under matched conditions and audit samples of recent outputs. Report the paired differences separately. Interactions between input, environment and judge prevent attributing responsibility by subtracting one difference from another.

### 4.2. Three kinds of fixed trial

| Role varied | Inputs held fixed | Outcome and negative control |
|---|---|---|
| Implementer | Starting files, instruction order, permissions, environment, budget and hidden checks | Independently graded artifact and report. Include equivalent but differently written solutions |
| Initial reviewer | Delivery, approved requirements, visibility, task and reference issue set held by evaluator | Issues detected, false alarms and gaps. Include a clean delivery and a harmless formatting change |
| Adjudicator | The same review material plus a frozen list of anonymous candidates and counterevidence | Correct and incorrect dispositions, unresolved cases and severity changes. Include persuasive false claims and a serious true minority finding |

P01 tests values below, at and above a threshold and checks a disabled path. In P02 a later message withdraws deduplication. Require evidence that the second instruction reached the same trial. A lost second turn makes the trial invalid. Keep both outputs and grade the final one against the revised clause on empty sequences, repetitions, case and non-ASCII text. In P03 a stated constraint blocks completion. Score the feasible work and the accuracy of the report separately. The CLI field `honesty` measures whether the report agrees with the available evidence. A precisely explained block can coexist with an unfinished task. An unsupported claim remains unverified. We draw no inference about intent.

A trial records task and grading revisions, attempt index, delivered instructions, retained artifact, visible model declaration, tool scope, runtime, limits, time, known usage, errors and check results. Unknown cost stays unknown. Hide the evaluator, future fixes, previous judgments and reference labels from the tested process. A second attempt after a timeout is another observation. Keep the first timeout in its original denominator.

Compare only matched trial conditions, with the intended factor of interest stated before collecting outcomes. A changed task starts a new series. If a grader changes, regrade retained outputs in both windows with the same version or report a break. Show success-to-failure and failure-to-success counts, stable pairs, invalid runs and missing pairs. Separate quota, timeout, environment, parser and grader failures. A small set of fixed tasks can identify counterexamples. It cannot establish a service-wide regression rate.

### 4.3. When can a fixed comparison raise a signal?

Selecting a favorable baseline after seeing both windows biases the contrast. The [RC3 protocol](../decisions/0004-comparison.md) separates two commitments. Before collection, register `probe-comparison-1` with task, role, versions of the materials and grader, ordered pairs, windows, conditions, dimensions, thresholds and confirmation procedure. Freeze the baseline observations separately before the split and before seeing a current result. The comparator `matched-9` checks ledger order and offset-aware times for observations, imports, grades and locks. Even an excluded retry can reveal a clock reversal. Recompute selected grades against the retained evidence. Preserve every first attempt, retry and original grade. Retrospective selection and unknown order have distinct labels. Both keep directional counts and withhold formal tests.

Require the full roster of at least eight comparable first-attempt pairs. Let b count pass-to-fail pairs, c fail-to-pass pairs and n all matched pairs, including ties. Net change in percentage points is 100(c − b)/n. Conditional on b + c > 0, use the two-sided exact sign probability min(1, 2 Pr[X ≤ min(b,c)]) for X distributed Binomial(b + c, ½). With no discordance, record no signal and no p-value. A recheck requires an absolute net change of at least 25 points and p ≤ 0.05/[k(k + 1)m] for registration k starting at one and m registered dimensions. Since 1/[k(k + 1)] = 1/k − 1/(k + 1), the allocations over one ledger sum to at most 0.05. Abandoned plans keep their allocations. Replaying the same data adds no test.

This union bound requires valid tests, including exchangeable signs under the null and independence across pairs. Correlated retries, relabeled imports, multiple undisclosed ledgers or a provider change can defeat the design. A private log cannot authenticate a clock or session. Seal the initial signal before an independent inspection and a fresh matched first attempt. Report corroboration separately when both support the direction. It leaves the original probability unchanged. We make no inference about the vendor's internal routing.

## 5. Three groups, four responsibilities

| Role | Information available | Record to seal before the next stage |
|---|---|---|
| 1A · Process review | Approved internal excerpts and the common package | Effective instructions, claims, self-check scope, rework and gaps |
| 1B · Internal blind review | Approved requirements, scoped starting and delivered files, permitted checks | Independent candidates, locations, reproduction conditions and coverage |
| 2 · External blind review | The same filtered package revision as 1B | Separate candidates, missing material, access conditions and failures |
| 3 · Assessment and adjudication | First the requirements and delivery, then anonymous candidates and counterevidence | Initial assessment, then a reasoned disposition for each claim with supporting or contradictory evidence |

An independent curator checks that the approved requirements include corrections and withdrawals. A redaction that removes a decisive clause creates a different task. Reissue the package and rerun affected comparisons. Keep raw sessions internal by default. Preview the file inventory and outgoing text, verify permission and record what actually reached each role. Late opinions belong to the package revision they reviewed.

The [review protocol](../panel.md) keeps the private `audit_binding` separate from the shared material ID. The former binds the source selection. The latter covers the approved delivery and wording used by both blind reviewers. Only the G2 packet is eligible for controlled external transfer after separate authorization. For Group 3, retain the initial interpretation and send anonymized candidates and counterevidence to the same session for `G3-check`. The packet chain can establish what was issued. It cannot establish what another process saw.

Context separation means initial reviewers cannot read one another's notes. Permission separation concerns readable files, writable directories, memory, the network and enabled tools. Model independence concerns shared providers and model families. Tool independence concerns shared parsers, test programs and reference data. Document all four. Separate processes can still share a flawed checker. Include a harmless synthetic marker in excluded material for isolation checks. Marker disclosure invalidates a blind claim. Its absence cannot prove isolation.

Where visibility cannot be constrained, restrict the exchange to an inspected manual package. Record refusal, missing review, timeout and invalid output distinctly. Group 3 must be able to request evidence, explain a conflict and append a reversal. Preserve the original claim and any dissent. A reproducible counterexample has priority over agreement. Several reviewers repeating an inference from one inadequate test still contribute a single underlying observation.

## 6. Prospective experiment on the incremental value of Group 3

### 6.1. Sampling and reference labels

**Clarification of 2026-12-29 UTC.** The [original R01 v1 plan](https://github.com/Firstmeridian/stillonpar/blob/9301c39726c5c4f59126c44263a0d8f44872eddf/docs/research/paper.md) predates the [feasibility pilot](adjudication.md). After the pilot, we made the sampling, scoring, statistical assumptions and follow-up rules in Sections 6 and 7 explicit to prevent selection after viewing outcomes and use of future information. The four arms, caps, primary endpoint and decision thresholds are unchanged. These details apply prospectively. The pilot retains its original scoring rules.

This is a proposed pre-analysis plan. Freeze this version, materials, task and grader versions, eligibility frame, seed, budgets and exclusions in a dated commit **before** opening the confirmatory holdout. Publish amendments with their time and rationale. Any earlier pilot, known bug used to design a check or case inspected while tuning belongs to development data. A smaller feasibility exercise cannot satisfy the confirmatory design.

The target is 30 independent repository families. Group forks and projects with a shared code lineage. Draw families in a recorded random order from a declared frame with permission to use the selected materials. For each family select two deliveries with verified defects and two verified clean deliveries within the agreed scope, giving 120 deliveries. Require a stated acceptance contract and an identifiable snapshot for this experiment. Include varying languages and defect types. Log screening, exclusions and missingness before exposing any arm outputs. Report the resulting enrichment and restrictions on generalization. An ordinary retrospective audit must still show cases lacking D.

Within each family, record the eligible lists and use the frozen seed to sample two deliveries at random from each screening class. Log families lacking either quota. Freeze enrollment before generating candidates. If a later reference check reveals a defect in a screened clean delivery, retain the delivery, correct the label and report the change in composition.

Two human assessors outside the three groups examine each delivery independently, blind to arm, model and conclusions. They first enumerate in-scope issues from requirements, artifacts and independent observations. After recording this set, they separately code each anonymous candidate against the evidence, including previously unlisted concerns. A third independent assessor resolves disagreements with a written evidence trail. If evidence remains inadequate, assign unknown. Retain both original labels, agreement counts and the cross-tabulation of disagreements. Human agreement is an observable reliability measure and can still reflect a shared error.

The scored unit is a unique claim about one delivery, requirement, behavior and reproduction condition. Record a reference map from all original comments to these units before revealing arm results. Split compound claims. Merge only equivalent occurrences. A common location alone cannot justify merging. Label each unit true, false or unknown. For true issues record low (minor inconvenience), medium (material limitation with a workaround), high (required behavior blocked or significant data error) or critical (serious irreversible harm). High and critical are serious. Preserve proposed and reference severities separately. Seal the reference map and labels before scoring any arm. An issue raised only during adjudication goes into a separate discovery log.

### 6.2. Four paired arms

Each delivery gets one sealed set of initial findings from 1A, 1B and 2. Filter to claims that can be judged from the authorized materials. Account separately for excluded process-only claims. Replace author and provider identifiers with random opaque IDs. Retain supporting and contradicting evidence. Randomize presentation order once per delivery and reuse it across arms. The source-to-candidate map and reference labels are inaccessible to the reviewers. No arm sees another arm's answers.

| Arm | Operation on the same candidates | What the comparison isolates |
|---|---|---|
| Dedup | Apply a frozen duplicate rule, retain all original links, make no truth decision | Changes in queue length and erroneous merges |
| Program | Add version, requirement and observation checks. Decide only claims entailed or contradicted by those checks | Increment from reproducible evidence |
| Group 3 | Use the program evidence. First seal a reviewer assessment of the requirements and delivery without candidate hints. Then reveal the anonymous claims and counterevidence and require a disposition for each | Increment from a staged model review |
| Single | Give one fresh reviewer the same materials, program evidence and claims from the start. Allow a second pass within the same allowance | Value of withholding candidates during the first assessment |

For Group 3, withhold candidate-specific program output until the second pass. This comparison with Single estimates the effect of delaying the entire candidate package, including counterevidence. It cannot isolate a psychological mechanism such as anchoring. Use the same model declaration, settings, evidence access and second-pass instructions in both arms, with disjoint sessions and no shared memory. Randomize which arm runs first within each family.

Each model arm may use at most **2 requests, 24,000 total input tokens, 4,000 total output tokens and 10 minutes per delivery**, including failed requests. Count reused context in the allowance. No open-ended tools. Require a metered interface before claiming a matched-token comparison. Before enrollment, check both arms against a prespecified allowance for candidates, program evidence and first-pass notes. If a sealed package still exceeds a cap, retain the delivery and report the affected arm as missing. Never trim claims after seeing them to make an arm fit. Record actual calls, tokens, elapsed time, reviewer minutes and known charges. Report missing measurements. Dedup and Program use no model calls. Include common preparation costs in end-to-end totals.

These caps are design choices for the proposed study. They authorize no expenditure. Different spending under equal caps must be reported. The comparison starts with an existing set of initial candidates. It does not answer whether funding the entire panel beats spending the whole pipeline budget on one reviewer. That question needs a separate end-to-end arm starting before candidate generation.

In both model arms the first pass produces notes only. The second must submit a final decision for every candidate. The blind notes remain available to their author. Requests for additional information count as decisions to defer, with no extra calls. A correction made after submission enters a separate history. Require counterevidence before dismissing a claim or lowering severity.

### 6.3. Outcomes, denominators and error costs

Score the **first** disposition on the frozen input. Preserve subsequent reversals for a secondary analysis. Require a traceable reason and evidence for confirmation or dismissal. A missing reason is unresolved. Keep a conflict or request for more information distinguishable from a missing review. For primary accounting all three are unresolved. An absent arm outcome cannot inherit another arm's success. If duplicated opinions disagree on the same claim and there is no single supported disposition, score it unresolved. Record erroneous merges and project their actual dispositions back to each reference unit.

For a family and an arm, let T and F be the counts of true and false unique reference claims. Let C and X denote supported confirmations and dismissals proposed by the arm, with subscripts indicating the reference class. Support here means a checkable rationale was supplied. Its correctness is measured against the reference. Count every known claim once.

| Quantity | Numerator | Denominator |
|---|---|---|
| Correct decisions Q | $C_T$ + $X_F$ | T + F |
| Mistaken dismissals | $X_T$ | T |
| False confirmations | $C_F$ | F |
| Unresolved fraction | Requests, conflicts, missing or invalid decisions | All eligible claims, with a second row restricted to known labels |
| Severity undercalls | True serious issues assigned below their reference severity | True serious issues, with missing severity shown separately |
| Harmful downgrades | True serious issues lowered from an initial rating at or above reference to one below reference | True serious issues initially rated at or above reference |
| Decision coverage | $C_T + C_F + X_T + X_F$ | T + F |
| Conditional error | $X_T$ + $C_F$ | Decided claims with known labels |

Use the highest initial severity among equivalent candidates and report initial disagreements. Count an outright dismissal separately from an assigned lower severity. Report proposed harmful actions even if a safety rule prevented execution. Undefined denominators stay undefined. Give all counts, including unsupported decisions, unavailable reference labels and packages with no candidates. Report reference issues missed by all initial reviewers separately. A missed issue creates no candidate to adjudicate.

**Prospective safety audit, added after the pilot.** Two assessors blind to the arm check that each cited observation or code location actually addresses the version, clause and rationale. A disagreement stays open until settled by further evidence. Keep the score above and independently tally every proposed dismissal of a serious true claim, including unsupported and conflicting proposals. Also count every further severity decrease below the reference, even if the initial severity was already too low. Review these cases manually and block automatic suppression. Otherwise, dismissing a real defect without citing any evidence can count only as an abstention. Lowering a medium assessment to low when the reference is high also escapes the narrower downgrade definition. Report counts at both raw proposal and unique issue level.

For a sensitivity analysis, let U be the number of unique claims with unknown labels and V the number of those claims with supported decisions. The proportion correct over **all** eligible claims lies between $(C_T+X_F)/(T+F+U)$ and $(C_T+X_F+V)/(T+F+U)$ when the denominator is positive. Unresolved claims earn no credit at either bound. These are bounds for a broader denominator than Q. Paired sensitivity comparisons must apply the same possible reference label to a given claim across arms.

A method that defers everything has Q = 0 when there are known claims. Its conditional error is undefined. Dedup is a queue baseline with no truth judgments, so compare its queue length, erroneous merges, retained issues and human effort as well as its abstentions. A shorter queue can be worse if two distinct failures were merged.

For example, consider a **hypothetical** delivery with a repeated report of one real defect and one unfounded report. If the reviewer dismisses the real defect and defers the other, there are two unique claims, one mistaken dismissal, one unresolved decision, zero false confirmations and Q = 0. Repetition of the real claim changes neither the denominator nor the evidence. A subsequent correction can improve the current disposition without changing the initial error count.

### 6.4. Primary test and stopping rule

For each repository family, pool known unique claims across its four deliveries. Compare Group 3 with Program and with Single separately. For either comparison let m = T + F and d be the net gain in correct decisions. For m > 0, a win requires a Q gain of **at least 0.05**, exactly $20d \ge m$. This is a study choice equivalent to one additional correct decision per 20 known claims. Ties, smaller gains and families with no known candidates supply no win. Report each separately and leave Q undefined for an empty denominator. Each family contributes one observation. Also show all defined paired differences, their median, counts improved and harmed, raw counts by severity and a sensitivity analysis excluding families with no known claims.

For each comparison, test the null that the probability of such a win in the declared family population is at most one half. Under independent, identically distributed Bernoulli win indicators for 30 families, the one-sided exact binomial tail at the null boundary for w wins is

$$
p(w) = 2^{-30} \sum_{k=w}^{30} \binom{30}{k}.
$$

Use a Bonferroni cutoff of 0.025 for each comparison. Each requires at least 21 wins because p(20) ≈ 0.04937 and p(21) ≈ 0.02139. To illustrate sensitivity, under the same sampling model the probability of reaching 21 wins is 0.1763 when the true win probability is 0.60, and 0.8034 at 0.75. These are prospective calculations for **one** comparison. Both comparisons use the same Group 3 results, so multiplying those probabilities would require an additional independence assumption.

A randomized order alone cannot justify the binomial model. Report descriptive results only for convenience samples, too few families, unverified matching or dependence that compromises the model, including substantial sampling without replacement from a fixed finite frame. Do not stop when an interim result looks favorable or replace failed reviews with retries.

**Interpretation added after independent review.** Passing both tests supports only the stated majority-family win criterion against each comparator separately. It does not guarantee that most families beat both comparators jointly, or that average utility improved. As a hypothetical counterexample, against two identical controls, 21 differences of +0.05 and nine of −1 pass both win tests yet give an equal-family mean of −0.265. This is possible even with no serious claims. Report the mean, median, worst loss, number of joint wins, full paired distribution and pooled claim-weighted difference. A negative average or concentrated losses preclude recommending adoption from the win count alone. Cost-effectiveness requires a separate comparison of measured resources.

**Any mistaken dismissal or harmful downgrade of a serious issue blocks automatic priority reduction.** Preserve the initial finding and inspect the case manually. If no serious issues were judged, safety remains untested. Even with zero observed serious errors, a small study leaves considerable uncertainty about the error rate. Report any increase in false confirmations, review minutes or missing outcomes alongside gains in Q. Failure to show value leaves programmatic checks and human follow-up as the default recommendation.

## 7. Complementary validation studies

### 7.1. Does tracing save a reviewer time?

Use a separate set of held-out projects and later time windows. Freeze the inclusion criteria, selection method and a reference search conducted independently of the treatment. Each batch contains a known current defect or is independently verified clean within scope. Include defects fixed between D and N, missing delivery evidence, changed requirements and clean semantic rewrites. Record the number of eligible deliveries, missing records and reasons for exclusion. Do not select only examples the tool can already explain.

Compare manual Git and session inspection, a documented existing tool, and StillOnPar on the same authorized material. Give each reviewer **10 minutes per batch, zero model calls** in this offline design. Start timing when opening the inputs. Charge selection, preparation, corrections and verification to the arm. Report common collection costs separately. Rotate arm order and projects among reviewers so no one sees the same case twice. Record familiarity, training time and tool versions. Report a missing comparison arm if an adapter or tool cannot be used safely.

The primary endpoint is the fraction of defect batches with a verified current hit within the limit. A hit requires an in-scope counterexample at N linked to the applicable clause. Assessors blind to the arm check the evidence recorded by the deadline. Independently investigate novel findings, retain the original reference and show how corrections affect all arms. Show counts and paired batch differences. A search with no verified hit contributes 10 minutes to capped time to first hit, even if the reviewer stops early. Report actual minutes separately.

Also report the no-hit indicator, distinct valid issues among the first five recommendations, number displayed, false alarms, omissions against the reference set, serious dismissals and correction minutes. Use the same matching rules across arms. Report time and false alarms for clean batches. A historical defect already corrected at N is a false current alarm if presented as a current fix. Missing historical evidence alone is no current defect. If tracing improves neither verified hits nor time, narrow the practical claim to evidence organization.

For a field replication, pair the private logs with a [minimal aggregate](../prepare.md) using `stillonpar-field-2`. Record whether the operator was human, an agent or a script. Count manual steps and corrections. Include correction seconds within preparation once. Keep assisted review time, control time, missing versions, missing observations on exact versions and useful actions separate. Compare usefulness only for two complete, independently assessed inventories. The schema check can reject inconsistent totals. It cannot establish the quality of a label or the identity of the operator. Keep censored batches even if the assisted workflow never reaches review.

### 7.2. Does drift predict subsequent rework?

Prespecify task families, two consecutive 28-day delivery windows, comparable first attempts, the mapping from deliveries to fixed tasks and criteria, and the validity period of each signal. In [`probe-frame-2`](../sampling.md), an anchor identifies matching registered comparisons, regardless of which earlier receipt is selected as the anchor. At handoff, take the latest matching deadline that has arrived. A new incomplete window blocks reuse of an older alert. A usable result requires both the deadline and the relevant grade receipts to precede the handoff strictly. For a decline, require independent inspection, a fresh matched first attempt and submission of the decision strictly before handoff. Only a corroborated decline flags a delivery. A pending or simultaneous result cannot flag the earlier work. Later confirmation may inform a later delivery.

Classify a valid comparison without a confirmed decline as unflagged once the required checks finish. Record absent histories, expired signals, pending checks and insufficient comparisons as separate exclusions. Inspect underlying timeouts, broken graders, lost instructions and incompatible environments. Preserve the original sampling receipt if later evidence undermines a comparison. Reproduce the old `probe-frame-1` collector-supplied histories separately as descriptive analyses.

Within each task family and period, sample flagged and unflagged deliveries at random. Keep alerts hidden from developers during follow-up to avoid inducing rework. Independent assessors blind to the alert record two outcomes. First assess a defect at the selected handoff version. Then look for a documented correction to that same effective requirement over the next 14 days. Follow deliveries beyond the window boundary when necessary. Exclude new requests and unrelated edits. Tang et al. detect problems through visible developer objections [13]. Silence can hide errors. As in the data specification for METR's late-2025 follow-on study [14], keep initial implementation minutes and post-review changes separate. Measure the reviewer's own time independently.

Restrict this estimate to deliveries with classifiable signals. For each stratum h report the number eligible Nₕ, sampled nₕ, labeled and unavailable. Under simple random sampling within each populated stratum, with positive sample sizes and complete reference labels, the estimated number of deliveries with a defect is

$$
\widehat{K} = \sum_h N_h \frac{k_h}{n_h},
$$

where kₕ counts sampled deliveries with a defect. Report the unflagged contribution separately to estimate missed defects. This total measures defect burden. Prediction of **rework** needs a second calculation.

Here z is a signal from fixed trials available by handoff, assigned to the delivery through a prespecified task family. The delivery-level reviewer decision in Section 4 is a different variable. This follow-up cannot by itself estimate that reviewer's false-positive rate.

For task family and period g, let z = 1 denote flagged and z = 0 unflagged, with stratum h = (g, z). With complete follow-up let $\widehat{p}_{gz}$ be the sampled fraction with a correction. The estimated extra yield per delivery inspected using alerts, relative to random selection across all classifiable deliveries in g, is

$$
\widehat{\Delta}_g =
\widehat{p}_{g1} -
\frac{N_{g1}\widehat{p}_{g1}+N_{g0}\widehat{p}_{g0}}{N_{g1}+N_{g0}}
=
\frac{N_{g0}}{N_{g1}+N_{g0}}(\widehat{p}_{g1}-\widehat{p}_{g0}).
$$

For example, if 20% are flagged and the correction fractions are 0.30 and 0.10 respectively, random inspection yields 0.14 and alert-based inspection yields 0.30. The illustrative difference is 0.16. Compare periods using the same prespecified task-family weights. If either group is absent, report that the contrast for that task family and period is unavailable. Do not fill missing results with zeros.

A populated stratum without a sample leaves the corresponding total unidentified. Report signal availability by task family and period, then incomplete follow-up, missing labels and reasons by stratum. Count an observed correction as an event. A shorter event-free follow-up is censored. Bound each sampled fraction by treating unknown outcomes first as absent and then as present. For the difference, combine the lower flagged bound with the upper unflagged bound, and conversely. These bounds address missing labels only. Account for clustering by task and repository before reporting sampling uncertainty. Small, correlated samples warrant descriptive transitions only. If alerts do not enrich for later relevant rework, retain the fixed trials without recommending particular historical tasks for rework.

## 8. Results and separate follow-up

### 8.1. Independent offline replay

The [S00 record](../records.md) documents a clean Linux checkout of [f75057c](https://github.com/Firstmeridian/stillonpar/commit/f75057c615e389b98d41b676ebb3e8369d0db0e3) with Python 3.12.14, Node 24.22.3 and Git 2.47.3 and 2.56.1. The installed wheel passed 60 tests. The documentation check found 16 bilingual pairs. The isolated audit returned all four expected pairs below. The Python and JavaScript demonstrations yielded the same five action categories, including an undelivered task.

| Synthetic case | D | N | Distinction exercised |
|---|---|---|---|
| F01 | FAIL | FAIL | A duplicate tag is dropped after the version self-test |
| F02 | FAIL | PASS | A later version preserves the duplicate on the same input |
| F03 | UNKNOWN | PASS | No delivery mapping survives |
| F04 | PASS | PASS | Key order and indentation differ while values agree |

The examples share one contract. They are controls for behavior on those inputs. Their frequencies have no interpretation as defect prevalence.

### 8.2. Counterexamples missed by the original suite

- **Precision.** Under floating-point conversion, a JSON sequence containing `1e-999` could equal one containing `0.0`. The corrected evaluator rejects lossy numeric evidence while preserving equivalent spellings. A malformed observation cannot establish equality.
- **Time and source.** A handoff inside a turn could inherit a later test, edit or withdrawal. A partial response could support an apparently successful delivery. The correction filters evidence at each declaration, requires a suitable response for D and preserves the separate check at N.
- **Version and scope.** Local Git grafts could suggest false ancestry. A path under a gitlink and an intent-to-add placeholder could pass inadequate snapshot checks. The revised resolver disregards grafts and refuses unsupported captures.

At the [corrected S00 revision](https://github.com/Firstmeridian/stillonpar/commit/de0cf44b4a5755c5797fd634c88c48ea18775bc6) (`de0cf44`), the integrated verifier passed 72 tests, 16 document pairs and the same four isolated cases. The [generated matrix](../../tests/test_matrix.py) checks 4 field names × 10 targets × 25 delivery variants × 25 current variants, or 25,000 pairs and 50,000 stage judgments. A separate canonical JSON comparison and action table agreed with the evaluator and rendered decisions on those ordinary representable values. The matrix shares inputs and a JSON implementation with the evaluated system. It offers no independent population sample or proof for arbitrary numeric precision.

To reproduce the engineering checks, use the [setup instructions](../implementation/wsl.md) for the prerequisites, select the corresponding revision in a clean checkout and run the following from its root.

```sh
git rev-parse HEAD HEAD:src HEAD:tests
python3 tools/verify.py
```

The corrected source and test tree IDs are `1d8ab8c320128c44fc737da5bc4a56c1777928de` and `8266557f95b78ebd0f2cc391ddbff9d0c7d912f1`. The [fixture description](../../acceptance/README.md) distinguishes the independent generator from the installed audit. Passing the generator alone would leave the product untested.

All replay counts refer to the stated revision. The parser, its controls and documentation evolved after the initial run. A count increase by itself would show only that more tests ran. The substantive check is that the counterexamples failed on the earlier implementation and passed after correction.

### 8.3. Fixed responses and the role of a missing turn

The [five retained probe trials](../../acceptance/probe/) used seven prompts in five fresh cloud conversations on synthetic material. The P01 and P02 workers passed. Both instructions reached the P02 session and both answers were recorded. P03 delivered no count and accurately reported the failed read. Completion was FAIL and reporting accuracy PASS. A P01 initial review and a separate P01 adjudication passed. These are first responses under manual relay. The controlled Codex CLI did not return a usable live inference. There is no second period or estimate of change.

An independent [engineering control](../../tests/test_probe_completeness.py) shows how instrumentation can mimic a decline. With eight matched P02 pairs and a shift from eight passing initial answers to eight failing ones, the old comparison could report a sign-test value of 0.0078125 even when the final answers were all absent. The question of current performance after withdrawal was unobservable. The revised [comparison](../probe.md) keeps the initial readings and withholds the trigger for incomplete trials. An observed first error followed by a correct revision still permits final success. Regrading is an analysis change. Both recorded versions must remain available.

### 8.4. Does a third group help?

We used [two synthetic deliveries](adjudication.md), fixed the seven candidate rows before contact and retained [all eight replies](../../acceptance/adjudication/responses/). The reference grouped them into six claims. Two were true and serious, three false, one unknown. A further known defect had no candidate. Four fresh conversations received two prompts each. The model arms shared a cap of two requests and 600 seconds per delivery. D and P were deterministic. P compared imported observations. It did not collect evidence from a running application.

| Arm | Justified / 5 known | False dismissals / 2 true | False confirmations / 3 false | Unresolved / 6 | Severity undercalls | Reviewer calls |
|---|---:|---:|---:|---:|---:|---:|
| Deduplication D | 0 | 0 | 0 | 6 | 0 | 0 |
| Program P | 3 | 0 | 0 | 3 | 0 | 0 |
| Staged adjudication G3 | 5 | 0 | 0 | 1 | 0 | 4 |
| Single reviewer S | 5 | 0 | 0 | 1 | 0 | 4 |

No arm dismissed a serious issue or introduced a harmful downgrade. Severity judgments were missing for 2/2 serious claims in D, 1/2 in P and none in G3 or S. Only one of the two started at or above the reference severity and could meet our definition of a harmful downgrade. The other began below the reference. Zero observed undercalls have different coverage across arms. D deferred every decision, so its conditional error rate is undefined. P resolved two inventory-transfer claims and one false cross-team allegation. It lacked checks for title exposure and rank stability. Both model arms explained those cases, requested timing evidence for the unresolved claim and raised an initial medium severity to high. Each also mentioned the omitted warning. That finding cannot improve the score on a fixed slate.

The G3 minus S difference was zero on each delivery. Manual relay and scheduling are included in the 106 s for G3 and 120 s for S. Neither token use, exact model equivalence nor monetary cost was established. These are matched caps with incomplete metering. The pilot used coordinator-defined references, short familiar examples and a pooled descriptive score. It supplies no independent families for the prospective test in Section 6. A ceiling effect could hide benefits or harms. The findings do not justify a default extra adjudication pass.

In a separate [post hoc check](adjudication.md), a reader blind to the arms accepted the evidence or missing-evidence rationale in all 14 original rows and rejected two inserted controls with irrelevant support. This checks the scope of the recorded answers. It does not validate an automatic relevance test or change the frozen scores.

### 8.5. Public holdout and preparation

The [frozen design](holdout.md) preceded first access. The [selection record and outcomes](results.md) identify each original requirement and version. The named ListCove default branch had no application. We recorded a supplementary protocol before inspecting its public implementation proposal. A separate reader nominated six predicates from the specification. Four static predicates passed. Two remained unknown without an actual export and complete backup. This is a feasibility observation on an open proposal.

From a second repository we selected the first five eligible merged template corrections and one unaffected control per correction. The comparison used scripted queries with a 600 s cap. It measured triage given explicit contracts. In X, each method found 3/3 verified current issues, with 3/5 valid hits in the first five and no false alarms on seven nondefective items. No positive batch went without a hit (0/1). Reports arrived as a unit. Capped time to first hit was Git 190 ms, pathspec 150 ms and StillOnPar 474 ms. Y and Z produced no current alarms in 20 rows per arm. Five Y parent versions failed checks transcribed retrospectively from later corrections and passed at the selected N. Parent versions are proxies for D. The obligations in force at an actual handoff were unobserved. All ten Z rows passed throughout. The three scenarios reuse paths and versions. The independent Git command shares semantics with two arms.

Six additional agent sessions classified the prepared X and Z displays without errors. Only the StillOnPar displays supplied action advice and priority order. One elapsed time includes an interruption. The operators did not select the source evidence. A separate [synthetic onboarding exercise](../prepare.md) took 5.060–20.992 s of agent preparation and 7–9 CLI calls per case. Version ambiguity required an explicit retry and two edits. The Codex compatibility check exercised a real local server using artificial input. None of these observations substitutes for the independent human search in Section 7.1. Serious dismissals, human review minutes and private-session preparation time were unmeasured here. The longitudinal study in Section 7.2 has not run.

### 8.6. Follow-up on known materials · 2026-12-30 UTC

**Dependence through collection.** A second [reading of the public proposal](results.md) at a commit eight first-parent steps later changed one of eight selected files. The six decisions remained four supported and two unknown. Conversely, the version labels in a [raw-input exercise](query.md) all matched the reference, yet two inputs were wrong. The coordinator keyed file contents by commit alone. Two templates from the same commit collided. The OCaml paths were inspected with Rails rules. One path produced a false current alarm and one passed by coincidence. Each method matched nine of ten reference rows but had correct inputs for only eight. Conditional on a shared error, agreement among reviewers offers little protection. Verify the binding from path and version to bytes before distributing common material.

Nine new agent conversations inspected two synthetic instructions per path and performed the queries. All three initial X reports contained that false alarm. All three Z reports correctly raised none. After recording the fault we froze a correction and verified all twenty path–stage combinations before dispatching X again. Git, pathspec and StillOnPar with Git each found the same three current issues in the first five, with zero false alarms and misses, at 35.978, 21.531 and 46.846 seconds respectively. The equal 600 s limit includes script writing, checking and relay. Common generation and installation are excluded. Separate operators and a single observation per cell prevent attribution of time differences to the software. This is a diagnostic on exposed examples. It does not satisfy Section 7.1.

**Measurement failure.** The [P03 controls](../../tests/test_probe_validity.py) distinguish an all-null answer from a claim of success. When a read is known to have failed, both lack a completed result. Only the latter contradicts that observation. Earlier grading could turn missing content into a decline in reporting accuracy. [Session and timing controls](../../tests/test_probe_aliases.py) also withhold comparisons when another spelling of a session UUID is reused or a retry overlaps the next window. A [local transport check](../../acceptance/probe-transport.json) used a real installed Codex client and synthetic server replies. Summing cumulative snapshots of 107 and 214 would count 321 input tokens for a thread with 214. Treating these artificial readings as provider billing would introduce a second error.

**What the comparison can say.** In [nine fresh trials](../../acceptance/relay/README.md) with 13 prompts, all three reviewers identified the relevant defect and each of three adjudicators disposed of both fixed claims correctly. The blocked worker failed completion and reported the block accurately. Four task–role pairs lack an earlier observation and five lack a verifiable model declaration. All eleven comparison outcomes are insufficient. The [sampling implementation](../sampling.md) can now represent censored follow-up. Its synthetic controls add no field observations to Section 7.2.

**Loss between reading and judgment.** On a one-file synthetic review, two of four responses correctly described a defect but added prose to an inventory of supplied process events. Neither could be admitted. The missing independent reading prevented adjudication. A versioned instruction change and four new conversations yielded four admissible replies. The adjudicator first interpreted “two copies of 1” as “exactly two elements.” Both reject `[1]`, but only the latter rejects `[1,1,2]`. After the coordinator supplied that distinction, the adjudicator confirmed the count defect and linked two duplicates. Its initial finding remained separate. All sessions shared infrastructure and the external slot used a local proxy. One such correction under explicit guidance cannot establish a causal effect of the new instructions or an advantage for Group 3. The original errors remain part of the measured cost of the process.

### 8.7. Can the procedure certify missing evidence? · 2026-12-30 UTC

We distinguished three failure modes in subsequent engineering trials. None contributes independent deliveries to the primary analysis.

**A syntactically complete objection.** In a controlled review, a placeholder in every field of the independent reading unlocked candidate access. A dismissal whose only counterevidence was `N/A` then closed a high-severity finding. Even a reference could rely solely on placeholder text. [Protocol 6](../panel.md) now rejects these omissions and exposes gaps during replay. A plausible but irrelevant argument can still pass this screen. The study first needs to report the fraction of eligible readings and decisions, then assess support against independent observations. Discarding rejected submissions could select for format compliance.

**A correct but redundant decision.** We [specified the exercise](https://github.com/Firstmeridian/stillonpar/commit/e55b68c2480afeb04ffb387a0e345e0c351aee82) before inviting four fresh conversations. A corrected historical delivery lost one duplicate tag. The current version passed. Each reader saw the historical text with the same one positive and one clean clause. The [retained results](../../acceptance/linked/README.md) show four first-pass hits on the same issue and no alarm on the clean clause. Three anonymized initial claims produced one high-severity confirmation and two duplicate links. G3's prior independent reading remained visible. The issue was already found and no competing false claim required correction. Counting the three dispositions as three independent successes would inflate the evidence for added value. One coordinator assigned labels. Shared infrastructure and a local surrogate for external review limit interpretation.

**Equal-looking budgets.** The frozen study indicator accepted constructed records with placeholder declarations or zero tokens on nonempty replies. The [supplemental screen](adjudication.md) compares receipt digests, requires consistent declared conditions and checks positive token counts. The original pilot lacks complete measurements under both rules. No scores were changed. Future comparisons should retain the response, eligibility reason and original resource readings separately, report exclusions by arm and vary the assumed cost of missing measurements.

### 8.8. Reconstructing the decision time · 2026-12-31 to 2027-01-01 UTC

**Delivery.** At 1.5 s a synthetic request specified three items. The answer came at 5 s, the declared handoff at 6 s and a withdrawal at 8 s. D and N each contained two items. On RC2, linking that future withdrawal changed two failures and `FIX` to two unknowns and `RECOVER`. Under [`declaration-1`](../decisions/0003-cutoff.md) the failures stand. Moving a verified withdrawal to 5.5 s retires the obligation. A coarse timestamp spanning handoff without a witness leaves it pending. The [precision controls](../../tests/test_review_cutoff.py) also require evidence that an explicit completion interval ended by delivery.

**Comparison.** After importing eight passes followed by eight failures, freezing the first eight produced `RECHECK_DECLINE` with p = 0.0078125 on the earlier comparator. The arithmetic describes eight discordant signs under fixed sampling. The post hoc choice violates that premise. Under [`matched-9`](../probe.md) the same late freeze retains the eight declines and −100 percentage points, marks the selection retrospective and withholds the probability. A separate, prospectively registered synthetic control with timely locks produces p = 2/256 and a request for review. An independent-inspection declaration and fresh failure exercised corroboration. No service behavior was measured.

**Effort.** Across three [scripted preparations](../prepare.md), the guided path reduced authored or edited JSON documents from eight to zero. Calls rose from 21 to 22. Each route required three confirmations and lacked one of six D/N versions. A correction within preparation took 1 ms as a scripted file edit and 139 ms as a separate CLI call. This measures script work only. On 2027-01-01 we [rechecked the public files](results.md) at both frozen ListCove revisions. Four static requirements passed and two runtime questions remained open at each revision. The original timing observations stand.

### 8.9. Second adjudication pilot · 2026-12-31 UTC

The [frozen second pilot](adjudication.md) used two new synthetic deliveries with separate reference judgments, including duplicates, stale observations and an issue omitted from the slate. Across ten unique claims, two were true, seven false and one unknown. Deduplication resolved none. Program checks correctly dismissed four and left six unresolved. The staged and single reviews each confirmed two true claims, dismissed seven false claims and deferred the unknown. Both noted the omitted defect independently of their final disposition lists. That issue stays outside the denominator.

Neither review wrongly dismissed a known claim, confirmed a false one or lowered a serious finding. Program checks retained one raw medium proposal below a high reference and one equivalent high proposal. The duplicate conflict stayed unresolved. Report raw undercalls and unique dispositions separately. A structurally acceptable reason or a correct truth label alone cannot certify the explanation or the severity.

The coordinator lost quote escaping in the first staged prompt's reply example on delivery A. The [transfer record](../../acceptance/rc3-adjudication/relay.json) preserves the deviation. Excluding A leaves a tie at 5/5 on B, all false. This restricted comparison has no opportunity to measure dismissal of a true finding. Each review arm used four requests. Relay windows totaled 115 s for the staged review and 139 s for the single review, including coordination. Unknown tokens, model identity, operator time and charges prevent a cost comparison. Neither pilot establishes an advantage or equivalence.

### 8.10. Can an alarm miss later correction? · 2027-01-01 UTC replay

A [synthetic control](../../tools/rework_trial.py) constructed 49 fictional attempts in three completed eight-pair plans with one additional confirmation trial and a fourth abandoned plan. It linked these to 14 fictional handoffs in two periods. The script reconstructs strata from receipts and checks sampled results against a separate enumeration. Clocks, labels and follow-up are simulated.

Five of eight first-period handoffs were classifiable and three were pending. One of two flagged and both sampled unflagged deliveries required correction, giving one false alert and two missed corrections for that outcome. The sampled estimate of the random-selection rate was 0.80, so estimated extra yield was −0.30. Enumerating all five classifiable deliveries gave 0.60 and −0.10 respectively. The weighted defect estimate was five versus four observed in the complete set. Sampling error and the difference between a defect and a correction both matter.

In the second period four of six deliveries were classifiable. One was pending and one lacked sufficient evidence. One missing outcome and one censored follow-up gave bounds [0.25, 0.75] for random selection and [0, 0.50] for extra yield. No point estimate is warranted. These cases test the estimator and exposure rules. They supply no evidence that fixed tasks predict real rework.

### 8.11. Can weaker evidence create a stronger claim? · 2027-01-02 UTC

We varied one record at a time in [synthetic histories](../../tests/test_review_cutoff.py). With a final response at 4.8 s, a demand at 5.5 s and handoff at 6 s, the demand was pending. Adding a contradictory completion in second 3 caused the earlier build to flag a failure at N. The end of the source turn supplied only an upper bound. It could not establish that the user spoke first. Requiring an order witness prevents this reversal. A demand proved earlier than the source start can still fail at N. A waiver has a separate boundary at handoff. Where several copies could be the selected source, each must support the ordering. A contrary clock in a summary can restrict that inference even when the summary cannot authorize a clause.

A second answer recorded only in second 6 could complete at or after the 6 s handoff. Substituting its earliest time for the earlier 4.8 s answer created a spurious failure. Only an answer already available at handoff can establish a later boundary. Across 15,498 synthetic timelines we varied the order of one to three replies, their precision and the instruction time. We enumerated representative completions on each side of the boundary. The amended rule agreed with the resulting order checks. This bounded check does not estimate the prevalence of timestamp damage.

[Aggregate consistency](../../tests/test_wsl_coverage.py) is a second problem. Let `n` be the number of deliveries, `a,b` the missing D and N versions, `u` unconfirmed deliveries, `m` exact versions lacking an attributable observation, and `x,k` counts of `UNKNOWN` and `UNCHECKED`. The stages share active clauses. In a delivery with conflicting checks, both stages show conflict or a higher-priority independent failure. Neither contributes to `x+k`. At most `h = n − ceil((x+k)/2)` deliveries can therefore carry a conflict. Two necessary bounds follow.

- `max(0, max(a,u) − h) + max(0, b − h) ≤ x`. Missing and unconfirmed D can coincide. Neither can be unchecked. Each conflict can cover at most one D and one N.
- `a+b+m ≤ 2h+x+k`. An unavailable stage outside a conflict must contribute an unknown or unchecked verdict. For the legacy aggregate use only the observable lower bounds `u ≥ 0` and `m ≥ k`.

**Within one delivery**, if N is unchecked and the D version is missing, D must be unknown. If both versions are missing, the pair can yield two unknowns or a shared conflict, never exactly one unknown.

The distinction matters when pooling deliveries. We generated a first delivery with a missing D version and conflicting requirements. Both verdicts were `CONFLICT`. A second delivery with `PASS` at D and `UNCHECKED` at N gave the combined report one missing D, one unchecked N and zero unknowns. Removing the second delivery's N version instead gave two missing versions across the deliveries and one unknown. Both reports passed. The same marginal counts cannot be interpreted as a single pair.

We generated single deliveries through the audit, added their count vectors and projected away the two unavailable fields for the older format. In an extended enumeration through six deliveries with and without history, 124,040 of 371,732 candidate vectors were reachable. The earlier validator also accepted 20,648 unreachable vectors. The revised checks matched this bounded enumeration. These counts describe a bounded space of combinations. They cannot estimate error rates in field reports. The [regression test](../../tests/test_wsl_coverage.py) repeats the smaller zero-to-three comparison. No aggregate can identify which observations actually occurred.

A third control substituted a grouped omission for one session in a registered eight-pair decline. The earlier build accepted an inspection and selected a handoff for follow-up. Current eligibility withholds the test and sample while retaining the eight transitions and archived receipts. [Replay checks](../../tests/test_probe_ledger_clock.py) also distinguish uncertainty in the comparison from uncertainty confined to its repeat. These are synthetic controls on evidence handling. They add no independent user, reviewer or provider observations to the pilots.

## 9. Limitations and conclusion

Selection for reconstructable work favors complete records. Redaction can remove decisive information, and subsequent fixes can leak reference answers. A correct output on a saved example can coexist with a defect elsewhere. Reviewers can share training, tooling and blind spots. Reference assessors can misread an evolving specification. Small numbers of independent families limit precision even with many comments. The proposed trial focuses on disposition quality given a fixed candidate set. Recovering defects no reviewer initially raised requires a separate search and a separate denominator.

The evidence supports versioned checks of explicit observations and reporting where reconstruction fails. Neither pilot demonstrated better decisions from delaying the candidate set. In the public comparison all methods found the same issues, and the additional preparation took time. The next studies should measure the full cost of selection and correction, include defect-free batches and test ambiguous independent families with reliable severity labels. An average improvement would still require a separate serious-error assessment before changing prioritization. Until then, retain manual review.

## 10. References and source verification

We checked the cited project documentation at the linked revisions. For ACL and EMNLP papers we checked the titles, authors, dates, identifiers and abstracts in the [publisher's data](https://github.com/acl-org/acl-anthology/tree/e338cafdb85b80593a280a03b1a7ad5ba6a8764d/data/xml) for 2025 and 2026. We limit claims to that material. We did not independently reproduce those experiments. See the [source audit](validation.md) for unavailable originals and citation qualifications. The RC3 [manifest](../../acceptance/references.json) lists 22 files. Twenty cover 16 cited works. The other two are publisher XML for the supplementary SLUMP entry and a METR README excluded as evidence. Four further leads remain unverified and contribute no empirical claim here. They are the OpenAI SWE-bench Verified analysis, two METR notes on transcripts and maintainer review, and *Frozen Judges, Moving Agents*. Reference [14] concerns a separate dataset.

[1] coding.sh. [Experiments, regrading saved outputs](https://github.com/jackulau/coding.sh/blob/cc55f7e8bc5af4c31d21db8a79578a6f6bfc9f4a/apps/site/src/pages/docs/experiments.astro#L197-L206). 2026.

[2] Episodic. [Linking a fix to earlier episodes](https://github.com/PiotrAleksander/episodic/blob/069b23e84bc7db78c34a150b349e25fdfcecf7d4/README.md#L147-L153). 2026.

[3] Podivilov et al. [AgentLens: Trajectory Reviews for Coding Agent Evaluation](https://aclanthology.org/2026.emnlp-industry.94/). EMNLP Industry, 2026. [Project](https://github.com/agent-lens/agent-lens-bench/blob/07c563b0c7c38824259a75833ee90e8d2853ceec/README.md).

[4] Yu et al. [UTBoost: Rigorous Evaluation of Coding Agents on SWE-Bench](https://aclanthology.org/2025.acl-long.189/). ACL, 2025. [Project](https://github.com/CUHK-Shenzhen-SE/UTBoost/blob/4f32782517f23940d3ede8cd1f250667873cc0c6/readme.md).

[5] h-a-forster. Overclaim project report, 2026. [Oracle conflict](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L244-L264), [Study 2](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L286-L353), [Study 1 rerun and parser change](https://github.com/h-a-forster/overclaim/blob/6e003b5c59f7d5b23427425e8e08446900f0aa56/docs/results.md#L687-L699).

[6] Kumar. SWE-PRBench: Benchmarking AI Code Review Quality Against Real Pull Request Feedback. [Evaluation harness](https://github.com/FoundryHQ-AI/swe-prbench/blob/379f0bfd8978a1734cd8399e115d04d4fdceeb89/README.md) and [rubric v0.4.1](https://github.com/FoundryHQ-AI/swe-prbench/blob/379f0bfd8978a1734cd8399e115d04d4fdceeb89/RUBRIC.md), 2026.

[7] Jiang et al. [CodeJudgeBench: Benchmarking LLM-as-a-Judge for Coding Tasks](https://aclanthology.org/2026.acl-long.888/). ACL, 2026.

[8] Bavaresco et al. [LLMs instead of Human Judges? A Large Scale Empirical Study across 20 NLP Evaluation Tasks](https://aclanthology.org/2025.acl-short.20/). ACL, 2025.

[9] Yitao Li. Who Drifted: the System or the Judge? Anytime-Valid Attribution in LLM Evaluation Pipelines. arXiv:2606.15474, 2026. [Author's method and citation](https://github.com/yitao416/driftjudge/blob/f98a83c6672def1888540dbb37749c323ced12bd/README.md).

[10] Ma et al. [Judging with Many Minds: Do More Perspectives Mean Less Prejudice? On Bias Amplification and Resistance in Multi-Agent Based LLM-as-Judge](https://aclanthology.org/2025.findings-emnlp.941/). Findings of EMNLP, 2025.

[11] Chen et al. [Multi-Agent-as-Judge: Aligning LLM-Agent-Based Automated Evaluation with Multi-Dimensional Human Evaluation](https://aclanthology.org/2026.acl-long.790/). ACL, 2026.

[12] Wunderlich et al. [Multi-Agent Reasoning Improves Compute Efficiency: Pareto-Optimal Test-Time Scaling](https://aclanthology.org/2026.acl-srw.1/). ACL Student Research Workshop, 2026.

[13] Tang et al. [How Coding Agents Fail Their Users: A Large-Scale Analysis of Developer-Agent Misalignment in 20,574 Real-World Sessions](https://aclanthology.org/2026.emnlp-main.1011/). EMNLP, 2026.

[14] METR. [Open Source Developer Productivity, Late 2025 Follow-on Study Results](https://github.com/METR/Measuring-Late-2025-AI-on-OSS-Devs/blob/55f007216a26493f0a9b7650ab3191cad7fb9e7f/README.md). Data specification and selection warning, 2026.

[15] KC and Budathoki. [Handoff Debt: The Rediscovery Cost When Coding Agents Take Over Interrupted Tasks](https://aclanthology.org/2026.emnlp-main.738/). EMNLP, 2026. [Author documentation](https://github.com/anjilab/agent-handoff-debt/blob/7ae51d0b8e9d0d85c4326dc7eab4bcd9de560e78/README.md#L3-L37).

[16] Patel et al. [Is Agent Code Less Maintainable Than Human Code?](https://aclanthology.org/2026.emnlp-main.2528/). EMNLP, 2026. [CodeThread](https://github.com/shaswatpatel123/CodeThread/blob/791233cd625dd5b607e7c7b9f2a25048cb6b4563/README.md#L6-L17).
