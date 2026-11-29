#!python
# bin/launch.py — Materials Studio 无头脚本启动器（v2.3.0，版本感知 + AMD 32 位引擎 + 结果判据 + 安全调用 + 统一结果契约）
#
# 核心改动：不再按脚本后缀硬选一种路径，而是先「识别 MS 版本」再决定 Perl-only / Python-only：
#   - 仅装 MS 2017            → Perl-only：x64 Server 的 RunMatScript.bat（MatServer COM）
#   - 装了 MS 2026+（或两者都有）→ Python-only：内置 Python 解释器 + MaterialsStudio 模块目录
#                                （2026 仍保留 .pl/RunMatScript 能力，故 .pl 也兼容）
#
# 选文件：
#   --script PATH   直接给脚本（2017 必须 .pl；2026 可 .pl 或 .py）
#   --case  NAME    给案例名，自动按识别出的语言挑 templates/NAME.pl 或 NAME.py
#
# 用法：
#   # 版本自动识别（本机只有 2017 → 走 Perl）
#   python bin/launch.py --case hello --runmode flat --np 4 --workdir outputs/ms_run1 -- 1.xsd
#   # 显式指定版本（即便两个都装了，也强制用 2017 的 Perl 路径）
#   python bin/launch.py --ms 2017 --case 01_forcite_geoopt --workdir outputs/r1 -- 1.xsd
#   # 显式用 Python 路径
#   python bin/launch.py --ms 2026 --case 01_forcite_geoopt --workdir outputs/r1 -- 1.xsd
#
# 注意：真正跑计算需有效 License Pack（本机已确认 Accelrys LicensePack + 运行中的 lmgrd/msi）。
#       本脚本只负责把环境与命令组装对，不校验许可；失败会体现在退出码/输出。

import argparse
import ctypes
import datetime
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import calibration_status, get_config
from verify_results import SPEC, print_report, verify_case

cfg = get_config()


