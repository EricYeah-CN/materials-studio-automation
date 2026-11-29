# 已核实 API 速查（取自 MS 2017 自带示例，版本匹配）

> 以下片段均来自 `share/Examples/Scripting/*.pl`，可直接抄。键名/枚举以本地
> `share/doc/content/scripting/scriptingapi/*.htm` 为准。

## 文档 Documents
- 新建：`my $doc = Documents->New("Methane.xsd");`
- 取已有（flat 模式读 cwd）：`my $doc = $Documents{"MORCH3Cl.xsd"};`
- 遍历项目：`foreach my $key (keys %Documents) { my $d=$Documents{$key}; if($d->Type eq "3DAtomistic"){...} }`
- 保存：`$doc->Save;` / `Documents->SaveAllAtEnd = "Yes";`
- 关闭：`$doc->Close;` / `$doc->Delete;`
- 类型判断：`$doc->Type eq "3DAtomistic"`

## 建结构
- 原子：`my $a = $doc->CreateAtom("C", Point(X=>1,Y=>1,Z=>1));`
- 成键：`$doc->CreateBond($a1, $a2, "Single");`  ("Single"/"Double"/"Triple"/"Aromatic")
- 平移：`$chloroMethane->Translate(Point(X=>0,Y=>0,Z=>-1));`
- 晶胞原子：`$doc->UnitCell->Atoms`。⚠️ 示例里的「非周期：`$doc->Atoms`」**实测不可用**
  （Document 上 `Atoms` 未定义）→ 统一走 `UnitCell->Atoms`，见文末「已核实 API 事实补充」。
- 距离/角度：`$doc->UnitCell->Distances` / `->Angles`；`$dist->Count` / `->Item($i)->Distance`

## 模块 Modules（设参 + Run）
- Forcite 优化（默认参）：`Modules->Forcite->GeometryOptimization->Run($doc);`
- Forcite 能量：`Modules->Forcite->Energy->Run($doc);`
- 带参数（来自 DFTBEval.pl）：
  ```perl
  my $s = Settings(
      Quality => "Fine", TheoryLevel => "GGA",
      NonLocalFunctional => "PBE", BasisFile => "4.4",
      UseSmearing => "Yes", OptimizeCell => "Yes");
  my $res = Modules->DMol3->GeometryOptimization->Run($doc, $s);
  my $res = Modules->DFTB->GeometryOptimization->Run($doc, $s);
  ```
- 量子模块名（按示例）：`Modules->DFTB` / `Modules->DMol3` / `Modules->CASTEP`（CASTEP 见 API 文档）
- 结果读取：`$res->TotalEnergy`、`$res->DFTBReport->Delete`、`$res->Report->Delete`
- 文档级能量：`$doc->PotentialEnergy` / `$doc->ValenceDiagonalEnergy`

## 结果表 Study Table
- 新建：`my $st = Documents->New("Out.std"); my $sh = $st->Sheets->Item(0);`
- 表头：`$sh->ColumnHeading(0) = "Structure";`
- 写格：`$sh->Cell($row, 0) = $doc; $sh->Cell($row, 1) = $doc->PotentialEnergy;`
- 保存：`$st->Save;`

## 异常捕获范式（来自 DFTBEval.pl）
```perl
eval {
    my $data = Modules->DFTB->GeometryOptimization->Run($doc, $settings);
    $data->DFTBReport->Delete;
    1;
} or do {
    $output->Append("Calculation failed! $@\n");
};
```

## 命令行参数
- `use Getopt::Long;` 解析脚本自有参数；RunMatScript 用 `--` 后的参数喂给脚本 ARGV。

---

## 已核实 API 事实补充（v1.6.0 真机验证）

### 原子 / 键
- **`$doc->Atoms` 在 Document 上未定义**（上一条「非周期：`$doc->Atoms`」是本仓早期照抄示例的写法，
  实测不可用）→ **统一走 `$doc->UnitCell->Atoms`**（本 skill 用 `ms_atoms_of($doc)` 兜底）。
- 元素符号：`$atom->ElementSymbol`（可读可写，改它即改元素，用于 Si→Al 取代）。
- **键**：`$atom->Bonds` 可用（返回 Cfx::COM 集合，`for my $bd (@$bonds)`）；**`$atom->BondCount` 不可用**。
  `$bd->Length` 给键长（Å）。**每根键被两端各数一次 → 唯一键数 = 计数 / 2。**
- **键只存在于带连接信息的结构**：`share/Structures/organics/*.msi`、`*.xsd` 有键；
  纯坐标 `.cif` 导入后常为 **0 键**（此时报 `ok_no_bonds`，不是错误）。

