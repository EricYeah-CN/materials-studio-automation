## 10. 版本历史
- **v1.1.0**：初版。确立 Materials Studio 自动化正路 = MaterialsScript **Perl API** + 无头 `RunMatScript.bat`
  （MatServer COM），而非外部 Python/COM 推 GUI。沉淀"四步范式"与"黄金纪律"（先真机、API 不靠猜、CopyScript 起步法）。
- **v1.2.0**：① 新增**版本兼容**——同时覆盖 MS 2017（Perl-only）与 MS 2026+；② 新增 **MS 2026+ 的 Python 路径**
  （内置 Python + `MaterialsStudio` 模块目录，`.py` 四步范式与 Perl 同构，API 名标 `[VERIFY]`）。
- **v1.3.0**：① **版本感知**：`bin/launch.py` 先识别装的哪个 MS 版本 → 2017 走 **Perl-only**、2026+ 走
  **Python-only**，不再是单一固定路径（可用 `--ms 2017/2026` 强制）；② **包内零 `.pl`**：`skill-hub` 拒绝上传含
  `.pl` 的 skill 包，故 2017 的 Perl 源码以 Python 字符串存于 `templates/perl_lib.py` 的 `PERL_CASES`，运行时再渲染成
  workdir 外的 `.pl`，两约束同时成立；③ 新增 **10 个不同类型案例**（Forcite 几何优化/单点能/MD、CASTEP 几何优化/
  单点能、DMol3 几何优化、DFTB+、晶体构建、构象扭转扫描、批量+Study Table），Python 版 `templates/*.py` 与 Perl 版
  `perl_lib.PERL_CASES` 各一套，全部通过语法预检。
- **v1.4.0**：① **量子引擎 SIGILL 根因定位与软处置**：确认本机 AMD Zen 4 缺 AVX-512ER/PF，MS 2017 量子二进制
  `-xMIC-AVX512` 编译触发 SIGILL；`launch.py` 增加 **AMD+量子预检告警** 与 **脏 workdir 自动换全新子目录**（顺带修掉
  复用脏目录 `rc=2` 的独立 bug）；量子案例改为优先 `Final energy`、缺失时标注 `atomic_ref_only`，DMol3/DFTB 如实记录
  `engine_crash(AMD_SIGILL_*)`；② 同步纠正 §9 对 CASTEP 能量的误读（之前把"原子参考能"当成"主胞总能"）；③ 新增 §11
  专题说明根因、已证伪的缓解（含 `MKL_DEBUG_CPU_TYPE=5` 无效）与 v1.4.0 当时以为的"唯一真解"（换 Intel 主机 / 升级 MS 2024+）。
- **v1.5.0**：**推翻 v1.4.0 的"纯软件无解"结论，量子三模块在本机 AMD 上全部打通。**
  ① **根因升级**：MS 2017 装了**两套引擎**——GUI 用的 **32 位客户端**（无 AVX-512ER 指令流）与
  `RunMatScript` 默认调用的 **64 位服务端**（`-xMIC-AVX512`）。**改用 32 位客户端引擎即可无头跑通**，
  且与 64 位结果**逐位一致**（同输入 DFTB 的 `Total energy` 完全相同）；这也解释了"GUI 手动能算、无头算不了"。
  ② **新增 3 个 AMD 案例**（`perl_lib.PERL_CASES`）：`05b_castep_energy_amd32`（NaCl → `Final energy -6912.609223 eV`）、
  `06b_dmol3_energy_amd32`（苯 Fine → `Ef=-232.227695 Ha, scf_converged=1`）、
  `07b_dftb_energy_amd32`（甲烷 → `-2027.541920 kcal/mol`）。
  ③ **新增 `bin/dftb_offline.py` + `bin/unpack_skflib.py`**：DFTB 的网关 job-start 在除最简体系外的结构上会
  `No such interface supported`（拿不到 `.hsd`），故提供**完全离线**路径——自解析几何、自读 `skf.aux` 元素参数、
  自建 `dftb_in.hsd`、FIRE 外层几何优化；甲烷单点能与 MS 网关吻合到 1.3e-5、GeoOpt 吻合到 1e-4。
  ④ 记录新踩到的坑：DFTB 周期体系必须给 `KPointsAndWeights`；3ob 是三阶参数集（缺 `ThirdOrderFull`/`HubbardDerivs`
  会偏 ~1.2 kcal/mol）；MS 在坐标恰为原点时会省略 `.xsd` 的 `XYZ` 属性；内置 DFTB+ r4729 只认
  `Driver = {}` / `SteepestDescent` / `ConjugateGradient`。
  ⑤ **路径全部收敛到「config.json → 环境变量 → 默认值」三层**：新增 `common.ms2017_client_bin`；
  `launch.py` 透传 `MS_CLIENT_BIN` / `MS_LICENSE_DIR` / `MS2017_SERVER` / `MS2017_CLIENT` / `MS_PYTHON` /
  `MS_SKILL_DIR` / `MS_DFTB_SKFDIR` 给 Perl 与 `dftb_offline.py`（用户显式导出的环境变量优先）；
  `perl_lib` 的 AMD32 前导改读 `MS_CLIENT_BIN` / `MS_LICENSE_DIR`，不再在脚本里写死绝对路径。
  ⑥ **skill 包瘦身**：DFTB 参数库（244 文件 / 78 MB）移出 skill 目录，改解包到 `~/ms_automation_outputs/skfdb/`，
  全包由 266 文件降到 **22 文件 / ~216 KB**；`07b_dftb_energy_amd32` 增加缺库**自愈**（自动触发解包）。

