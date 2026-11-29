---
name: materials-studio-automation
version: 2.3.0
description: "Materials Studio 自动化（版本感知：识别 MS 版本 → 自动选 Perl-only / Python-only 路径；且 skill 包内零 .pl 文件，可正常上传 skill-hub）。用 MaterialsScript 驱动 BIOVIA Materials Studio 做建模 / 力场优化 / 量子计算（CASTEP / DMol3 / Forcite / DFTB+ / Reflex）/ 批量结果提取。MS 2017 仅 Perl，经 x64 Server 的 RunMatScript.bat 无头引擎（MatServer COM）执行；MS 2026+ 原生支持 Python（from MaterialsStudio import *），用内置 Python + MaterialsStudio 模块目录跑 .py。两分支共享「取文档 → 取模块 → 设参运行 → 读结果」四步范式。v1.6.0 关键升级：新增 10 个真机验证过的不同案例（Forcite 力学性质/MD 轨迹分析/力场筛选、Reflex 粉末 XRD、Morphology BFDH 晶习、结构几何分析、分子筛 Si→Al 取代，以及 CASTEP/DMol3/DFTB+ 几何优化），Perl 案例总数 15→25（v1.7.0 再补 10 个跨模块案例 18–27，总数 25→35）；新增 bin/pl_syntax.py（用 MS 自带 Perl 5.8.9 + 桩 MaterialsScript.pm 做真实 perl -c 语法校验，35/35 PASS）与 launch.py --list（可机读的案例索引）；抽出 _PERL_COMMON 共享前导消除重复。关键设计：包内不存放 .pl，2017 的 Perl 源码以 Python 字符串存于 templates/perl_lib.py，运行时由 bin/launch.py 渲染成 workdir 下的 .pl 再交给 RunMatScript；核心资产：config.json + bin/common.py（版本探测+三层路径解析）、bin/launch.py（版本感知选路+Perl 渲染+案例索引）、bin/preflight.py、bin/pl_syntax.py（真实 perl -c）、bin/dftb_offline.py（DFTB+ 离线驱动）、bin/unpack_skflib.py（.skflib 解包）、templates（27 个案例的 .py + perl_lib.py 35 个 Perl 案例）、references/api_signatures.md。触发词：Materials Studio、MaterialsScript、BIOVIA、MS 自动化、Perl 脚本、RunMatScript、Forcite、CASTEP、DMol3、DFTB+、Reflex、Morphology、力学性质、弹性常数、XRD、晶习、几何优化、批量计算、Study Table、材料计算、脚本自动化、AMD、SIGILL、AVX-512。v1.8.0：将 04/05/06/07 四个量子案例从 64 位 SIGILL 引擎移植到 32 位客户端引擎路径，本机真机全部跑通并产出可核验数据，Perl 案例 35/35 PASS。v1.9.0：补齐结果判据（bin/verify_results.py 按 rc+日志+CSV 数值/收敛标志判定，launch.py 跑完自动校验并写 run_manifest.json / verify_report.json），preflight 自检 Perl 案例 35/35+32 位引擎+SKF+元数据（消除 Perl 0/0 假绿），新增 MS 2026 路径探测与校准门禁（bin/calibrate_ms2026.py + references/ms2026_calibration.md）。v1.10.0：P1 安全与一致性加固——命令拼接改为参数列表+逐项 quote（Python 分支 shell=False）、新增 --timeout/--retries/--dry-run、版本矩阵收敛为 2017/2026+ 两档并明确 MS 2024 未适配、修正 templates/README.md 与 AMD 告警过时表述。v2.1.0：P2 工程化质量——统一结果契约（references/result.schema.json + run_manifest.json 输入哈希/引擎/耗时 + bin/result_summary.py 跨案例汇总）、一键门禁 bin/selftest.py、DFTB 三档真实 SCF 参数与 --kpoints 及 .msi/.pdb/.mol2 解析、.py 双胞胎 29/35 且标注 6 个 AMD32 为 2017 专属、SKILL.md 长篇章节拆分到 references/。v2.2.0：P3 覆盖与易用性——35/35 案例真机全通过（补跑 hello/zz_make_box）、验证 --runmode project 真机（自动生成 .stp 工程）、新增 bin/batch_run.py 批量调度器（并行/失败隔离/断点续跑/dry-run）、新增 bin/copyscript_diff.py CopyScript 漂移检查、修复结果判据假绿（合并 <case>.pl.out 成功标志，run.log 恒空不再跳过检查）、从描述移除无法真机复现的模块触发词。v2.3.0：P4 探索性扩展——新增 bin/visualize_results.py（纯标准库从 .xcd/.bands/CSV 生成 SVG 曲线+汇总 HTML，真机 XCD/bands 已验）、bin/api_discover.py（扫本机 694 个 MS2017 API 文档，把量子性质扩展分成 documented/named/deprecated/none 四态，避免臆造 API）、bin/cluster_adapter.py（Windows↔Linux 路径映射+SLURM/PBS 脚本生成+远程命令序列，仅生成不执行，标 [VERIFY]）、references/quantum_properties.md 与 gui_automation_alternatives.md（扩展路线图与 GUI 备选评估，不实装未验证路径）；selftest 扩到 12 项并纳入 P4 工具与版本一致性。"
agent_created: true
---

# Materials Studio 自动化（版本感知：识别 MS 版本 → 自动选 Perl-only / Python-only；包内零 .pl）

## 0. 一条结论
Materials Studio 的自动化**正路是 MaterialsScript Perl API**，由 MS 自带的
**无头脚本引擎 `RunMatScript.bat`**（底层 = `ScriptingAPI.ScriptableApplication.1`
/ MatServer COM）执行。

**不要**像 Aspen 那样用外部 Python/COM 客户端去 `Dispatch("MaterialsStudio.Application")`：
那个 COM 对象绑定前台 GUI，在 64 位 Server 版未注册、无法无头、易句柄泄露/死锁。
MS 的脚本是"**反向驱动**"——你写一段 Perl 交给 MS 自己的引擎跑，而不是你从外部推它。

