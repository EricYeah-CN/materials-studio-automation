## 9. 真实运行状态（案例实测最近一次 2026-10-28；工具链自测 2026-11-24）

本机只有 **MS 2017**（Perl-only）。**完整链路已在真机端到端跑通**：`launch.py` 版本感知 → 从
`perl_lib.py` 字符串渲染 `.pl` 到 workdir 外 → `RunMatScript.bat -flat -np 1` 驱动 MatServer 真引擎结算
→ 回读结果。**v1.7.0 起 Perl 案例共 35 个，其中 33 个已真机产出可核验数据**（§9.0 / §9.0b / §9.0c）：
**13 个经典/力场/分析案例（01/02/03/08/09/10 + 11–17）产出经核验的真实计算数据**；
**量子案例（CASTEP/DMol3/DFTB+）在 AMD Zen 4 上通过"32 位客户端引擎"法可正常出数**（见 §9.2 / §11）：
含 **04/05/06/07**（已直接走 32 位引擎）与其 **`*b`/`*c`** AMD 专用案例，以及完全离线的 `bin/dftb_offline.py`。
（未跑实机的 2 个：`hello` / `zz_make_box` 是冒烟/辅助用例；原 **04/05/06/07** 已在本轮（2026-10-28）改用
32 位客户端引擎打通，见 §9.0 与 `templates/perl_lib.py` 的 AMD32 内联前导。）

### 9.0 真机实跑证据 —— v1.3.0 的 10 个案例（10/10）

| # | 案例 | 模块 / 任务 | 输入 | 产物 | 真机结果 | 关键数值 |
|---|------|------------|------|------|---------|---------|
| 01 | forcite_geoopt | Forcite 几何优化 | Methane.xsd | Methane_geoopt.xsd | ✅ | E=-0.225 kcal/mol |
| 02 | forcite_energy | Forcite 单点能 | Methane.xsd | energy_report.csv | ✅ | 8240.02 kcal/mol |
| 03 | forcite_md | Forcite NVT 动力学 | benzene_crys.cif | benzene_crys_*.xtd（100 步轨迹）+ _md.xsd | ✅ | 轨迹已生成 |
| 04 | castep_geoopt | CASTEP 几何优化（DFT） | NaCl.cif | castep_geoopt.csv | ✅ **ran32_rc0** | **Final energy = -6908.576031854 eV**，18 步收敛（NaCl.cif；本机 64 位引擎 SIGILL，已改走 32 位客户端引擎，见 §9.2） |
| 05 | castep_energy | CASTEP 单点能 | NaCl.cif | castep_energy.csv | ✅ **ran32_rc0** | **Final energy = -6912.609220616 eV**（NaCl.cif；本机 64 位引擎 SIGILL，已改走 32 位客户端引擎，见 §9.2） |
| **05b** | castep_energy_amd32 | CASTEP 单点能（**AMD 可用解**） | NaCl.cif | castep_energy_amd32.csv | ✅ **ran32_rc0** | **Final energy = -6912.609223070 eV**（真实主胞总能） |
| 06 | dmol3_geoopt | DMol3 几何优化（LCAO-DFT） | Methane.xsd | dmol3_geoopt.csv | ✅ **module_engine_ok** | **Ef = -40.481820 Ha**，几何优化 1 步收敛（Methane.xsd；小分子不触发 AVX-512 内核，模块自带引擎跑完，见 §9.2） |
| **06b** | dmol3_energy_amd32 | DMol3 单点能（**AMD 可用解**） | Benzene.xsd | dmol3_energy_amd32.csv | ✅ **ran32_rc0** | **Ef = -232.227695 Ha，scf_converged=1**（Fine 档苯） |
| 07 | dftb_calc | DFTB+ 计算 | Methane.xsd | dftb_calc.csv | ✅ **ran32_rc0** | **-2027.541920 kcal/mol**（Methane.xsd；本机 64 位引擎 SIGILL，已改走 32 位客户端引擎，见 §9.2） |
| **07b** | dftb_energy_amd32 | DFTB+ 单点能（**AMD 可用解**） | Methane.xsd | dftb_energy_amd32.csv | ✅ **ran32_rc0** | **-2027.541920 kcal/mol**（对 MS 网关 -2027.541907） |
| **离线** | `bin/dftb_offline.py` | DFTB+ 单点能/几何优化（**不经网关**） | .xsd/.cif/.car | dftb_in.hsd + detailed.out | ✅ | 苯 -7851.536517；甲烷 GeoOpt -2027.58496 kcal/mol（对 MS -2027.584912） |
| 08 | build_crystal | CIF 晶体构建 + 优化 | benzene_crys.cif | benzene_crys_*_crystal.xsd + .txt | ✅ | E=-0.617 kcal/mol（COMPASS） |
| 09 | conformer_scan | 扭转角扫描（力场） | 自构建正丁烷 | torsion_scan.csv | ✅ | 12 角点能量 331–4098 kcal/mol，随二面角变化 |
| 10 | batch_studytable | 批量 + 研究表 | 1/2/3.xsd | batch_results_study.std | ✅ | 3 个结构能量 -0.50 / -1.86 / -2.71 |