- **v1.6.0**：**再补 10 个真机验证过的不同案例，并把工具链补齐到"可校验、可检索"。Perl 案例 15 → 25。**
  ① **新增 7 个经典/力场/分析案例**（`perl_lib.PERL_CASES` + `templates/*.py` 双份）：
  `11_forcite_mechprops`（NaCl → C11=61.1533/C12=19.6356/C44=19.5663 GPa，K=33.4748/G=20.0349/E=51.6085）、
  `12_forcite_md_traj_analysis`（51 帧，E∈[−745.762, −745.725]，漂移 0.037275 kcal/mol）、
  `13_reflex_powder_xrd`（801 点，最强峰 2θ=31.7000°）、`14_morphology_bfdh`（{111}=77.599%/{200}=22.401%）、
  `15_struct_geom_analysis`（苯 12 原子/12 键，C6H6，1.0947/1.3911 Å）、
  `16_forcite_forcefield_screen`（COMPASS −752.09 / Dreiding +47.99 / Universal −0.90 kcal/mol）、
  `17_zeolite_substitution`（LTA 骨架 Si 96 → Al 9，E=−26276.662 kcal/mol）。
  ② **新增 3 个量子「几何优化」案例**：`04b_castep_geoopt_amd32`、`06c_dmol3_geoopt_amd32`、`07c_dftb_geoopt_amd32`。
  ③ **新增 `bin/pl_syntax.py`**：用 MS 自带 Perl 5.8.9 + 桩 `MaterialsScript.pm` 做**真实 `perl -c`**，
  25/25 PASS（此前只能校验 Python 容器、校验不了 Perl 源码本身）；**`launch.py --list`** 输出机读案例索引。
  ④ **抽出 `_PERL_COMMON` 共享前导**（`ms_load`/`ms_uniq_name`/`ms_err`/`ms_csv_open`/`ms_vector`/`ms_atoms_of`），
  消除 10 个新案例的重复样板；AMD 量子案例另有 `_PERL_AMD32_PRELUDE`。
  ⑤ **修掉两个让量子几何优化"看似无解"的真坑**（详见 §9.2）：
  CASTEP 必须 `OptimizeCell=>"Yes"`（否则前置检查报 "all atom positions are constrained"、`.cell` 压根不生成），
  且必须 `CellOptimizationScheme=>"Fixed Basis Size"`（默认值会让 NaCl 陷入 3 步极限环、跑满 100 步不收敛）；
  DMol3 成功跑完会**回收 `.input/.car`**，只留 `.outmol`，故判定"输入是否生成"要走双通路。
  ⑥ **沉淀一批易踩的 API 事实**（§9.1 v1.6.0 段）：结果文件**延迟落盘**（Forcite `.txt` 要等 `Documents->CloseAll()`
  才由 1082 B 补成 3120 B，故必须"算完一批 → CloseAll → 再统一解析"）；设置键挂**模块**不挂 task；
  `MakeP1` 是 **Document** 方法；`Lattice3D` 对非周期文档**抛异常**；`$atom->Bonds` 可用但 `BondCount` 不可用、
  纯 `.cif` 常常 0 键；Reflex `.xcd` 含**两条** `<SERIES_2D>` 只取第一条；几何优化会**重建原子集合**故取代数要在优化前取。

