# MS 2026+ Python 分支校准清单（v1.9.0）

## 为什么必须校准

本 skill 的 MS 2017 / Perl 路径已在本机真机验证（35 案例语法全过、33 案例出数）；
但 **MS 2026 分支从未真机跑过**：

- `config.json` 的 `ms2026.*` 四个路径是合理推测，标 `[VERIFY]`；
- `templates/*.py` 的 API 名（约 300 处 `[VERIFY]`）是按 Perl 对象模型类推的骨架，
  其中 `Documents.Open` 在 MS 2017 上就不存在（2017 用 `Documents->Import`），
  2026 的 Python 写法必须以 GUI 的 **Copy Script (Python)** 导出为准；
- `launch.py` 的 `build_py_cmd()` 也标 `[VERIFY]`：2026 是否真能用内置 python 无头跑 `.py`、
  还是必须走 `RunMatScript xxx.py`，未经证实。

因此 **v1.9.0 起 `launch.py` 对 `.py` 分支默认阻断**；未完成校准前，
即使 `rc=0` 也不允许把它当作真机结论。

## 校准步骤

### 1) 探测真实安装（可在任意机器跑）

```bash
PY="C:/Users/Eric Ye/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd "C:/Users/Eric Ye/.workbuddy/skills/materials-studio-automation"
"$PY" bin/calibrate_ms2026.py --probe
```

工具会扫注册表（`SOFTWARE\BIOVIA\Materials Studio`）和常见目录（`D:\`、`C:\Program Files\BIOVIA` 等），
输出每个候选的 home / server / python.exe / MaterialsStudio 模块目录。

### 2) 回填配置

```bash
"$PY" bin/calibrate_ms2026.py --write-config --index 0
"$PY" bin/preflight.py
```

原 `config.json` 会备份到 `~/.materials-studio-automation/config.json.bak.<时间戳>`。
确认 preflight 的 MS 2026 四项不再显示 `[VERIFY]` 且路径真实存在。
若探测不到，手动在 `config.json` 或环境变量 `MS2026_HOME / MS2026_SERVER / MS2026_PYTHON / MS2026_PY_MODULE` 中填写。

### 3) 列出待校准的 API 位置

```bash
"$PY" bin/calibrate_ms2026.py --list-verify --per-file 10
```

输出每个 `.py` 模板里的 `[VERIFY]` 行号与代码。按以下顺序优先校准（覆盖面最广）：

1. `01_forcite_geoopt.py` — 文档打开/建、取模块、设参运行、读能、保存
2. `02_forcite_energy.py` — 结果 CSV 落盘
3. `10_batch_studytable.py` — Study Table 写入（Python 是函数式 `sh.Cell(i,0,doc)`，
   Perl 是赋值式 `$sh->Cell($i,0)=$doc`，不可照抄）
4. 其余量子/分析案例按课题需要

在每个目标对话框点 **Copy Script → Python**，把导出的对象名/方法名/参数键替换模板对应段，
并删掉该处 `[VERIFY]` 标记。

### 4) 真机验证（必须在装有 MS 2026 且许可有效的机器上）

```bash
"$PY" bin/launch.py --case 01_forcite_geoopt --workdir <out> -- Methane.xsd
"$PY" bin/launch.py --case 02_forcite_energy --workdir <out> -- Methane.xsd
```

v1.9.0 的 `launch.py` 会在跑完自动做结果判据（退出码 + `run.log` 致命错误 +
结果 CSV 数值/收敛标志），报告写到 `<out>/verify_report.json`。
**只有 `verdict=PASS` 且日志里的关键数值与 GUI 同算例一致，才算校准通过。**

若发现 2026 的 `python.exe` 无法直接跑 `.py`（例如缺 `MaterialsStudio` 模块或无头宿主未启动），
改走 `RunMatScript` 路径并在 `bin/launch.py:build_py_cmd()` 里更新命令组装，
然后重跑本步骤。

### 5) 留下校准证据

```bash
"$PY" bin/calibrate_ms2026.py --mark-calibrated \
  --evidence <out>/verify_report.json --case 01_forcite_geoopt \
  --notes "MS 2026.0 内置 Python，CopyScript 校准 01/02，结果 PASS"
```

标记写到 `~/.materials-studio-automation/ms2026_calibrated.json`，`launch.py` 检测到它之后
才允许跑 `.py` 分支。标记只表示「有人留下了证据」，不替代每次运行的结果判据。

## 回退路径

- 若 MS 2026 机器暂时不可用，但装有 MS 2017：继续用 Perl 案例（`--case 04b_...` 等 AMD32 变体），
  这些路径已真机验证，不依赖本清单。
- 调试未校准的 Python 分支可用 `--allow-uncalibrated`，但输出不得写成真机结论。
- 任何校准改动都应同步更新 `references/api_signatures.md` 的「MS 2026+ Python 对象模型」小节。

## 验收标准（全部满足才算 P0-2 完成）

| 项 | 标准 |
|---|---|
| 路径 | `preflight.py` 的 MS 2026 四项全 PASS，无 `[VERIFY]` |
| API | 至少 01/02 两个模板去掉 `[VERIFY]` 且来自 CopyScript 导出 |
| 真机 | 两个案例 `verify_report.json` 均 `verdict=PASS`，数值与 GUI 一致 |
| 门禁 | 校准标记存在；未标记时 `launch.py --case 01_...` 明确阻断 |