> 运行产物位于 `~/ms_automation_outputs/run_all/<NN>/`，每个案例含 `.pl`、`.out`、MS 日志及计算产出。

### 9.0b 真机实跑证据 —— v1.6.0 新增的 10 个案例（10/10）

全部在本机 MS 2017 上实跑，命令形如
`python bin/launch.py --case <案例名> --workdir <目录外路径> -- <输入结构>`。

| # | 案例 | 模块 / 任务 | 示例输入 | 关键产物 | 真机结果 |
|---|------|------------|---------|---------|---------|
| 11 | forcite_mechprops | Forcite 力学性质 | NaCl.cif | mechprops csv | ✅ C11=61.1533 / C12=19.6356 / C44=19.5663 GPa，**K=33.4748，G=20.0349，E=51.6085 GPa** |
| 12 | forcite_md_traj_analysis | Forcite 动力学 + 轨迹分析 | NaCl.cif | 轨迹 `.xtd` + csv | ✅ frames=51，E ∈ [−745.762023, −745.724748]，**能量漂移 0.037275 kcal/mol** |
| 13 | reflex_powder_xrd | Reflex 粉末衍射 | NaCl.cif | `.xcd` 二维图 | ✅ **801 点**，最强峰 **2θ=31.7000°**（I=100），范围 5–45° |
| 14 | morphology_bfdh | Morphology BFDH | NaCl.cif | `.std` 面族表 | ✅ 2 个面族：**{111}=77.599%、{200}=22.401%** |
| 15 | struct_geom_analysis | （纯脚本，无模块） | benzene.msi | csv | ✅ 12 原子 / **12 键**，分子式 **C6H6**，键长 1.0947 / 1.3911 / mean 1.2429 Å |
| 16 | forcite_forcefield_screen | Forcite 单点能 ×3 力场 | NaCl.cif | csv | ✅ **COMPASS −752.091863** / Dreiding +47.990934 / Universal −0.898783 kcal/mol |
| 17 | zeolite_substitution | MakeP1 + Si→Al 取代 + Forcite | LTA.msi | `LTA_sub.xsd` + csv | ✅ **Si 96 → 取代 9 个 Al**，优化后 E=−26276.662 kcal/mol |
| 04b | castep_geoopt_amd32 | CASTEP 几何优化（32 位引擎） | NaCl.cif | `.cell` **58 872 B** + `.castep` | ✅ `NaCl.cif,**ran32_rc0**,-6908.577087856,**17**,1` —— 17 个离子步后 **收敛**；step-3 能量 −6912.609221927 eV 与单点能案例 05b 的 −6912.609223070 eV 吻合到 9 位有效数字 |
| 06c | dmol3_geoopt_amd32 | DMol3 几何优化（32 位引擎） | Methane.xsd | `.outmol` | ✅ `Methane.xsd,**module_engine_ok**,-40.481820,1,1,1` —— SCF 收敛 + `Geometry optimization completed successfully` |
| 07c | dftb_geoopt_amd32 | DFTB+ 几何优化（完全离线 FIRE） | Methane.xsd | `result.txt` | ✅ **−2027.576484 kcal/mol**，9 步收敛 |