- **v1.7.0**：**再补 10 个跨模块真机验证案例，Perl 案例 25 → 35；并补齐 MS2026 `.py` 双胞胎（01–27 全覆盖）。**
  ① **新增 10 个 Perl 案例**（`perl_lib.PERL_CASES`，全部本机实跑产出真实数据，§9.0c）：
  `18_forcite_cohesive_energy_density`（urea → **CED=2.124×10⁹，Hildebrand δ=46.0906**）、
  `19_forcite_npt_dynamics`（NaCl → frames=21，平衡 a=**5.6569 Å**）、
  `20_forcite_analysis_rdf`（NaCl → 500 点，Na-Cl 首峰 **r=2.630 Å, g=3.034**）、
  `21_forcite_mechanical_properties`（NaCl → **K=35.56 GPa, G=20.81 GPa**）、
  `22_sorption_fixed_pressure`（CH₄@LTA → **loading=11.838 mol/uc**）、
  `23_morphology_growth`（NaCl → 生长形貌 **{100} 占 100%**）、
  `24_vamp_geometry_optimization`（methane → AM1 **E=−183.229706 eV**）、
  `25_dmol3_dos_amd32`（Benzene → 32 位引擎 **Ef=−232.135587 Ha，DOS 2427 点**）、
  `26_castep_bandstructure_amd32`（NaCl → 32 位引擎 **n_kpoints=4, n_bands=60, fermi_eV=4.3845**）、
  `27_castep_band_gap_amd32`（NaCl → 32 位引擎 **gap=5.6432 eV，VBM=−0.7271, CBM=4.9162 eV**）。
  ② **固化 `CalculateDOS=>"Full"` 的真实行为**：MS 不是把 DOS 写进主 `.param`，而是额外生成 `<seed>_DOS` 子计算
  （`.cell/.param`，任务 `ElectronicSpectroscopy` / `spectral_task : BandStructure`）；必须对 **base** 与 **`_DOS`** 两个 seed
  各跑一次 32 位引擎才出 `.bands`。
  ③ **本机 32 位 CASTEP 2017 不支持 DOS（关键真机定位）**：`calculate_density_of_states` / `write_dos` /
  `spectral_task:DensityOfStates` 均被引擎拒或运行期 `MPI_Abort`（该二进制编译于 2016-05，CASTEP 内核较老）；
  但 `spectral_task : BandStructure` 可正常跑通并写出 `<seed>_DOS.bands`。故 26/27 改走**能带结构**：API 用
  `CalculateDOS=>"Full"` 生成 `_DOS` 子计算、对两 seed 各跑 32 位 `castepexe`、最后解析 `.bands` 拿费米能级 / VBM / CBM / 带隙。
  DMol3 的 DOS（案例 25）则正常，无需此绕行。
  ④ **Perl 5.8.9 正则坑（真机踩到）**：字符类内含 `/` 且用 `/.../` 定界符时误报 `Unmatched [ in regex`；
  凡正则内含 `/` 一律改用 `m{...}` 大括号定界符（如 `m{([^/\\]*)\.([^.]+)$}`）。04b/06c 已据此修正。
  ⑤ **补齐 MS2026 `.py` 双胞胎**：新增 `templates/18–27_*.py`（Forcite/Sorption/Morphology/VAMP/DMol3/CASTEP），
  与 01–17 同款四步范式 + `[VERIFY]` 标注 + `getattr` 兜底；量子案例注明「AMD32 单独调 32 位引擎」仅 MS2017 专属，
  2026 走原生 Python 直接驱动引擎。包内文件 21→31（`templates/*`），**仍零 `.pl`**。
  ⑥ **`bin/pl_syntax.py` 35/35 PASS**（修掉 04b/06c 正则 + 移除 `ms_find-DBG` 调试打印）；`PERL_CASES_META` 同步扩到 35 条。
  ⑦ 运行时产物（渲染 `.pl`、解包 `skfdb`）一律落在 skill 包外 `~/ms_automation_outputs`；包恒定 40 文件 / ~424 KB，可原样上架。

