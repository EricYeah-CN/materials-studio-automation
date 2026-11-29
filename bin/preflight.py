#!python
# bin/preflight.py — Materials Studio 自动化环境体检（v2.3.0，版本感知，不消耗许可、不跑计算）
#
# 核对内容：
#   - 探测已装 MS 版本（2017 / 2026+），据此决定 Perl-only / Python-only 路径。
#   - 逐项核对所选版本的安装/引擎/自带解释器/许可包。
#   - v1.9.0：对 templates/perl_lib.py 的 PERL_CASES 做真实 perl -c（复用 pl_syntax.check_cases），
#     对 templates/*.py 做 compile() 静态检查；另查 32 位量子引擎、DFTB SKF 参数库、
#     案例/元数据一致性与结果判据规格覆盖——不再出现「Perl 模板 0/0」假绿。
#
# 用法： python bin/preflight.py

import glob
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import calibration_status, get_config

cfg = get_config()
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(SKILL_DIR, "templates")
sys.path.insert(0, TEMPLATES_DIR)
from pl_syntax import check_cases          # v1.9.0：复用真实 perl -c，避免 Perl 0/0 假绿
from verify_results import SPEC            # v1.9.0：结果判据覆盖检查
import perl_lib


def check(label, path, verify=False):
    ok = os.path.exists(path)
    mark = "PASS" if ok else ("FAIL" if not verify else "VERIFY")
    suffix = "  [VERIFY=路径需在你机器确认]" if (verify and not ok) else ""
    print(f"[{mark}] {label:<30} {path}{suffix}")
    return ok


def perl_version(perl_exe):
    try:
        out = subprocess.run([perl_exe, "--version"], capture_output=True, text=True, timeout=30)
        text = (out.stdout or "") + (out.stderr or "")
        for ln in text.splitlines():
            if "perl" in ln.lower():
                return ln.strip()
        return "(未能解析版本)"
    except Exception as e:
        return f"(无法获取: {e})"


def check_perl_template(tp, perl_exe, perl_lib):
    perl_bin = os.path.dirname(perl_exe)
    try:
        env = os.environ.copy()
        env["PATH"] = perl_bin + os.pathsep + env.get("PATH", "")
        p = subprocess.run([perl_exe, "-I", perl_lib, "-c", tp],
                           capture_output=True, text=True, timeout=60, env=env)
        ok = (p.returncode == 0) and ("syntax OK" in (p.stderr + p.stdout))
        mark = "PASS" if ok else "FAIL"
        tail = p.stderr.strip().splitlines()[-1] if not ok else "syntax OK"
        print(f"[{mark}] Perl 模板   {os.path.basename(tp):<28} {tail}")
        return ok
    except Exception as e:
        print(f"[FAIL] Perl 模板   {os.path.basename(tp):<28} 异常: {e}")
        return False


def check_py_template(tp):
    try:
        src = open(tp, "r", encoding="utf-8").read()
        compile(src, tp, "exec")
        print(f"[PASS] Python 模板 {os.path.basename(tp):<26} syntax OK")
        return True
    except SyntaxError as e:
        print(f"[FAIL] Python 模板 {os.path.basename(tp):<26} 语法错误: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Python 模板 {os.path.basename(tp):<26} 异常: {e}")
        return False


