# Choose a configuration

[简体中文](configuration_ZH.md) · [First run](getting-started.md) · [Examples](examples.md) · [Architecture](architecture.md)

RC3 takes command-line options, selected files and explicit receipts. There is no global profile to edit. The following combinations are recommendations. A profile name is never an option.

```mermaid
flowchart TD
  A["Choose a question"] -->|"What failed?"| B["Offline · one audit"]
  A -->|"What should we fix?"| C["Daily · audit and optional review"]
  A -->|"Did performance change?"| D["Research · registered probe"]
  B --> E["Explicit inputs and private output"]
  C --> E
  D --> E
  E --> F{"External action needed?"}
  F -->|"No"| G["Keep local"]
  F -->|"Yes"| H["Check visibility, scope, cost and consent"]
```

| Start with | Required locally | Add when needed |
|---|---|---|
| Offline | Linux, Python 3.11+ and installed wheel. A transcribed `example-1` needs only `audit --input`. | HTML and a local browser. No account, Node.js or credential. |
| Daily | A private work directory, approved copies, complete Git objects, time zone data and independent checks. | Selected snapshots, Skill and separate review sessions for a dispute. |
| Research | A new private ledger, a registered design, fixed task, role, grader and conditions. | Blind follow-up, metering and comparison against independent labels. Keep the answer key outside the subject's view. |

## Set the boundary before collecting

| Purpose | Setting | Meaning |
|---|---|---|
| Select | `--index FILE`, `--session HANDLE`, `--context` on `prepare list` | Repeat file and session options as needed. Context retains other turns. Supply no home directories. |
| Time | `--since YYYY-MM-DD --until YYYY-MM-DD --timezone Asia/Taipei` | Start inclusive, end exclusive. Default UTC. Listing uses candidate ends, audit uses declared handoffs. |
| Map | `--repo PATH`, `--map D=FULL_ID` on `prepare draft`, optional `--snapshot FILE` | Select exact objects. A suggestion never authorizes a mapping. [Record missing versions](prepare.md) explicitly. |
| Observe | `prepare observe --observations TEMPLATE --result ENTRY STAGE VERSION FILE --checker NAME --environment NAME` | Use one separate output per check and the exact version from the request. Keep selected snapshot files out of the results. |
| Compare | `probe design`, `register`, `baseline`, `compare --plan RECEIPT` | Register before the first observation. Lock every baseline before the split. Period lists support exploration only. |
| Store | `--store DIR` on review and probe operations | Separate directories, owner only. Keep copies of the original ledger and receipts. Read-only reports need no write access to evidence. |
| Disclose | `review preview` then `review export --confirm ID` | Initial case approval and G2 disclosure are separate. Check each exact packet. Export saves a local file. |

## Read a report

Text is the default. Use `--format json` to inspect the full local evidence. `audit`, `review report`, `probe report` and `probe compare` also accept `--format html` with optional `--lang en` (default) or `--lang zh`. Redirect standard output to a **new** file inside a private directory. The shell may truncate an existing destination even if the command fails. Keep `--seal` separate from HTML output.

The self-contained HTML shows a limited projection of the same judgments, using aliases instead of local identifiers by default. Use `--include-labels` only after approving IDs, version and field labels for that file. The language, theme and filters run inside the page. Without JavaScript, expand individual entries manually. Evidence, status counts and patterns can still be sensitive. Keep the original JSON and inputs for replay.

The audit view separates a captured command status from the process exit code. A failed command can have exit code 0. Check gaps such as a test after the response. Transcribed examples without an execution status only display the reported exit code. Neither number nor status certifies the delivery.

## Optional integrations

[Skill installation](integrations.md) uses preview and confirmation. Live Codex trials and the Copilot G2 command are experimental and may cost money. Check grant, client version, permissions, model, budget and destination first. The API extension requires an operator-supplied adapter. Automatic history discovery, a hosted dashboard and automatic code changes are outside this release.