- **v1.9.0（2026-11-24，P0 正确性补齐）**：
  ① **结果判据落地**：新增 `bin/verify_results.py`（35 个案例的 CSV 规格 + 日志致命错误 + rc + 成功标志），
  `launch.py` 跑完自动校验、写 `run.log` / `run_manifest.json` / `verify_report.json`，
  新增 `--verify-only` / `--no-verify`；**最终成功判据从 rc 改为 `verdict=PASS`**。
  ② **preflight 去假绿**：`pl_syntax.py` 抽出可复用的 `check_cases()`，preflight 直接对
  `perl_lib.PERL_CASES` 跑真实 `perl -c`（35/35），并新增 32 位量子引擎、DFTB SKF 库、
  案例/元数据一致性、结果规格覆盖检查；不再出现「Perl 模板 0/0 但宣称就绪」。
  ③ **MS 2026 校准门禁**：`common.py` 新增注册表/磁盘探测 `probe_ms2026()` 与校准状态，
  新增 `bin/calibrate_ms2026.py` 和 `references/ms2026_calibration.md`；未写校准标记前
  `launch.py` 阻断 `.py` 分支（`--allow-uncalibrated` 仅调试）。
  ④ 文档同步：SKILL.md 补 v1.9.0 更新说明、文件清单、调用示例、§8 校准流程；
  包 40 → 43 文件 / ~484 KB，仍零 `.pl`、零缓存。
  **限制：本机无 MS 2026，P0-2 的真机校准（CopyScript + 01/02 跑通）必须在 2026 机器上完成。**
- **v1.10.0（2026-11-24，P1 安全与一致性加固）**：
  ① **命令调用安全（P1-5）**：`build_py_cmd` 返回 argv list，`run_and_log` 对 list 用 `shell=False`
  （实测含空格/`&`/`|`/分号参数原样传入）；`build_pl_cmd` 因 `RunMatScript.bat` 内部
  `call ... %otherargs%` 二次展开，保留 `shell=True` 但新增 `quote_win_arg()` 对 `rest` 逐项 quote，
  并对 `&|<>` 元字符告警。manfiest 增记 `shell` 字段。
  ② **作业控制（P1-4）**：新增 `--timeout`（超时 kill，rc=124，日志留痕）、`--retries N`（失败重试前
  备份 `run.attemptN.log`）、`--dry-run`（临时目录渲染、结束清理，不启动计算、不写任何产物）。
  ③ **版本矩阵（P1-1）**：§0.5 收敛为 2017 / 2026+ 两档，明确 **MS 2024 未适配**
  （无 profile、`--ms` 不接受 2024），避免"支持"误预期。
  ④ **一致性（P1-2/P1-3）**：AMD 告警改为"04–07 本体已 32 位化，不必换 *b/*c"；
  `templates/README.md` 全面重写（去掉不存在的 `reference/*.pl`、统一 `--case` 与 dry-run/retry 用法）；
  全文件版本标记统一 1.10.0。
  **P1 全部在本机可验证范围内完成**；仍未解决的是 MS 2026 真机校准（同 v1.9.0 限制）。
- **v2.1.0（2026-11-24，P2 工程化质量）**：
  ① **统一结果契约（P2-1）**：新增 `references/result.schema.json`（run_manifest / verify_report /
  summary_row 三个 definition）；`launch.py` 每次运行写输入 SHA-256、引擎绝对路径、elapsed、
  每次 attempt 与 verdict，失败运行也有 manifest；`verify_case()` 输出 `converged` /
  `key_metrics`；新增 `bin/result_summary.py` 把多 workdir 汇总成 CSV（字段不同用 JSON 列承载）。
  ② **一键门禁（P2-2）**：新增 `bin/selftest.py`，串起 compile、preflight（解析输出，因为 preflight
  恒返回 0）、35 案例真实 `perl -c`、元数据/规格一致性、schema、判据合成自测、CLI、包内零污染、
  版本一致性；`--quick` 跳过慢项，返回单一退出码。
  ③ **DFTB 参数（P2-3）**：三档 SCF 参数由「三档全同 1e-4/50」改为 coarse 1e-4/50、
  medium 1e-5/100、fine 1e-6/200（coarse 保持历史真机值）；新增 `--kpoints N1 N2 N3`
  写 SupercellFolding；新增 `.msi/.pdb/.mol2` 几何解析（含晶胞）。
  ④ **案例与文档（P2-4/P2-5）**：补 `templates/zz_make_box.py`，`.py` 双胞胎 28→29/35；
  `--list` 标注 6 个 AMD32 案例为 MS 2017 专属；SKILL.md 65 KB → ~36 KB，真机证据 /
  踩坑 / 版本历史拆到 `references/case-evidence.md`、`troubleshooting.md`、`changelog.md`，
  SKILL.md §9 给出映射索引；包 43 → 51 文件 / ~556 KB，零 `.pl`、零缓存。
  **遗留：MS 2026 真机校准仍需在有 2026 的机器上完成（同 v1.9.0 限制）。**

