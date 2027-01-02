# 开发工作流

[English](workflow.md) · [文档地图](index_ZH.md) · [开发记录](records_ZH.md)

## 独立复验候选版

使用[交接记录](handoff_ZH.md)指定的版本，遵循 [AGENTS.md](../AGENTS.md) 和[验收计划](implementation/plan_ZH.md)。按 [WSL 指南](implementation/wsl_ZH.md)准备干净环境。每次变更后执行 `python3 tools/verify.py`。

验证脚本检查文档和样例，重新构建 wheel，在源码树外用标准库 `unittest` 测试安装产物。临时仓库使用系统 Git，JavaScript 样例使用 Node.js。手工检查时可对照[使用说明](usage_ZH.md)和[示例报告](../acceptance/example.txt)。

| 工作包 | 复验内容 |
|---|---|
| T01 离线审计 | 用安装后的 CLI 核对四个案例及其变体，包括错误输入。比较 JSON 与终端输出 |
| T02 Codex 历史导入 | 用合成导出样例检验完整、截断、未知、归档和重复记录，核对跨日及跨会话的测试与修改顺序 |
| T03 Git 与交付还原 | 在临时仓库中核对精确提交、区间与主动留存的快照。缺失的交付保持未知，保留更正记录，确认被审工作树和索引未变 |
| T04 历史复核 | 运行 Python 和 JavaScript 演示，对照生效要求、已撤回要求、测试后修改、后续修复、缺证和未交付的处置 |
| S01 持续集成 | 核对当前 PR 头部提交的 Python 3.11–3.15 任务。检查两种发行包的测试，含安装后的 CLI 和双语文档 |
| S02 材料准备 | [选择来源](prepare_ZH.md)，更正一次有意设置的错配，核对缺失与过晚证据仍可见。真实与模拟环境分开记 |
| T05 复测与抽查 | [复测](probe_ZH.md)全部角色。复核原始、追加和重评结果。在随访期限前后[核对结局](sampling_ZH.md) |
| T06 独立审查 | [预览材料](panel_ZH.md)、隔离角色、追加一次改判。分别测试 [Skill 与适配器](integrations_ZH.md) |
| R01 研究 | 复查[引文](research/validation_ZH.md)与[四组对照](research/adjudication_ZH.md)。明确标出未实施的研究 |
| T07 留出与发布 | 使用完整本地历史复跑[升级](implementation/upgrade_ZH.md)，用留存输入复核[试验结果](research/results_ZH.md)，标注已接触的材料 |

保留首跑与重试，记录阻塞并继续可独立完成的工作。PR #1 完成 T01–T04 里程碑，PR #2 已将 CI、证据准备、复测、独立审查、验证和方法论文合入 `main`。PR #3 确立了 [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4) 使用的 RC2 基线。CI 备好工具后离线测试。真实服务及获准公开材料另行明确授权试验。先冻结规则再选留出。后续变更从最新 `main` 建分支并通过 PR 交付。合并、打标签和发布分别需要授权。

## 在 Linux 上复验 RC3

从完整检出的指定提交和[复验环境](handoff_ZH.md)开始，使用普通账户。[工作流](../.github/workflows/offline.yml)包含五个 Python 任务和一个负责升级、安装后试验及浏览器检查的任务。核对六个任务是否都对应待审的准确提交。对比两次结果时，还要逐项核对归档输入和工具版本。

### 复现 wheel

激活构建环境后，在干净检出目录中用 Bash 运行。**解包前设置权限掩码，两次构建均保持这一设置。** 时间基准取选定提交的秒级时间戳。记录当次运行的实际制品摘要。

