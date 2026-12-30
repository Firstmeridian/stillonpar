# 离线升级试验

[English](upgrade.md) · [安装](../../README_ZH.md) · [审计](../usage_ZH.md) · [Skill](../integrations_ZH.md) · [记录](../records_ZH.md)

请在可信的 Linux 工作副本根目录运行，下表的三个提交都应已在本地。预先准备 Python 3.11+、venv、pip 23+、setuptools 77+、wheel、系统 Git 和 IANA 时区数据。[试验脚本](../../tools/upgrade_trial.py)构建并执行三份固定归档和当前工作树中的代码。脚本不接受版本参数。若提交缺失或归档内容不符，脚本会在构建前停止，不会拉取历史或用 `HEAD` 替代。

```sh
python3 -I -m unittest discover -s tests -p test_upgrade_trial.py -v
python3 -I tools/upgrade_trial.py
```

第一条命令只测试验证器，无需项目历史。常规 `tools/verify.py` 在浅克隆中也能运行这些测试。第二条命令单独执行真实升级。脚本禁用 pip 索引、缓存和构建隔离，使用临时主目录，退出时清理临时安装。试验不假设整台主机已断网。

请保存脚本打印的候选 wheel 文件名和构建输入摘要。摘要覆盖 `pyproject.toml`、`LICENSE`、包内的 Python 源文件和两个 Skill 文件。脚本按相对文件名排序，依次拼接文件名、一个零字节和文件的二进制 SHA-256 摘要，再计算整体 SHA-256。历史归档的校验范围还包括各自的合成示例脚本和输入。源码改动后请重新验证。

## 升级至 0.1.0rc2 · 2026-12-29、30 UTC

较早使用协议 4 复验时，构建输入摘要为 `6cd2f0debe0fbc10e5e50c3254a8189550b88a1e3493f91b3245255f9d839d84`。在 `0aad639` 再次复验，构建输入摘要为 `0b80a9e7d9816a706b70800c6deda650027cab912b5f4f914f15f1fc2edbc02f`。两者分别标识对应的源码输入。不同构建的归档元数据可能有差异。

每个起点各自拥有独立的构建目录和空虚拟环境。脚本先装历史 wheel，再用 `--upgrade` 原地升级，最后对同一个候选 wheel 执行 `--force-reinstall`。九次安装都通过了版本核对和 `pip check`。

| 历史来源 | 升级前 D 精度对照 | 升级后 | 重装后 |
|---|---|---|---|
| 交接版 dev0 `f75057c615e389b98d41b676ebb3e8369d0db0e3` | PASS（误判通过） | UNKNOWN | UNKNOWN |
| 合并后的 main dev0 `3e752a65166f063f19af6700e851567c63cf0c48` | UNKNOWN | UNKNOWN | UNKNOWN |
| 冻结版 RC1 `710559d1d062e3983bea31c3d11fc9ebc805b84d` | UNKNOWN | UNKNOWN | UNKNOWN |

精度对照将包含 `1e-999` 的观测数组与 `[0.0]` 比较。最初的交接版把观测值舍入为零。候选版保留不确定性。N 的独立观测值为 `[0.0]`，始终通过。

- 每条升级路径都用归档中的 Python 示例生成一个合成 Git 仓库和一份 `review-1` 文件。升级和重装后，四个 `example-1` 案例和五项评审行动均保留。两种审计、`history` 和 `versions` 的终端输出逐字节一致，JSON 原有键、类型、值和数组顺序不变，允许新增字段。输入文件和合成仓库的文件内容均未改变。
- 预览并确认后，两个 Skill 文件都安装到了临时目录。重装后同一操作返回 `unchanged`。两份文件都与候选版源码逐字节一致。

### RC1 创建的证据

三个起点中只有 RC1 提供两种账本。升级前，试验用已安装的 RC1 命令行工具在临时目录中生成以下数据。

