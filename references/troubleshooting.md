### 9.1 真机验证过的关键 API 事实（黄金纪律：先真机、不臆造）

- **版本感知**：本机 MS 2017 → Perl-only；渲染 `perl_lib` 字符串为 `<workdir>/<name>.pl`，`RunMatScript` 传**裸脚本基名**（非全路径），`cwd=workdir`。
- **加载文件**：MS 2017 `Documents` 集合**无 `Open`/`New`（仅 Import）**；加载已有结构用 `Documents->Import(...)`。
- **DSD Gateway 工程会话是持久的**：同一文件名跨 run 残留 → Import 报 "already contains this document"。**每个案例都先 `copy` 成带 PID 的唯一文件名再 Import**（如 `SiO2_5352.cif`）。
- **`SaveAs` 吃裸文件名**（相对工程根=cwd）；传全路径会路径叠加报错。
- **力场键是 `CurrentForcefield`**（经 `Settings`），不是 `Forcefield`。
- **量子模块用子模块 `Run` 选任务**，不是 `ChangeSettings(Task=>...)`：
  `Modules->CASTEP->GeometryOptimization->Run`、`->CASTEP->Energy->Run`、
  `Modules->DMol3->GeometryOptimization->Run`、`Modules->DFTB->GeometryOptimization->Run`。
  `Run` 返回 Results 对象（`TotalEnergy`/`Converged`/`Structure`/`BandGap`/`FermiLevel`）。
- **Forcite 能量**：单点能跑完读 `$doc->PotentialEnergy`（不是 `EnergyComponents`）。
- **Forcite 动力学设置键**：3D 周期体系用 **`Ensemble3D`**（非 `Ensemble`）；另有 `Temperature`/`TimeStep`/`NumberOfSteps`/`Thermostat`/`CurrentForcefield`。
- **扭转二面角**：`Torsion->Angle` 是**只读测量量**，赋值不驱动几何；本案例改为**真实绕 C2–C3 键轴旋转尾端片段坐标**（`Atom->X/Y/Z` 可写，Rodrigues 旋转），并自构建非共线正丁烷（自带 `Butane.xsd` 为退化共线几何，旋转无效）、预弛豫消除奇异点。
- **MS 2017 自带 Perl < 5.10**：**不支持 `//` 定义或运算符** → 全部用 `defined` 习惯写法；`eval { ... } or warn` 包裹脆弱调用。
- **`rc=0` 不是成功信号**：必须查 `.castep`/`.outmol`/`.csv` 实际内容；CASTEP/DMol3/DFTB 的 `Run` 在本机会抛错仍 `rc=0`。

**v1.6.0 新增（写这 10 个案例时踩到并已实测确认）：**

- **结果文件"延迟落盘"**：Forcite `MechanicalProperties` 的 `<base>.txt` 在 `Run()` 返回时**只有 1082 B 表头**，
  必须等 `Documents->CloseAll()` 之后才补全成 **3120 B** 的完整报告（Morphology 的 `.std`、Hamiltonian 研究表同理）。
  → 凡读这类产物，一律走**两阶段**：先 `Run` 完所有输入并记录 base 名，再 `Documents->CloseAll()`，最后统一解析。
  直接 `Run` 完就 parse 会得到全 `n/a`（案例 11 第一次就是这么挂的）。
- **设置键挂在「模块」上，不是挂在 task 对象上**：`ChangeSettings` 要调 `Modules->Forcite->ChangeSettings([...])`；
  传给 task 对象会被拒（`None of the tasks support the 'XXX' setting`）。
- **`$doc->MakeP1` 是 Document 的方法**，不是 `SymmetrySystem` 的方法。编辑对称等价原子（如分子筛 Si→Al 取代）前必须先降为 P1。
- **`$doc->Lattice3D` 对非周期文档会抛异常**（不是返回 undef），必须 `eval {}` 包住。
- **`$doc->Atoms` 在 Document 上未定义**：取原子要经 `$doc->UnitCell->Atoms`（案例里统一用 `ms_atoms_of()` 兜底）。
- **键（bond）只存在于带连接信息的结构**：`share/Structures/organics/*.msi` 有键，纯坐标 `.cif` 导入后常为 **0 键**。
  API 上 `$atom->Bonds` 可用（返回 Cfx::COM 集合），**`$atom->BondCount` 不可用**。每根键被两端各数一次 → 唯一键数 = 计数 / 2。