> **v2.3.0 更新（2026-11-24，P4 探索性扩展）**：
> P4 的定位是「有明确需求再做」，本版只落地**可本机验证**或**明确标注未验证**的部分，不把探索性方向伪装成已支持：
> ① **结果可视化与汇总报告** `bin/visualize_results.py`：纯标准库（无 matplotlib/numpy）把 `.xcd` 曲线、
> `.bands` 能带、任意 CSV 两列数据画成 SVG，并汇总 `verify_report.json` 生成 HTML 报告；
> 本机真机 XCD（3 点收敛曲线）与 NaCl `.bands`（4 k 点，Ef=4.276 eV）已解析验证。
> ② **量子性质扩展的 API 发现器** `bin/api_discover.py` + `references/quantum_properties.md`：
> 扫本机 694 个 MS 2017 API 文档，把声子/弹性常数/NMR/TDDFT/过渡态分为
> `documented`（振动分析有完整示例）/ `named`（弹性与 TS 仅模块总览有任务名）/
> `deprecated`（TDDFT 仅见于废弃键名）/ `none`（NMR 无证据）四态；**没有新增未验证案例到 35 案例库**，
> 需要扩展时按 CopyScript 校准流程补。
> ③ **Linux/集群提交适配** `bin/cluster_adapter.py`：Windows↔Linux 路径映射、SLURM/PBS/裸 shell
> 作业脚本生成、ssh/scp 命令序列，`--self-check` 用 `bash -n` 校验三种脚本语法全过；
> **只生成不执行**，集群路径/许可/队列全标 `[VERIFY]`（本机无集群）。
> ④ **GUI 备选路径评估** `references/gui_automation_alternatives.md`：记录 COM/UIA/键鼠模拟的
> 失败前提与代价，明确**不实装**，仅在 MS 2026 Python 校准彻底失败后按纪律启用。
> ⑤ `selftest.py` 扩到 12 项（新增 P4 工具自检与三个模块的版本一致性）。
>
> **v2.2.0 更新（2026-11-24，P3 覆盖与易用性）**：
> ① **35/35 案例真机全通过**：补跑 `hello`（冒烟）与 `zz_make_box`（辅助盒子），两者 verdict=PASS；
>    `--runmode project` 亦真机验证（自动建 `<script>.stp` 工程，产物落在 `<script>_Files/Documents/`）。
> ② **批量调度**：`bin/batch_run.py` 读 JSON 清单 → 逐例调 `launch.py` → 汇总 manifest；
>    支持 `--jobs N`（并行）、`--resume`（跳过已 PASS）、`--dry-run`、单任务失败隔离。
> ③ **CopyScript 漂移检查**：`bin/copyscript_diff.py` 对比 GUI 导出脚本与内置案例的
>    模块/任务调用、Settings 参数、属性名，可选 `--api-xml` 对照官方 Scripting XML 校验。
> ④ **判据加固（防假绿）**：RunMatScript 把脚本 `print()` 写到 `<case>.pl.out` 而非捕获的
>    `run.log`（后者恒 0 字节）；`verify_results.py` 现合并 `*.pl.out` 做成功标志与致命错误检查，
>    空日志不再让校验静默跳过；缺标志的失败运行正确判 FAIL。
> ⑤ **描述去漂移**：Mesocite 模块本机虽装、但无现成粗粒化结构且 bead type 需在项目中预定义，
>    无法低成本真机复现，故从 description 触发词移除（不宣称未验证的覆盖）。
>
> **v2.1.0 更新（2026-11-24，P2 工程化质量）**：
> ① **统一结果契约**：`references/result.schema.json` 定义 run_manifest / verify_report / summary_row；
>    `launch.py` 每次运行记录输入 SHA-256、引擎绝对路径、耗时、每次尝试与 verdict；
>    `bin/result_summary.py` 把任意多个 workdir 汇总成一张 CSV（跨案例 key_metrics 放 JSON 列）。
> ② **一键门禁**：`bin/selftest.py` 串起编译、preflight、35 案例 `perl -c`、元数据/规格一致性、
>    结果判据合成自测、CLI、包内零污染与版本一致性，返回单一退出码；`--quick` 供快速迭代。
> ③ **DFTB 参数（P2-3）**：coarse/medium/fine 改为 1e-4/50、1e-5/100、1e-6/200
>    （coarse 与历史真机结果逐位一致）；新增 `--kpoints N1 N2 N3` 与 `.msi/.pdb/.mol2` 结构解析。
> ④ **案例/文档（P2-4/P2-5）**：补 `templates/zz_make_box.py`，`.py` 双胞胎 28→29/35，
>    缺 6 个均为 MS 2017 AMD32 专属（已在 `--list` 标注）；SKILL.md 65 KB → ~35 KB，
>    长篇证据/踩坑/历史拆到 `references/`（见 §9 索引）。

## 0.4 v1.3.0 核心设计：版本感知 + 包内零 .pl（可上传 skill-hub）
本版要解决两个硬约束，二者必须同时成立：
1. **版本感知**：识别装的是哪个 MS，2017 走 **Perl-only**、2026+ 走 **Python-only**；不做成只固定一种路径。
2. **包内零 `.pl`**：skill-hub 拒绝上传含 `.pl` 的 skill 包，所以仓库里**不存任何 `.pl` 文件**。

实现方式（两全）：
- 2017 的 Perl 源码以 **Python 字符串**存在 `templates/perl_lib.py` 的 `PERL_CASES` 字典里（包内无 `.pl`）。
- 运行时 `bin/launch.py` 识别到 MS 2017 后，把对应源码**渲染成 `<workdir>/<case>.pl>`（skill 包外临时文件）**，再交给 `RunMatScript` 跑。
- 2026+ 直接跑 `templates/*.py`（`.py` 不在 hub 限制内）。

> 验证结论（本机实测，2026-10-15）：版本识别 ✅ → perl_lib 渲染 ✅ → RunMatScript 正确引号+短路径调用 ✅ →
> MatServer 真引擎结算 ✅。本机（AMD Ryzen 9 7940H + MS 2017）**经典/力场案例（01/02/03/08/09/10）全部产出
> 真实计算数据**；量子案例 04/05（CASTEP）在 64 位引擎崩溃前只写出原子参考能（**非结构总能**）。
>
> **v1.5.0 更新**：06/07（DMol3/DFTB）以及 04/05 现已在本机**全部跑通**——根因是 MS 2017 同时装了
> **32 位客户端引擎**（GUI 用的那套，无 AVX-512ER 指令流）与 **64 位服务端引擎**（`RunMatScript` 默认调用的那套，
> `-xMIC-AVX512` 编译，AMD 上 SIGILL）。改用 32 位客户端引擎即可无头出数，结果与 64 位**逐位一致**。
> 见新增案例 `05b/06b/07b` 与完全离线的 `bin/dftb_offline.py`，原理详见 §9.2 / §11。
>
> **v1.6.0 更新**：再补 **10 个真机验证过的不同案例**（Perl 案例 15 → **25**，§9.0b），覆盖力学性质、MD 轨迹分析、
> 粉末 XRD、晶体形貌、结构几何分析、力场筛选、分子筛改性；工具链补 **`bin/pl_syntax.py`（真实 `perl -c`）**
> 与 **`launch.py --list`（机读案例索引）**；见 §9.4 / §9.5。CASTEP/DMol3 几何优化在 32 位引擎上的两个坑也已修掉
> （`OptimizeCell=>"Yes"` 是硬性前置；DMol3 成功跑完会回收 `.input/.car`），见 §9.2 / §11.2。

