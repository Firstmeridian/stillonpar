# 首次留出验证说明了什么

[English](results.md) · [冻结方案](holdout_ZH.md) · [数据与复跑](../../acceptance/holdout/README_ZH.md) · [论文](paper_ZH.md)

**决策** · 将候选版的效用主张收窄到整理证据、核对明确要求。在一个有意提高问题占比的批次里，Git、pathspec 和 StillOnPar 都找到了三个当前问题。含准备的 StillOnPar 用时 474 毫秒，另两组分别为 190 和 150 毫秒。没有观察到提速或命中增益。指定项目四项要求的静态核验可行，运行行为及其余两项仍未验证。

## 顺序与成本

时间均为 2026-12-29 UTC。[冻结提交 710559d](https://github.com/Firstmeridian/stillonpar/commit/710559d1d062e3983bea31c3d11fc9ebc805b84d) 已推送并核对远程，之后才在 22:33:10 首次接触留出项目。本地方案及评分器锁定产品版本、样本量、对照组和判定规则，未做站外注册。指定项目默认分支只有两次文档提交。查看实现材料前增加了[开放提案补充方案](https://github.com/Firstmeridian/stillonpar/commit/1d04102)。另一个只看到规范文件的独立上下文提出六项要求。[2eb9efb](https://github.com/Firstmeridian/stillonpar/commit/2eb9efb) 在打开实现文件或运行比较前锁定六项要求和五组模板。

共同筛选从首次接触到 22:35:15 共 125 秒，含联网、协调和转录。另行下载十份模板和八个提案对象分别用了 3,534 和 2,962 毫秒。合成预检发现 `check-ignore` 不支持所用 Git 选项，已在运行留出路径前从实验驱动脚本移除。计时比较从 22:37:20 开始，环境为 Linux、Python 3.12.14、Git 2.47.3、pathspec 1.1.1 和冻结安装版 0.1.0rc1。计时不含编写驱动、安装、参照核验和公共数据获取。每个批次的每个方法运行一个冷启动进程。九次运行均未调用模型。

## 公开修复

[提交列表起点](https://github.com/github/gitignore/commits/2dd7806f98e9d52e8568c52afe126c0721f38dcf/) · [选定版本、对象 ID 与预期](../../acceptance/holdout/selection.json)

共返回 100 条，筛选在第 12 条停止。第 1、3、4、5、12 条合并符合要求。第 2 条为[新模板](https://github.com/github/gitignore/pull/4804)。第 6 至 11 条包括已入选或已排除变更的五条侧分支提交和一次同步合并。四份更早的描述虽已预取，但按顺序排除。逐项对照原始意图、变更规则和独立 Git 参照，检查所有报警与未报警项。V 为可见，I 为忽略。对照路径两版行为相同。X 在交付时用父提交，复核时交替用父提交和修复版。

| 来源与变更 | 受影响路径 | 父提交 → 修复后 | 未变对照 | X 中受影响项处置 |
|---|---|---|---|---|
| [Haskell #4960](https://github.com/github/gitignore/pull/4960) 首条新增 `*.p_o` | `Main.p_o` | V → I | `Main.hs` V | FIX |
| [C #4959](https://github.com/github/gitignore/pull/4959) 删除配置文件规则 | `dkms.conf` | I → V | `Module.symvers` I | NOT_REPRODUCED |
| [Rails #4957](https://github.com/github/gitignore/pull/4957) 仅排除本地选项 | `.rspec` | I → V | `sample.rbc` I | FIX |
| [OCaml #4961](https://github.com/github/gitignore/pull/4961) 新增 `*.conflicts` | `parser.conflicts` | V → I | `parser.mly` V | NOT_REPRODUCED |
| [Syncthing #4954](https://github.com/github/gitignore/pull/4954) 新增 `.stfolder/` | `.stfolder/syncthing-folder-a1b2c3.txt` | V → I | `.stignore` V | FIX |

使用了 Main 与 parser 作为样例文件名词干，Rails 的稳定规则用 sample 实例化，Syncthing 沿用 PR 中的例子。实验在隔离环境核查历史修复，不推断当前上游质量或作者身份。从合并修复回溯，可能比从原始会话整理要求容易。多个批次复用了提交与对照。

## 排查结果

每组每批预算 600 秒，整份报告一次提交。X 的用时也就是定位首个已核实问题的时间。Y 和 Z 无此端点。表中为[冷启动结果](../../acceptance/holdout/machine.json)的毫秒数。参照使用另一个临时仓库的 `git ls-files`。直接组使用脚本运行 `git check-ignore`。StillOnPar 组采用相同的取值方法，另计 JSON 转换、调用与排序开销。共同依赖 Git 语义，部分一致性来自设计。

| 批次 | Git | pathspec | StillOnPar | 参照 | 每组处置结果 |
|---|---:|---:|---:|---:|---|
| X 混合 | 190 | 150 | 474 | 203 | 当前 3，历史已修 2，通过 5 |
| Y 至 N 时全部修复 | 176 | 125 | 332 | 247 | 历史已修 5，通过 5 |
| Z 始终正确 | 259 | 93 | 332 | 222 | 通过 10 |

各方法均在前五项命中全部三个已核实问题，召回 3/3，前五命中 3/5。X 其余 7 项无误报，无已知漏报，无缺乏支持的报警，有问题却未命中的批次为 0/1。Y 和 Z 合计 20 条复核记录，各组均无当前报警。逐一检查的阴性对照，D 和 N 结果也都一致。三种情景复用了同一批 10 条路径。这里没有裁决环节，严重误驳率与人工复核时间均未知。

另用六个不继承上下文的独立云端会话分别处理 X 和 Z。各会话只看到本方法的[显示数据和指令](../../acceptance/holdout/README_ZH.md)，每组每批请求一次回答。六份回答均给出十个有效 ID，所有处置与参照一致。X 的前五命中与差错数未变。冷启动加协调转交至提交的用时，按 Git、pathspec、StillOnPar 的顺序，X 为 175.190、22.150 和 20.474 秒，Z 为 20.259、21.093 和 21.332 秒。总计结合了毫秒级进程计时与整秒转交计时。首次转交包含较长的上下文整理中断，所有组均包括分派和转录。**这些时长不能用于方法排名。** 上下文隔离和相同上限无法保证注意力、实际消耗或模型独立。缺少独立真人、获准的真实私人会话以及令牌计量。操作方只分类已备好的结果，没有自行检索仓库证据。

## 指定提案

[ListCove PR 1](https://github.com/Firstmeridian/listcove/pull/1) 核查时处于公开开放状态。D 和 N 都用[受检提案版本](https://github.com/Firstmeridian/listcove/tree/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/)。公开递归树含 243 个文件，未截断。另一个审查者独立检查了规范与固定文件。[投影核验](../../acceptance/holdout/static.json)与参照六项判定一致，只计一组六项。另用 jq 直接检查 JSON 类型、许可、版本和 npm 关联。读取本地对象、运行 CLI 并显示结果约用 0.16 秒，不含采集、转录和复核时间。

| 要求 | 证据与范围 | D 与 N |
|---|---|---|
| [原创许可](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/specs/listcove-spec.md#L3) | [LICENSE](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/LICENSE#L1)、[npm](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package.json#L6) 和[桌面清单](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/src-tauri/Cargo.toml#L5) 声明 MIT。第三方条款不在范围内。 | PASS |
| [桌面框架](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/specs/listcove-spec.md#L35) | [应用依赖](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/src-tauri/Cargo.toml#L14)、[引用关系](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L2034) 及[唯一同名包](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L3704-L3705) 指向 Tauri 2.13.0。 | PASS |
| [JSON 导出](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/02-data-sync-mcp.md#L122) | 没有可确认的生产导出，无法检查五项必需元数据。 | UNKNOWN |
| [备份](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/02-data-sync-mcp.md#L128) | 附件适用性未确认，缺少完整快照、清单与所引用文件。 | UNKNOWN |
| [工具链](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/01-implementation-guide.md#L28) | [Rust](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/rust-toolchain.toml#L2) 1.100.1、[Node](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/.nvmrc#L1) 24.23.0、[npm](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package.json#L7-L11) 11.21.3 已固定。未安装。 | PASS |
| [依赖锁文件](https://github.com/Firstmeridian/listcove/blob/146de0e60a4434d4855785555409f7e7cf3f2875/docs/implementation/01-implementation-guide.md#L51) | 有[工作区配置](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.toml#L1-L2)、格式 4 的 [Cargo 锁文件](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/Cargo.lock#L3) 和格式 3 的 [npm 锁文件](https://github.com/Firstmeridian/listcove/blob/f3a8ec5db3e6b765a95f29817e39c6db690e6f94/package-lock.json#L2-L10)。 | PASS |

这项补充核验未读取私人记录，没有据此推断构建结果、运行行为、实际链接的 SQLite 版本、同步正确性、作者、合并或验收状态。未提交提案源码。缺少导出或备份的两项均返回 RECOVER。

## 冻结后的变化

多轮完成、会话重叠和局部审查覆盖方面的独立反例促成了 [T05](https://github.com/Firstmeridian/stillonpar/commit/bec971e)、[S02](https://github.com/Firstmeridian/stillonpar/commit/8b854ce) 和 [T06](https://github.com/Firstmeridian/stillonpar/commit/d20caa2) 修复，版本与 RC1 试验分开。[RC2 复跑](../../tools/verify_studies.py) 核对原标签、三个批次、静态投影及此前的裁决实验。包括单独重跑的 pathspec 在内，结果均一致。这是已接触数据上的回归，不更新原计时、不为特定项目修改产品规则，也不计作新的留出成功。

## 同一提案的第二次判读 · 2026-12-30 UTC

在打开新对象前，[补充方案](https://github.com/Firstmeridian/stillonpar/commit/5eaab5f820612e6a17fad57162db939cb4866eeb)已固定 N。从 [N](https://github.com/Firstmeridian/listcove/tree/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f) 沿第一父提交回溯八步到 D。八个选定路径中只有一项[对象标识](../../acceptance/holdout/temporal-objects.json)改变。新的 [Cargo.lock](https://github.com/Firstmeridian/listcove/blob/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f/Cargo.lock#L2020-L2039) 仍可将应用依赖关联到 [Tauri 2.13.0](https://github.com/Firstmeridian/listcove/blob/ca8413c91fda2c3ba3751b44ab41dd9e979c8d1f/Cargo.lock#L3704-L3708)。采集端读取并核对八个对象耗时 2,762 毫秒，不含选取和独立审查。

[配对审计](../../acceptance/holdout/temporal.json)与[独立判读](../../acceptance/holdout/temporal-reference.json)对 N 的六个结论和每个文件的两种摘要均一致。四项 PASS → PASS，两项 UNKNOWN → UNKNOWN。选定范围中仍未观察到实际导出与备份。仅凭文件变更无法认定退化。此次没有增加新仓库或独立的表现估计。

## 已知案例的原始输入试验

[操作者补测](query_ZH.md)增加合成要求变更，由九个新代理自行查询并计时。首批 X 材料把同一提交中的两项观察绑定到错误文件。三种方法都出现同一项误报。修正后的复测中各组均保持三项命中，无误报、漏报。保留首次结果。本次未增加独立留出项目，也未证明节省人工时间。

## RC3 复核已知版本 · 2027-01-01 UTC

仅重查 D 和 N 已选的八个公开路径。提交记录对应的目录树为 `cb6d070d27c61fcd829578a8af5800c6d4d77663` 和 `7b74866b2b42241b402b50293de2e0a27fa4a746`。重新追溯了八级第一父提交，逐个版本核对路径、Git 文件对象标识和 SHA-256。16 个条目与冻结清单一致，涉及 9 个不同对象。没有安装或执行该项目。

将安装后的 RC3 CLI 放入 `PATH`，把逐字节一致的副本分别放入两个目录。文件名中以 `--` 替换 `/`，例如 `src-tauri/Cargo.toml` 应存为 `src-tauri--Cargo.toml`。[原始流程](../../acceptance/holdout/README_ZH.md)说明了输入集合。保留相互独立的两个根目录。

```sh
python3 -I -B tools/static_trial.py --objects "$D_ROOT"
python3 -I -B tools/static_trial.py --followup --objects "$N_ROOT"
```

两个版本仍能支持四项静态核验。其余缺口需要实际生产导出证据，涵盖格式、模式版本、时间、范围与选项，还需证明同一快照中备份清单与其引用的全部附件一致。这两项仍为未知。Git、pathspec 和 StillOnPar 的回放与原分类一致。本次复验使用已知数据，保留原始计时及留出结论。