- **Reflex 的 `.xcd` 可能含 2 条 `<SERIES_2D>`**（模拟曲线 + 差值/背景），只取**第一条**；
  否则点数会翻倍、`two_theta_max` 被截断（实测 805 点/31.78° → 修正后 801 点/45°）。
- **几何优化会重建原子集合**：取代数要在优化**之前**取（实测优化后回查 Al 得 105，而实际只取代了 9 个）。
- **MS 2017 自带 Perl 5.8.9**：`<server>/bin/perl.exe` + `<server>/lib/perl`（`MaterialsScript.pm`）——
  因此**可以做真实 `perl -c`**（配一个桩 `MaterialsScript.pm` 即可，见 §9.4）。
- **MS 2017 自带 Perl 5.8.9 正则坑（v1.7.0 真机踩到）**：字符类里含 `/` 且用 `/.../` 定界符时，会误报 `Unmatched [ in regex`（把类内 `/` 当成未闭合字符类开头）。凡正则内含 `/`，统一改用 `m{...}` 大括号定界符（如 `m{([^/\\]*)\.([^.]+)$}`）。04b/06c 已据此修正。


### 9.2 量子引擎（CASTEP/DMol3/DFTB）在 AMD Zen 4 上的 SIGILL —— **已在 skill 内解决（v1.5.0；几何优化补齐于 v1.6.0）**

**现象（本机实测，2026-10-15）**：本机 CPU 是 **AMD Ryzen 9 7940H（Zen 4）**——有 AVX-512F/VL/BW/DQ，
但**缺 Intel AVX-512ER / AVX-512PF（Xeon-Phi / Knights Landing）扩展**。MS 2017 用 `RunMatScript` 无头驱动时，
量子引擎会 `forrtl: severe (168): Program Exception - illegal instruction`（SIGILL，崩溃栈落在 exe 内部）。

**根因（v1.5.0 真机定位，推翻了 v1.4.0 的"无软件解"结论）**：MS 2017 在同一台机器上装了**两套引擎二进制**：

| 模块 | 客户端（32 位，i686） | 服务端（64 位） | 事实 |
|---|---|---|---|
| CASTEP | `D:\Materials Studio 2017\Materials Studio 17.1\bin\castepexe.exe`（56.6 MB） | `…\Materials Studio 17.1 x64 Server\bin\castepexe.exe`（105.8 MB） | md5 不同，体积近 2× |
| DMol3 | `…\Materials Studio 17.1\bin\dmol3.exe`（26.6 MB） | `…\ x64 Server\bin\dmol3.exe`（39.6 MB） | 同上 |
| DFTB+ | `…\Materials Studio 17.1\bin\dftb.exe`（25.7 MB） | `…\ x64 Server\bin\dftb.exe`（44.6 MB） | 同上 |

**只有 64 位服务端那份的 SCF/FFT 内核是 `-xMIC-AVX512` 编译** → AMD 上 SIGILL。
**32 位客户端那份不含该指令流，在 AMD 上可以正常算完** —— 这正解释了"为什么 GUI 手动算得出结果"：
GUI 加载的是 32 位客户端引擎，而无头 `RunMatScript` 走的是 64 位服务端引擎。

**验证（直接 A/B，同一输入）**：
- 64 位 `castepexe.exe` → `rc=168`（SIGILL）；32 位 → `rc=0`，写出 `Final energy`；
- DFTB+ 同一份 `dftb_in.hsd`，32 位与 64 位引擎的 `Total energy` **逐位相同**（`-3.2292210678 H`）。
  即 **32 位引擎不是"降级近似"，物理结果与 64 位一致**。
- 32 位引擎需要 `PATH` 含客户端 `bin` + `C:\Program Files (x86)\Common Files\Accelrys\LicensePack`（`ls_license_vs2008.dll`）。

**统一解法（本 skill 已内置，不改只读网关 `.pl`、不需管理员权限、不需换硬件）**：
1. **CASTEP** → 案例 **`05b_castep_energy_amd32`**：API 生成 `.cell/.param`（64 位引擎会在主胞 SCF 崩，但输入已落盘）
   → `system("castepexe.exe <seed>")` 用 32 位引擎复算 → 解析 `Final energy`。
   真机结果：NaCl → **`-6912.609223070 eV`**，`ran32_rc0`。
