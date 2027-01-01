# Codex Skill 与外部审查

[English](integrations.md) · [安装 CLI](../README_ZH.md) · [审查材料包](panel_ZH.md) · [受控复测](probe_ZH.md)

## 安装 Skill

先安装 CLI，确认 Codex 所在环境能运行 `stillonpar --help`。wheel 同时包含[入口文件](../src/stillonpar/skill/SKILL.md)和中文译本。两者是操作说明，不安装钩子、启动监听或授予权限。

选择个人技能目录或获准的工具仓库，放在被审项目外。以下使用 Bash。

```bash
root="$HOME/.agents/skills"
stillonpar skill install --root "$root"
read -r -p "Installation ID: " id
stillonpar skill install --root "$root" --confirm "$id"
```

预览 ID 绑定解析后的目标和准确文本。内容相同可重复安装。已有副本如有改动或多余文件，操作会停止。升级时先把旧技能目录移到发现范围外，比较预览后再安装。卸载时只移除已核实由你安装的 `stillonpar` 子目录。证据另行保存。

在获准工作区中开启新的 Codex 会话，选择 `$stillonpar`，指明可使用哪些输入文件。检出目录中有合成样例时可这样请求。

> $stillonpar 仅用已安装的 CLI 审计 acceptance/synthetic/evidence.json。缺失交付单列。不要联网、委派模型或执行项目。

Codex 自身回答时可能需要联网，离线 CLI 可以独立工作。[本地 API 试验](../tools/codex_trial.py)默认仅预览。加 `--run` 后在全新临时主目录安装，通过 `skills/list` 核对启用状态和准确路径，再验证[合成历史](prepare_ZH.md)。Linux 上的 Codex CLI 0.172.0-alpha.2 和 0.180.0 均已通过此试验。只验证发现，不发起模型轮次。[官方 App Server 协议](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md)介绍了发现和调用。

## 复验集成

从仓库根目录使用安装了 wheel 的 Python 环境。以下命令只预览试验，核对范围后，给**选中的一条**加 `--run`。传输试验也支持 `--client 0.172.0-alpha.2`。将对应的可信原生客户端加入 PATH。不要将试验指向私人历史。

~~~bash
python3 -I tools/codex_trial.py --installed
python3 -I tools/probe_transport_trial.py --client 0.180.0
python3 -I tools/probe_transport_trial.py --skill --client 0.180.0
python3 -I tools/probe_transport_trial.py --paged --client 0.180.0
python3 -I tools/copilot_trial.py --api-only
python3 -I tools/copilot_trial.py
~~~

| 检查 | 实际操作 | 边界 |
|---|---|---|
| App Server | 在全新主目录分页读取两个虚构旧格式回合，检查条目接口和已安装 Skill 的准确路径 | 须启用 Linux 套接字限制。只测发现及本地读取。 |
| 传输 | 真实 `exec` 和 `resume`，P02 执行者、P01 裁决者及过期回执对照各两轮 | 本机回环提供模拟答复与用量。对照须返回 `protocol_error`。 |
| 传输加 `--skill` | 分别在独立临时主目录发普通请求和明确点名 `$stillonpar` 的请求，核对仅点名时送达完整安装指令 | 无推理或工具调用。请求中出现指令不能证明模型会遵循它。 |
| 传输加 `--paged` | 将新录制的两页完整回合和四页条目与已知本地消息对照。 | 默认摘要、未加载条目和缺少较早分页时均须报告缺口。 |
| G2 API | 向本地函数传入获准的虚构材料包。验证显式导入，以及导出前和撤销后仍有空位时均拒绝交接。 | `--api-only` 不需要 Copilot 客户端。须启用 Linux 套接字限制。 |
| G2 预检 | 加测原生 Copilot 版本、帮助、最低额度和缺少认证时的行为 | 不向客户端提供凭据或审查包。未验在线响应和计费。 |

