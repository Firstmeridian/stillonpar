# 在 WSL Ubuntu 中复验 StillOnPar

[English](wsl.md) · [使用说明](../usage_ZH.md) · [可选的 Codex 目标](goal_ZH.md) · [开发记录](../records_ZH.md)

从默认分支 `main` 新检出 Linux 候选版 0.1.0rc2。复验时请保留提交号。辅助工具已在 Linux 上通过合成数据检查，原生 WSL 尚未实测。

**单命令检查**　已检出候选版时，在 WSL Ubuntu 的仓库根目录执行下列命令。需要 Python 3.11+ 和 Git。

~~~bash
python3 -I tools/wsl_trial.py
~~~

预期得到 `stillonpar-field-1`、`mode=synthetic`、四项交付，版本缺失率 0.125。该命令在临时样例上运行源码。WSL 内核标记不能证明访问过实际历史。测试选定副本或仅回传检查后的汇总测量值，参照[本地试验说明](../prepare_ZH.md)。禁止提交日志、令牌、本地路径或项目内容。第 1 至 3 节介绍安装及完整测试。

## 1. 检查工具

在 Windows Terminal 中打开 Ubuntu，逐段在 WSL Bash 中运行命令，遇错先处理。需要 Python 3.11 或更高版本及其 `venv` 模块、系统安装的 Git 2.28 或更高版本，以及系统时区数据库。完整测试还需用 `node` 运行 JavaScript 样例。审计命令本身无需 Node.js 或 Codex。

如缺少工具，可安装下列 Ubuntu 软件包。

```bash
sudo apt update
sudo apt install -y git python3 python3-venv nodejs tzdata
```

```bash
python3 --version
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Use Python 3.11+"'
git --version
node --version
```

如果默认 Python 版本过低，请改用已安装的 Python 3.11 或更高版本和对应的 venv 包，例如 `python3.12` 与 `python3.12-venv`。检查版本和创建环境时请用该解释器。激活后，`python3` 会使用虚拟环境中的解释器。

## 2. 克隆默认分支

在 WSL 文件系统中使用新目录。如果已有 `~/src/stillonpar-audit`，请在克隆和切换目录的命令中另选名称。记录完整提交号，确认分支为 `main` 且工作树干净。

```bash
mkdir -p "$HOME/src" &&
cd "$HOME/src" &&
git clone https://github.com/Firstmeridian/stillonpar.git stillonpar-audit &&
cd stillonpar-audit &&
git status --short --branch &&
git rev-parse HEAD
```

在仓库根目录准备构建工具。请使用与当前 Python 兼容的 pip 版本，例如，pip 23.0.1 在 Python 3.12 上执行 `pip list` 时会失败。克隆和安装依赖时可能需要联网。如使用本地 wheel 目录，可在 pip 命令中加上 `--no-index --find-links /path/to/wheels`。

```bash
python3 -m venv .venv &&
source .venv/bin/activate &&
python3 -m pip install --upgrade 'pip>=23' 'setuptools>=77' wheel
```

## 3. 验证全新安装

```bash
python3 tools/verify.py
```

验证脚本检查双语文档和合成样例，在临时环境安装全新构建的 wheel。另一份对照构建在源码清单中加入额外文件。两个 wheel 都必须包含双语 Skill，并排除未声明的额外数据。随后在仓库外检查各 CLI 帮助命令，运行标准库 `unittest` 测试套件，覆盖 Python 和 JavaScript 仓库。使用留存输入复跑[公开研究](../../acceptance/holdout/README_ZH.md)。最后在隔离环境中用四个案例的输入副本执行审计。整个验证过程可离线运行。

确认退出码为零，末行包含 `Isolated audit matched all four cases.`。较早出现的 `4 synthetic cases matched. No product was tested.` 仅表示样例自检通过。失败和跳过的检查需分别记录。详见[验收条件](plan_ZH.md#t01)。

## 4. 在开发环境中查看报告

下列可选的可编辑安装会给当前环境添加 `stillonpar` 命令。验证脚本使用自行构建的 wheel。演示程序为每种语言新建目录，在临时仓库中提交合成文件，运行自身内置的可信样例程序收集观察结果。审计只读取生成的证据，不执行仓库代码或会话中的命令。

```bash
python3 -m pip install --no-index --no-build-isolation --no-deps -e . &&
(
  set -eu
  workspace="$(mktemp -d)"
  echo "$workspace"
  for language in python javascript
  do
    run="$workspace/$language"
    python3 acceptance/demo.py "$run" --language "$language"
    stillonpar audit --input "$run/review.json" --repo "$run/repo" \
      --index "$run/codex/index.json" --since 2026-12-29 --until 2026-12-30 \
      --timezone Asia/Taipei
  done
)
```

命令打印的临时目录中保留了两组样例。时间窗口覆盖台北时间 12 月 29 日全天，不含 12 月 30 日。对照[示例报告](../../acceptance/example.txt)检查处置建议。两种语言的 Git 提交号不同，但都应以 `FIX  catalog` 开头，保留 `archive` 的历史失败，并显示 `inventory` 为 `D=UNKNOWN  N=PASS`。输入约定和 JSON 输出见[使用说明](../usage_ZH.md)。

## 5. 恢复工作或排查失败

重新打开终端后，回到原仓库并检查本地状态。

```bash
cd "$HOME/src/stillonpar-audit" &&
source .venv/bin/activate &&
git status --short --branch &&
git diff --stat &&
git diff --check
```

独立复现缺陷后，修改前保留失败输入，按本次任务选择合适的分支。重跑 `python3 tools/verify.py`，检查差异和新增文件。在可信的完整克隆中执行[升级验证](upgrade_ZH.md)。原始输出留在本地。

如使用 Codex CLI，在仓库根目录运行 `codex`，进入交互界面后粘贴[单行目标](goal_ZH.md)。用 `codex resume` 返回原会话，结合工作树确认进度。同一工作树只让一个会话写入。直接运行离线检查无需 Codex 账号。