2. **DMol3** → 案例 **`06b_dmol3_energy_amd32`**：API 生成 `.input/.car/.mdf` → 32 位 `dmol3.exe` 复算 → 解析 `.outmol`。
   真机结果：苯（Fine）→ **`Ef=-232.227695 Ha`，`scf_converged=1`**（连 64 位上会崩的 Fine/苯都能算）。
3. **DFTB+** → 两条路：
   - 案例 **`07b_dftb_energy_amd32`**：API 生成 `<seed>.hsd` → 把 `SlaterKosterFiles` 的绝对路径重定向到
     **永久解包的 SKF 目录** → 写 `dftb_in.hsd` → 32 位 `dftb.exe` 复算 → 解析 `detailed.out`。
   - **`bin/dftb_offline.py`（完全离线，推荐）**：DFTB 的网关 job-start 在**除最简体系外的结构上会莫名失败**
     （`No such interface supported`，所以拿不到 `.hsd`）。该脚本**根本不经过网关**：自己解析
     `.xsd/.cif/.car` 几何 + 读参数库的 `skf.aux`（`MaxAngularMomentum` / `ThirdOrderParameters`，含各元素
     Hubbard 导数）→ 自建 `dftb_in.hsd` → 32 位引擎。支持 `energy` 与 `geoopt`（FIRE 优化器，与 MS 官方
     `DFTB.pl` 同构的外层循环）。
     真机结果：甲烷单点能 **`-2027.541920 kcal/mol`** 对 MS 网关值 `-2027.541907`（差 1.3e-5，纯换算常数舍入）；
     甲烷几何优化 **`-2027.58496 kcal/mol`** 对 MS 网关 GeoOpt 值 `-2027.584912`；苯 `-7851.536517 kcal/mol`；
     10 Å P1 苯盒 `-7851.508434`（与气相差 0.028 kcal/mol，交叉验证周期路径）。

**v1.6.0 补齐：量子「几何优化」任务在 32 位引擎上的两个专用坑**（单点能不需要、几何优化必须）：

1. **CASTEP `GeometryOptimization` 必须显式给 `OptimizeCell => "Yes"`。**
   不给会**在引擎启动前**就被前置检查拦掉：
   `The selected task cannot be performed because all atom positions are constrained.` ——
   此时 `.cell` 根本不会生成（实测 NaCl.cif：无此键 → **0 字节**；加上后 → **58 872 B** 完整输入）。
   注意这与单点能相反：`05b_castep_energy_amd32` 用的是 `OptimizeCell => "No"`，**两者语义不同，别互相照抄**。
   试过但**无效**的替代：`MakeP1` 后再跑（仍报全约束）、`FixCenterOfMass`、`UseDelocalizedCoords`（后者直接
   `None of the tasks support the 'UseDelocalizedCoords' setting`）。
2. **CASTEP 几何优化还要给 `CellOptimizationScheme => "Fixed Basis Size"`，否则不收敛。**
   默认是 `"Fixed Basis Quality"`：Coarse 基组下逐离子步的基组叠加误差会把胞越压越小，NaCl 上陷入
   **3 步极限环** `−6907.642 / −6906.724 / −6906.446` 无限循环，跑满 `geom_max_iter`（默认 100）也不收敛
   （实测跑到 **40 步**仍在同一循环里）。改成 `"Fixed Basis Size"` 后**17 步收敛**，
   打印 `BFGS: Geometry optimization completed successfully.`，案例 CSV 实测
   `NaCl.cif,ran32_rc0,-6908.577087856,17,1`（能量序列 `−6908.5753 → −6908.5741 → −6908.5735`）。
   该设置项的可用枚举取自 `<server>/share/Components/State/SMCastep.GeomOptState.xml`。
   另可用 `MaxIterations => N` 给运行时封顶（它直接映射 `.param` 里的 `geom_max_iter`）。
3. **DMol3 `GeometryOptimization` 成功跑完会回收 `.input/.car`，只留 `.outmol`。**
   所以判定「输入是否生成」不能只看 `.input` 是否存在——实测 `Methane.xsd` 上模块自带引擎一次跑完
   （小分子不触发 AVX-512 内核），目录里 **没有 `.input/.car`**，产物只有 `.outmol/.arc/.xsd/.xtd/.sdf`。
   正确做法是**双通路**：有 `.input/.car` → 走 32 位 `dmol3.exe`；否则若已有 `.outmol` → 直接解析
   （案例 06c 的 `status` 会写 `module_engine_ok`）。**DMol3 不要加 `OptimizeCell`**（那是周期体系 CASTEP 用的）。
