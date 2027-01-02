# 选择配置

[English](configuration.md) · [首次使用](getting-started_ZH.md) · [示例](examples_ZH.md) · [架构](architecture_ZH.md)

RC3 使用命令行选项、指定文件和显式回执，无需编辑全局配置。下列组合是使用建议，组合名称不作为命令行参数。

```mermaid
flowchart TD
  A["选择要回答的问题"] -->|"哪里出错了？"| B["离线 · 审计一次"]
  A -->|"现在先修什么？"| C["日常 · 审计与按需审查"]
  A -->|"表现有变化吗？"| D["研究 · 预先登记固定复测"]
  B --> E["显式输入和私有输出"]
  C --> E
  D --> E
  E --> F{"需要对外操作吗？"}
  F -->|"否"| G["保留在本地"]
  F -->|"是"| H["核查可见内容、范围、费用和授权"]
```

| 使用方式 | 本地准备 | 按需增加 |
|---|---|---|
| 离线 | Linux、Python 3.11+ 及已安装的 wheel。转录的 `example-1` 只需要 `audit --input`。 | HTML 和本地浏览器。无需账号、Node.js 或凭据。 |
| 日常 | 私有工作目录、获准的副本、完整 Git 对象、时区数据和独立检查。 | 选定快照、Skill 和解决争议用的独立审查会话。 |
| 研究 | 新的私有账本、预先登记的设计、固定任务、职责、判据和条件。 | 盲态随访、计量和独立标签对照。受试者不能看到答案。 |

## 先界定范围再采集

| 目的 | 设置 | 含义 |
|---|---|---|
| 选择 | `prepare list` 的 `--index FILE`、`--session HANDLE`、`--context` | 文件和会话可以重复指定。上下文选项保留其他轮次。不要传入主目录。 |
| 时间 | `--since YYYY-MM-DD --until YYYY-MM-DD --timezone Asia/Taipei` | 含首日，不含末日。默认 UTC。列表按候选结束时间筛选，审计按声明的交付时点筛选。 |
| 映射 | `--repo PATH`、`prepare draft` 的 `--map D=FULL_ID`，可选 `--snapshot FILE` | 选择精确对象。候选提示不能核准映射。应明确[记录缺失版本](prepare_ZH.md)。 |
| 观察 | `prepare observe --observations TEMPLATE --result ENTRY STAGE VERSION FILE --checker NAME --environment NAME` | 按请求核对准确版本，每次检查使用独立的输出文件。选定的快照文件不能兼作检查结果。 |
| 比较 | `probe design`、`register`、`baseline`、`compare --plan RECEIPT` | 首次观测前登记。在分界前锁定每个基线时段。传入时段列表仅供探索。 |
| 存储 | 审查和探针操作的 `--store DIR` | 分目录保存，仅属主可用。另存原始账本和回执。只读报告无需获得证据写权限。 |
| 披露 | `review preview` 后执行 `review export --confirm ID` | 核准初始案例和授权 G2 披露分别处理。逐份检查实际包。导出仅写本地文件。 |

## 阅读报告

默认输出文本。用 `--format json` 查看完整的本地证据。`audit`、`review report`、`probe report` 和 `probe compare` 还支持 `--format html`，可选 `--lang en`（默认）或 `--lang zh`。将标准输出重定向到私有目录中的**新文件**。命令失败时 shell 也可能截断已有目标。不要将 `--seal` 与 HTML 输出合用。

自包含 HTML 只呈现同一判定的部分字段，默认用别名替代本地标识符。只有核准了该文件中的 ID、版本和字段标签，才使用 `--include-labels`。切换语言、主题和筛选都在页面内完成。禁用 JavaScript 时可以手动逐项展开。即使使用别名，证据、状态计数和分布仍可能敏感。保留原始 JSON 和输入以便回放。

审计视图区分自测命令状态与进程退出码。状态失败的命令也可能记录退出码 0。留意答复后才执行测试等证据缺口。缺少执行状态的转录样例仅显示已报告的退出码。退出码和命令状态都不能单独证明交付合格。

## 可选集成

[安装 Skill](integrations_ZH.md) 时先预览再确认。在线 Codex 试次和 Copilot G2 命令属试验性功能，可能产生费用。先核查授权、客户端版本、权限、模型、预算及目的地。API 扩展需要操作者自行提供适配器。本版不包含自动发现历史、托管面板或自动改码。