- **[探针](../probe_ZH.md)** · P02 合成任务中，执行者的第一次尝试在第一轮提交空对象，第二轮按修订要求正确回答。重试时两轮都正确。RC1 用 `checks-3` 将两次尝试均评为 PASS，另存 `checks-1` 和 `checks-2` 的评分，再冻结该时段。RC2 能读出三组原评分和同一份冻结回执。用 `checks-4`、`checks-5`、`checks-6` 和 `checks-7` 重评时，每个版本各追加两条记录。三个版本都将首次尝试评为 UNKNOWN（两轮分别为 UNKNOWN、PASS），重试仍为 PASS（两轮均为 PASS）。重装后再次重评新增零条记录。原有账本文件逐字节不变。
- **[独立评审](../panel_ZH.md)** · 归档中的虚构示例按协议 2 建立一轮评审，包含两项发现、一次对严重问题的错误驳回、一次质疑和一次纠正，随后撤销共享。升级和重装后，报告都保留协议 2、评审包标识、回复、裁决和计数。可靠性评分版本从 `panel-accuracy-2` 变为 `panel-accuracy-3`。原评审轮次的所有文件逐字节不变。新建轮次使用协议 4，重装后仍可打开。[另一次 RC2 试验](../../acceptance/relay/README_ZH.md)原样回放了较早的协议 3 账本。
- **[Skill](../integrations_ZH.md)** · 试验将 RC1 Skill 安装在两个根目录中，再给其中一份加上模拟的本地修改。文件相同的副本返回 `unchanged`。如果新旧版本的文件不同或存在本地修改，确认安装时必须拒绝覆盖，并完整保留两个文件。候选版另装在新的根目录中。

最初因缺少 RC1 验证逻辑，新增的四项验证器测试均未通过。随后一个反例表明，验证器会接受缺少第二轮结果的新报告。现在两次尝试的两轮结果都会核对。七项验证器测试全部通过。2026-12-30 UTC，原评分检查首次遇到扩展后的版本列表时报错。先要求截至 `checks-6` 的三份新评分都在，后来扩展到截至 `checks-7` 的四份，逐份独立核验。另有安装后的 CLI 测试将 P03 全空报告的准确性从 FAIL 重评为 UNKNOWN，已知的任务失败与原始回执均保留。

## 先前升级至 0.1.0rc1 的结果 · 2026-12-29 UTC

两个 `0.1.0.dev0` 起点在最初的六次安装和审计检查中均通过。当时这两个版本都尚未提供探针或评审账本。最初两项验证器测试因脚本尚不存在而失败，随后原有三项测试均通过，包括拒绝被改动的归档。RC1 构建输入摘要为 `0269e2d305bdef361c97954b6ba0b31242df55ca21397654af145c21006a0e77`。

两次试验的环境均为 Linux、Python 3.12.14、pip 25.0.1、setuptools 84.2.1、wheel 0.48.0 和系统 Git 2.47.3。未测试个人历史、用户的实际安装环境、在线集成、WSL 或已发布的软件包。

## 跨 Python 版本交换账本 · 2026-12-30 UTC

在可信的干净源码树中运行[离线试验](../../tools/interchange_trial.py)，至少指定两个带 `venv` 的不同次版本，按实际情况替换解释器路径。主控 `python3` 应具备构建依赖，且 pip 须兼容**所有**选定版本。实测在 Python 3.12 下，pip 25.0.1 捆绑的类型工具使用了已移除的接口，无法向 Python 3.15 安装。换用 pip 26.2.2，原 wheel 安装通过。

```sh
python3 -I -m pip wheel --no-index --no-build-isolation --no-deps -w dist .
python3 -I tools/interchange_trial.py --wheel dist/stillonpar-0.1.0rc2-py3-none-any.whl \
  --python "$(command -v python3.11)" --python "$(command -v python3.12)" \
  --python "$(command -v python3.13)" --python "$(command -v python3.14)" \
  --python "$(command -v python3.15)"
```

Linux 上使用从 `0aad639` 软件包源码构建的同一个 wheel，CPython 3.11.18、3.12.14、3.13.18、3.14.10、3.15.2 的 25 种有序写入和读取组合全部通过，包含五种同版对照。每个写入端按 `checks-6` 导入[九项试次](../../acceptance/relay/README_ZH.md)并冻结时段。每个读取端打开独立副本，核对回执、报告与原始字节，按 `checks-7` 追加九条记录，再次执行新增零条。八次首答通过，P03 执行者任务失败、报告准确性通过。虚构评审保留了一次严重误驳和后续纠正。故意修改存盘的冻结摘要或时段时，初版验证器未报错，现已覆盖这两项检查。结论只适用于这些输入与解释器。