4. **DMol3 的几何收敛原文是小写、且无 `Message:` 前缀**：
   `  Geometry optimization completed successfully in    4 steps.` ——
   按 06b 里 `Message: Geometry optimization completed` 那样写**永远匹配不上**。末次能量取最后一行 `Ef`。

**v1.7.0 新增（CASTEP DOS / 能带结构在 32 位引擎上）**：
- **32 位 CASTEP 2017 不支持 DOS**：`calculate_density_of_states` / `write_dos` / `spectral_task:DensityOfStates` 全被引擎拒或运行期 abort（二进制编译于 2016-05，CASTEP 内核较老）。唯一可用的电子结构子任务是 **`spectral_task:BandStructure`**（ElectronicSpectroscopy），跑完写 `<seed>_DOS.bands`。
- **`CalculateDOS=>"Full"` 会另写一份 `<seed>_DOS` 子计算文件**：MS 不是把 DOS 直接塞进主 `.param`，而是额外生成 `<seed>_DOS.cell` / `<seed>_DOS.param`（任务 `ElectronicSpectroscopy` / `spectral_task:BandStructure`）。故必须先对 base seed 跑 32 位引擎出 `.check`，**再对 `_DOS` seed 跑一次** 32 位引擎才出 `.bands`——只跑 base 不会得到 DOS/能带数据（案例 26/27 已固化此双 seed 流程）。
- **解析走 `.bands` 而非 DOS 文件**：从 `<seed>_DOS.bands` 读 `Number of k-points` / `Number of eigenvalues` / `Fermi energy (in atomic units)`，把每条特征值（Hartree）× 27.211386 转 eV，按费米能级划分占据/未占据，得 VBM / CBM / 带隙。NaCl/Coarse 实测 fermi = 4.3845 eV、gap = 5.6432 eV（PBE 对 NaCl 的低估带隙，量级合理）。

**已证实无效的缓解（别再踩）**：`MKL_DEBUG_CPU_TYPE=5/7`、`OMP_NUM_THREADS=1`、`-np 4`、降 `Quality`/换
`Functional`、纯延迟绑定——**全都无效**，因为 SIGILL 来自编译器发射的 `-xMIC-AVX512` 指令流本身，
不是 MKL 分派、不是并行度、不是计算规模。

> ⚠️ **对 v1.4.0 的纠正**：案例 04/05 从 64 位引擎 `.castep` 里读到的 `-2040.902 eV` 是 **O 的"原子参考能"
> （atomic `ae energy`）**，不是主胞总能——主胞 SCF 在 SIGILL 前从未完成。用 **32 位引擎** 后拿到的是真正的
> `Final energy`（主胞总能）。


## 11. 量子引擎在 AMD Zen 4 上的可用解（v1.5.0 专题，几何优化补齐于 v1.6.0；推翻 v1.4.0 的"无解"结论）

**一句话**：MS 2017 装了**两套引擎**——GUI 用的 **32 位客户端**（无 AVX-512ER 指令流）和
`RunMatScript` 无头路径默认调用的 **64 位服务端**（`-xMIC-AVX512`，AMD 上 SIGILL）。
**改用 32 位客户端引擎即可在本机无头跑通 CASTEP / DMol3 / DFTB+，结果与 64 位逐位一致。**

### 11.1 判据：怎么确认自己踩的是这个坑
- 现象：`forrtl: severe (168): Program Exception - illegal instruction`，栈在 `castepexe.exe` / `dmol3.exe` / `dftb.exe` 内部；
- 反证：**同一台机器上手动开 GUI 算同一个体系却能出结果** → 说明不是许可、不是调用方式、不是结构问题，**是引擎二进制不同**；
- 一句话判据：比较两套 exe 的体积/md5（如 `castepexe.exe` 56.6 MB vs 105.8 MB）——**体积小的那份是 32 位、能在 AMD 上跑**。