### 对称性 / 晶胞
- **`$doc->MakeP1;` 是 Document 的方法**（不是 `SymmetrySystem` 的方法）。
  编辑对称等价原子（如分子筛 Si→Al 取代）前必须先降为 P1，否则改动会被对称性回写。
- 周期判定 / 晶胞向量：`$doc->SymmetrySystem->SymmetryDefinition` → `VectorA/B/C`；夹角用向量点积算。
- **`$doc->Lattice3D` 对非周期文档会抛异常**（不是返回 undef）→ 必须 `eval { ... }` 包住。

### 模块 / 设置
- **`ChangeSettings` 挂在「模块」上**：`Modules->Forcite->ChangeSettings([...])`；
  传给 task 对象会报 `None of the tasks support the 'XXX' setting`。
- Forcite 几何优化：`Settings(Quality=>..., CurrentForcefield=>..., MaxIterations=>N)`。
  力场键是 **`CurrentForcefield`**。
- 动力学 3D 周期体系用 **`Ensemble3D`**（不是 `Ensemble`）；**`Dynamics` 任务不接受 `Ensemble`**。
- **CASTEP `GeometryOptimization` 必须给** `OptimizeCell => "Yes"` **和**
  `CellOptimizationScheme => "Fixed Basis Size"`（详见 SKILL.md §9.2）。
  单点能则用 `OptimizeCell => "No"`。
- 可选设置键以本地 XML 为准：`<server>/share/Components/State/SM<模块>.<状态>State.xml`
  （如 `SMCastep.GeomOptState.xml` 列出 `OptimizeCell`/`CellOptimizationScheme`/`MaxIterations`/`OptimizationAlgorithm` 等）。

### 结果文件（都可能是「延迟落盘」）
- **Forcite `MechanicalProperties` → `<base>.txt`**：`Run()` 返回时只有 **1082 B** 表头，
  必须 `Documents->CloseAll()` 后才补成 **3120 B** 完整报告 → 走「算完一批 → CloseAll → 统一解析」两阶段。
- Morphology `BFDH` → `<base>.std`（study table：hkl / Multiplicity / dhkl / Distance / facet Area / Area%）。
- Reflex `PowderDiffraction` → `<base>.xcd`（`POINT_2D XY="2θ,I"`）。
  **可能含 2 条 `<SERIES_2D>`**（模拟曲线 + 差值/背景）→ 只取**第一条**。
- DMol3 → `<base>.outmol`（末次 `Ef`；收敛原文小写
  `Geometry optimization completed successfully in N steps`，**无 `Message:` 前缀**）。
  **成功跑完会回收 `.input/.car`**。
- CASTEP → `<base>.castep`（`Final energy, E = ...`；`BFGS: Geometry optimization completed successfully.`）
  + `<base>.cell` / `<base>.param`（输入；`MaxIterations` 映射 `geom_max_iter`）。

### 其他
- **MS 2017 自带 Perl 5.8.9**：`<server>/bin/perl.exe`，库在 `<server>/lib/perl` → 可做真实 `perl -c`
  （配桩 `MaterialsScript.pm`，见 `bin/pl_syntax.py`）。
- Perl 5.8 语法限制：不支持 `//`、`say`、`s///r`、`state`。
- 几何优化会**重建原子集合** → 取代/计数要在优化**之前**取。

# MS 2026+ Python 对象模型（骨架，待 CopyScript 补全）

> MS 2026 起 MaterialsScript 原生支持 Python：`from MaterialsStudio import *`，
> 与 Perl 共享同一套 Documents / Modules / Study Table 对象模型与四步范式。
> 以下为**结构骨架**，对象名/方法名一律以 GUI 的 CopyScript（Python）导出与本地帮助为准，
> 公开渠道无完整签名。

```python
from MaterialsStudio import *          # [VERIFY] 模块名

doc   = Documents.New("Methane.xsd")   # 取/建文档（对应 Perl Documents->New）
mod   = Modules.Forcite                 # 取模块（对应 Perl Modules->Forcite）
mod.GeometryOptimization.Run(doc, Settings(Quality="Fine"))  # 设参+运行
energy = doc.PotentialEnergy           # 读结果

# Study Table（Python 写入为函数式，注意与 Perl 的赋值式不同）：
st = Documents.New("BatchOut.std")
sh = st.Sheets.Item(0)
sh.ColumnHeading(0, "Structure")        # [VERIFY] 写法以 CopyScript 为准
sh.Cell(i, 0, doc)                     # [VERIFY]
```

> 关键差异：Perl 用 `$sh->ColumnHeading(0) = "x"`（赋值式），Python 用 `sh.ColumnHeading(0, "x")`
> （函数式）。其余四步结构完全一致。切到 2026+ 时，优先用 CopyScript 导出 Python 版本，
> 不要手写 API 名。

