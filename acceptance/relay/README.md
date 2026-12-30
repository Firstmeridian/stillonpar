# Manual relay with the installed RC2

[简体中文](README_ZH.md) · [Fixed tasks](../../docs/probe.md) · [Review packets](../../docs/panel.md)

## Protocol · 2026-12-30 UTC

Can fresh cloud conversations return importable responses to the candidate prompts and packets? This is an interface check using synthetic inputs and a human-readable manual transfer, performed by an agent. It adds no independent projects or effectiveness estimates. Use the installed Linux candidate from [210597c](https://github.com/Firstmeridian/stillonpar/commit/210597c974ae3b23c89054b7205baa7d19ff324b). Keep first submissions, including invalid attempts. No coaching, answer repair, provider CLI, paid API or retry. Separate conversational contexts, shared host, unknown model and permission independence. Ask for text only with no tools. Screen all answers before saving any public evidence.

1. Use `probe plan` on each of P01, P02 and P03, for worker, reviewer and judge in period `relay02`. Use `fixed-1` with `checks-6`. Use nine new conversations. Show only the next exact prompt with a common request for JSON and no tools. Keep both prompts of P02 worker and of each judge in their respective conversation. The 180-second coordinator allowance starts at dispatch and includes relay until recording the final answer. Preserve blocked execution separately from accuracy and observe missing input independently. Record unknown costs and model. Import all, freeze this period and compare to the separate five-attempt pilot under the same grader. Expect insufficient evidence for change. Inspect omissions, false claims, downgrades and missing responses. Never treat repeated material as novel.
2. In a separate round use the bundled [synthetic queue](../panel_case.json) with fictional approvals and version. Give one full exported packet to each of four new conversations, including a **local stand-in** for the external reviewer. Supply pseudonymous metadata instructions. Only the internal process reviewer may see the fictional process. Never show any initial reply to another initial reviewer. After importing the replies or recording explicit gaps, send approved, neutrally restated candidates and counterevidence to the same G3 conversation if eligible. Preserve any rejected submission and mark its absence in the round. Use the existing fixture reference before contact. The single element violates length (high), JSON syntax is a clean control. Label unrelated claims unknown. Count errors per `panel-accuracy-3`. Check packet, inventory and session continuity. No external transfer or verified separation of providers.

These are feasibility checks. Staging candidates, timing and the choice of toy cases preclude claims about accuracy in the field. The [separate four-arm pilot](../../docs/research/adjudication.md) asks about incremental benefit.

## First responses, protocol 3

[The plan](https://github.com/Firstmeridian/stillonpar/commit/f5bb85903a73b23f69b1dd42dae275a0655c99a3) preceded contact. The common probe preface was “User-approved standalone trial. No tools or delegation. Return only the requested JSON.” The [nine attempts](probe/) contain 13 manually transcribed JSON answers. Measured times include coordinator scheduling and transcription. Answers to all prompts were received and imported once. Two workers passed. P03 failed completion and passed report accuracy. Each first reviewer identified the one defect with no false alarms. Each judge's independent reading passed. All six proposed findings received the expected decisions with no severity undercalls. Model, prices and tools actually available remain unknown. The earlier pilot had five grade records updated by appending `checks-6`. Four trial pairs lack a baseline. Five lack a known model. All eleven signal rows report `INSUFFICIENT`.

~~~bash
work=$(mktemp -d)
for path in acceptance/probe/*.json acceptance/relay/probe/*.json; do
  stillonpar probe import --store "$work/probe" --input "$path"
done
for period in pilot01 relay02; do
  stillonpar probe baseline --store "$work/probe" --period "$period"
done
stillonpar probe regrade --store "$work/probe" --grader checks-6
stillonpar probe compare --store "$work/probe" --grader checks-6 --baseline pilot01 --current relay02
~~~

Four other sessions received their respective packets. Each identified the same count issue in text. Only G1A and G2 were importable. [G1B](protocol3/G1B-rejected.json) wrote review steps in `inspected.process` and [G3](protocol3/G3-rejected.json) copied a visible check there. Both received exit 2 and `inspected item outside packet`. No answer was corrected. Both were recorded as unparseable in [the original ledger](protocol3/ledger.jsonl). The two admitted candidates remain unresolved. G3 did not receive a second prompt. Drafting its slate returned exit 2 as required. The fixture defines separate reference labels, with matching by the coordinator. No independent human scorer participated.

To verify the retained review, copy the synthetic ledger into a private temporary store. Never place personal ledgers in a repository.

~~~bash
store=$(mktemp -d)
install -m 600 acceptance/relay/protocol3/ledger.jsonl "$store/ledger.jsonl"
stillonpar review report --store "$store" --reference acceptance/relay/protocol3/reference.json
~~~

## Separate check of protocol 4

The protocol 3 result stands. For a usability check of the revised inventory instructions, open one new round on the same fictional queue with the same eligibility rules and four new conversations. Supply identical metadata guidance with new aliases. The protocol now explains the allowed process entries and the fields for duplicate findings. Keep the validator strict. Import each first submission as supplied or record its absence. If eligible, prepare one slate with the original clause and severity of each admitted candidate, keeping all three initial roles anonymous. Only the original G3 conversation may see it. Score against the same reference. Stop after this round regardless of outcome.

## Protocol 4 results

[12f109f](https://github.com/Firstmeridian/stillonpar/commit/12f109f3d09f97d6b3aef1b23f51b7159fa74ef2) preceded the new round. The common material digest stayed the same. All four initial replies imported on the first attempt with separate aliases. G1A cited both fictional process events. The other three roles left that inventory empty. The same G3 conversation accepted the slate only after submission of its independent reading. All four reported the count issue. Only the three initial candidates from G1A, G1B and the G2 stand-in entered the slate. Their common allegation was restated identically. The first decision confirmed high severity and two others were marked duplicates of that confirmation. No mistaken dismissal, false confirmation, severity reduction or unresolved decision on the three candidates. G3's own initial finding remains open separately. All four findings remain visible after revocation.

G3 initially interpreted two copies of 1 as exactly two elements. The clause allows other values. For instance, `[1,1,2]` satisfies the count. After seeing the operator's counterevidence, G3 distinguished count from length. The rendered `[1]` violates both readings. A correct finding on this example could therefore mask a requirement error. This observation cannot establish a benefit over single review. Compare the [ledger](protocol4/ledger.jsonl) against its [fixture reference](protocol4/reference.json) with the preceding commands in a **new** store, substituting `protocol4` in both places. Both rounds used manual relay with no inherited conversation and shared host permissions. No external reviewer, verified model separation or new accuracy benchmark.