### 11.2 三个模块的落地用法（本 skill 已内置）
```bash
# 0) 首次引导：把 DFTB 参数库从 MS 安装目录的 .skflib 解包出来（只需一次，
#    默认落到 skill 包外的 ~/ms_automation_outputs/skfdb/，不污染 skill 目录）
python bin/dftb_offline.py --lib 3ob --ensure-lib

# 1) CASTEP（AMD 可用解）—— API 落盘 .cell/.param → 32 位 castepexe.exe 复算
python bin/launch.py --case 05b_castep_energy_amd32 -- NaCl.cif

# 2) DMol3（AMD 可用解）—— API 落盘 .input/.car/.mdf → 32 位 dmol3.exe 复算
python bin/launch.py --case 06b_dmol3_energy_amd32 -- Benzene.xsd

# 3a) DFTB+（网关能出 .hsd 时）—— 重定向 SKF 路径 → 32 位 dftb.exe
python bin/launch.py --case 07b_dftb_energy_amd32 -- Methane.xsd

# 3b) DFTB+（推荐，完全离线、不依赖网关 job-start）
python bin/dftb_offline.py --struct Benzene.xsd --lib 3ob --task energy
python bin/dftb_offline.py --struct Benzene.xsd --lib 3ob --task geoopt --fmax 1e-3

# 4) 【v1.6.0】几何优化（geoopt 比单点能多两个前置条件，见 §9.2 第 1–3 条）
python bin/launch.py --case 04b_castep_geoopt_amd32 -- NaCl.cif      # 17 步收敛（≈5 min）
python bin/launch.py --case 06c_dmol3_geoopt_amd32  -- Methane.xsd   # 4 步收敛
python bin/launch.py --case 07c_dftb_geoopt_amd32   -- Methane.xsd   # 离线 FIRE，9 步收敛
```
- 32 位引擎路径默认 `D:/Materials Studio 2017/Materials Studio 17.1/bin`，可用环境变量 `MS_CLIENT_BIN` 覆盖；
- DFTB 的 SKF 目录默认 `~/ms_automation_outputs/skfdb/<lib>`（skill 包外），可用 `MS_DFTB_SKFDIR` / `--skfroot` 覆盖；
- 多套 MS 安装（客户端/服务端）时，**只要改 `MS_CLIENT_BIN` 就换到另一套引擎**，其余不变。

### 11.3 DFTB+ 为什么干脆离线自建 hsd
实测发现：**DFTB 的网关 job-start 在除最简体系外的结构上会失败**——`Methane.xsd` 能生成 `.hsd`，
而 `Butane.xsd` / `Benzene.xsd` / `NaCl.cif` 全部报 `Failed to continue job start` +
`MatServer terminated with unknown error status. No such interface supported`（E_NOINTERFACE，
发生在引擎启动之前，与 SIGILL 是两回事）。因此 `bin/dftb_offline.py` 直接绕开网关：
- 自己解析 `.xsd`（`<Atom3d>`，注意 MS 在坐标恰为原点时会**省略 `XYZ` 属性**）/ `.cif` / `.car`；
- 从参数库 `skf.aux` 读 `MaxAngularMomentum` 与 `ThirdOrderParameters`（3ob 是**三阶**参数集，
  必须带 `ThirdOrderFull = Yes` + `DampXH` + 各元素 `HubbardDerivs`，否则能量偏 ~1.2 kcal/mol）；
- 周期体系（GenFormat `S`）**必须给 `KPointsAndWeights`**，否则引擎报 `Missing child: KPointsAndWeights`；
- 几何优化用**外层循环 + FIRE**（仅需梯度）：MS 内置的 DFTB+ r4729 只认
  `Driver = {}` / `SteepestDescent` / `ConjugateGradient`，**不支持 `GeometryOptimization`**；
  且 `detailed.out` 的 `Total Forces` 段可直接拿力。

### 11.4 仍然成立的"换硬件/升级"选项
32 位引擎是本机**零成本**的解法，但有天然上限：单进程内存受 32 位地址空间限制、大体系会吃力。
若要做**大体系 / 高并行 / 需 MPI** 的量子计算，仍建议：
1. 换 Intel 主机（带 AVX-512ER 的 Skylake-SP / Xeon 可扩展），或
2. 升级到 MS 2024+（新编译器/新指令集目标），或
3. 把大任务交给带 x64 引擎的 Linux/集群 MS 服务端。