> **v1.7.0 更新**：再补 **10 个跨模块案例（18–27，§9.0c）**，Perl 案例总数 **25 → 35**。新增覆盖：
> 内聚能密度（Forcite CED / Hildebrand δ）、NPT 系综动力学、MD 轨迹 RDF（Na–Cl 第一壳层）、
> 力学性质弹性常数（K/G/E）、Sorption 巨正则吸附（CH₄@LTA）、Morphology 生长形貌、VAMP 半经验几何优化，
> 以及 **AMD 32 位引擎可用的两个量子电子结构案例**（DMol3 DOS、CASTEP 能带结构 + 带隙）。
> 真机踩坑并已固化进代码：`CalculateDOS=>"Full"` 在 MS 里会**另写一份 `<seed>_DOS` 子计算 .cell/.param**（ElectronicSpectroscopy / BandStructure），
> 必须再对 `_DOS` seed 跑一次 32 位引擎才出 `.bands`；**本机 32 位 CASTEP 2017 不支持 DOS 关键字**（`calculate_density_of_states` / `write_dos` / `spectral_task:DensityOfStates` 均被拒或运行期 abort），
> 故 CASTEP 电子结构改走 BandStructure 子任务并解析 `.bands` 拿费米能级/价带顶/导带底/带隙；
> 另修掉一个 Perl 5.8.9 专属坑——**正则里 `/` 定界符 + 字符类内 `/` 会被误判 Unmatched `[`**，统一改用 `m{...}` 定界符（04b/06c）。

