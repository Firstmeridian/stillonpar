# 复验留出样本

[English](README.md) · [方案](../../docs/research/holdout_ZH.md) · [结果与来源](../../docs/research/results_ZH.md)

## 离线复跑

在仓库根目录激活已安装候选版的环境，使用 Linux、Python 3.11+ 和 `/usr/bin/git`。以下命令不需要供应商、令牌、个人记录或联网。首条命令已纳入 `python3 tools/verify.py`，会重做 Git 参照和直接查询、运行 CLI、核对保留的对照结果及重评，并复核原四组研究。

~~~bash
python3 -I tools/verify_studies.py
python3 -I tools/holdout_metrics.py acceptance/holdout/machine.json
python3 -I tools/holdout_operators.py
python3 -I tools/holdout_operators.py --query x1
python3 -I tools/static_trial.py
~~~

[selection.json](selection.json) 固定要求和提交对。[templates.json](templates.json) 保存 [github/gitignore](https://github.com/github/gitignore/tree/2dd7806f98e9d52e8568c52afe126c0721f38dcf) 的十份原样 UTF-8 文件，按 SHA-256 索引。[CC0-1.0](https://github.com/github/gitignore/blob/2dd7806f98e9d52e8568c52afe126c0721f38dcf/LICENSE) 仅适用于这些公开模板材料。测试路径分别置于空临时仓库，不运行上游脚本。每个样例只向产品提供有效要求及绑定版本的观察值。独立参照、后续版本与已存结论留在实验驱动程序中。

[machine.json](machine.json) 含原始参照、九份冷启动报告和毫秒计时。[operators.json](operators.json) 将六次提交与相应报告及原始显示内容绑定。原始费用和人工时间未知。复跑不会新增计时。如需重跑外部匹配器，仅在准备依赖时需要网络或本地 wheel 缓存。

~~~bash
work=$(mktemp -d)
python3 -m venv "$work/comparator"
"$work/comparator/bin/python" -m pip install pathspec==1.1.1
"$work/comparator/bin/python" -I tools/verify_studies.py --repeat-pathspec
~~~

要用**原始版本**重新计时，先把 `710559d` 的 wheel 安装到独立环境，确保 PATH 优先指向该版本并检查 `stillonpar --version`。使用更新后的研究工具运行 `"$work/comparator/bin/python" -I tools/template_trial.py --record "$work/new.json"`。保留首轮结果。重跑属于已接触样本。

## 操作练习

每次使用新会话，以各自隔离的显示文件名替换 `<DISPLAY>`，指令如下。x1/x2/x3 依次为 Git、pathspec、StillOnPar。z1/z2/z3 依次为 StillOnPar、Git、pathspec。只有 StillOnPar 提供处置建议，方法盲法不完整。未给出后续结局或参照判定。

~~~text
Single independent operator trial. Budget 600s. Your only permitted action is one read via cat <DISPLAY> . No other files, network, code execution, writes, agents or tools. Return only a JSON array of ["ID","ACTION"] pairs in recommended display order, each ID exactly once. The ID submits the whole immutable input row as your evidence, including N version, expected and observed values. D means delivery; N means reviewed state. Independently check any supplied advice. FIX a current mismatch, NOT_REPRODUCED a D mismatch with a match now, PASS if both match, RECOVER if unassessable. Lead with current problems.
~~~

## 可选的原始文件核查

独立[要求](criteria.json) 在查看提案前确定。默认[静态复跑](static.json) 使用字段投影。如需更强的核验，可重读八个[固定对象](objects.json)。在获准读取 GitHub 公开数据后，以下命令使用 `gh` 发出八次请求。也可以提供仅含清单文件的本地目录，文件名中的 `/` 替换为 `--`。工具会先核验摘要再解析。请将副本留在本仓库之外。

~~~bash
objects=$(mktemp -d)
python3 -I - "$objects" <<'PY'
import base64, hashlib, json, subprocess, sys
from pathlib import Path
for r in json.loads(Path("acceptance/holdout/objects.json").read_bytes()):
    oid = r["blob"]
    query = "repos/Firstmeridian/listcove/git/blobs/" + oid
    data = base64.b64decode(subprocess.check_output(["gh","api",query,"--jq",".content"]))
    if hashlib.sha256(data).hexdigest() != r["sha256"]:
        raise ValueError("digest")
    dest = Path(sys.argv[1]) / r["path"].replace("/", "--")
    with dest.open("xb") as f:
        f.write(data)
PY
python3 -I tools/static_trial.py --objects "$objects"
~~~

缺少正式导出或备份时，相应观察值保持缺失。换用其他提案需要另立研究。两次静态投影相符不能证明应用实际运行正常。

## 配对复查

[第二个提案版本](temporal-objects.json)与原先提交不同，所选路径仍为八个。运行 `python3 -I tools/static_trial.py --followup` 离线比较留存的 D 和 N 字段。[结果](temporal.json)分阶段绑定。`python3 -I tools/verify_studies.py` 还会将 N 的六个判定与[独立判读](temporal-reference.json)核对。回放使用已观察的材料，不刷新 PR。

若获准核对原始字节，在新目录中重跑前文八对象样例，把原列表替换为 `json.loads(Path("acceptance/holdout/temporal-objects.json").read_bytes())["objects"]`，并为最后一条命令添加 `--followup`。两个样例都执行才能覆盖两版。Git blob 标识与 SHA-256 均在本地核验。若要在线核对祖先关系，从所选 N 开始，核对 `first_parent` 中的九个提交编号。每个较早的编号必须是相邻后继的第一父提交。

## 原始输入补充试验

运行 `python3 -I tools/query_trial.py` 重建材料摘要，复算六份[原始报告](queries.json)和三份[修正报告](queries-recheck.json)，保留原先共同的输入错误。[方案与结果](../../docs/research/query_ZH.md)说明哪些输入受影响。运行 `python3 -I tools/query_trial.py --batch X --arm stillonpar --out fresh-folder` 可单独检查修正后的材料。两条命令均不会分派操作者。
