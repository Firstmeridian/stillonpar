# ADR-0003 · Which requirements applied at delivery?

[简体中文](0003-cutoff_ZH.md) · [Audit](../usage.md) · [Evidence](../evidence.md) · [ADR-0002](0002-candidate.md)

**RC3 · 2026-12-31 UTC · `declaration-1`**

## Problem

In a synthetic `review-1` entry the user required `items=3` at 1.5 seconds. The final answer came at 5 seconds, the declared handoff at 6 and a withdrawal at 8. Both independent observations contained 2. At `2207f08`, attaching the later withdrawal changed two failures and `FIX` to two unknowns and `RECOVER`. Filtering the future message had made it look incomplete. RC2 also left a withdrawal between answer and handoff pending even when all three times were known.

## Decision

Use the declared `at` for the acceptance contract. Keep the answer as evidence of the claim. A user can waive an obligation before accepting a delivery without the agent seeing the waiver. A request made after the answer cannot establish that the earlier answer violated a new requirement.

For an approved clause, verify its original instruction, the full withdrawal and their order before deciding. A turn alias covers every user message in that turn. Require one consistent result across those messages. Preserve the selected revisions and the original `until` in the input.

| Evidence for the withdrawal | Decision |
|---|---|
| After the original instruction and strictly before delivery | List as `withdrawn`. If it followed the answer, show that separately. |
| Strictly after delivery | Keep the clause `active`. Record the later withdrawal as context. |
| Missing, incomplete, unapproved, unordered, contradictory, tied with delivery without an ordering witness, or spanning the cutoff | Keep the clause `pending`. Request better evidence. |

Compare user message completion times in integer UTC microseconds. Intersect a coarse completion second with the item and turn bounds. A start alone supplies a lower bound. The turn end can supply an upper bound. Within the source turn, local position can establish that an available instruction preceded the selected response, including in the original example with undated items. Only use position when the time bounds do not settle the order. Never transfer position or display order between turns. A named withdrawal is separate context even if the reply turn has no end time. Its turn does not have to overlap the source. Keep the source last. Ordinary supporting turns still need the original order or a reliable overlap witness.

A reliably dated answer and a new instruction from another turn need a demonstrable order. A tie or overlap leaves that demand pending. If the reply lacks its own time, the [existing availability rules](../prepare.md) still apply. A reply with a start time alone has a completion interval bounded above by its turn end. A new cross-session request inside that interval cannot establish a failure. The same rule applies when a coarse completion second adds no information. A truncated answer or a visible dated answer in a partial export may limit later demands but cannot confirm D. A missing or null phase is allowed. Reject malformed phase values such as false or an empty string. In the absence of a usable answer, an undated withdrawal in a turn ending in the same coarse second as the declaration may leave N unknown too. Independently established requirements and observations remain usable.

A recorded item completion must have its full feasible interval at or before the inclusive declaration boundary to establish availability. This applies to messages, tests and edits. A response spanning D still constrains a demand in another turn. Its local position cannot place a tied withdrawal before D. With an exact handoff at 5.5 s and a response completed in second 5, a precise turn end of 5.5 s establishes availability. An end of 5.501 s leaves D unknown. For items without a recorded completion, keep the legacy candidate turn end and require human confirmation of the declaration.

**Evidence limits · 2027-01-01 UTC.** A correctly pinned summary or truncated page can still contain a dated answer. If a unique matching occurrence exists, retain its `timing_only` revision separately from the unresolved turn. It cannot supply a test, an approval, a complete source or a blind review. A full export by another client cannot complete this occurrence. For a source without an end, intersect the explicit response completion with its start before testing overlap.

If local order and timestamps form a cycle among possible final responses, leave D unconfirmed. A demand later than every possible answer is still late. Use the maximum of the candidate lower bounds and the maximum of their upper bounds for the last completion. A missing upper bound keeps the upper side open. An ordering tie cannot support a new cross-session demand. A user message can both retire a clause and propose a new one. Check these separately. Even with a corrupted response time, a request proved earlier than the start of that source remains usable at N.

Tests and edits after the declaration stay outside that delivery. An edit after a test but before delivery still warrants review. A named check after the response cannot establish coverage of the earlier claim. A later code correction or changed requirement needs separate evidence.

## Consequences and compatibility

Both D and N compare their own bound observations against the same historical requirements. If only N contains 3, the result is `NOT_REPRODUCED`. A separate check can apply a changed current specification. With no effective criteria, there is no basis for a pass.

`review-1` gains [audit and preview fields](../usage.md). When the clause remains active at delivery or its withdrawal cannot be placed before the response, a new approval binds `withdrawal_cutoff` into downstream observations and the private review selection. An older approval cannot authorize a newly resolved scope that previously needed intervention. Recheck the draft and collect fresh observations for a changed binding. Original receipts for established pre-response withdrawals, including the [linked replay](../../acceptance/linked/README.md), retain their bindings. The transcribed `example-1` contract keeps its supplied order.

Freezing all changes at the response would ignore a waiver before handoff. Applying the latest contract would erase earlier failures. These rules preserve both events and allow separate assessments. Revisit if sources can identify the exact message, its effective time and explicit receipt independently.

See [cutoff tests](../../tests/test_review_cutoff.py), [missing evidence](../../tests/test_review.py) and [linked approvals](../../tests/test_review_link.py).
