# 第一次本地审计

[English](getting-started.md) · [安装](../README_ZH.md) · [工作示例](examples_ZH.md) · [配置](configuration_ZH.md)

在 Linux 新目录中按 [README 安装步骤](../README_ZH.md)操作。留在仓库根目录并保持虚拟环境激活。确认 `stillonpar --version` 输出 `0.1.0rc3`。第一份练习使用转录约定，不调用 Git 或模型。

~~~bash
stillonpar --version
umask 077
work=$(mktemp -d)
stillonpar audit --input acceptance/synthetic/evidence.json
stillonpar audit --input acceptance/synthetic/evidence.json --format json > "$work/audit.json"
stillonpar audit --input acceptance/synthetic/evidence.json --format html --lang zh > "$work/audit.html"
printf '%s\n' "$work"
~~~

## 决定接下来做什么

在打印的目录中打开 `audit.html`。在页首切换语言，筛选 `FIX`。原始案例 ID 可在本地终端输出中查到，默认 HTML 会隐藏这些标签。

| 案例 | 交付 D | 复查 N | 行动 |
|---|---|---|---|
| F01 | FAIL | FAIL | FIX · 按原顺序保留重复标签。 |
| F03 | UNKNOWN | PASS | RECOVER · 找回缺失的交付版本。当前通过无法还原 D。 |
| F02 | FAIL | PASS | NOT_REPRODUCED · 保留历史失败并补回归测试。 |
| F04 | PASS | PASS | PASS · 在本次核验范围内接受格式变更。 |

## 用 Git 检查已安装的工具

这项合成检查只需 Python 和系统 Git。先看预览，再运行后两行。脚本只执行内置演示并在本地生成汇总。在 WSL 上按 [WSL 指南](implementation/wsl_ZH.md)给运行命令加 `--require-wsl`。

~~~bash
python -I -B tools/wsl_trial.py --installed --preview
python -I -B tools/wsl_trial.py --installed > "$work/trial.json"
python -I -B tools/wsl_trial.py --check "$work/trial.json"
~~~

预期四次交付，八个 D/N 映射中缺一个。这只能测量脚本在本机的运行情况，无法证明用户节省了时间。失败时在本地保留首次错误，核对已激活的 Python 和 CLI、可用的 Git 对象及时区数据。不要发送私人日志。

## 开始使用自己的证据

1. 只将获准的导出保存在项目外的私有目录里。按[选择与核准](prepare_ZH.md)关联轮次、映射版本、检查建议和记录更正。
2. 导入独立采集的输出。进程成功不能单独证明条款通过。保留未知项，按[审计指南](usage_ZH.md)解读冲突。
3. 有争议时先检查获准的条款和版本摘录，再启动[独立审查](panel_ZH.md)。需要重复比较时，在收集结果前另行发起[探针](probe_ZH.md)。
