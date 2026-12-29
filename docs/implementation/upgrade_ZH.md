# 离线升级试验

[English](upgrade.md) · [安装](../../README_ZH.md) · [审计](../usage_ZH.md) · [Skill](../integrations_ZH.md) · [记录](../records_ZH.md)

请在可信的 Linux 工作副本根目录运行，下表的两个提交都应已在本地。预先准备 Python 3.11+、venv、pip 23+、setuptools 77+、wheel、系统 Git 和 IANA 时区数据。[试验脚本](../../tools/upgrade_trial.py)构建并执行两份固定归档和当前工作树中的代码。脚本不接受版本参数。若提交缺失或归档内容不符，脚本会在构建前停止，不会拉取历史或用 `HEAD` 替代。

```sh
python3 -I -m unittest discover -s tests -p test_upgrade_trial.py -v
python3 -I tools/upgrade_trial.py
```

第一条命令只测试验证器，无需项目历史。常规 `tools/verify.py` 在浅克隆中也能运行这些测试。第二条命令单独执行真实升级。脚本禁用 pip 索引、缓存和构建隔离，使用临时主目录，退出时清理临时安装。试验不假设整台主机已断网。

## 结果 · 2026-12-29 UTC

两个起点都使用 `0.1.0.dev0`，各自拥有独立的构建目录和空虚拟环境。脚本先装历史 wheel，再用 `--upgrade` 升级到候选 wheel，最后对同一个候选 wheel 执行 `--force-reinstall`。六次安装都通过了版本核对和 `pip check`。

| 历史来源 | 升级前 D 精度对照 | 升级后 | 重装后 |
|---|---|---|---|
| 交接版 `f75057c615e389b98d41b676ebb3e8369d0db0e3` | PASS（误判通过） | UNKNOWN | UNKNOWN |
| 合并后的 main `3e752a65166f063f19af6700e851567c63cf0c48` | UNKNOWN | UNKNOWN | UNKNOWN |

精度对照将包含 `1e-999` 的观测数组与 `[0.0]` 比较。最初的交接版把观测值舍入为零。候选版保留不确定性。N 的独立观测值为 `[0.0]`，始终通过。

- 每条升级路径都用归档中的 Python 示例生成一个合成 Git 仓库和一份 `review-1` 文件。升级和重装后，四个 `example-1` 案例和五项评审行动均保留。两种审计、`history` 和 `versions` 的终端输出逐字节一致，JSON 原有键、类型、值和数组顺序不变，允许新增字段。输入文件和合成仓库的文件内容均未改变。
- 预览并确认后，两个 Skill 文件都安装到了临时目录。重装后同一操作返回 `unchanged`。两份文件都与候选版源码逐字节一致。

最初两项验证器测试因脚本尚不存在而失败。现在三项均通过，包括拒绝被改动的归档。本次环境为 Linux、Python 3.12.14、pip 25.0.1、setuptools 84.2.1、wheel 0.48.0 和系统 Git 2.47.3。脚本按相对文件名排序，依次拼接文件名、一个零字节和文件的二进制 SHA-256 摘要，再计算并打印整体 SHA-256。本次 `0.1.0rc1` 构建输入摘要为 `0269e2d305bdef361c97954b6ba0b31242df55ca21397654af145c21006a0e77`。源码改动后请重新验证。

这些检查仅覆盖合成历史审计。两个起点都尚未提供探针或独立评审账本。未测试个人历史、用户环境原地安装、在线集成、WSL 或已发布的软件包。
