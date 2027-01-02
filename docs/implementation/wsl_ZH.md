# 在 WSL Ubuntu 中复验 StillOnPar

[English](wsl.md) · [使用说明](../usage_ZH.md) · [可选的 Codex 目标](goal_ZH.md) · [开发记录](../records_ZH.md)

默认分支 `main` 上是尚未发布的 Linux 候选版 0.1.0rc2。本说明针对开发分支 `dev/rc3-evidence-reliability` 上尚未合并的候选版 0.1.0rc3。请在本机用完整提交号记录结果。辅助工具已在 Linux 上通过合成检查，原生 WSL 尚未实测。

**WSL 单命令检查**　请在 WSL Ubuntu 的 RC3 检出根目录执行下列命令。需要 Python 3.11+ 和 Git。可先加 `--preview` 查看范围，此时不会读取证据。

~~~bash
python3 -I tools/wsl_trial.py --require-wsl
~~~

预期得到 `stillonpar-field-2`、`mode=synthetic`、`runtime=source`、四项交付，版本缺失率 0.125。若没有 Microsoft Linux 内核标记，检查会停止。其他 Linux 主机可去掉 `--require-wsl` 仅做 Linux 演练。内核标记和选择本地文件都不能证明真实用户试用。干净安装检查见第 3 节，选定副本和汇总回传见[本地测量](../prepare_ZH.md)。切勿提交路径、终端日志、会话、令牌或项目内容。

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

## 2. 克隆仓库，选择 RC3

在 WSL 文件系统中使用新目录。如果已有 `~/src/stillonpar-audit`，请在克隆和切换目录的命令中另选名称。记录完整提交号，确认当前分支为 `dev/rc3-evidence-reliability` 且工作树干净。若无法获取候选分支，请使用获得的 RC3 检出，核实修订后再继续。

```bash
mkdir -p "$HOME/src" &&
cd "$HOME/src" &&
git clone https://github.com/Firstmeridian/stillonpar.git stillonpar-audit &&
cd stillonpar-audit &&
git switch dev/rc3-evidence-reliability &&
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

### 核查指定的已安装构建

请留在构建环境中。下列命令导出记录的提交，离线构建一份 wheel，并安装到全新的非可编辑环境。工作区尚未提交的修改不会计入。请在本机保留修订和 wheel 摘要。最后一条命令可单独复跑已安装包的 WSL 检查。

```bash
umask 077
field="$(mktemp -d)" &&
mkdir "$field/source" &&
revision="$(git rev-parse HEAD)" &&
SOURCE_DATE_EPOCH="$(git show -s --format=%ct "$revision")" &&
export SOURCE_DATE_EPOCH &&
git archive "$revision" -o "$field/source.tar" &&
tar -xf "$field/source.tar" -C "$field/source" &&
python3 -m pip wheel --no-index --no-deps --no-build-isolation --no-cache-dir \
  --wheel-dir "$field" "$field/source" &&
sha256sum "$field"/stillonpar-*.whl &&
python3 -m venv --without-pip "$field/venv" &&
python3 -m pip --python "$field/venv" install --no-index --no-deps --no-cache-dir \
  "$field"/stillonpar-*.whl &&
"$field/venv/bin/python" -I "$field/source/tools/wsl_trial.py" --installed --require-wsl
```

核对 `runtime=installed`、产品版本、`wsl_detected=true` 和相同的合成计数。工具按本机 wheel 的元数据校验 Python 文件。若失败，保留首次诊断，核实环境和安装产物后再重试。下面的可选演练使用相同合成输入对照两种准备流程。请先检查预览，再使用 `--run`。

对选定的回传文件，在本机运行 `python3 -I tools/wsl_trial.py --check aggregate.json`，按 [D/N 规则](../prepare_ZH.md)核对计数。`validation=schema_only` 包括算术和成对判定的必要约束，校验通过无法证明实际使用了 WSL 或真人测量属实。比较制品摘要请按[复现步骤](../workflow_ZH.md)操作。

```bash
"$field/venv/bin/python" -I "$field/source/tools/prepare_trial.py"
"$field/venv/bin/python" -I "$field/source/tools/prepare_trial.py" --run
```

对于[选定文件](../prepare_ZH.md)，可使用上面的解释器，也可在另一终端设置相同的 `field` 值并用 `source "$field/venv/bin/activate"` 激活环境。私人输入请留在 Codex 之外，由本人在 WSL Bash 中运行命令。读取获准副本前先用 `--preview`。在本机审阅汇总后，再考虑获准回传。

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
