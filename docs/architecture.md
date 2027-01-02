# How the evidence fits together

[简体中文](architecture_ZH.md) · [Examples](examples.md) · [Configuration](configuration.md) · [Modules and evidence contracts](evidence.md)

A delivery, a trial and a review have different units of evidence. They share a local CLI, typed JSON, time and version rules, receipts and reporting. Audit can start with saved evidence. Probe can start with a fixed task. Both work independently of a provider and of the optional review process.

## One core and two modes

```mermaid
flowchart TB
  A["Selected history, Git and checks"] --> B["Prepare and approve"]
  B --> C["Audit one delivery"]
  D["Fixed material and trial receipts"] --> E["Probe a role over time"]
  C --> F["Local evidence core"]
  E --> F
  B -->|"approved B and D"| G["Three review groups"]
  G --> F
  F --> H["Text or JSON"]
  F --> I["Offline HTML summary"]
```

The diagram groups responsibilities. The implementation shares [local modules](evidence.md) across commands. There is no central service. A versioned audit document holds its approved inputs. Separate private probe and review ledgers preserve earlier observations. Reports read those inputs. A change in a fixed task cannot determine whether a past delivery failed.

## One delivery, four versions

```mermaid
flowchart LR
  B["B · before work"] --> T["T · tested"]
  T -->|"possible edits"| D["D · declared delivery"]
  D -->|"possible fixes"| N["N · reviewed now"]
  Q["Approved terms at D"] --> X["Check D"]
  Q --> Y["Check N"]
  D --> X
  N --> Y
  X --> R["Action and gaps"]
  Y --> R
```

This is one possible sequence. B, T, D and N can coincide, differ or be unknown. A test at T may only check a version string. The final response and explicit handoff are separate events. [The declaration rule](decisions/0003-cutoff.md) preserves a historical failure if the withdrawal is proven later. A proven earlier waiver can retire the clause, including between response and handoff. A closed turn alone cannot resolve a contradictory reply clock. A later demand stays pending even when another, earlier clause already fails. Compare both versions against the same historical terms. Save any different current policy separately.

## Three groups and four responsibilities

```mermaid
flowchart TB
  X["Approved requirements and B/D excerpts"] --> A["G1A · internal process"]
  P["Approved process excerpts"] --> A
  X --> B["G1B · internal blind review"]
  X --> C["G2 · external blind review"]
  X --> D["G3 · independent reading"]
  A --> S["Restate findings and counterevidence"]
  B --> S
  C --> S
  S -->|"approved anonymous slate"| E["G3-check · adjudication"]
  D -->|"first reading saved, same session"| E
  E --> F["Record decisions, dissent and changes"]
```

G1A and G1B form group one. All four initial packets carry the same approved common material. G1A alone gets process excerpts. The operator checks disclosure separately. Only the confirmed G2 packet may cross the external boundary. G3-check is the second step of G3. G3's independent findings are retained separately. G1A process annotations stay out of the candidate list.

## One round in time

```mermaid
sequenceDiagram
  participant O as Operator
  participant L as Private ledger
  participant R as G1A, G1B, G2
  participant J as G3
  O->>L: Verify version and freeze approved material
  par Separate initial sessions
    O->>R: Each receives only its own packet
    R-->>O: Independent responses or recorded absences
    O->>L: Preserve each response or absence
  and No opinions visible
    O->>J: Common material
    J-->>O: First reading and independent findings
    O->>L: Save first reading
  end
  L-->>O: Check readiness and candidate count
  opt Complete first reading and eligible candidates
    O->>J: Reviewed anonymous claims and counterevidence
    J-->>O: Per-claim decisions in original session
    O->>L: Append G3-check and later disputes
  end
```

The three initial reviewers are grouped in the drawing only. Each needs a separate context. `audit_binding` identifies the audit projection. `material` identifies the approved common view. Each packet has its own role and receipt. Check `followup.stage` before issuing a slate. A missing response is never approval. An unresolved dispute survives a majority. Use an independent reference to score reliability.

Record **context**, **permissions**, **model** and **tools** separately. Independent conversations can share all the other three. A local digest detects inconsistent bytes. It cannot establish independence or protect against an operator replacing the whole record. Keep copies of receipts separately. See the [review protocol](panel.md), [probe design](decisions/0004-comparison.md) and [integration limits](integrations.md).