~~~bash
set -euo pipefail
umask 077
revision="$(git rev-parse HEAD)"
SOURCE_DATE_EPOCH="$(git show -s --format=%ct "$revision")"
export SOURCE_DATE_EPOCH PIP_NO_INDEX=1
out="$(mktemp -d)"
mkdir "$out/source" "$out/direct" "$out/rebuilt"
git archive "$revision" | tar -C "$out/source" -xf -
git rev-parse "$revision" "$revision^{tree}" "$revision:src" "$revision:tests"
python3 -VV
python3 -I -m pip freeze --all
printf 'epoch=%s umask=%s\n' "$SOURCE_DATE_EPOCH" "$(umask)"
(
  cd "$out/source"
  python3 -I -m build --no-isolation --wheel --sdist --outdir "$out/direct"
)
python3 -I -m pip wheel --no-index --no-deps --no-cache-dir --no-build-isolation \
  --wheel-dir "$out/rebuilt" "$out/direct/"*.tar.gz
cmp "$out/direct/"*.whl "$out/rebuilt/"*.whl
sha256sum "$out/direct/"* "$out/rebuilt/"*.whl
~~~

`b65b2e8` 的时间基准为 `1798822674`。Linux 上使用 Python 3.12.14、pip 26.3.1、build 1.6.1、setuptools 84.2.1 和 wheel 0.48.0，两个环节都用 `077`，复现出 `efde89588bc6df96f74ac3ddd850979f8994248ca9528388a761920ec8f863ce`。均改用 `022` 时，43 个 ZIP 条目的权限由 0600 变为 0644，全部 45 个条目内容相同。只改解包时影响 3 项，只改构建时影响 40 项。四组对照见[记录](records_ZH.md)。

摘要不同时，先对照条目名称、解压后的字节和外部属性。这一步比较两个 wheel。重建时源码压缩包的时间戳可能不同。保留证据和工作目录的严格权限。仅凭版本号无法定位同一次构建。

### 只读源码

使用临时归档以外的 Python 环境。从检出目录用 Bash 运行下列命令。清理前仅对**本次临时归档**恢复属主写权限。另行测试只读[证据账本](panel_ZH.md)。

~~~bash
set -euo pipefail
archive="$(mktemp -d)"
proof="$(mktemp -d)"
git archive HEAD | tar -C "$archive" -xf -
(
  cd "$archive"
  chmod -R a-w .
  test -z "$(find . -perm /222 -print -quit)"
  find . -type f -print0 | sort -z | xargs -0 sha256sum > "$proof/files"
  find . -printf '%m %p\n' | sort > "$proof/modes"
  PIP_NO_INDEX=1 python -I -B tools/verify.py
  sha256sum --check --quiet "$proof/files"
  find . -printf '%m %p\n' | sort | cmp - "$proof/modes"
)
~~~

### 浏览器与图示

浏览器验证使用已安装的 CLI、本地 Chrome、Node.js 24 和两个开发工具。仅在准备阶段允许访问 npm。报告本身无需这些工具。下列示例将截图和合成报告保存到新目录。

~~~bash
set -euo pipefail
browser="$(mktemp -d)"
(
  cd "$browser"
  npm install --ignore-scripts --no-audit --no-fund --save-exact playwright-core@1.62.1
  npm pack --ignore-scripts --silent mermaid@11.17.2
  tar -xzf mermaid-11.17.2.tgz package/dist/mermaid.min.js
  echo "581ed7d74bd9048d0e3a91363927d72ef22942d7722546b27f7cc29e35390eb8  package/dist/mermaid.min.js" | sha256sum --check
)
export NODE_PATH="$browser/node_modules"
node tools/browser_trial.cjs --chromium "$(command -v google-chrome)" \
  --cli "$(command -v stillonpar)" --out "$browser/results" \
  --mermaid "$browser/package/dist/mermaid.min.js"
~~~

核对 `file_url`、七份报告、四种视口宽度、十二张图，确认没有意外请求和页面错误。若受管理的浏览器禁止打开本地文件，可加 `--memory` 在内存中加载相同字节。请分别记录受阻的尝试和范围较小的验证结果。该测试不需要私人证据。

## 本地修复或后续任务的步骤