- **v2.2.0（2026-11-24，P3 覆盖与易用性）**：
  ① **35/35 案例真机全通过**：补跑 `hello`（冒烟，E≈0 kcal/mol）与 `zz_make_box`（辅助盒子，
  NaCl.cif → Ethanol_box.xsd），两者 verdict=PASS；`--runmode project` 亦真机验证
  （RunMatScript 按 `<script>.stp` 建工程，产物落 `<script>_Files/Documents/`）。
  ② **批量调度 `bin/batch_run.py`**：JSON 任务清单 → 逐例 `launch.py` → `result_summary.py` 汇总；
  支持 `--jobs N` 并行、`--resume` 断点续跑、`--dry-run` 零产物、单任务失败隔离（坏任务 FAIL 不阻断好任务）。
  ③ **CopyScript 漂移检查 `bin/copyscript_diff.py`**：对比 GUI 导出脚本与内置案例的
  模块/任务调用、Settings 参数、属性名，`--api-xml` 对照官方 Scripting XML（提取 602 个合法参数名）。
  ④ **判据防假绿（关键修复）**：RunMatScript 把脚本 `print()` 写到 `<case>.pl.out`，捕获的
  `run.log` 恒 0 字节；旧逻辑在日志为空时跳过成功标志检查 → 无产物/无标志也判 PASS。
  `verify_results.py` 现合并 `*.pl.out` 做标志与致命错误扫描，缺标志/脚本输出含 SIGILL 均判 FAIL。
  ⑤ **描述去漂移**：Mesocite 本机虽装但无现成粗粒化结构、bead type 需项目预定义，无法低成本真机复现，
  从 description 触发词移除（不宣称未验证覆盖）。包 51 → 53 文件 / ~588 KB，零 `.pl`、零缓存。
  **遗留：MS 2026 真机校准仍需在有 2026 的机器上完成；P4 探索性扩展本版未做。**


- **v2.3.0（2026-11-24，P4 探索性扩展）**：
  ① **结果可视化与报告（P4-3）**：新增 `bin/visualize_results.py`，纯标准库把 `.xcd`（MS 二维曲线）、
  `.bands`（CASTEP 能带/费米能级）、任意 CSV 两列数据画成 SVG，并从 `verify_report.json` 生成汇总 HTML；
  本机用真机 XCD（甲烷收敛 3 点）与 NaCl `.bands`（4 k 点，Ef=4.276 eV）验证解析与绘图，零第三方依赖。
  ② **量子性质扩展的 API 发现（P4-1）**：新增 `bin/api_discover.py` + `references/quantum_properties.md`，
  扫本机 694 个 MS2017 scriptingapi 文档，把声子/弹性常数/NMR/TDDFT/过渡态判为
  `documented`（VibrationalAnalysis 有完整示例）/ `named`（ElasticConstants、TSSearch 仅模块总览）/ 
  `deprecated`（TDDFT 仅见于废弃键名）/ `none`（NMR 无证据）四态；**未向 35 案例库塞入未验证案例**，
  扩展须先 CopyScript 校准并真机验证。
  ③ **集群提交适配（P4-2）**：新增 `bin/cluster_adapter.py`，Windows↔Linux 路径映射、SLURM/PBS/裸 shell
  脚本生成、ssh/scp 命令序列；`--self-check` 用 `bash -n` 验证三种脚本语法全过；**只生成不执行**，
  集群路径/许可/队列全标 `[VERIFY]`（本机无集群）。
  ④ **GUI 备选路径评估（P4-4）**：新增 `references/gui_automation_alternatives.md`，给出 COM/UIA/键鼠模拟的
  启用前提与代价，明确不实装、仅在 MS2026 Python 校准彻底失败后按纪律启用。
  ⑤ `bin/selftest.py` 扩到 12 项（新增 P4 工具自检 + 三个新模块版本一致性）；包 53 → 58 文件 / ~660 KB，
  零 `.pl`、零缓存。**遗留：MS 2026 真机校准仍需在有 2026 的机器上完成（同 v1.9.0 限制）。**
