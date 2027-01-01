# 三个日常问题

[English](examples.md) · [安装](../README_ZH.md) · [首次使用](getting-started_ZH.md) · [配置选项](configuration_ZH.md)

在检出根目录中激活已安装 RC3 的环境，在同一个 Bash 里依次运行。下列练习相互独立，共用一个新目录。只有演示脚本会运行自身固定的导出器。全程不外发、不调用服务商。

```mermaid
flowchart LR
  A["要求保留重复标签"] --> B["智能体只测版本号"]
  B --> C["在 D 只观察到一个标签"]
  C --> D{"在 N 重测"}
  D -->|"只剩一个"| E["FIX"]
  D -->|"序列正确"| F["NOT_REPRODUCED"]
  D -->|"未检查"| G["补充证据"]
```

## 现在还要修什么

~~~bash
umask 077
work=$(mktemp -d)
python -I -B acceptance/demo.py "$work/demo" --language python
repo="$work/demo/repo"
index="$work/demo/codex/index.json"
input="$work/demo/review.json"
stillonpar prepare list --index "$index" --repo "$repo" --context \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
stillonpar versions --repo "$repo" --input "$input"
stillonpar audit --repo "$repo" --index "$index" --input "$input" \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei
~~~

[终端报告](../acceptance/example.txt)把 `catalog` 排在最前。自测只覆盖版本号，独立检查发现少了一个重复标签。未完成的 `draft` 单列。要查看缺失 D 后修正映射的案例，先预览 `python -I tools/prepare_trial.py`，再加 `--run` 执行。使用自己的输入时参阅[证据准备](prepare_ZH.md)。

## 真实问题是否被误驳

~~~bash
python -I -B acceptance/panel_demo.py "$work/review" > "$work/review.json"
stillonpar review report --store "$work/review/store" --reference "$work/review/ref.json"
stillonpar review report --store "$work/review/store" --reference "$work/review/ref.json" \
  --format html > "$work/review.html"
python -I -B acceptance/linked/replay.py
~~~

在 `review.html` 中展开异议。虚构的 G3 先驳回一个严重的数量错误，在收到质疑后改判。初次错误仍计入可靠性统计。最后一条命令用保存的答复回放[另一份与审计关联的案例](../acceptance/linked/README_ZH.md)。本例 G2 由本地替代。实际披露控制见[审查协议](panel_ZH.md)。

## 智能体的表现是否有变化

~~~bash
log="$work/trials"
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$log" --input "$record"
done
stillonpar probe baseline --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01 --format html > "$work/trials.html"
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02 \
  --format html > "$work/change.html"
printf '%s\n' "$work"
~~~

五份已存试次展示了为何分开计算任务完成和报告诚实性。P03 的执行者未能交付计数，但准确报告了输入缺失。`pilot02` 没有试次。这次比较属于探索，证据不足。要做[前瞻性比较](probe_ZH.md)，在**两个窗口都未开始采集前**登记新方案。保留首次尝试，复核匹配条件，对信号另行确认。

## 功能索引

| 需要 | 使用 `--help` 查阅的命令 |
|---|---|
| 检查选定材料 | `history`、`versions`、`snapshot`、`prepare list` |
| 核准交付 | `prepare draft`、`correct`、`approve`、`template`、`observe`，再执行 `audit` |
| 组织审查 | `review prepare`、`init`、`preview`、`export`、`import`、`absent`、`draft`、`append`、`revoke`、`report` |
| 采集固定任务 | `probe plan`、`import`、`run`、`interrupt`、`report`、`regrade` |
| 比较与随访 | `probe design`、`register`、`baseline`、`compare`、`confirm`、`sample`、`followup` |
| 增加集成 | `skill install`、`copilot` · [范围与控制](integrations_ZH.md) |

每个子命令都要保留所属命令组，例如 `stillonpar review preview --help`。审查和探针账本请分目录保存。
