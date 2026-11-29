# P4-1 量子性质扩展路线图（v2.3.0）

本文件回答一个具体问题：**用户若要在本 skill 里加声子/弹性常数/NMR/激发态/过渡态案例，
哪些能直接做、哪些必须先 CopyScript 校准、哪些本机根本无脚本 API 证据。**
不臆造 API、不把 GUI 任务当成已验证的脚本案例——这是 v2.2.0 之后必须守住的纪律。

## 1. 本机 API 证据（可复核）

来源：`D:\Materials Studio 2017\Materials Studio 17.1\share\doc\content\scripting\scriptingapi\`（694 个 `.htm`）。
随时可重跑：`python bin/api_discover.py --discover --out report.md --json-out report.json`。

| 方向 | 支持度 | 证据 | 结论 |
|---|---|---|---|
| 振动频率 / 准声子 | `documented` | `apivibrationalanalysistask.htm`、`apicalculatevibrations.htm` 给出完整调用示例与设置 | **可直接写案例**：`Tools->VibrationalAnalysis->VibrationalAnalysis->Calculate($doc)`；前置是文档已有 Hessian |
| 弹性常数 | `named` | `apimodules.htm` 列出 `CASTEP/DMol3/DFTB->ElasticConstants` 任务名，无独立任务文档 | **须先 CopyScript**：历史 `castep_elastic_amd32.csv` 的 Cij 全 `n/a`，说明未校准的参数不可直接用 |
| 过渡态搜索 | `named` | `apimodules.htm` 列出 `CASTEP.TSSearch`、`CASTEP.TSConfirmation`、`DMol3.TSSearch`、`DMol3.TSOptimization`、`VAMP.TSSearch` | **须先 CopyScript + 化学先验**：LST/QST 需要合理的反应物/产物结构，不能盲跑 |
| NMR | `none` | 本机 scriptingapi 无 NMR / Shielding / ChemicalShift 文档 | **只做 GUI 手动任务**，不要写进自动案例库 |
| TDDFT / 激发态 | `deprecated` | 仅 `deprecatedscriptingfunctionality.htm` 出现 `TDDFT optimization report → TDDFTOptimizationReport`（键名大小写修正） | **接口已变更**，须查新键名并真机验证后才可用；不要照抄废弃键 |

> 判定细则见 `bin/api_discover.py::assess()`：`documented` 需有独立任务/工具文档；
> 只命中模块总览/通用属性算 `named`；只命中废弃清单算 `deprecated`；无命中算 `none`。

## 2. 唯一可直接落地的方向：振动频率

本地文档的原文示例（MS 2017 Perl）：

```perl
my $tool = Tools->VibrationalAnalysis;
$tool->ChangeSettings(Settings(ProjectOutZeroFrequencyModes => "No"));
my $task = $tool->VibrationalAnalysis;
my $studyTable = $task->Calculate($doc);   # $doc 必须已含 Hessian
```

要点：
1. **前置 Hessian**：`Calculate` 的文档明确写 "from the Hessian in the provided document"。
   Hessian 通常由 DMol3 / CASTEP 的频率任务产出（本机 `v170/06bb/Benzene_20788.hessian` 即真机产物）。
   没有 Hessian 直接调 `Calculate` 属于必失败的用法。
2. **返回 Study Table**：频率结果在返回的 `.std` 文档里，而不是修改输入文档；
   需要像案例 10 那样从 `$studyTable->Sheets->Item(0)` 逐行读回。
3. **零频模式**：`ProjectOutZeroFrequencyModes=>"Yes"`（默认）会投影掉零频模；
   做声子/晶格振动对比时要设 `"No"` 并自行区分平移/旋转模。
4. **与"严格声子色散"的区别**：Tools->VibrationalAnalysis 算的是**单胞 Gamma 点振动频率**，
   不是沿高对称路径的声子色散。后者在本机脚本 API 无文档，别把两者混称。

### 建议的新案例（尚未写入 `perl_lib.py`，需真机验证后再收录）

- `28_vibrational_frequencies`：输入含 Hessian 的文档 → `Calculate` → 写 `vibrational_freq.csv`
  （列：`structure, n_modes, min_freq_cm1, max_freq_cm1, imaginary_count, status`）。
- 验证条件：用本机 `v170/06bb` 的 Benzene 文档 + Hessian 跑通，且频率数 = 3N−6（非线性分子）；
  在此之前不得把它列入 `PERL_CASES_META` 或宣称 36/36 真机通过。

## 3. 需 CopyScript 校准的两个方向（弹性常数 / 过渡态）

流程（复用已有工具，不新增魔法）：

1. GUI 打开输入结构，手动配置 `CASTEP->ElasticConstants` 或 `DMol3->TSSearch` 参数；
2. 对话框 **Copy Script** 导出 Perl 脚本到 skill 包外（如 `D:/gui_exports/`）；
3. `python bin/copyscript_diff.py D:/gui_exports/<case>.pl --baseline <existing_case>.pl`
   查看模块调用、Settings 参数、属性名差异；若官方 `--api-xml` 可用再加参数合法性校验；
4. 只把**文档或导出脚本证实的**键名写进 `perl_lib.py`，并同步 `PERL_CASES_META` /
   `verify_results.SPEC` / `selftest.py` 的案例计数；
5. 真机跑通并看到 CSV 关键字段有真实数值（不是 `n/a`）后，才能把案例标为 ✅。

特别提醒：弹性常数需要 6×6 张量的多次应变计算，单项 `final_energy_eV` 有值
**不代表** `C11/C12/C44` 已算出；判据必须检查 Cij 数值字段。

## 4. 无脚本文档的方向（NMR / 激发态）

- 保持为 GUI 手动任务；如果用户确实需要自动化，优先在 **MS 2026+** 上用 Python 分支
  做 CopyScript 校准（见 `ms2026_calibration.md`），而不是在 2017 Perl 里猜键名。
- 任何新增 API 必须有：① 本地文档页 或 ② GUI 导出脚本 作为证据；两者都没有就不写案例。
- `api_discover.py --keyword NMR` 返回 0 处命中，这个"零证据"本身就是结论，不要绕过它。

## 5. 与 P4 其它方向的关系

- P4-2（Linux/集群）只解决**提交位置**，不解决 API 是否存在；以上三态判定在任何平台都成立。
- P4-3（可视化）可消费振动频率 CSV（频率棒图）与弹性常数 CSV（Cij 矩阵），
  但 `visualize_results.py` 的通用曲线入口要求数据有两列数值，频率谱需先整理成 `(mode, freq)` CSV。
- P4-4（GUI 备选）只在 MS2026 Python 校准失败时启用，不能用来绕过本节的无文档结论。