def main():
    print("=== Materials Studio 自动化环境体检 (v2.3.0, 版本感知 + 案例库自检) ===\n")
    installed = cfg.detect_installed_versions()
    profile = cfg.resolve_profile()
    print("检测到已安装版本 :", installed or "(无自动识别)")
    if profile["chosen"]:
        print(f"选定路径         : MS {profile['chosen'][-4:]} → "
              f"{'Perl-only' if profile['language']=='perl' else 'Python-only (2026 仍兼容 .pl)'}")
    else:
        print("选定路径         : (无已识别版本，下方逐项核对)")
    print()

    # ---------------- MS 2017（Perl-only）----------------
    print("--- MS 2017 (Perl-only) ---")
    r17 = []
    r17.append(check("x64 Server 安装根", cfg.ms2017_server))
    r17.append(check("RunMatScript.bat", cfg.ms2017_runmatscript))
    r17.append(check("自带 perl (x64)", cfg.ms2017_perl))
    r17.append(check("MaterialsScript.pm", os.path.join(cfg.ms2017_perl_lib, "MaterialsScript.pm")))
    r17.append(check("本地 API 文档 (客户端)", cfg.ms2017_api_doc))
    r17.append(check("官方示例 Scripts", os.path.join(cfg.ms2017_server, "share", "Examples", "Scripting")))
    if os.path.isfile(cfg.ms2017_perl):
        print(f"[INFO] perl 版本             {perl_version(cfg.ms2017_perl)}")

    # ---------------- MS 2026+（Python + Perl）[VERIFY] ----------------
    print("\n--- MS 2026+ (Python + Perl) [VERIFY] ---")
    r26 = []
    r26.append(check("home 安装根", cfg.ms2026_home, verify=True))
    r26.append(check("内置 Python", cfg.ms2026_python, verify=True))
    r26.append(check("MaterialsStudio 模块目录", cfg.ms2026_python_module_path, verify=True))
    r26.append(check("RunMatScript (若保留)", cfg.ms2026_runmatscript, verify=True))
    cands = cfg.probe_ms2026()
    if cands:
        print(f"[INFO] 探测到 MS 2026 候选  : {len(cands)}")
        for i, c in enumerate(cands):
            print(f"[INFO]   [{i}] {c['home']}  python={c['python'] or '(缺)'}"
                  f"  module={c['python_module_path'] or '(缺)'}")
    else:
        print("[INFO] 探测到 MS 2026 候选  : 0（可设 MS2026_HOME 或用 calibrate_ms2026.py --probe）")
    st = calibration_status()
    print(f"[{'PASS' if st['ok'] else 'FAIL'}] MS 2026 校准标记      "
          f"{st.get('reason') or st.get('data', {}).get('evidence_file', '')}")

    # ---------------- 许可包 ----------------
    lic = profile["license"]
    if lic:
        print(f"\n[PASS] License Pack            {lic}")
    else:
        print(f"\n[FAIL] License Pack            (未检测到；需有效 License Pack 才能真机跑)")

    # ---------------- 32 位客户端引擎（AMD 量子模块可用解）----------------
    print("\n--- MS 2017 32 位客户端引擎（AMD 量子模块） ---")
    n32 = 0
    for exe in ("castepexe.exe", "dmol3.exe", "dftb.exe"):
        p = os.path.join(cfg.ms2017_client_bin, exe)
        ok = os.path.isfile(p)
        n32 += 1 if ok else 0
        print(f"[{'PASS' if ok else 'FAIL'}] 32 位引擎 {exe:<16} {p}")
    skf = os.path.join(os.path.expanduser("~"), "ms_automation_outputs", "skfdb", "3ob", "skf.aux")
    print(f"[{'PASS' if os.path.isfile(skf) else 'WARN'}] DFTB SKF 参数库      "
          f"{skf}{'' if os.path.isfile(skf) else '  (按需用 dftb_offline.py --ensure-lib 解包)'}")

    # ---------------- 案例库预检（v1.9.0：不再只扫 templates/*.pl）----------------
    print("\n=== 案例库自检 ===")
    try:
        okpl, badpl = check_cases(verbose=False)
        total_pl = len(okpl) + len(badpl)
        print(f"[{'PASS' if not badpl else 'FAIL'}] Perl 案例真实 perl -c : "
              f"{len(okpl)}/{total_pl} syntax OK")
        for n in badpl:
            print(f"[FAIL]   {n}")
    except Exception as exc:
        okpl, badpl = [], []
        print(f"[FAIL] Perl 案例真实 perl -c : {exc}")

    cases, meta = set(perl_lib.PERL_CASES), set(perl_lib.PERL_CASES_META)
    ok_meta = (cases == meta)
    print(f"[{'PASS' if ok_meta else 'FAIL'}] 案例元数据一致性     : "
          f"{len(cases)} 案例 / {len(meta)} 元数据"
          + ("" if ok_meta else "  差异: %s" % sorted(cases ^ meta)))
    miss_spec = sorted(cases - set(SPEC))
    if miss_spec:
        print(f"[WARN] 结果判据规格         : 缺 {len(miss_spec)} 个案例: {', '.join(miss_spec)}")
    else:
        print(f"[PASS] 结果判据规格         : {len(SPEC)} 个案例全覆盖")

    py_files = sorted(glob.glob(os.path.join(TEMPLATES_DIR, "*.py")))
    npy = sum(1 for tp in py_files if check_py_template(tp))
    print(f"\nPython 模板 : {npy}/{len(py_files)} syntax OK（仅语法；MS 2026 API 仍需 CopyScript 校准）")

    # ---------------- 结论 ----------------
    print()
    np17 = sum(1 for r in r17 if r)
    pl_ok = bool(okpl) and not badpl
    print(f"MS 2017 环境项  : {np17}/{len(r17)} PASS")
    print(f"32 位量子引擎   : {n32}/3 PASS")
    print(f"Perl 案例语法   : {len(okpl)}/{len(okpl) + len(badpl)} PASS")
    print(f"MS 2026+ 路径项 : 见上 [VERIFY]（未校准前不可用于真机结论）")
    print(f"许可包          : {'已检测' if lic else '未检测'}")
    if profile["chosen"] == "ms2017" and all(r17) and lic and pl_ok:
        print("\n结论：MS 2017 环境 + 许可 + Perl 案例语法就绪，可用 bin/launch.py --case 跑真机；")
        print("      launch.py 跑完会自动做结果判据（rc + 日志 + CSV 数值/收敛标志），写统一 schema 的 manifest/报告；")
        print("      另支持 --timeout/--retries/--dry-run，一键门禁用 bin/selftest.py。")
    elif profile["chosen"] == "ms2026" and lic:
        print("\n结论：检测到 MS 2026+，但 Python 路径/API 未校准——先按 references/ms2026_calibration.md")
        print("      完成 CopyScript 校准，否则 launch.py 会阻断（--allow-uncalibrated 仅调试用）。")
    elif all(r17) and not lic:
        print("\n结论：MS 2017 引擎就绪，但缺许可包——补 License Pack 路径后即可真机跑。")
    else:
        print("\n结论：存在缺失项，先补齐上方 FAIL 路径再继续。")
    print("注：MS 2026+ 的 [VERIFY] 项本机无安装；探测/校准门禁见 references/ms2026_calibration.md，真机需在你机器完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