> 说明：04b 的 CASTEP 几何优化在 32 位引擎上**单离子步约 16 s**（NaCl/Coarse，共约 4–5 min），
> 案例默认自带 `CellOptimizationScheme=>"Fixed Basis Size"`（见 §9.2），建议后台运行；
> **对照组**（不设该键、用默认 `"Fixed Basis Quality"`）实测跑到 **40 步**仍在
> `−6907.642 / −6906.724 / −6906.446` 之间循环——永远不会收敛。
> 06c 命中的是「模块自带引擎一次跑完」分支（小分子不触发 AVX-512 内核），
> 故 status 为 `module_engine_ok` 而非 `ran32_rc0`（见 §9.2 第 3 条）。

### 9.0c 真机实跑证据 —— v1.7.0 新增的 10 个跨模块案例（18–27，10/10）

全部在本机 MS 2017 上实跑（命令同 §9.0b）。其中 25/26/27 为 AMD 32 位客户端引擎的量子电子结构案例。

| # | 案例 | 模块 / 任务 | 示例输入 | 关键产物 | 真机结果 |
|---|------|------------|---------|---------|---------|
| 18 | forcite_cohesive_energy_density | Forcite 内聚能密度 | urea.xsd | ced csv | ✅ CED = **2.124×10⁹**（单位随 MS），**Hildebrand δ = 46.0906** |
| 19 | forcite_npt_dynamics | Forcite NPT 动力学 | NaCl.cif | 轨迹 `.xtd` + csv | ✅ frames = **21**，平衡晶胞 a = **5.6569 Å** |
| 20 | forcite_analysis_rdf | Forcite Analysis(RDF) | NaCl.cif | `.xcd` 径向分布 | ✅ **500 点**，Na–Cl 第一壳层 **r = 2.630 Å, g = 3.034** |
| 21 | forcite_mechanical_properties | Forcite 力学性质 | NaCl.cif | mechprops csv | ✅ **K = 35.56 GPa, G = 20.81 GPa**（弹性常数 Cij） |
| 22 | sorption_fixed_pressure | Sorption 巨正则(GCMC) | LTA.msi | csv | ✅ CH₄@LTA，**loading = 11.838 mol/uc**（100 kPa） |
| 23 | morphology_growth | Morphology 生长形貌 | NaCl.cif | `.std` 面族表 | ✅ 生长形貌 **{100} 占 100%**（立方体） |
| 24 | vamp_geometry_optimization | VAMP 半经验(AM1) 几何优化 | methane.xsd | `.out` | ✅ **E = −183.229706 eV**（AM1） |
| 25 | dmol3_dos_amd32 | DMol3 单点能 + DOS（32 位引擎） | Benzene.xsd | `.outmol` + `.xcd` | ✅ **Ef = −232.135587 Ha，DOS 2427 点**（32 位 dmol3.exe） |
| 26 | castep_bandstructure_amd32 | CASTEP 能带结构（32 位引擎） | NaCl.cif | `.bands` | ✅ **ran32_rc0，n_kpoints = 4, n_bands = 60, fermi = 4.3845 eV**（32 位 castepexe） |
| 27 | castep_band_gap_amd32 | CASTEP 带隙（32 位引擎） | NaCl.cif | `.bands` | ✅ **ran32_rc0，gap = 5.6432 eV（VBM = −0.7271, CBM = 4.9162 eV）** |

> 重要坑（v1.7.0 真机定位）：**本机 32 位 CASTEP 2017 不支持 DOS**——`calculate_density_of_states` / `write_dos` / `spectral_task:DensityOfStates` 均被引擎拒或运行期 abort（该 32 位二进制编译于 2016-05，CASTEP 内核较老）。但 `spectral_task:BandStructure` 子任务可正常跑通并写出 `<seed>_DOS.bands`。故 26/27 改走能带结构：API 用 `CalculateDOS=>"Full"` 让 MS 生成 `<seed>_DOS` 子计算 `.cell/.param`，再对 base 与 `_DOS` 两个 seed 各跑一次 32 位 `castepexe`，最后解析 `.bands` 拿费米能级 / 价带顶 / 导带底 / 带隙。DMol3 的 DOS（案例 25）则正常。

