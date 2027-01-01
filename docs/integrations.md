# Codex Skill and external review

[简体中文](integrations_ZH.md) · [Install the CLI](../README.md) · [Review packets](panel.md) · [Controlled probes](probe.md)

## Install the Skill

Install the CLI first. Make sure `stillonpar --help` works in the environment used by Codex. The wheel contains both [the entry point](../src/stillonpar/skill/SKILL.md) and its Chinese translation. They are instructions. They install no hooks, start no listeners and grant no permissions.

Choose your personal skills root or an authorized tooling checkout. Keep it outside the project under audit. For example, run these in Bash.

```bash
root="$HOME/.agents/skills"
stillonpar skill install --root "$root"
read -r -p "Installation ID: " id
stillonpar skill install --root "$root" --confirm "$id"
```

The preview ID covers the resolved target and exact text. Repeating installation with identical files is harmless. An existing copy with changes or extra files blocks the operation. To update, move your old Skill directory outside the discovery roots, compare the preview and install again. To uninstall, remove only the verified `stillonpar` subdirectory you installed. Keep your evidence separately.

Start a fresh Codex session in the approved workspace. Select `$stillonpar` and specify which input files may be used. Example request with the synthetic example available in the checkout.

> $stillonpar Use the installed CLI to audit only acceptance/synthetic/evidence.json. Report missing deliveries separately. No network, model delegation or project execution.

Codex itself may require network access to answer you. The offline CLI works independently. The [local API trial](../tools/codex_trial.py) previews by default. With `--run` it installs into a new temporary home, checks the enabled entry and exact path through `skills/list` and exercises the [synthetic history](prepare.md). This succeeded on Linux with Codex CLI 0.172.0-alpha.2 and 0.180.0. It checks discovery without a model turn. The [official App Server protocol](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md) describes discovery and invocation.

## Reproduce the integration checks

From the checkout use the Python environment containing the wheel. These commands only preview the tests. Read the scope and add `--run` to **one** selected command. The transport commands also accept `--client 0.172.0-alpha.2`. Put the corresponding trusted native client on PATH. Never point a test at personal history.

~~~bash
python3 -I tools/codex_trial.py --installed
python3 -I tools/probe_transport_trial.py --client 0.180.0
python3 -I tools/probe_transport_trial.py --skill --client 0.180.0
python3 -I tools/probe_transport_trial.py --paged --client 0.180.0
python3 -I tools/copilot_trial.py --api-only
python3 -I tools/copilot_trial.py
~~~

| Check | Real operation | Limits |
|---|---|---|
| App Server | Page through two invented legacy turns in a fresh home, check the item endpoint and the exact installed Skill path | Linux socket guard required. This measures discovery and local reads. |
| Transport | Real `exec` and `resume`, two turns each for a P02 worker, a P01 judge and a stale receipt control | Synthetic responses and usage on loopback. The control must report `protocol_error`. |
| Transport with `--skill` | Compare a plain request and an explicit `$stillonpar` request in separate temporary homes. Verify the complete installed instructions arrive only on selection. | No inference or tool calls. A local request containing the text cannot establish that a model will follow it. |
| Transport with `--paged` | Compare two freshly captured full turn pages and four item pages with the known local messages. | Default summaries, unloaded items and a missing older page must still report gaps. |
| G2 API | Pass a fictional approved packet to a local callable. Check explicit import and denial before export and after revocation with the seat still open. | `--api-only` requires no Copilot client. Linux socket guard required. |
| G2 preflight | Add native Copilot version, help, credit floor and missing authentication checks | No credentials or review packet supplied to the client. No online reply or billing check. |

