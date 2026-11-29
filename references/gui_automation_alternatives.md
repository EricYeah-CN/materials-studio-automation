# P4-4 非 Perl/Python 的 GUI 自动化备选路径评估（v2.3.0）

**结论先行：本 skill 不实装任何 GUI 自动化备选路径。** 本文档只做评估，供一个明确场景启用：
**MS 2026 的 Python 路径按 `ms2026_calibration.md` 校准后仍然真机失败**时，再决定是否投入。
在此之前，2017 走 Perl + RunMatScript、2026 走内置 Python + MaterialsStudio 模块仍是唯一正式路径。

## 1. 为什么要先写评估、而不是先写代码

1. 本 skill 的黄金纪律是「先真机、不臆造 API」。GUI 自动化（按键模拟 / UI Automation）的
   可靠性低于脚本引擎：控件名随版本、语言包、DPI、窗口焦点变化，且无法在无头环境运行。
2. 现有路径已把「无头、可复现、可判据」做到 35/35 真机通过；替代路径必须有**明确失败前提**
   才值得引入，否则是拿稳定性换“看起来能覆盖更多版本”。
3. MS 的 GUI 与无头引擎用的是**不同的二进制**（见 `troubleshooting.md`：GUI 加载 32 位客户端、
   `RunMatScript` 默认调 64 位服务端；AMD 上正是这个差异导致 SIGILL）。因此“GUI 能点出来”
   不等于“无头能跑出来”，反过来“GUI 自动化”也不会解决引擎指令集问题，只会绕开它。

## 2. 备选路径对比

| 路径 | 原理 | 可无头 | 跨版本 | 主要风险 | 本 skill 现状 |
|---|---|---|---|---|---|
| **A. Perl / RunMatScript**（现行，2017） | 自带 Perl 交给 MS 自己的 MatServer 引擎 | ✅ | 2017 已验证 | 引擎编译选项（已由 32 位方案解决） | **主力，35/35 真机** |
| **B. Python / 内置解释器**（现行，2026+） | `from MaterialsStudio import *` | ✅ | 2026 待校准 | API 名未经 CopyScript 核实 | **待真机校准，未解锁** |
| **C. 外部 COM `Dispatch("MaterialsStudio.Application")`** | 从外部 Python 推前台 GUI | ❌ | 2017 已证伪 | 绑定前台 GUI、x64 Server 未注册、句柄泄露/死锁（SKILL.md §0 与 §5 已有结论） | **不采用** |
| **D. Windows UI Automation（UIA）/ pywinauto** | 通过辅助功能树找控件点按 | ❌ | 需逐版本适配 | 控件名/层级不稳定；不能后台并发；无法保证结果文件落盘语义 | **仅评估，不实装** |
| **E. 键鼠模拟（pyautogui / AutoHotkey）** | 坐标点击 + 键盘输入 | ❌ | 需逐分辨率适配 | DPI/多显示器/焦点敏感；无法断言计算是否真的完成 | **仅评估，不实装** |
| **F. 直接调用求解器二进制** | 越过 MS 直接跑 castepexe/dmol3/dftb.exe | ✅ | 与 MS 版本解耦 | 输入文件生成与后处理需自行实现；等价于已有 `dftb_offline.py` 的思路 | **DFTB 已有离线路径；其它模块未铺开** |

> F 值得单独说明：`bin/dftb_offline.py` 已经是“越过 GUI/网关、自建 `.hsd` 直调 32 位引擎”
> 的成功先例。若 2026 Python 路径确实失败，**优先扩展 F 这类离线直调**，
> 而不是回退到 D/E 的 GUI 点击——前者可无头、可判据、可复现，后者都不具备。

## 3. 启用前置条件（必须全部满足才考虑 D/E）

1. `python bin/calibrate_ms2026.py --probe` 已确认机器装的是 MS 2026；
2. 按 `references/ms2026_calibration.md` 完成 CopyScript 替换 `[VERIFY]`；
3. 真机至少跑 01/02 两个案例仍失败，并有 `verify_report.json` 的 FAIL 证据；
4. 排除引擎二进制问题（参考 `troubleshooting.md` 的 AMD SIGILL 章节）；
5. 明确接受「不可无头、不可并发、结果需人工复核」的代价，并记录在案例元数据里。

## 4. 如果不得不做的实施纪律

- 每个 GUI 步骤**必须**有可机读的落地断言（结果文件出现 + `verify_results.py` PASS），
  不能把“窗口显示完成”当成成功。
- 控件选择以**自动化 ID / 名称**为主，禁止硬编码屏幕坐标；分辨率与缩放必须参数化。
- 脚本必须写进 skill 包外的 workdir，包内仍然零 `.pl`、零产物（见 SKILL.md §4-#6）。
- 不得把 GUI 路径的结果标为“无头验证通过”；`run_manifest.json` 要记 `driver = gui-uia` 之类显式标记。
- 先在 1 个案例上做到 3 次连续可复现，再考虑第二个案例。

## 5. 本版状态

- **未实装**：没有新增 GUI 自动化代码，也没有把它接进 `launch.py` 的版本选路。
- **未验证**：D/E/F 在 MS 2026 上的行为均无本机证据（本机未装 2026）。
- **可复核**：上述 A–C 的结论来自本机真机与 SKILL.md/troubleshooting.md 已有记录；
  F 的 DFTB 先例来自 `dftb_offline.py` 的真机吻合数据。
