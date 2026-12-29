# 在 WSL Ubuntu 启动 StillOnPar 开发

[English](wsl.md) · [粘贴目标](goal_ZH.md) · [四项验收](plan_ZH.md#t01) · [开发记录](../records_ZH.md)

本指南按 2026-12-30 的[初始提交](https://github.com/Firstmeridian/stillonpar/commit/dbcd804c85692234302fd6729982ab8e35450cba)编写。仓库已有 Apache-2.0 的 `LICENSE`，开发包不包含该文件或 `.git`，不会替你推送。后续若仓库已合入本包，克隆后核对现有文档，直接从环境准备继续。

## 1　检查本机

在 Windows Terminal 打开 Ubuntu。以下代码块在 **WSL Bash** 逐段执行，遇错先处理。`/goal` 只粘贴进交互式 Codex。代码放在 WSL 的 `~/src` 以便 Linux 工具直接读写。

```bash
git --version
python3 --version
type -a codex
codex --version
codex login status
codex features list | grep -w goals
```

- 本轮开发要求 Python 3.11+。Git 2.28+。样例自检单独只需 Python 3.9+ 和 Git。优先复用现有 WSL 内的 Codex CLI。登录状态不正常时运行 `codex login`。如找不到 Codex，按[官方说明](https://developers.openai.com/codex/cli/)在 WSL 内安装。
- 缺少基础工具时运行下列命令。Ubuntu 的默认 Python 版本随发行版变化。若低于 3.11，请用已有的 `python3.12` 等合适解释器和对应的 venv 包，替换创建环境时的 `python3`。若已安装 uv，也可用 `uv venv --python 3.12 --seed .venv` 代替创建环境的步骤。
- T04 的另一种编程语言可选 JavaScript 或 Bash。测试驱动可以使用本机已有的对应工具，不要求给产品引入 Node.js 依赖。无需 Docker、额外的模型账号或个人会话导出。

```bash
sudo apt update
sudo apt install -y git unzip python3 python3-venv
```

## 2　准备仓库和双语开发包

在 WSL 执行下列命令，打开 Linux 下载目录。把下载好的 `StillOnPar-WSL-Kit.zip` 原样复制进去。未启用 Windows 互操作时，也可直接把下面的 `archive` 指向实际文件路径，例如挂载盘中的 Windows 下载目录。

```bash
mkdir -p "$HOME/Downloads"
cd "$HOME/Downloads"
explorer.exe .
```

**全新克隆**　整段执行。压缩包内自带 `stillonpar/` 顶层目录，因此解压目标是其父目录 `~/src`。若已有同名路径，克隆会停止。若上游新增了文件，脚本会在解压前停止。两种情况都按下方“已有仓库”处理。

```bash
(
  set -eu
  archive="$HOME/Downloads/StillOnPar-WSL-Kit.zip"
  test -r "$archive"
  mkdir -p "$HOME/src"
  cd "$HOME/src"
  git clone https://github.com/Firstmeridian/stillonpar.git stillonpar
  cd stillonpar
  git log -1 --oneline
  git status --short --branch
  test "$(git ls-files)" = "LICENSE" || { echo "Existing files detected. Compare before merging."; exit 1; }
  git switch -c dev/audit-t01-t04
  unzip -qn "$archive" -d "$HOME/src"
  python3 tools/check_docs.py
  python3 acceptance/check_example.py
  git diff --exit-code -- LICENSE
  git status --short --branch
)
```

**已有仓库**　不要重复克隆或覆盖已有改动。在原仓库根目录运行以下命令，先比较文件。若是干净的初始仓库，可运行 `git switch -c dev/audit-t01-t04`，再执行 `cp -an "$stage/stillonpar/." .` 只补缺少的文件。旧包用户需逐项合并同名文件，尤其是旧的“只完成 T01”指令。已经合入双语包的仓库不必重复导入。保留既有许可证和本地改动。

```bash
git status --short --branch
stage="$(mktemp -d)"
unzip -q "$HOME/Downloads/StillOnPar-WSL-Kit.zip" -d "$stage"
diff -qr --exclude=.git --exclude=.venv --exclude=LICENSE "$stage/stillonpar" .
```

`diff` 找到差异会返回 1。合并后在仓库根运行 `python3 tools/check_docs.py` 和 `python3 acceptance/check_example.py`。首版为 15 对文档，自检末行应为 `4 synthetic cases matched. No product was tested.`。文档检查覆盖中英配对、互链、常规 Markdown 内联本地路径及任务锚点。语义一致性需人工复核。自检不代表 T01 通过。

## 3　开发环境和本地基线

以下命令按新克隆路径编写。若使用现有仓库，请改为实际路径。先确认 Python 版本合格，再准备构建和测试依赖。安装依赖可能联网。离线环境可改用准备好的本地 wheel 目录和 `--no-index --find-links`。产品审计和离线验收不应依赖网络。首次导入开发包时尚无 `pyproject.toml`，由 T01 创建并验证本地包。

```bash
cd "$HOME/src/stillonpar"
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Use Python 3.11+"'
python3 -m venv .venv
source .venv/bin/activate
python -m pip install setuptools wheel build pytest
python -m pytest --version
```

建议先提交准备材料，方便后面查看产品改动。仅在本次新建的干净开发分支上整组暂存。若有其他工作，逐个选择本次文件。检查 Git 暂存范围与空白错误。

```bash
git add -- .gitignore README*.md AGENTS*.md CHANGELOG*.md docs acceptance tools/check_docs.py
git diff --cached --check
git diff --cached --stat
git status --short --branch
```

确认暂存区只有准备材料后，在本地运行以下命令。如 Git 尚未设置提交身份，先在该仓库设置 `git config user.name` 和 `git config user.email`，使用自己的姓名和希望公开的邮箱。

```bash
git commit -m "docs: prepare bilingual development plan and offline fixtures"
git status --short --branch
```

## 4　启动、暂停和恢复

在仓库根目录、已激活的虚拟环境中运行 `codex`。若 `codex features list` 显示 `goals` 存在且值为 `false`，可改用 `codex --enable goals`，只在这次启动启用。若没有此条目，先输入 `/` 查看命令列表。命令缺失时检查版本及安装来源，按对应渠道更新。不要用放宽沙箱权限来解决命令缺失。

确认交互式界面的工作目录正确、当前允许修改工作区，再复制[目标文件](goal_ZH.md)中的一行。`/goal` 查看状态，`/goal pause` 暂停，`/goal edit` 修改，`/goal resume` 继续已暂停目标。一个目标可以跨多个回合。终端关闭、用量限制或权限确认都可能中断工作。

关闭后用下列命令选回原会话，核对目标和进度。若启动时使用了一次性开关，恢复时相应改用 `codex --enable goals resume`。只有处于暂停状态时才需 `/goal resume`。会话无法恢复时，新开 Codex 并再次使用同一条目标，让它从记录和工作树核实已完成的阶段。不要让两个会话同时改同一工作树。

```bash
cd "$HOME/src/stillonpar"
source .venv/bin/activate
git status --short --branch
codex resume
```

验收结束时检查 `git status --short`、`git diff --stat`、新增文件及两份工作记录。按交接命令重现一次真实产品报告。目标不会自动提交产品改动、推送或发布。个人历史暂不参与。

[WSL 文件系统](https://learn.microsoft.com/en-us/windows/wsl/filesystems) · [Codex CLI 命令](https://developers.openai.com/codex/cli/slash-commands/) · [Codex 目标](https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex)