Both tested Codex versions succeeded on these local controls. In both, the legacy item endpoint returned `-32601`. The direct rollout importer retains an explicit coverage gap. Each simulated turn supplied 107 input and 13 output tokens. On resume the CLI reported 214 and 26. See the [event processor](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L715-L738) and the [Skill loader](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/ext/skills/src/loader/host.rs#L144-L200). The loopback checks use a test provider, no inherited credentials and isolated homes. They require a clean host and cannot prove OS isolation. Even with shell access disabled, both clients advertised `apply_patch`. The fixture never requested it.

## Optional GitHub Copilot CLI

Prefer manual G2 handoff when authorization, isolation, model availability or budget is uncertain. The adapter is experimental, may incur charges and sends the approved G2 packet to a provider. Never give it private sessions, nonpublic code or credentials embedded in material. See [the tested CLI release](https://github.com/github/copilot-cli/releases/tag/v1.0.129) and consult `copilot help permissions` in your environment.

1. On an isolated host with a trusted executable and PATH, initialize and preview a [review](panel.md). Export the **G2** packet locally only after approving the specific content. Do not copy a private review store to another party. Only run this adapter on an operator-controlled host. Use manual packet transfer if the host cannot be separated from confidential material.
2. With the exported round in `$store`, preview one new CLI session. The output directory must already exist outside the store. Choose a supported model ID and set `$model` explicitly.

```bash
stillonpar copilot --store "$store" --out "$work/copilot.json" --model "$model" --credits 30 --seconds 120
```

3. Stop at preview unless separate account and cost approval is in place. Check the executable, checksum, full packet, instructions, model, flags and limits. With explicit permission only, provision a dedicated `COPILOT_GITHUB_TOKEN` through a secure environment. Repeat the exact command with `--isolated --confirm "$adapter_id"` using **the adapter's** ID. This is a second authorization. It is separate from the local export ID.
4. Inspect the new private response. If acceptable, use `stillonpar review import --store "$store" --input "$work/copilot.json"`. For missing or failed reviews use `review absent` and give the reason. A retry can cost credits. `review revoke` blocks subsequent adapter access. It cannot recall bytes already sent.

A temporary home and empty work directory, minimal environment, stdin, exact version check, explicit model, 30–100 credit session limit, elapsed timeout and bounded output reduce exposure. Tool flags restrict available tools to `ask_user` while disabling questions and denying shell, file, URL and memory tools. Built-in MCP servers, custom instructions, automatic updates and client telemetry are disabled by request. These requests cannot prove isolation, total invoice cost or server-side retention. The checksum identifies the launcher. With an npm wrapper it does not cover the backing executable or Node. Verify the whole installation. Isolation defaults to unknown in the reply. Session IDs are local aliases and the model is a request.

In a Linux offline test the real 1.0.129 CLI rejected a one-credit limit. At 30 it parsed the same options and stopped at missing authentication with new sockets blocked. A simulated CLI exercised full receipt validation and manual import. No paid run or live response was tested.

## API extension

A trusted host application may call `stillonpar.integrations.exchange(store, packet_id, adapter)`. The callable accepts canonical G2 bytes and returns one response dictionary. The boundary rechecks prior export and packet ID, then validates the reply without importing it. The host is responsible for endpoint approval, a second transfer preview, secrets, costs, log handling, timeouts and isolation. Never load adapter code from supplied evidence. No hosted API or third-party SDK is required.

Preview launches no provider process. The confirmed plan counts two CLI invocations. The first checks the local version without the token or packet. The second requests one review. These counts do not measure provider usage. The CLI checks authorization again after the version probe, immediately before dispatch. A concurrent revocation after this last check cannot interrupt an in-flight request. Coordinate transfers with the operator. The response is screened in full, including fields that the adapter replaces. A reported shared context disqualifies the reply. Other admitted sharing is retained. Positive isolation claims remain unverified.

Before assigning its local alias, the adapter rejects a reported session alias that matches an initial review already in the store, ignoring case. It recognizes compact, hyphenated, braced and URN spellings of a UUID. A missing, blank or `unknown` alias or an all-zero UUID provides no evidence of isolation. The adapter cannot check against reviews imported later. Check actual session separation before accepting the reply.

The local subprocess adapter rejects a successful exit when its reader closed the input pipe with packet bytes still unwritten. A nonzero exit remains a process failure. A complete write only establishes transfer into the pipe. It cannot establish that the recipient read, understood or checked every byte. A custom adapter must enforce its own transport checks.