两个受测 Codex 版本均通过这些本地对照。两者的旧格式条目接口均返回 `-32601`。直接导入 rollout 仍会明确提示覆盖缺口。每次模拟答复提供 107 个输入和 13 个输出 token，续会后 CLI 报告 214 和 26。参见[事件处理器](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L715-L738)与 [Skill 加载器](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/ext/skills/src/loader/host.rs#L144-L200)。回环检查使用测试端点和隔离主目录，不继承凭据。须在干净主机运行，不能证明操作系统隔离。即使禁用了 shell，两个客户端仍声明 `apply_patch` 可用。试验从未请求该工具。

## 可选的 GitHub Copilot CLI

授权、隔离、模型可用性或预算不确定时优先人工交接 G2。适配器属试验功能，可能收费，会把已批准的 G2 包发送给提供商。不得提供私人会话、非公开代码或夹在材料中的凭据。参见[所测 CLI 版本](https://github.com/github/copilot-cli/releases/tag/v1.0.129)，在实际环境查阅 `copilot help permissions`。

1. 在具有可信可执行文件和 PATH 的隔离主机初始化并预览[审查](panel_ZH.md)。只有逐项批准后才能在本地导出 **G2** 包。不要把私有审查目录复制给他人。适配器只在操作者控制的主机运行。如主机无法与保密资料隔离，用人工传包。
2. 设已导出的审查轮次目录为 `$store`，预览一个新 CLI 会话。输出目录须已存在且位于存储目录外。选受支持的模型 ID，明确设置 `$model`。

```bash
stillonpar copilot --store "$store" --out "$work/copilot.json" --model "$model" --credits 30 --seconds 120
```

3. 未单独获准使用账号和费用时停在预览。核对可执行文件、校验值、完整材料、提示、模型、选项与上限。仅在明确获准后，通过安全环境提供专用 `COPILOT_GITHUB_TOKEN`。原命令加 `--isolated --confirm "$adapter_id"`，使用**适配器**的 ID。这是本地导出之外的第二次授权。
4. 检查新生成的私有响应。可接受时使用 `stillonpar review import --store "$store" --input "$work/copilot.json"`。缺席或失败用 `review absent` 并给出原因。重试可能计费。`review revoke` 可阻止后续适配器访问，无法召回已发送的内容。

临时主目录、空工作目录、精简环境、标准输入、准确版本检查、明确模型、每会话 30–100 credits 上限、超时和输出限制可减少暴露。工具列表仅保留 `ask_user`，同时禁用提问，拒绝 shell、文件、网址及记忆工具。请求禁用内置 MCP、自定义指令、自动更新和客户端遥测。这些请求不能证明隔离、总账单或服务端留存情况。校验值标识启动器，使用 npm 包装时不覆盖后端程序或 Node。须核验整个安装。回复中的隔离状态默认为未知。会话 ID 为本地别名，模型为请求值。

Linux 离线试验中，真实 1.0.129 CLI 拒绝了 1 credit 上限。改为 30 后，在禁止新建套接字的条件下解析其余参数并因缺少认证停止。模拟 CLI 验证了完整响应校验与人工导入。未做付费运行或在线响应验证。

## API 扩展

受信任的宿主程序可调用 `stillonpar.integrations.exchange(store, packet_id, adapter)`。可调用对象接收规范化的 G2 字节，返回一个响应字典。接口重新核对既有导出与材料 ID，随后校验响应，不自动导入。宿主负责端点授权、第二次传输预览、密钥、费用、日志处理、超时和隔离。不得从输入证据加载适配器代码。无需托管 API 或第三方 SDK。

预览不会启动服务商进程。确认后的计划包括两次 CLI 调用。第一次不携带令牌或材料包，只检查本地版本。第二次请求一次审查。这些计数无法衡量服务商的实际用量。CLI 在版本探测完成后、即将发送前再次核对授权。最后检查之后发生的并发撤销不能中止已进入发送阶段的请求。请与操作者协调外发。校验涵盖完整响应，包括适配器将要替换的字段。声明上下文共享的回复不合格，其他主动披露的共享情况会保留。声称已隔离仍属未核实。

适配器在分配本地别名前，会将回复中声明的会话别名与已入库的初审会话别名进行比较。若忽略大小写后相同，将拒绝该回复。UUID 可识别紧凑、带连字符、带花括号和 URN 四种写法。别名缺失、留空、为 `unknown` 或为全零 UUID 均不能证明会话隔离。适配器无法与之后导入的初审记录核对。接受回复前请确认实际会话相互隔离。

若接收进程提前关闭输入管道，仍有材料未写入，即使退出码为零，本地子进程适配器也会拒绝结果。非零退出码仍作为进程失败处理。全部写入仅能证实字节已送入管道，不能证实对方已逐字读取、理解或复核。自定义适配器需自行核查传输是否完整。