# ---------------------------------------------------------------------------
# [v1.4.0] CPU / 指令集预检：MS 2017 的量子模块（CASTEP/DMol3/DFTB）是 Intel
# `-xMIC-AVX512`（Xeon-Phi / AVX-512ER/PF）编译；AMD Zen 系（Ryzen 9 7940H 等）
# 缺少 AVX-512ER/PF → 运行期 SIGILL（forrtl severe 168, illegal instruction）。
# 这里只做"提前告警"，不阻断运行（Intel 主机上这些模块完全正常）。
# ---------------------------------------------------------------------------
def cpu_vendor():
    """返回 CPU 厂商（AuthenticAMD / GenuineIntel / unknown）。

    探测顺序（在 bash/Git-Bash 子进程里 wmic 常因不在 PATH 而失败，故优先用纯
    Python 的 winreg 读注册表，无需任何子进程；再退 PowerShell、wmic）：
      1. winreg: HKLM\\HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0\\VendorIdentifier
      2. powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Processor ...).Manufacturer"
      3. wmic cpu get Manufacturer /value
    """
    # 1) 纯 Python 读注册表（最稳，无子进程依赖）
    try:
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            val, _ = winreg.QueryValueEx(key, "VendorIdentifier")
            if val:
                return str(val).strip()
    except Exception:
        pass

    # 2) PowerShell（直接调 powershell.exe，不要走 bash 内的 `powershell` 内建以避免策略拦截）
    try:
        out = subprocess.check_output(
            "powershell.exe -NoProfile -NonInteractive -Command "
            "\"(Get-CimInstance Win32_Processor | Select-Object -First 1).Manufacturer\"",
            shell=True, text=True, stderr=subprocess.DEVNULL, timeout=20)
        for line in out.splitlines():
            line = line.strip()
            if line:
                return line
    except Exception:
        pass

    # 3) wmic 兜底
    try:
        out = subprocess.check_output(
            "wmic cpu get Manufacturer /value", shell=True,
            text=True, stderr=subprocess.DEVNULL, timeout=15)
        for line in out.splitlines():
            line = line.strip()
            if line.lower().startswith("manufacturer="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return "unknown"


QUANTUM_HINTS = ("castep", "dmol", "dftb")


def looks_quantum(case):
    c = (case or "").lower()
    return any(h in c for h in QUANTUM_HINTS)


def is_dirty(wd):
    """判断 workdir 是否已残留 MatServer 会话状态（复用会导致 RunMatScript rc=2 启动失败）。"""
    if not os.path.isdir(wd):
        return False
    markers = ("MatStudioLog.htm", "Materials Studio Workspace")
    try:
        for name in os.listdir(wd):
            if name in markers or name.endswith(".xms"):
                return True
    except OSError:
        return False
    return False


def fresh_subdir(wd, rest):
    """为复用的工作目录生成全新子目录，并把存在的输入参数文件拷进去，避免 rc=2。"""
    base = wd.rstrip(os.sep)
    new = f"{base}_run{os.getpid()}_{int(time.time() * 1000)}"
    os.makedirs(new, exist_ok=True)
    for a in rest or []:
        if os.path.isfile(a):
            shutil.copy(a, new)
        else:
            cand = os.path.join(wd, a)
            if os.path.isfile(cand):
                shutil.copy(cand, new)
    return new



def build_env(license_dir, extra_path=None, extra_pythonpath=None):
    env = os.environ.copy()
    if extra_path:
        env["PATH"] = extra_path + os.pathsep + env.get("PATH", "")
    if extra_pythonpath:
        env["PYTHONPATH"] = extra_pythonpath + os.pathsep + env.get("PYTHONPATH", "")
    # 注意：本机许可由运行中的 lmgrd/msi 守护进程（Windows 服务）自动提供，MSI_LIC_PACK_DIR 留空即可。
    # 仅在用户显式 --license-dir 时才强制设置，并补结尾分隔符，避免拼成 "LicensePackshare" 之类的坏路径。
    if license_dir:
        env["MSI_LIC_PACK_DIR"] = license_dir.rstrip("/\\") + os.sep
    return env


# ---------------------------------------------------------------------------
# [v1.10.0 / P1-5] 命令组装：把「拼字符串」改为「参数列表 + 受控 quote」。
#
# 实测结论（Windows + Python 3.13，见交付说明探测记录）：
#   1) python.exe 用 argv list + shell=False → 含空格/&/|/分号的参数【原样】传入，最安全；
#   2) .bat 不能用 argv list 直接执行（rc=255）；走 cmd.exe /c 时 Python 的 list2cmdline
#      会再次转义引号成字面 \" ，且 RunMatScript.bat 内部 `call ... %otherargs%` 会二次展开，
#      因此 .bat 分支只能保留 shell=True，但必须对 rest 【逐项 quote】防劈参。
# 因此两条分支返回统一结构 (argv_or_str, display, shell_flag)。
# ---------------------------------------------------------------------------
def quote_win_arg(s):
    """[v1.10.0] 对单个 Windows 命令行参数做引号保护（shell=True 场景用）。

    含空格/制表符或 cmd 元字符 (&|<>()^;!%") 时用双引号包裹，内部双引号翻倍转义
    （cmd 的转义规则，非 POSIX 的反斜杠）。纯字母数字参数原样返回。
    """
    s = str(s)
    if s == "":
        return '""'
    if any(c in s for c in ' \t&|<>()^;!"%'):
        return '"' + s.replace('"', '""') + '"'
    return s


def want_list_display(argv):
    """argv list → 人类可读且大致可复制的命令字符串（仅显示用，不用于执行）。"""
    return subprocess.list2cmdline(argv)


# [VERIFY] MS 2026+ 的 Python 无头调用默认按「内置 python + PYTHONPATH 指向模块目录」直接运行；
# 若你机器上是 `RunMatScript xxx.py` 或其他方式，请在此调整。
def build_py_cmd(python_exe, module_path, script_abs, rest):
    """[v1.10.0] Python 分支：返回 argv list，shell=False（参数零劈参、零注入）。

    module_path 通过 PYTHONPATH 环境变量注入（见 build_env），不进命令行。
    """
    argv = [python_exe, script_abs] + [str(a) for a in (rest or [])]
    return argv, want_list_display(argv), False


def short_path(p):
    """转成 Windows 8.3 短路径（去除空格），避免 RunMatScript.bat 内 %otherargs% 未加引号时
    把含空格的路径（如 C:\\Users\\Eric Ye\\...）劈成多段导致「语法不正确」。"""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(p, buf, 1024):
            return buf.value or p
    except Exception:
        pass
    return p


def build_pl_cmd(runmatscript, runmode, np_, script_base, rest):
    """[v1.10.0] Perl 分支：返回 (命令字符串, 显示串, shell=True)。

    RunMatScript.bat 内部 `set otherargs=%otherargs% %1` + `call ... %otherargs%` 会
    二次展开参数，因此 cmd 元字符 (&|<>) 无法在 bat 层完全免疫；这里对 rest 逐项 quote，
    至少消除【空格劈参】与绝大多数注入，并对危险元字符给出提示（见 main）。
    script_base 保持 8.3 短路径（无空格），与历史真机行为一致。
    """
    rest_q = [quote_win_arg(a) for a in (rest or [])]
    # rest 为空时不加末尾 "--"，否则 RunMatScript/MatServer 会把空 "--" 当成异常参数（进度 -1 失败）。
    tail = (" -- " + " ".join(rest_q)) if rest_q else ""
    cmd = f'"{runmatscript}" -{runmode} -np {np_} {script_base}{tail}'
    return cmd, cmd, True


def run_and_log(cmd, cwd, env, log_path, timeout=None):
    """[v1.10.0] 执行引擎命令，实时回显 + 落日志。

    - cmd 为 list → shell=False（参数安全路径，Python 分支）；
    - cmd 为 str  → shell=True（.bat 兼容路径，Perl 分支）。
    - timeout（秒，v1.10.0 新增）：超时后 kill 进程树，日志留痕，返回 rc=124。
      实测挂死的 CASTEP 作业可被终止，且不会无限占用许可。
    """
    use_shell = isinstance(cmd, str)
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, shell=use_shell,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", bufsize=1)
        if timeout and timeout > 0:
            # [v1.10.0] readline() 在子进程无输出时会阻塞；超时判断不能依赖它。
            # 用后台线程收净 stdout，主线程只做 wait(timeout)，超时即 kill 后直接返回，
            # 不再 readline（否则管道关闭前会一直阻塞，失去"及时终止"的意义）。
            chunks = []

            def _drain():
                for line in proc.stdout:
                    chunks.append(line)

            import threading
            reader = threading.Thread(target=_drain, daemon=True)
            reader.start()
            try:
                proc.wait(timeout=timeout)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                lf.write(f"\n[launch][TIMEOUT] 超过 {timeout}s 未结束，强制终止进程。\n")
                lf.flush()
                sys.stdout.write(f"\n[launch][TIMEOUT] 超过 {timeout}s，已强制终止。\n")
                sys.stdout.flush()
                reader.join(timeout=1)
                for line in chunks:
                    sys.stdout.write(line)
                    lf.write(line)
                sys.stdout.flush()
                lf.flush()
                return 124
            reader.join(timeout=2)
            for line in chunks:
                sys.stdout.write(line)
                sys.stdout.flush()
                lf.write(line)
                lf.flush()
            return rc
        else:
            for line in proc.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                lf.write(line)
                lf.flush()
        proc.wait()
        return proc.returncode


def choose_script(profile, case_or_script, templates_dir, workdir):
    """根据 profile 的版本/语言，把 --case 或 --script 解析成最终要跑的脚本绝对路径。
    返回 (script_abs, ext)。

    MS 2017（Perl-only）特殊处理：skill 包内不存放 .pl（hub 拒绝上传），
    源码以字符串形式存在 templates/perl_lib.py 的 PERL_CASES 里；本函数把对应源码
    渲染成 <workdir>/<name>.pl（包外临时文件）再返回，由 RunMatScript 执行。
    """
    if case_or_script is None:
        return None, None

    if os.path.isfile(case_or_script):
        return os.path.abspath(case_or_script), os.path.splitext(case_or_script)[1].lower()
    # 没后缀也没目录分隔 → 当作 case 名
    name = case_or_script

    lang = profile["language"]
    if lang == "perl":
        # 1) 优先用包内 .pl（理论上不存在，因 hub 限制）；2) 否则从 perl_lib 渲染
        cand = os.path.join(templates_dir, name + ".pl")
        if os.path.isfile(cand):
            return cand, ".pl"
        try:
            sys.path.insert(0, templates_dir)
            import perl_lib
            src = perl_lib.PERL_CASES.get(name)
        except Exception as e:
            sys.exit(f"[FATAL] 导入 perl_lib 失败: {e}")
        if not src:
            sys.exit(f"[FATAL] MS 2017 为 Perl-only，但 perl_lib.PERL_CASES 没有 '{name}'。"
                     f" 可用: {sorted(perl_lib.PERL_CASES.keys())}")
        rendered = os.path.join(workdir, name + ".pl")
        with open(rendered, "w", encoding="utf-8") as fh:
            fh.write(src)
        print(f"[launch] 已从 perl_lib 渲染 Perl 脚本 -> {rendered}")
        return rendered, ".pl"
    elif lang == "python":
        # 2026 优先 .py，退而求其次 .pl（2026 仍支持；.pl 也走 perl_lib 渲染）
        for ext in (".py", ".pl"):
            cand = os.path.join(templates_dir, name + ext)
            if os.path.isfile(cand):
                return cand, ext
        # .py 不存在但 perl_lib 有同名 → 渲染 .pl 走 RunMatScript（2026 兼容）
        try:
            sys.path.insert(0, templates_dir)
            import perl_lib
            src = perl_lib.PERL_CASES.get(name)
        except Exception:
            src = None
        if src:
            rendered = os.path.join(workdir, name + ".pl")
            with open(rendered, "w", encoding="utf-8") as fh:
                fh.write(src)
            print(f"[launch] 已从 perl_lib 渲染 Perl 脚本 -> {rendered}")
            return rendered, ".pl"
        sys.exit(f"[FATAL] MS 2026 需要 .py 或 .pl 模板，但 templates/ 下找不到 {name}.*")
    sys.exit(f"[FATAL] 无法解析脚本: {case_or_script}")


def hash_inputs(rest, workdir):
    """[v2.1.0 / P2-1] 输入指纹：存在的文件按内容 SHA-256，其余按字面值哈希。

    写入 manifest 后可用于回答「这次结果用的是哪份输入」；不文件内容落盘，不泄露结构内容。
    """
    out = {}
    for item in (rest or []):
        s = str(item)
        cand = s if os.path.isabs(s) else os.path.join(workdir, s)
        if os.path.isfile(cand):
            h = hashlib.sha256()
            with open(cand, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            out[s] = h.hexdigest()
        else:
            out[s] = hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()
    return out


def print_case_index():
    """打印案例索引（来自 templates/perl_lib.py 的 PERL_CASES / PERL_CASES_META）。

    这是本 skill 的"案例总目录"——新增案例时只需在 perl_lib 里登记，--list 自动带出。
    """
    templates_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
    sys.path.insert(0, templates_dir)
    try:
        import perl_lib
    except Exception as e:  # pragma: no cover
        sys.exit(f"[FATAL] 无法导入 templates/perl_lib.py: {e}")

    cases = sorted(perl_lib.PERL_CASES)
    meta = getattr(perl_lib, "PERL_CASES_META", {})
    # [v2.1.0 / P2-4] 这 6 个是 MS 2017 AMD 无 AVX-512 引擎的专用案例；
    # MS 2026 走原生引擎，不需要也不存在对应 .py 骨架。
    amd32_only = {"04b_castep_geoopt_amd32", "05b_castep_energy_amd32",
                  "06b_dmol3_energy_amd32", "06c_dmol3_geoopt_amd32",
                  "07b_dftb_energy_amd32", "07c_dftb_geoopt_amd32"}
    print("=" * 100)
    print("Materials Studio Perl 案例索引（MS 2017 路径；用法 --case <名> -- <输入结构>）")
    print("=" * 100)
    print(f"{'案例':30s} {'模块':14s} {'任务':22s} {'示例输入':18s} 说明")
    print("-" * 100)
    for name in cases:
        m = meta.get(name)
        if m:
            mod, task, inp, note = m
        else:
            mod, task, inp, note = "", "", "", "(基础/辅助案例，见 perl_lib.py 注释)"
        py = "有" if os.path.isfile(os.path.join(templates_dir, name + ".py")) else \
             ("缺(2017 AMD32 专属)" if name in amd32_only else "缺")
        print(f"{name:30s} {mod:14s} {task:22s} {inp:18s} {note}  [Python 版:{py}]")
    print("-" * 100)
    py_twins = sum(1 for n in cases if os.path.isfile(os.path.join(templates_dir, n + ".py")))
    missing = [n for n in cases if not os.path.isfile(os.path.join(templates_dir, n + ".py"))]
    print(f"共 {len(cases)} 个 Perl 案例（{len(meta)} 个带元数据说明）；其中 {py_twins} 个有 MS 2026+ 的 .py 双胞胎。")
    print(f"缺 {len(missing)} 个：{', '.join(missing)}")
    print("说明：缺失项全部是 MS 2017 AMD32 专属（64 位引擎 SIGILL 回退方案）；MS 2026 原生引擎不需要。")
    print("提示：量子模块（CASTEP/DMol3/DFTB）在 AMD 机器上走 *_amd32 ——")
    print("      单点能 05b/06b/07b；几何优化 04b/06c/07c（07c 为完全离线 FIRE）。")
    print("提示：语法自检请用 python bin/pl_syntax.py（真实 perl -c，不耗 License）。")
    return 0


def main():
    ap = argparse.ArgumentParser(
        description="Run a MaterialsScript task headless. Version-aware: detects MS 2017 (Perl) vs MS 2026+ (Python).")
    ap.add_argument("--script", help="显式脚本路径（2017 必须 .pl；2026 可 .pl/.py）")
    ap.add_argument("--case", help="案例名，按识别出的语言自动挑 templates/<case>.pl 或 .py")
    ap.add_argument("--ms", choices=["2017", "2026"], default=None,
                    help="强制指定 MS 版本（覆盖自动识别）；不填则自动选最新已装版本")
    ap.add_argument("--runmode", choices=["flat", "project"], default="flat",
                    help="[MS2017] flat=处理工作目录文件(默认)；project=在 <script>.stp 工程内运行")
    ap.add_argument("--np", type=int, default=1, help="[MS2017] 并行核数")
    ap.add_argument("--workdir", default=None,
                    help="运行工作目录（.xsd 与产物放这）。默认落到 skill 包【外】的 ~/ms_automation_outputs，"
                         "避免产物（含运行时渲染的 .pl）污染 skill 包导致 skill-hub 拒绝上传")
    ap.add_argument("--license-dir", default=None, help="显式指定 BIOVIA/Accelrys License Pack 目录")
    ap.add_argument("--list", action="store_true",
                    help="列出 templates/perl_lib.py 里的全部 Perl 案例（含模块/任务/示例输入/产出说明）后退出")
    ap.add_argument("--no-verify", action="store_true",
                    help="[v1.9.0] 关闭运行后的结果判据（默认开启；关闭后仅按退出码判定）")
    ap.add_argument("--verify-only", action="store_true",
                    help="[v1.9.0] 只校验已有 workdir 的产物/日志，不启动计算")
    ap.add_argument("--allow-uncalibrated", action="store_true",
                    help="[v1.9.0] 调试用：允许在未完成 MS 2026 CopyScript 校准时跑 .py（结果不可作真机结论）")
    ap.add_argument("--timeout", type=int, default=0, metavar="SEC",
                    help="[v1.10.0] 单次运行超时秒数（0=不限）；超时 kill 进程并返回 rc=124，日志留痕")
    ap.add_argument("--retries", type=int, default=0, metavar="N",
                    help="[v1.10.0] 失败重试次数（默认 0）；重试前把原始日志另存为 run.attemptN.log")
    ap.add_argument("--dry-run", action="store_true",
                    help="[v1.10.0] 只打印最终命令与环境，不启动计算、不写任何产物")
    ap.add_argument("rest", nargs="*", help="传给脚本的参数（-- 之后的内容）")
    args = ap.parse_args()

    if args.list:
        print_case_index()
        return 0

    if args.verify_only:
        wd = os.path.abspath(args.workdir or ".")
        vc = args.case or (os.path.splitext(os.path.basename(args.script))[0] if args.script else None)
        rep = verify_case(vc, wd, log=os.path.join(wd, "run.log"), rc=0, require_log=True)
        print_report(rep)
        with open(os.path.join(wd, "verify_report.json"), "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        return 0 if rep["verdict"] == "PASS" else 3

    if not args.script and not args.case:
        sys.exit("[FATAL] 必须给 --script 或 --case 之一")

    profile = cfg.resolve_profile(preferred=("ms" + args.ms) if args.ms else None)
    if profile["chosen"] is None:
        sys.exit(f"[FATAL] 未检测到任何 MS 安装（已查：{profile['installed']}）。\n"
                 f"        请确认 config.json / 环境变量 MS2017_SERVER / MS2026_HOME 指向真实安装。")

    # 仅当用户显式 --license-dir 时才强制 MSI_LIC_PACK_DIR；否则留空，由运行中的 lmgrd/msi 守护进程自动提供许可。
    explicit_lic = args.license_dir
    lic = explicit_lic or profile["license"]
    if not lic:
        print("[WARN] 未检测到 License Pack；若运行失败多为许可问题。", file=sys.stderr)

    # 默认工作目录放在 skill 包【外】（~/.workbuddy/.. 之外），避免产物污染 skill 包
    if args.workdir:
        workdir = os.path.abspath(args.workdir)
    else:
        workdir = os.path.join(os.path.expanduser("~"), "ms_automation_outputs")
    os.makedirs(workdir, exist_ok=True)

    # [v1.4.0→v1.5.0] 量子模块在 AMD（缺 AVX-512ER/PF）上会触发 Intel -xMIC-AVX512 的 SIGILL：提前告警
    # v1.5.0 起给出**可直接执行的解法**（改用 32 位客户端引擎），不再是"无解"结论。
    vendor = cpu_vendor()
    if vendor == "AuthenticAMD" and looks_quantum(args.case or args.script):
        case_name = (args.case or "").lower()
        if case_name.endswith("_amd32"):
            pass  # 已经是 AMD 专用案例，无需告警
        else:
            print("[WARN] 检测到 AMD CPU；MS 2017 的 64 位服务端 CASTEP/DMol3/DFTB 是 Intel "
                  "-xMIC-AVX512（AVX-512ER/PF）编译，AMD Zen 系缺该指令集会在计算阶段触发 SIGILL "
                  "（forrtl severe 168, illegal instruction）。\n"
                  "       [v1.8.0 起] 04_castep_geoopt / 05_castep_energy / 06_dmol3_geoopt / "
                  "07_dftb_calc 本体已内联 32 位客户端引擎路径（MS_CLIENT_BIN + system() 直调），"
                  "可直接用本体案例，无需改用 *b/*c：\n"
                  "         CASTEP : --case 05_castep_energy（或对照 05b_castep_energy_amd32）\n"
                  "         DMol3  : --case 06_dmol3_geoopt（或对照 06b_dmol3_energy_amd32）\n"
                  "         DFTB+  : --case 07_dftb_calc（或 07c_dftb_geoopt_amd32 / 完全离线的 bin/dftb_offline.py）\n"
                  "       原理与真机数据见 SKILL.md §9.2 / §11。",
                  file=sys.stderr)

    # [v1.10.0 / P1-4] dry-run：渲染/复制都落到系统临时目录，结束即清理，绝不污染指定 workdir。
    dry_tmp = None
    if args.dry_run:
        dry_tmp = tempfile.mkdtemp(prefix="ms_dryrun_")
        workdir = dry_tmp

    # [v1.4.0] 复用残留 MatServer 状态的 workdir 会让 RunMatScript 直接 rc=2 启动失败；
    # 检测到脏目录时自动换用全新子目录，并把输入参数文件拷进去。
    if is_dirty(workdir):
        fresh = fresh_subdir(workdir, args.rest)
        print(f"[launch] 工作目录疑似复用（残留 MatServer 状态），改用全新子目录: {fresh}")
        workdir = fresh
    os.makedirs(workdir, exist_ok=True)

    templates_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

    script_abs, ext = choose_script(profile, args.script or args.case, templates_dir, workdir)

    # [v1.4.0] 若 --script 指向工作目录【之外】的文件，复制进工作目录。
    # 因为 RunMatScript/MatServer 只在 cwd(=workdir) 内按裸基名查找脚本；
    # 不复制会导致 "Couldn't read Perl script" 而静默 FAIL（外部实验脚本/独立 .pl 常踩此坑）。
    if args.script and os.path.isfile(args.script):
        _dst = os.path.join(workdir, os.path.basename(script_abs))
        if os.path.abspath(_dst) != os.path.abspath(script_abs):
            shutil.copy(script_abs, _dst)
            script_abs = _dst

    if ext == ".pl":
        perl = profile["perl"]
        if not perl or not os.path.isfile(perl["runmatscript"]):
            sys.exit(f"[FATAL] 找不到 RunMatScript.bat: {perl and perl['runmatscript']}\n"
                     f"        确认对应 MS x64 Server 已安装，或检查 config.json / MS2017_SERVER。")
        # 把脚本基名（不含路径/后缀）交给 RunMatScript，并以 workdir 为 cwd，
        # 由引擎在 cwd 内找 <name>.pl —— 规避脚本路径含空格被 %otherargs% 劈参的问题。
        # （真机实测：传裸基名 + cwd=workdir 才能稳定打通，传完整路径易触发 Gateway 初始化/劈参异常）
        script_base = os.path.splitext(os.path.basename(script_abs))[0]
        env = build_env(explicit_lic, extra_path=os.path.dirname(perl["exe"]))
        cmd, cmd_display, use_shell = build_pl_cmd(
            perl["runmatscript"], args.runmode, args.np, script_base, args.rest)
        engine = "MS 2017 (Perl) RunMatScript"
        engine_path = perl["runmatscript"]
    else:  # .py
        # v1.9.0：MS 2026 的 Python API 骨架尚未真机校准，默认阻断，避免 rc=0 被误当成功
        cst = calibration_status()
        if not cst["ok"] and not args.allow_uncalibrated:
            cands = cfg.probe_ms2026()
            sys.exit("[FATAL] MS 2026 Python 分支未校准：%s\n"
                     "        探测到的候选安装: %s\n"
                     "        先按 references/ms2026_calibration.md 用 CopyScript 校准 API，"
                     "再用 bin/calibrate_ms2026.py --mark-calibrated 留下真机证据；\n"
                     "        仅调试可用 --allow-uncalibrated（此时结果不可作为真机结论）。"
                     % (cst["reason"], cands or "(未探测到)"))
        if not profile["python"] or not os.path.isfile(profile["python"]["exe"]):
            sys.exit(f"[FATAL] 找不到 MS 2026+ 内置 Python: {profile['python'] and profile['python']['exe']}\n"
                     f"        请在 config.json 设 ms2026.python 或环境变量 MS2026_PYTHON（[VERIFY] 路径需核实）。")
        env = build_env(explicit_lic, extra_pythonpath=profile["python"]["module_path"])
        cmd, cmd_display, use_shell = build_py_cmd(
            profile["python"]["exe"], profile["python"]["module_path"], script_abs, args.rest)
        engine = "MS 2026+ (Python) 内置解释器 + MaterialsStudio 模块"
        engine_path = profile["python"]["exe"]

    env["MS_WORKDIR"] = workdir
    # [v1.5.0] 把「32 位客户端引擎」路径透传给 Perl 脚本 / dftb_offline.py：
    # AMD（无 AVX-512ER/PF）机器上量子模块改调这对 exe 即可无头跑通。
    # 路径仍走 config.json → 环境变量 → 默认值，脚本内不写死。
    try:
        env.setdefault("MS_CLIENT_BIN", cfg.ms2017_client_bin)
        if lic:
            env.setdefault("MS_LICENSE_DIR", lic)
        env.setdefault("MS2017_SERVER", cfg.ms2017_server)
        env.setdefault("MS2017_CLIENT", cfg.ms2017_client)
        # [v1.5.0] 供 Perl 案例在缺 skfdb 时自愈（自动解包 DFTB 参数库）
        env.setdefault("MS_PYTHON", sys.executable)
        env.setdefault("MS_SKILL_DIR",
                       os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        # SKF 参数库解包到 **skill 包外**（与渲染 .pl 的约定一致），避免运行期产物污染 skill 包
        env.setdefault("MS_DFTB_SKFDIR",
                       os.path.join(os.path.expanduser("~"), "ms_automation_outputs", "skfdb"))
    except Exception:
        pass
    print(f"[launch] 识别版本 : {profile['chosen']}  →  语言路径 {profile['language']}")
    print(f"[launch] 引擎     : {engine}")
    print(f"[launch] workdir  : {workdir}")
    print(f"[launch] script   : {script_abs}")
    if env.get("MS_CLIENT_BIN"):
        print(f"[launch] 32位引擎 : {env['MS_CLIENT_BIN']}  (AMD 量子模块回退用)")
    print(f"[launch] license  : {lic or '(未指定)'}")
    print(f"[launch] shell    : {use_shell}  ({'argv list' if isinstance(cmd, list) else 'quoted string'})")
    print(f"[launch] cmd      : {cmd_display}\n")

    # [v1.10.0 / P1-4] dry-run：只打印命令与环境，不启动计算、不写产物。
    if args.dry_run:
        print("[dry-run] 仅展示上述命令与环境，未启动计算、未写 run.log/manifest/verify_report。")
        print("[dry-run] PYTHONPATH = " + env.get("PYTHONPATH", "(未设置)"))
        print("[dry-run] MS_WORKDIR = " + env.get("MS_WORKDIR", "(未设置)"))
        if dry_tmp:
            shutil.rmtree(dry_tmp, ignore_errors=True)
        return 0

    # [v1.10.0 / P1-5] .bat 分支的 shell 元字符提示：RunMatScript.bat 内部会二次展开
    # %otherargs%，& | < > 等无法在 bat 层完全免疫，明确告知用户改用安全的参数形态。
    if use_shell:
        risky = [a for a in (args.rest or []) if any(c in str(a) for c in "&|<>")]
        if risky:
            print("[WARN] 参数中含 cmd 元字符 (&|<>)：%s\n"
                  "       RunMatScript.bat 内部会二次展开参数，这些字符可能被 shell 解释。\n"
                  "       建议把含特殊字符的参数写成 8.3 短路径或普通文件名后再传。" % risky,
                  file=sys.stderr)

    started = datetime.datetime.now().isoformat(timespec="seconds")
    t0 = time.time()
    log_path = os.path.join(workdir, "run.log")
    rc = None
    attempts = []
    for attempt in range(1, max(1, args.retries) + 2):
        attempt_t0 = time.time()
        rc = run_and_log(cmd, workdir, env, log_path, timeout=args.timeout or None)
        rec = {"attempt": attempt, "rc": rc,
               "elapsed_s": round(time.time() - attempt_t0, 2), "log": log_path}
        attempts.append(rec)
        if rc == 0 or rc == 124 or attempt > args.retries:
            break
        # 失败重试：保留原始日志，供事后比对
        backup = os.path.join(workdir, f"run.attempt{attempt}.log")
        try:
            shutil.copy(log_path, backup)
            rec["log"] = backup
            print(f"[launch] 第 {attempt} 次失败 (rc={rc})，原始日志已备份 -> {backup}；准备重试。")
        except OSError:
            pass
    elapsed = time.time() - t0
    print(f"\n[launch] 退出码 = {rc}  耗时 = {elapsed:.1f}s  日志 = {log_path}")

    vcase = args.case or (os.path.splitext(os.path.basename(args.script))[0] if args.script else None)
    manifest = {
        "schema": "result.schema.json#/definitions/run_manifest",
        "skill_version": "2.3.0",
        "case": vcase,
        "started_at": started,
        "finished_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "elapsed_s": round(elapsed, 2),
        "ms_version": profile["chosen"],
        "language": profile["language"],
        "engine": engine,
        "engine_path": engine_path,
        "script": script_abs,
        "workdir": workdir,
        "inputs": args.rest,
        "input_sha256": hash_inputs(args.rest, workdir),
        "cmd": cmd_display,
        "shell": use_shell,
        "timeout_s": args.timeout or 0,
        "retries": args.retries,
        "attempts": attempts,
        "log": log_path,
        "rc": rc,
        "cpu_vendor": vendor,
        "license_dir": lic or "",
        "has_result_spec": vcase in SPEC,
        "verdict": "NOT_VERIFIED",
    }
    with open(os.path.join(workdir, "run_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    if args.no_verify:
        print("[verify] 已按 --no-verify 跳过结果判据；rc=0 不可作为成功结论。")
        sys.exit(rc)

    # v1.9.0：结果判据 = rc + 日志 + CSV 数值/收敛标志（不再只看退出码）
    # v2.1.0：报告与 manifest 都挂到统一 schema，并回写 verdict 供汇总器直接读取
    rep = verify_case(vcase, workdir, log=log_path, rc=rc, require_log=True,
                      elapsed_s=round(elapsed, 2), manifest=manifest)
    print_report(rep)
    with open(os.path.join(workdir, "verify_report.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=2)
    manifest["verdict"] = rep["verdict"]
    with open(os.path.join(workdir, "run_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    if rep["verdict"] == "PASS":
        sys.exit(0 if rc == 0 else rc)
    sys.exit(3)


if __name__ == "__main__":
    main()