| 环节 | 操作 | 留下的结果 |
|---|---|---|
| 开始 | 读任务、记录和工作树，确认上一版通过的行为。写下一句用户需要的变化及一个失败条件 | 基线、任务范围、预期反例 |
| 先证伪 | 先写可复现的失败样例，再加一个通过的对照样例和一个缺证样例。说明哪一条要求支持预期 | 失败输出、预期行为、检查范围 |
| 实施 | 完成从输入到用户结果的一条路径。对照接口文档处理版本差异，避免提前泛化 | 最小改动、明确的降级状态 |
| 验证 | 先测相关规则，再从 CLI 检查实际报告。修改后重跑受影响的检查 | 被测内容标识、命令、结果与遗漏 |
| 审阅 | 根据风险选择独立审查者，先给有效要求与代码，再给初审意见。保留未决项 | 发现、反例、追加处置 |
| 交接 | 更新双语记录和文档。写清下次从哪项测试继续 | 一个可以从空会话接手的任务状态 |

## Git 与协作

- 先看 `git status --short --branch`，区分并保留用户已有工作。单独分派任务时可为每个工作包建一个短分支，提交按可独立验证的行为拆分。远程操作遵循仓库拥有者的授权。
- T02 与 T03 共用 T01 的最小输入约定。适配器只转换证据，判定规则由核心负责。T04 用符合支持格式的合成样例验证完整流程。
- PR 说明列出动机、验收前后、被测版本、证据位置、未验范围、兼容影响以及撤回改动的办法。只改文档时检查链接、双语状态和命令是否与实际一致。
- CI 检查离线测试、安装入口和合成仓库，并用从源码包重建的 wheel 复验双语 Skill。真实 CLI 与外部服务经授权后按需本地验证，避免在公共日志中打印原始会话或私有路径。
- 退回开发改动时保留既有用户数据。任何存储格式变化同时测试旧样例读取、失败恢复和索引重建。审计结果不自动触发目标项目回退。

## 状态与记录

**计划中 → 实施中 → 已实现 → 已验证 → 已发布**。受阻时记前一状态、阻塞原因和可继续的检查。已验证须有被测版本的实际证据。只有实际发布引用才能支持“已发布”。

开发文档始终同时维护英文版（`*.md`）和简体中文版（`*_ZH.md`）。同一次改动更新两份文件，添加双向链接，保持范围、状态、命令、验收条件和证据一致。运行 `python3 tools/check_docs.py`，再人工比对两版含义。机器可读证据共用一份。根目录的 [AGENTS.md](../AGENTS.md) 是唯一生效的指令文件，[中文译本](../AGENTS_ZH.md)供查阅。

仓库变动先更新[开发记录](records_ZH.md)和必要的规范，用户可见的行为变化再更新两个 README 与[变更记录](../CHANGELOG_ZH.md)。每条记录写明日期、状态、用户可感知的变化（中英各一句）、证据链接或测试标识、仍未覆盖的范围。涉及私有工作时仅保留脱敏事实。不得把个人交付证据写入公共仓库。

项目 Page 用中英文概述已确认的变化、来源和下一步。Page 和 Git 目前没有自动同步。[Page 更新稿](page_ZH.md)与[交接](handoff_ZH.md)保持一致，线上是否更新单独核对。

## 首次公开发布前

1. 先核对 `Firstmeridian/stillonpar` 中拟发布的版本。仓库已采用 Apache-2.0 许可证。核对发布包中的许可证与声明，由项目所有者确认分发范围和发布授权。核实 GitHub 发布目标与 PyPI 的实际名称状态，不用“搜不到”代替确认。
2. 从干净环境安装待发布的构建产物，验证导入、命令帮助、离线审计与跨目录执行，检查发布包不含个人记录或模型密钥。
3. 验证新增的 CLI 与 Skill 能力。没有验证的外部适配器标记为试验性或暂缓发布。
4. 记录版本、可重现构建步骤、两种语言说明和已知限制。发布完成后再填写真实版本链接。