> **v1.8.0 更新（2026-10-28）**：将原本在本机 AMD Zen 4 上因 MS 2017 **64 位服务端引擎（`-xMIC-AVX512` 编译，SIGILL）而失败**的四个量子案例 **04_castep_geoopt / 05_castep_energy / 06_dmol3_geoopt / 07_dftb_calc**，从"改用 *b/*c 替代案例"的文档化失败状态，正式移植到与已验证可用的 *b/*c 同款的 **32 位客户端引擎路径**（内联 AMD32 前导 + `system()` 直调 `castepexe/dmol3/dftb.exe`），并修掉一个 `basename($name)` 命名 bug（原写法把 `NaCl.cif` 的 base 误截成 `NaCl` 导致找不到生成的 `.cell`）；四案例现均已在本机**真机端到端跑通并产出可核验数据**（04: Final=−6908.576 eV/18 步收敛；05: −6912.609 eV；06: Ef=−40.482 Ha 几何收敛；07: −2027.542 kcal/mol，数值与 *b/*c 对照组逐位一致），`bin/pl_syntax.py` 全量 **35/35 PASS**，`PERL_CASES_META` 与 §9 文档同步把这四个案例标记由 ⚠️ 改为 ✅，"未跑实机的案例"清单因此收缩为仅 `hello`/`zz_make_box` 两个冒烟/辅助用例。

> **v1.9.0 更新（2026-11-24，P0 正确性补齐）**：① **结果判据落地**——`bin/verify_results.py`
> 把「rc=0 + 无致命日志 + 成功标志 + 结果 CSV 关键数值/收敛标志」变成可执行检查，
> `launch.py` 跑完自动调用并写 `run_manifest.json` / `verify_report.json`；**不再以退出码单独宣布成功**。
> ② **preflight 去假绿**——直接复用 `pl_syntax.py` 对 `perl_lib.PERL_CASES` 做真实 `perl -c`（35/35），
> 增加 32 位量子引擎、DFTB SKF 库、案例/元数据一致性、结果规格覆盖检查。
> ③ **MS 2026 分支加校准门禁**——`bin/calibrate_ms2026.py` 探测注册表/磁盘安装、回填配置、
> 列出 `[VERIFY]` 清单；未写校准标记前 `launch.py` 阻断 `.py` 分支。
> **本机没有 MS 2026，P0-2 的真机校准部分仍待在装有 2026 的机器上完成**（见 `references/ms2026_calibration.md`）。

> **v1.10.0 更新（2026-11-24，P1 安全与一致性加固）**：
> ① **命令调用安全**——`launch.py` 的 Python 分支改用 argv list + `shell=False`（含空格/`&`/`|` 的参数原样传入，
> 实测通过）；Perl 分支因 `RunMatScript.bat` 内部 `call %otherargs%` 二次展开，保留 `shell=True` 但对
> `rest` 逐项 quote，并对 `&|<>` 元字符给出告警（P1-5）。
> ② **作业控制**——新增 `--timeout`（超时 kill + 日志留痕，rc=124）、`--retries`（失败重试且备份原始日志）、
> `--dry-run`（只打印命令不计算，P1-4）。
> ③ **一致性**——版本矩阵收敛为 2017/2026+ 两档，明确 **MS 2024 未适配**（P1-1）；修正
> `templates/README.md` 对不存在的 `reference/*.pl` 的引用（P1-3）；AMD 告警改为"04–07 本体已 32 位化"
> （P1-2）。全部版本标记统一到 **1.10.0**。

## 0.5 版本兼容矩阵（v2.1.0：两档，2024 未适配）
本 skill **只正式支持两档**：**MS 2017（Perl-only）** 与 **MS 2026+（Python 优先）**。
两分支共用同一对象模型与四步范式；MS 2026 起 MaterialsScript 原生双语言（Perl + Python）。

| 维度 | MS 2017（Perl-only，已适配） | MS 2026+（Python + Perl，需校准） |
|---|---|---|
| 脚本语言 | 仅 Perl（内核 5.8.9） | Perl 5.40.2 + Python |
| Python 支持 | 无 | **原生** `from MaterialsStudio import *`（API 仍需 CopyScript 校准） |
| 无头引擎 | `RunMatScript.bat`（MatServer COM） | 同左 + 内置 Python 解释器 |
| 驱动方式 | Perl 源码存 `templates/perl_lib.py`，运行时由 `launch.py` 渲染成 `<workdir>/<case>.pl>` 交给 RunMatScript（包内零 .pl） | 优先跑 `templates/*.py`；Perl 分支同 2017（仍从 perl_lib 渲染） |
| API 文档 | 客户端 `share\doc\content\scripting\scriptingapi` | 同左（2026 新增 Python 对象模型文档） |
| 本机状态 | **已装、路径已核实** | 未装（路径标 `[VERIFY]`，待你机器确认） |

> **MS 2024 未适配（v1.10.0 明确化）**：代码没有 `ms2024` profile，`--ms` 也不接受 2024；
> `bin/calibrate_ms2026.py --probe` 虽可能把 2024 目录列为候选安装，但本 skill 未在 2024 上做过
> 真机验证，不能视为"支持"。若你只有 2024，请按 `references/ms2026_calibration.md` 走一遍校准，
> 成功后可把其路径回填 `ms2026` 段当 2026+ 分支用；失败则本 skill 不适用该版本。

> 切换版本只看配置，不改代码：`config.json` 的 `ms2017` / `ms2026` 两段，或环境变量
> `MS2017_SERVER` / `MS2017_CLIENT` / `MS2026_HOME` / `MS2026_PYTHON` / `MS2026_PY_MODULE`。
> 32 位客户端引擎（AMD 量子模块回退）另可用 `MS_CLIENT_BIN` 直接指定；许可目录用 `MS_LICENSE_DIR`；
> DFTB 参数库根目录用 `MS_DFTB_SKFDIR`。`launch.py` 会把前两项透传给 Perl 脚本与 `dftb_offline.py`。
> `bin/launch.py` **先识别本机装的是哪个 MS 版本**（探测 `ms2017`/`ms2026` 安装目录），
> 再自动选路：2017 → Perl-only（从 `perl_lib` 渲染 .pl）；2026+ → Python-only（直接跑 .py）。
> 可用 `--ms 2017/2026` 强制覆盖自动识别（**不接受 2024**）。

## 0.6 MS 2026+ 的 Python 路径（v1.3.0）
2026+ 新增的"Python 路径"指两样东西，由 `bin/launch.py` 的 .py 分支消费：

1. **内置 Python 解释器**：`ms2026.python`（默认推测 `...\Materials Studio 26.0\bin\python.exe`，`[VERIFY]`）。
2. **MaterialsStudio 模块目录**：`ms2026.python_module_path`（默认推测 `...\lib\python`，`[VERIFY]`），
   需放进 `PYTHONPATH` 才能 `from MaterialsStudio import *`。

调用形态（让 launch.py 自动识别为 2026；或显式 `--ms 2026`）：
```bash
python bin/launch.py --case 01_forcite_geoopt --workdir outputs/ms2026_run1 -- 1.xsd 2.xsd
```
`launch.py` 会把模块目录注入 `PYTHONPATH`，再用内置 python 直接运行 `templates/*.py`（见 `build_py_cmd`）。
Python 模板（`templates/*.py`）采用与 Perl 完全同构的四步范式，但**具体对象名/方法名一律
`[VERIFY]`**——因为 MS 的完整 Python API 只在内置帮助与 CopyScript 导出里，公开渠道无签名。

## 1. 本机已核实的真实路径（MS 2017, D 盘）
- 安装根：`D:\Materials Studio 2017\`
- 客户端（32bit bin）：`D:\Materials Studio 2017\Materials Studio 17.1\`
- **x64 Server（自动化用这个）**：`D:\Materials Studio 2017\Materials Studio 17.1 x64 Server\`
- 自带 Perl 5.8.9：`...\x64 Server\bin\perl.exe`（x64）、`...\Materials Studio 17.1\bin\perl.exe`（x86）
  - **必须用 MS 自带的 perl**，不能拿系统 Perl 跑 MaterialsScript（依赖 `Cfx::COM` 与 MS 注册表）。
- MaterialsScript 包：`...\lib\perl\MaterialsScript.pm`（同级有 `MSDocuments.pm` `MSModules.pm` `Cfx\`）
- **无头引擎**：`...\x64 Server\etc\Scripting\bin\RunMatScript.bat`
- **官方示例（API 真值）**：`...\share\Examples\Scripting\`（BuildMethane / BuildStudyTable / DFTBEval / ForeachDocument …）
- **本地 API 文档（完整对象模型，公开渠道无签名）**：`D:\Materials Studio 2017\Materials Studio 17.1\share\doc\content\scripting\scriptingapi\*.htm`（注意：只在**客户端**安装里有，x64 Server 不含）

## 2. 四步范式（所有脚本都是它的排列组合）
```
取文档 Documents  →  取模块 Modules  →  设参 Settings + Run  →  从结果/Study Table 读回
```
导出全部 API：`use MaterialsScript qw(:all);` 得到
`$Documents %Documents $Modules %Modules $Tools %Tools Settings Initialize Finalize`。

已核实的规范写法（来自 2017 自带示例，可直接抄）：
- 新建结构文档：`my $doc = Documents->New("Methane.xsd");`
- 取已存在文档：`my $doc = $Documents{"MORCH3Cl.xsd"};`（flat 模式下读 cwd 里的 .xsd）
- 创建原子：`$doc->CreateAtom("C", Point(X=>1,Y=>1,Z=>1));`
- 建键：`$doc->CreateBond($a1, $a2, "Single");`
- 遍历项目内文档：`foreach my $key (keys %Documents) { my $d=$Documents{$key}; if($d->Type eq "3DAtomistic"){...} }`
- 跑模块：`Modules->Forcite->GeometryOptimization->Run($doc);`
- 带参数跑：`Modules->DMol3->GeometryOptimization->Run($doc, Settings(Quality=>"Fine", TheoryLevel=>"GGA", ...));`
- 读结果：`$doc->PotentialEnergy` / `$result->TotalEnergy` / `$doc->UnitCell->Distances`
- 建结果表：`my $st = Documents->New("Out.std"); my $sheet=$st->Sheets->Item(0);`
  `$sheet->ColumnHeading(0)="Structure"; $sheet->Cell($i,0)=$doc; $sheet->Cell($i,1)=$doc->PotentialEnergy;`

## 3. 无头执行（RunMatScript）
用法（`RunMatScript.Readme` 原文）：
```
RunMatScript [-h] [-q <queue>] [-np <cores>] [-project|-flat] <scriptname> -- [scriptargs...]
```
- `-project`：在 `<script>.stp` 工程内运行（脚本自行 import 文件）。
- `-flat`（**默认**）：直接处理启动目录下的文件，最适合"一批 .xsd 进、结果出"的批处理。
- 例：`RunMatScript -np 4 -flat forcite_geoopt_batch -- 1.xsd 2.xsd`
- 脚本通过标准 Perl `ARGV`（或 `%Documents`）取输入；`RunMatScript` 用 `--` 后的参数喂给脚本。

## 4. 黄金纪律（与 Aspen skill 一致：先真机、不臆造 API）
1. **API 不靠猜**：完整类名/方法名/枚举只在客户端安装 `Materials Studio 17.1\share\doc\content\scripting\scriptingapi` 本地帮助里，
   以及 `share\Examples\Scripting` 示例里。任何新任务先去这两个地方核对签名。（2026+ 的 Python 对象模型文档在同一帮助的 Python 章节。）
2. **CopyScript 起步法**：在 MS GUI 里手动把任务参数点好 → 对话框的 "Copy Script" 把设置导出成
   参数名正确的脚本（2026+ 可切 Perl/Python）→ 存为 `templates/reference/<task>.pl` / `.py` → 再改造成批处理。**diff 它来发现版本 API 变化。**
3. **路径走配置，不写死**：所有安装/解释器/模块路径集中在 `config.json` + `bin/common.py`，脚本里只调 `get_config()`。
   改机器或升版本只动配置，不碰 `launch.py`/`preflight.py` 逻辑。
4. **自带解释器跑 + 语法预检**：
   - `.py` 用 MS 2026+ 内置 python，**必须让 `MaterialsStudio` 模块目录在 `PYTHONPATH` 上**；静态语法用 Python `compile()` 预检（不真正 import，避免无引擎报错）。本 skill 的 10 个 .py 案例 + `perl_lib.py` 均通过此项。
   - **包内零 `.pl`**：2017 的 Perl 源码以字符串存于 `templates/perl_lib.py` 的 `PERL_CASES`，**不走 `perl -c` 预检**——
     因为 MS 自带的 `Cfx::COM` 是 XS DLL，即便官方示例 `perl -c` 也会因 XS 加载失败而报错（环境通病，与代码无关）。
     Perl 源码是否正确，唯一权威校验是**真机 `RunMatScript` 跑一遍**（见 §9 已知限制：本机受 Gateway 重定向阻塞，换正常机器即可）。
   - 若你本地另存了独立 `.pl` 文件想预检：`PATH` 必须含 x64 Server 的 `bin`，否则 XS 加载失败：
     `PATH="...\x64 Server\bin;$PATH" "...\x64 Server\bin\perl.exe" -I"...\lib\perl" -c xxx.pl`（免许可）。
5. **真机结账**：批量任务用 `bin/launch.py` 真正跑一遍，报 BLKSTAT 等价物——MS 没有 BLKSTAT，
   判据是：脚本退出码 0 + 结果文件/Study Table 出现目标数值 + 无 `$@` / 未捕获异常。
6. **产物不污染 skill 目录**：运行产物（.stp/.std/.out/.castep/渲染出的 .pl 等）默认写到 skill 包**外**的 `~/ms_automation_outputs`
   （`launch.py` 的 `--workdir` 不传时），或用 `--workdir` 显式指定包外路径。打包上传 skill-hub 前确保 skill 目录里
   没有 `outputs/`、没有 `.pl`、没有 `__pycache__`/`.pyc`（见 §9 包内零 .pl 自检）。

## 5. 与外部 COM 的对比（为什么不像 Aspen 那样做）
| 维度 | Aspen Plus | Materials Studio 2017 (Perl) | Materials Studio 2026+ (Python) |
|---|---|---|---|
| 驱动方式 | 外部 Python + pywin32 `Dispatch("Apwn.Document")` | 写 .pl，交给 `RunMatScript`(MatServer) 跑 | 写 .py，用内置 python + `MaterialsStudio` 模块跑 |
| COM 对象 | `Apwn.Document`（本地服务器，可无头） | `MaterialsStudio.Application` 绑 GUI，Server 版不注册；改用 `ScriptingAPI.ScriptableApplication.1` | 同左（Python 模块背后仍是 MatServer） |
| 解释器 | 受管 venv python + pywin32 | MS 自带 perl 5.8.9（x64 Server） | MS 2026 内置 Python（默认推测 `...\bin\python.exe`，`[VERIFY]`） |
| 批量 | 参数扫描 / Design-Spec | for 循环 + Study Table 汇总 | 同左（Python 语法，对象模型一致） |
| 判据 | BLKSTAT==0, PER_ERROR==0 | 退出码 0 + 结果文件存在 + 无 `$@` | 退出码 0 + 结果文件存在 + 无未捕获异常 |

## 6. 本 skill 的文件
- `SKILL.md`：本文件（途径总纲 + 版本兼容矩阵 + Python 路径 + 真实运行状态）。
- `config.json`：安装/解释器/模块路径配置（优先级最高；MS 2026+ 路径标 `[VERIFY]` 待填）。
- `bin/common.py`：共享配置解析（config.json → 环境变量 → 默认值三层合并 + 版本探测 `resolve_profile()`）。
- `bin/launch.py`：版本感知启动器——先识别 MS 版本 → 选 Perl-only(2017)/Python-only(2026+)；2017 分支从 `perl_lib` 渲染 `.pl` 到 workdir 再交给 RunMatScript；2026+ 直接跑 `.py`；抓输出与退出码。**`--list` 打印机读案例索引**（模块/任务/示例输入/产出，见 §9.5）。v1.10.0：Python 分支 argv list + `shell=False`、Perl 分支逐项 quote；新增 `--timeout` / `--retries` / `--dry-run`。
- `bin/preflight.py`：环境体检——核实 2017 与 2026+ 两套路径、perl/python 版本、许可包、**Perl 案例真实 `perl -c`（35/35）+ 32 位引擎 + SKF 库 + 元数据一致性**；不真正跑计算。
- `bin/verify_results.py`：**结果判据（v1.9.0）**——按案例校验 `rc`、运行日志致命错误、成功标志、结果 CSV 的数值/状态/收敛字段；输出人类摘要 + `verify_report.json`。`launch.py` 跑完自动调用（`--no-verify` 可关，`--verify-only` 可只复查已有 workdir）。
- `bin/calibrate_ms2026.py`：**MS 2026 路径探测与校准门禁（v1.9.0）**——`--probe` 扫注册表/磁盘、`--write-config` 回填配置、`--list-verify` 列出 API 待校准点、`--mark-calibrated` 用真机证据写校准标记。流程见 `references/ms2026_calibration.md`。
- `bin/pl_syntax.py`：**真实 `perl -c` 语法校验器（v1.6.0）**——用 MS 2017 自带的 Perl 5.8.9（`<server>/bin/perl.exe`）+ 一个桩 `MaterialsScript.pm`（只声明 `import` 与 `%Documents/%Modules/%Tools/%Commands/Point/Settings`，不加载 XS）逐个校验 `PERL_CASES` 的语法，无需 License、秒级完成。支持 `--render-to DIR` 把全部案例渲染成真实 `.pl`。**当前 35/35 PASS**（见 §9.4）。
- `templates/perl_lib.py`：**MS 2017 的 35 个 Perl 案例源码库**（v1.7.0：01–10 编号案例 + 05b/06b/07b AMD 案例 + 11–17 新案例 + 18–27 跨模块案例，另加 `hello` / `zz_make_box` 两个辅助用例；以 Python 字符串存于 `PERL_CASES` 字典）。共享逻辑抽到 **`_PERL_COMMON` 前导**（`ms_uniq_name` / `ms_load` / `ms_err` / `ms_csv_open` / `ms_vlen` / `ms_vangle` / `ms_atoms_of`），AMD 量子案例另有 `_PERL_AMD32_PRELUDE`。`PERL_CASES_META` 是机读案例索引。包内零 `.pl` 的关键——运行时由 `launch.py` 渲染成 workdir 外的 `.pl` 再执行。
- `bin/dftb_offline.py`：**DFTB+ 完全离线驱动（v1.5.0）**——不经网关，自建 `dftb_in.hsd`（自解析 `.xsd/.cif/.car` 几何 + 从 `skf.aux` 读元素参数）+ 32 位引擎结算；支持 `--task energy|geoopt`（FIRE 优化器）与 `--ensure-lib` 引导。
- `bin/unpack_skflib.py`：把 BIOVIA 的 `.skflib` 归档（`[Begin file X]…[End file X]` 明文分块）解包成真实 `.skf` 目录；`dftb_offline.py --ensure-lib` 会自动调用它。
- `skfdb/<lib>/`：**按需生成的 DFTB 参数库目录**（如 `3ob`，244 个文件、约 78 MB）。**不在 skill 包内**——
  默认解包到 `~/ms_automation_outputs/skfdb/<lib>`（与渲染 `.pl` 的"产物出包"约定一致），由 `--ensure-lib`
  或首次 DFTB 调用时从 MS 安装目录的 `<lib>.skflib` 自动解包重建。
- `templates/01_forcite_geoopt.py` … `templates/17_zeolite_substitution.py`：**MS 2026+ Python 案例**。01–10 为 v1.3.0 的十个（Forcite 几何优化 / 单点能 / 分子动力学 / CASTEP 几何优化 / CASTEP 单点能 / DMol3 几何优化 / DFTB+ / 晶体构建 / 构象扭转扫描 / 批量+Study Table）；**11–17 为 v1.6.0 新增**（Forcite 力学性质 / MD 轨迹分析 / Reflex 粉末 XRD / Morphology BFDH 晶习 / 结构几何分析 / Forcite 力场筛选 / 分子筛 Si→Al 取代）。所有 `.py` 里 MS 2026 的 API 名都标了 `[VERIFY]`。
- `templates/hello.py` / `forcite_geoopt_batch.py`：MS 2026+ Python 骨架（v1.2.0 遗留，可作为参考，主推上面的编号案例）。
- `templates/README.md`：CopyScript / 示例 / API 帮助的发现流程。
- `references/api_signatures.md`：从 2017 示例提取的已核实 API 片段（Perl）+ Python 骨架。
- `references/ms2026_calibration.md`：**MS 2026 Python 分支校准清单（v1.9.0）**——探测 → 回填配置 → CopyScript 替换 `[VERIFY]` → 真机验证 → 写校准标记；本机未装 2026，P0-2 真机部分按此文件执行。
- `bin/selftest.py`：**一键自检门禁（v2.1.0）**——串起编译、preflight、35 案例 `perl -c`、元数据/规格一致性、判据合成自测、CLI、包内零污染与版本一致性，返回单一退出码；`--quick` 快速迭代。
- `bin/result_summary.py`：**跨案例结果汇总（v2.1.0）**——读多个 workdir 的 `run_manifest.json` + `verify_report.json`，输出统一 `result_summary.csv`（`--root DIR` 递归发现，`--workdir` 直接指定）。
- `references/result.schema.json`：**统一结果契约（v2.1.0）**——run_manifest / verify_report / summary_row 三个 definition，含输入 SHA-256、引擎路径、elapsed、verdict、key_metrics。
- `references/case-evidence.md` / `references/troubleshooting.md` / `references/changelog.md`：v2.1.0 从 SKILL.md 拆出的**真机证据 / 踩坑专题 / 版本历史**（映射见 §9）。
- `bin/batch_run.py`：**批量调度器（v2.2.0）**——读 JSON 任务清单（`--list tasks.json`）逐例调 `launch.py`；`--jobs N` 并行、`--resume` 跳过已 PASS、`--dry-run` 只打印、失败隔离并写 `batch_runs.json`；收尾自动调 `result_summary.py` 汇总。
- `bin/copyscript_diff.py`：**CopyScript 漂移检查（v2.2.0）**——对比 GUI 导出脚本与内置案例的模块/任务、Settings 参数、属性名；`--baseline` 指定基线、`--api-xml` 对照官方 Scripting XML 校验参数合法性；退出码 1 表示有漂移。


- `bin/visualize_results.py`：**结果可视化与汇总报告（v2.3.0，P4-3）**——纯标准库把 `.xcd` 曲线、`.bands` 能带、CSV 两列数据画成 SVG，配合 `verify_report.json` 生成汇总 HTML；零第三方依赖。
- `bin/api_discover.py`：**量子性质扩展 API 发现器（v2.3.0，P4-1）**——扫本机 scriptingapi 文档，输出声子/弹性常数/NMR/TDDFT/过渡态的 `documented`/`named`/`deprecated`/`none` 四态报告；不臆造 API、不新增未验证案例。
- `bin/cluster_adapter.py`：**Linux/集群提交适配（v2.3.0，P4-2）**——路径映射 + SLURM/PBS/裸 shell 脚本生成 + ssh/scp 命令序列；只生成不执行，集群侧全部 `[VERIFY]`。
- `references/quantum_properties.md` / `references/gui_automation_alternatives.md`：**P4 路线图与 GUI 备选评估（v2.3.0）**——前者给量子性质扩展的证据分级与 CopyScript 流程，后者记录 GUI 自动化的启用前提与代价（不实装）。

## 7. 典型调用
```bash
# 0) 体检（不耗许可，会同时报告 2017 与 2026+ 路径状态 + 模板语法）
python bin/preflight.py

# 1) MS 2017（Perl-only）—— 自动识别版本 → 从 perl_lib 渲染 hello.pl 真机跑
#    （--workdir 不传 → 产物落到 skill 包【外】的 ~/ms_automation_outputs，避免污染包）
python bin/launch.py --case hello --runmode flat --np 4 --

# 2) MS 2017（Perl-only）—— 跑 01 号案例（Forcite 几何优化），输入为 workdir 下的 .xsd
python bin/launch.py --case 01_forcite_geoopt --runmode flat --np 4 \
       --workdir D:/ms_runs/run1 -- 1.xsd 2.xsd

# 3) MS 2026+（Python-only）—— 自动识别版本 → 直接跑 .py（需有效许可包 + 已确认 python 路径）
python bin/launch.py --case 01_forcite_geoopt --workdir D:/ms_runs/run2026 -- 1.xsd 2.xsd

# 4) 显式强制 2017 的 Perl 路径（即便机器上两个版本都装了也强制用 2017）
python bin/launch.py --ms 2017 --case 01_forcite_geoopt --workdir D:/ms_runs/r1 --

# 5) 显式强制 2026 的 Python 路径
python bin/launch.py --ms 2026 --case 01_forcite_geoopt --workdir D:/ms_runs/r1 --

# 6) 【v1.5.0】AMD Zen 4 上跑量子模块 —— 32 位客户端引擎法（见 §9.2 / §11）
python bin/dftb_offline.py --lib 3ob --ensure-lib          # 首次：解包 DFTB 参数库
python bin/launch.py --case 05b_castep_energy_amd32 --workdir D:/ms_runs/q1 -- NaCl.cif
python bin/launch.py --case 06b_dmol3_energy_amd32  --workdir D:/ms_runs/q2 -- Benzene.xsd
python bin/launch.py --case 07b_dftb_energy_amd32   --workdir D:/ms_runs/q3 -- Methane.xsd
python bin/dftb_offline.py --struct Benzene.xsd --lib 3ob --task energy   # 完全离线，不依赖网关
python bin/dftb_offline.py --struct Benzene.xsd --lib 3ob --task geoopt --fmax 1e-3

# 7) 【v1.6.0】量子几何优化（AMD 32 位引擎；见 §9.2 / §11.2）
python bin/launch.py --case 04b_castep_geoopt_amd32 --workdir D:/ms_runs/q4 -- NaCl.cif
python bin/launch.py --case 06c_dmol3_geoopt_amd32  --workdir D:/ms_runs/q5 -- Methane.xsd
python bin/launch.py --case 07c_dftb_geoopt_amd32   --workdir D:/ms_runs/q6 -- Methane.xsd

# 8) 【v1.6.0】经典/力场新案例（Perl 与 Python 同名，按装到的版本自动选路）
python bin/launch.py --case 11_forcite_mechprops         --workdir D:/ms_runs/n11 -- NaCl.cif
python bin/launch.py --case 12_forcite_md_traj_analysis  --workdir D:/ms_runs/n12 -- NaCl.cif
python bin/launch.py --case 13_reflex_powder_xrd         --workdir D:/ms_runs/n13 -- NaCl.cif
python bin/launch.py --case 14_morphology_bfdh           --workdir D:/ms_runs/n14 -- NaCl.cif
python bin/launch.py --case 15_struct_geom_analysis      --workdir D:/ms_runs/n15 -- Benzene.xsd
python bin/launch.py --case 16_forcite_forcefield_screen --workdir D:/ms_runs/n16 -- NaCl.cif
python bin/launch.py --case 17_zeolite_substitution      --workdir D:/ms_runs/n17 -- LTA.msi

# 9) 【v1.6.0】工具：案例索引 + 真实 perl -c 语法校验（都不耗 License）
python bin/launch.py --list                                # 打印 35 个 Perl 案例的机读索引
python bin/pl_syntax.py                                    # 全部案例 perl -c（当前 35/35 PASS）
python bin/pl_syntax.py 04b 06c 11                         # 按名字过滤
python bin/pl_syntax.py --render-to D:/ms_runs/rendered    # 顺便把案例渲染成真实 .pl 供审阅

# 10) 【v1.9.0】结果判据：launch.py 跑完自动校验（默认），也可只复查已有 workdir
python bin/launch.py --verify-only --case 02_forcite_energy --workdir D:/ms_runs/run1
python bin/verify_results.py --case 02_forcite_energy --workdir D:/ms_runs/run1 --rc 0
python bin/verify_results.py --list-specs

# 11) 【v1.9.0】MS 2026 校准流程（本机未装 2026，须在 2026 机器上执行；详见 references/ms2026_calibration.md）
python bin/calibrate_ms2026.py --probe
python bin/calibrate_ms2026.py --write-config --index 0
python bin/calibrate_ms2026.py --list-verify --per-file 10
# ... CopyScript 校准 + 真机 verify PASS 之后 ...
python bin/calibrate_ms2026.py --mark-calibrated \
       --evidence D:/ms_runs/run2026/verify_report.json --case 01_forcite_geoopt

# 12) 【v1.10.0】作业控制：dry-run / 超时 / 失败重试
python bin/launch.py --case 02_forcite_energy --dry-run --workdir D:/ms_runs/dry -- Methane.xsd
python bin/launch.py --case 05_castep_energy --timeout 1800 --retries 1 --workdir D:/ms_runs/r1 -- NaCl.cif

# 13) 【v2.2.0】project 模式真机（脚本名对应 .stp 工程，不存在会自动创建）
python bin/launch.py --case hello --runmode project --workdir D:/ms_runs/proj

# 14) 【v2.2.0】批量调度：清单 → 逐例 launch → 汇总（并行/失败隔离/断点续跑）
python bin/batch_run.py --list D:/ms_runs/tasks.json --root D:/ms_runs/batch1 \
       --jobs 2 --resume --out D:/ms_runs/batch1/summary.csv
python bin/batch_run.py --list D:/ms_runs/tasks.json --dry-run      # 只打印命令

# 15) 【v2.2.0】CopyScript 漂移检查（GUI 导出脚本 vs 内置案例）
python bin/copyscript_diff.py D:/gui_exports/02_forcite_energy.pl     # 自动匹配同名基线
python bin/copyscript_diff.py new.pl --api-xml "D:/.../Forcite.Scripting.xml" --json-out drift.json
```

# 16) 【v2.3.0】P4：结果可视化（.xcd/.bands/CSV → SVG + 汇总 HTML）
python bin/visualize_results.py --xcd D:/runs/NaCl.xcd --bands D:/runs/NaCl.bands \
       --out D:/report --title "NaCl 结果"
python bin/visualize_results.py --csv D:/runs/rdf.csv --x-col r_A --y-col g_r \
       --report-root D:/ms_runs --out D:/report

# 17) 【v2.3.0】P4：量子性质 API 证据发现（不臆造 API）
python bin/api_discover.py --list-known
python bin/api_discover.py --discover --out D:/report/api.md --json-out D:/report/api.json
python bin/api_discover.py --keyword ElasticConstants

# 18) 【v2.3.0】P4：Linux/集群提交脚本（只生成、不执行；集群路径须核对）
python bin/cluster_adapter.py --probe
python bin/cluster_adapter.py --self-check                       # bash -n 语法自检
python bin/cluster_adapter.py --gen --case 02_forcite_energy \
       --workdir /scratch/$USER/ms/case1 --scheduler slurm --out job.sh
python bin/cluster_adapter.py --remote --host cluster.example.org --user me \
       --case 02_forcite_energy --workdir /scratch/$USER/ms/case1 --out steps.sh
> 说明：`--case NAME` 会按识别到的语言自动挑 `perl_lib.PERL_CASES[NAME]`（2017，运行时渲染成
> workdir 外 `.pl`）或 `templates/NAME.py`（2026+）。也可 `--script 绝对路径` 直接给脚本文件。
> `--workdir` 不传时默认 `~/ms_automation_outputs`（**在 skill 包外**）；传了就用你给的路径。
> 真机跑需要有效 License Pack（本机已确认 `C:\Program Files (x86)\Accelrys\LicensePack`）。
> v1.9.0 起每次运行自动写 `run.log` / `run_manifest.json` / `verify_report.json`，
> **只有 `verify_report.json` 的 `verdict=PASS` 才算成功**；`--no-verify` 仅用于调试。
> MS 2026 `.py` 分支在完成校准标记前会被阻断（`--allow-uncalibrated` 仅调试用）。
> v1.10.0 新增：`--dry-run` 只打印命令（临时目录渲染后清理，不写产物）、`--timeout SEC` 超时 kill
> （rc=124 + 日志留痕）、`--retries N` 失败重试（原始日志备份为 `run.attemptN.log`）；
> Python 分支走 argv list + `shell=False`，Perl 分支对参数逐项 quote（P1-5，见 §10）。
> v2.1.0 新增：`python bin/selftest.py` 一键门禁（全绿才可交付，`--quick` 快速迭代）；
> `python bin/result_summary.py --root D:/ms_runs --out D:/runs/summary.csv` 把多次运行汇总成一张表
> （字段契约见 `references/result.schema.json`）。
> v2.2.0 新增：`batch_run.py` 批量调度（含失败隔离/断点续跑）、`copyscript_diff.py` GUI 导出脚本漂移
> 检查；**结果判据现合并 `<case>.pl.out` 做成功标志检查**（`run.log` 恒 0 字节，防止空日志假绿）。

## 8. 升级到 2026+ 的待办（本机未装，路径 `[VERIFY]`；v1.9.0 已工具化）
完整清单见 **`references/ms2026_calibration.md`**；简要流程：
1. `python bin/calibrate_ms2026.py --probe` 探测真实安装 → `--write-config` 回填 `config.json`，
   再用 `bin/preflight.py` 确认四项不再是 `[VERIFY]`。
2. `--list-verify` 列出 `templates/*.py` 的 `[VERIFY]` 位置；按 GUI **Copy Script (Python)** 导出替换（优先 01/02/10）。
3. 真机跑 01/02，确认 `verify_report.json` 的 `verdict=PASS` 且数值与 GUI 一致；
   若内置 python 跑不了 `.py`，改 `launch.py::build_py_cmd`（例如改走 `RunMatScript xxx.py`）。
4. 用 `--mark-calibrated --evidence <verify_report.json>` 留证据，之后 `.py` 分支才解锁。
5. 把验证过的 API 写法回填 `references/api_signatures.md` 的 Python 小节。
> **未校准前 `launch.py` 阻断 `.py`；`--allow-uncalibrated` 只供调试，输出不得当真机结论。**


## 9. 详细资料索引（v2.1.0 拆分，v2.3.0 更新）

为控制单文件体积，长篇证据、踩坑专题与版本历史已拆到 `references/`。本文其余章节中的
`§9.x` / `§11` 引用按下表映射到对应文件的小节名：

| 引用 | 文件 | 内容 |
|---|---|---|
| §9 / 9.0 / 9.0b / 9.0c | `references/case-evidence.md` | 35 个案例的真机证据、产物与关键数值 |
| §9.1 / §9.2 / §11 | `references/troubleshooting.md` | 已核实 API 事实、AMD SIGILL 专题与 32 位引擎方案 |
| §10 | `references/changelog.md` | v1.0 – v2.3.0 版本历史 |
| 结果契约 | `references/result.schema.json` | run_manifest / verify_report / summary_row |
| MS 2026 校准 | `references/ms2026_calibration.md` | CopyScript 校准清单 |
| P4 量子性质扩展 | `references/quantum_properties.md` | API 证据四态 + CopyScript 校准流程 |
| P4 GUI 备选 | `references/gui_automation_alternatives.md` | COM/UIA/键鼠模拟评估（不实装） |

> 一键门禁：`python bin/selftest.py`（全量）或 `--quick`（快速迭代）。

### 9.3 包内零 .pl 自检（上传 skill-hub 前必做）
skill-hub 拒绝含 `.pl` 的包。打包前在 skill 根目录跑：
```bash
# 必须输出为空（0 个 .pl、0 个 __pycache__/.pyc、无 outputs/ 运行残留）
find . -name "*.pl" -o -name "__pycache__" -o -name "*.pyc"
# 再跑一次体检，确认 Perl 案例真实 perl -c 35/35、Python 模板全部 syntax OK（v1.9.0）
python bin/preflight.py
```
本机当前包（v2.3.0）已确认：**58 个文件 / ~660 KB**（SKILL.md + config.json + 12 个 `bin/*.py` + 6 个 `references/*` + 32 个 `templates/*`），
0 个 `.pl`、0 个 `__pycache__`、无 `outputs/` 与 `skfdb/` 运行残留；`perl_lib.py` 作为 Python 模块被 `compile()` 校验通过，
**且 35 个 Perl 案例全部通过真实 `perl -c`（`bin/pl_syntax.py`）**；运行时产物（渲染的 `.pl`、解包的 `skfdb`）一律写在 skill 包外的 `~/ms_automation_outputs`（见 §4-#6）。

> **v1.5.0 打包提示**：DFTB 参数库（每个参数集约 **244 个文件、78 MB**）是**运行期产物**，会让 skill 文件数暴涨
> （曾一度占全包 266 个文件中的 244 个）——**本包已将其移出 skill 目录**，改为解包到 `~/ms_automation_outputs/skfdb/`。
> 因此当时包保持 **22 个文件 / ~216 KB**（v2.3.0 当前为 58 文件 / ~660 KB），可原样上传 skill-hub、无需瘦身。
> 任意机器上首次用 DFTB 时会**自动解包**（或显式跑 `python bin/dftb_offline.py --lib 3ob --ensure-lib`），
> 从本机 MS 安装目录的 `3ob.skflib` 解出，秒级完成；`07b_dftb_energy_amd32` 缺库时也会**自愈**（自动触发解包）。

### 9.4 `bin/pl_syntax.py` —— 真实 `perl -c` 语法校验（v1.6.0）

**之前做不到**：包内零 `.pl`，且本机没有可用的独立 Perl；`perl -c` 一旦 `use MaterialsScript` 就会
`Can't load .../Cfx/COM/COM.dll`（该 XS 只在 Gateway COM 宿主里能加载），所以只能靠 Python 侧 `compile()` 校验
`perl_lib.py` 这个**容器**，根本没有校验 Perl 源码本身。

**v1.6.0 的解法**（两个前提缺一不可）：
1. **MS 2017 自带 Perl 5.8.9**：`<server>/bin/perl.exe`，库在 `<server>/lib/perl`（含 `MaterialsScript.pm`）。
   `pl_syntax.py::find_perl()` 按 `common.get_config()` 从 server → client 依次探测。
2. **桩 `MaterialsScript.pm`**：临时生成一个只声明接口、不加载 XS 的假模块——
   `import` 里把 `%Documents/%Modules/%Tools/%Commands` 别名进调用者包，并定义 `Point` / `Settings` 桩。
   这样 `use strict; use MaterialsScript qw(:all);` 能通过编译，语法错误却照样报出来。

```bash
python bin/pl_syntax.py                                 # 全部案例，当前 35/35 PASS
python bin/pl_syntax.py 04b 06c 11                      # 按名字子串过滤
python bin/pl_syntax.py --render-to D:/ms_runs/rendered # 顺便渲染成真实 .pl 供人工审阅
```
退出码：任一案例 FAIL 就返回 1，可直接挂进 CI/打包前自检。**不耗 License、秒级。**

> 注意 Perl 5.8 的语法限制会在这一步暴露：不支持 `//`（定义或运算符）、`say`、`s///r`、`state`——
> 写 2017 案例时一律用 `defined` 习惯写法。

### 9.5 `bin/launch.py --list` —— 机读案例索引（v1.6.0）

案例元数据集中在 `perl_lib.PERL_CASES_META`（`案例名 → (模块, 任务, 示例输入, 说明)`），
`launch.py --list` 会把它连同「是否有 `.py` 双胞胎」打成一张表：

```bash
python bin/launch.py --list
```

这是本 skill 的**案例总目录**——新增案例时只需在 `perl_lib` 里登记，`--list` 自动带出；
`pl_syntax.py` 也从同一份 `PERL_CASES` 取案例，三者不会漂移。

