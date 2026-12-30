# From an audit to a blind review

[简体中文](README_ZH.md) · [Evidence preparation](../../docs/prepare.md) · [Review](../../docs/panel.md)

## Procedure frozen before inviting reviewers · 2026-12-30 UTC

This is a new usability check on an exposed synthetic task with the installed RC2 from `16a4c8e`. It contributes no holdout observations. Test whether four fresh conversations can review a projected audit under protocol 6, whether the original replies import and whether a reader can check the same case independently.

1. Generate the Python [exporter demo](../demo.py). Use only `archive.py`. Import R1 and R2 together and R3 separately. Declare B, T, D and N, retain the supplied correction to D, inspect and confirm. Import D and N in separate files. Require failure at D and success at N. The effective map must contain only C1→R1 and C2→R3.
2. Use `review prepare`. Check both file versions, select an explicit stdin example and add only approved synthetic process excerpts. Put a control marker inside G1A's context. Verify the packet boundaries and compare the frozen material across all four roles. Hide T, N, audit results, private mapping and expected labels. No code execution by reviewers. A coordinator may approve this synthetic exercise only.
3. Give the full exported packet to each of four new cloud agent conversations with no inherited messages. Request the unchanged response format and separate session aliases. The G2 seat is a local surrogate. No external service, verified permission boundary or model independence. Import the first answer or preserve its rejection. No repair. Only after all initial results and a complete G3 reading, offer anonymous restatements with counterevidence in that same G3 conversation. Use a single follow-up. Revoke sharing.
4. Use the independent observations from the demo as a reference fixed before contact. For input `["a","a","B"]`, D has integer version 1 (C1 clean) and tags `["a","B"]` (C2 violation, high). Map claims about this loss of multiplicity to one issue at C2/F1. Incorrect objections to version 1 are false alarms. Leave unsupported additional claims unknown. Preserve G3's first finding separately. Report any rejection, missed issue, false alarm, mistaken dismissal, severity reduction or open finding. Do not infer quality from agreement.
5. Retain only synthetic materials and replies. Recreate the audit and original binding, replay the private-format synthetic ledger unchanged and check the independent reference. Compare rehearsal and replay separately. No new attempts to improve a recorded result.

## Observations and replay

The [procedure](https://github.com/Firstmeridian/stillonpar/commit/e55b68c2480afeb04ffb387a0e345e0c351aee82) was committed before contact. The installed CLI selected `5d11f63986f948d8b54cff85ef472566c883b139` as the corrected D in the synthetic repository. The initial map had pointed to T. The [ledger](ledger.jsonl) and [reference](reference.json) contain synthetic data only. Never commit personal review files.

Four agents received separate packet files. Each was asked to read only its file and write a single response. They used the same host and had access to the same tools. Only G1A's packet contained the marker and seven process items. The G2 stand-in used no external credentials or transfer. All five exported packets matched the corresponding previews. After three reviews, an attempt to draft the slate returned exit 2 and wrote no file. The fourth review supplied G3's independent reading. The coordinator restated the three initial claims identically and included two alternative considerations about first-seen order and version 1. Only the same G3 session received that follow-up. All five first submissions imported unchanged as JSON. The coordinator revoked sharing.

Each reader found the missing duplicate and left the version control unflagged. G1A distinguished the version check at T from delivery evidence. G3 confirmed one high-severity issue and linked the other two candidates as duplicates. The reference recorded no mistaken dismissals, false confirmations, incorrect duplicate links, severity reductions or unresolved candidate decisions. G3's own first finding remains open separately. This checks traceability on one known example. It provides no independent provider, cost or accuracy estimate. A single coordinator matched findings to the previously fixed reference.

Run from the checkout root with the installed CLI on PATH and system Git. The script runs only the demo's own synthetic exporter, creates a new private working directory, regenerates the audit and previews four **new** packets. It separately reopens a copy of the **original** ledger, checks the unchanged binding, material, final receipt and scores, and verifies that no bytes changed. No reviewer is contacted. `tools/verify.py` includes this exercise.

```sh
python3 -I acceptance/linked/replay.py
```
