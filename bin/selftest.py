#!/usr/bin/env python
# bin/selftest.py — v2.3.0 一键自检门禁（P2-2）
#
# 改任何代码后跑一条命令，得到单一退出码：
#   python bin/selftest.py                 # 全量：编译 + 环境体检 + 35 案例语法 + 判据 + 包完整性
#   python bin/selftest.py --quick         # 跳过 preflight / pl_syntax（快速迭代）
#   python bin/selftest.py --json-out r.json
#
# 注意：preflight.py 当前无论有无 FAIL 都返回 0，因此本门禁解析其输出文本判定，
#       不能只看退出码。MS 2026 的 [VERIFY] 是「未安装」提示，不算 FAIL。

import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

VERSION = "2.3.0"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
PY = sys.executable

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print("[%s] %-26s %s" % ("PASS" if ok else "FAIL", name, detail))
    return ok


def run_cmd(args, cwd=SKILL_DIR):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as exc:
        return 99, "执行失败: %s" % exc


def check_compile():
    files = glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(SKILL_DIR, "templates", "*.py"))
    bad = []
    for p in files:
        try:
            with open(p, "r", encoding="utf-8") as fh:
                compile(fh.read(), p, "exec")
        except Exception as exc:
            bad.append("%s: %s" % (os.path.basename(p), exc))
    return record("compile (%d 个 .py)" % len(files), not bad, "; ".join(bad) or "全部可编译")


def check_preflight():
    rc, out = run_cmd([PY, os.path.join(HERE, "preflight.py")])
    # MS 2026 校准标记未完成是本机无 2026 的预期状态，不算环境故障
    fatal = [l.strip() for l in out.splitlines()
             if "[FAIL]" in l and "MS 2026 校准标记" not in l]
    deferred = [l.strip() for l in out.splitlines()
                if "[FAIL]" in l and "MS 2026 校准标记" in l]
    m = re.search(r"Perl 案例语法\s*:\s*(\d+)/(\d+) PASS", out)
    pl = bool(m and m.group(1) == m.group(2) and int(m.group(1)) >= 35)
    ready = "结论：MS 2017 环境 + 许可 + Perl 案例语法就绪" in out
    ok = rc == 0 and not fatal and pl and ready
    return record("preflight 环境体检", ok,
                  "rc=%d, FAIL=%d, 预期未校准=%d, Perl=%s, 就绪=%s" %
                  (rc, len(fatal), len(deferred),
                   m.group(0).strip() if m else "(未找到)", ready))


def check_plsyntax():
    rc, out = run_cmd([PY, os.path.join(HERE, "pl_syntax.py")])
    m = re.search(r"合计 (\d+) 个案例：PASS (\d+)，FAIL (\d+)", out)
    ok = rc == 0 and bool(m and m.group(1) == m.group(2) == "35" and m.group(3) == "0")
    return record("perl -c 35 案例", ok, m.group(0) if m else out.strip().splitlines()[-1:] or "")


def check_metadata_and_spec():
    sys.path.insert(0, os.path.join(SKILL_DIR, "templates"))
    sys.path.insert(0, HERE)
    import perl_lib
    from verify_results import SPEC
    cases = set(perl_lib.PERL_CASES)
    meta = set(getattr(perl_lib, "PERL_CASES_META", {}))
    specs = set(SPEC)
    ok = len(cases) == 35 and cases == meta and cases == specs
    return record("元数据/规格一致性", ok,
                  "cases=%d meta=%d spec=%d 差集=%s" %
                  (len(cases), len(meta), len(specs),
                   sorted(cases ^ meta)[:3] or sorted(cases ^ specs)[:3] or "无"))


def check_schema():
    p = os.path.join(SKILL_DIR, "references", "result.schema.json")
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        defs = set(data.get("definitions", {}))
        ok = {"run_manifest", "verify_report", "summary_row"} <= defs
        return record("结果 schema", ok, "definitions=%s" % sorted(defs))
    except Exception as exc:
        return record("结果 schema", False, str(exc))


def check_verify_logic():
    from verify_results import verify_case
    d = tempfile.mkdtemp(prefix="selftest_verify_")
    with open(os.path.join(d, "energy_report.csv"), "w", encoding="utf-8") as fh:
        fh.write("structure,total_energy_kcal_per_mol\nMethane.xsd,-123.45\n")
    log = os.path.join(d, "run.log")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("[02] Methane.xsd: E=-123.45 kcal/mol\n")
    good = verify_case("02_forcite_energy", d, log, 0, True)
    bad_rc = verify_case("02_forcite_energy", d, log, 9, True)
    fatal = os.path.join(d, "bad.log")
    with open(fatal, "w", encoding="utf-8") as fh:
        fh.write("[02] ...\nforrtl severe (168): illegal instruction\n")
    bad_log = verify_case("02_forcite_energy", d, fatal, 0, True)
    ok = (good["verdict"] == "PASS" and good["key_metrics"].get("total_energy_kcal_per_mol") == -123.45
          and bad_rc["verdict"] == "FAIL" and bad_log["verdict"] == "FAIL")
    return record("结果判据合成自测", ok,
                  "good=%s bad_rc=%s bad_log=%s" %
                  (good["verdict"], bad_rc["verdict"], bad_log["verdict"]))


def check_cli():
    rc, out = run_cmd([PY, os.path.join(HERE, "launch.py"), "--help"])
    flags = ["--timeout", "--retries", "--dry-run", "--verify-only", "--no-verify", "--allow-uncalibrated"]
    missing = [f for f in flags if f not in out]
    return record("launch CLI 参数", rc == 0 and not missing,
                  "缺失=%s" % (missing or "无"))


def check_plout_verdict():
    """[v2.2.0] 校验器必须读 <case>.pl.out：run.log 空时仍要从 .pl.out 取成功标志。"""
    from verify_results import verify_case
    d = tempfile.mkdtemp(prefix="selftest_plout_")
    log = os.path.join(d, "run.log")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("")  # 模拟 RunMatScript 捕获的 stdout 为空
    with open(os.path.join(d, "hello.pl.out"), "w", encoding="utf-8") as fh:
        fh.write("[hello] 优化后势能 = 0.0\n")
    good = verify_case("hello", d, log, 0, True)
    with open(os.path.join(d, "hello.pl.out"), "w", encoding="utf-8") as fh:
        fh.write("nothing here\n")
    noflag = verify_case("hello", d, log, 0, True)
    ok = good["verdict"] == "PASS" and noflag["verdict"] == "FAIL"
    return record(".pl.out 判据", ok,
                  "有标志=%s 无标志=%s（防假绿）" % (good["verdict"], noflag["verdict"]))


def check_p3_tools():
    """[v2.2.0] batch_run --dry-run 零产物 + copyscript_diff 有/无漂移。"""
    d = tempfile.mkdtemp(prefix="selftest_p3_")
    tasks = os.path.join(d, "tasks.json")
    with open(tasks, "w", encoding="utf-8") as fh:
        json.dump([{"case": "hello", "args": []}], fh)
    rc, out = run_cmd([PY, os.path.join(HERE, "batch_run.py"), "--list", tasks,
                       "--root", os.path.join(d, "runs"), "--dry-run"])
    products = [p for p in os.listdir(os.path.join(d, "runs"))] if os.path.isdir(os.path.join(d, "runs")) else []
    batch_ok = rc == 0 and not products and "DRY_RUN" in out
    # copyscript_diff：用内置 02 案例自身当导出与基线
    sys.path.insert(0, os.path.join(SKILL_DIR, "templates"))
    import perl_lib
    src = os.path.join(d, "02_forcite_energy.pl")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(perl_lib.PERL_CASES["02_forcite_energy"])
    rc0, _ = run_cmd([PY, os.path.join(HERE, "copyscript_diff.py"), src])
    drift = src.replace("Quality=>", "BogusParam=>1, Quality=>")
    drift_path = os.path.join(d, "drift.pl")
    with open(drift_path, "w", encoding="utf-8") as fh:
        fh.write(drift)
    rc1, _ = run_cmd([PY, os.path.join(HERE, "copyscript_diff.py"), drift_path, "--baseline", src])
    diff_ok = rc0 == 0 and rc1 == 1
    return record("P3 工具自检", batch_ok and diff_ok,
                  "batch_dry=%s(no产物=%s) diff=%s/%s" %
                  (rc == 0, not products, rc0, rc1))


def check_p4_tools():
    """[v2.3.0] 可视化（合成 CSV + SVG）、API 发现、集群脚本生成三项自检。"""
    d = tempfile.mkdtemp(prefix="selftest_p4_")
    # 1) visualize_results：合成曲线 → SVG/HTML，验证数值与 XML 结构
    src = os.path.join(d, "curve.csv")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write("r,g\n2.0,0.1\n2.6,3.034\n3.2,1.2\nn/a,n/a\n")
    outdir = os.path.join(d, "report")
    rc, out = run_cmd([PY, os.path.join(HERE, "visualize_results.py"),
                       "--csv", src, "--x-col", "r", "--y-col", "g",
                       "--out", outdir, "--title", "selftest"])
    svg_path = os.path.join(outdir, "curve_curve.svg")
    idx_path = os.path.join(outdir, "index.html")
    try:
        with open(svg_path, "r", encoding="utf-8") as fh:
            svg = fh.read()
        with open(idx_path, "r", encoding="utf-8") as fh:
            idx = fh.read()
        import xml.etree.ElementTree as ET
        ET.fromstring(svg)  # SVG 必须是合法 XML
        # 3 个点应产出 polyline + 3 个 circle；n/a 行被跳过（若被当数值画入会多出 circle）
        viz_ok = (rc == 0 and "<polyline" in svg and "<circle" in svg
                  and svg.count("<circle") == 3 and "<svg" in idx)
    except Exception:
        viz_ok = False
    # 2) api_discover：--list-known 必须列出 5 个方向；--discover 若本机无文档目录也能报错退出
    rc1, out1 = run_cmd([PY, os.path.join(HERE, "api_discover.py"), "--list-known"])
    ids = ["phonon", "elastic", "nmr", "tddft", "ts"]
    api_ok = rc1 == 0 and all(i in out1 for i in ids)
    # 3) cluster_adapter：三种调度器脚本语法自检 + 映射
    rc2, out2 = run_cmd([PY, os.path.join(HERE, "cluster_adapter.py"), "--self-check"])
    cluster_ok = rc2 == 0 and "slurm  bash -n: OK" in out2 and "pbs    bash -n: OK" in out2
    return record("P4 工具自检", viz_ok and api_ok and cluster_ok,
                  "viz=%s api=%s cluster=%s" % (viz_ok, api_ok, cluster_ok))


def check_package():
    bad = []
    for pat in ("*.pl", "*.pyc", "run.log", "run_manifest.json", "verify_report.json", "*.attempt*.log"):
        hits = glob.glob(os.path.join(SKILL_DIR, "**", pat), recursive=True)
        if hits:
            bad.append("%s×%d" % (pat, len(hits)))
    caches = [p for p in glob.glob(os.path.join(SKILL_DIR, "**", "__pycache__"), recursive=True)]
    if caches:
        bad.append("__pycache__×%d" % len(caches))
    nfiles = sum(len(files) for _, _, files in os.walk(SKILL_DIR))
    return record("包内零污染", not bad, "files=%d 污染=%s" % (nfiles, bad or "无"))


def check_versions():
    vers = {}
    with open(os.path.join(SKILL_DIR, "config.json"), "r", encoding="utf-8") as fh:
        vers["config.json"] = json.load(fh).get("version")
    with open(os.path.join(SKILL_DIR, "SKILL.md"), "r", encoding="utf-8") as fh:
        m = re.search(r"^version:\s*(\S+)", fh.read(), re.M)
        vers["SKILL.md"] = m.group(1) if m else None
    sys.path.insert(0, HERE)
    import verify_results
    import calibrate_ms2026
    import batch_run
    import copyscript_diff
    import result_summary
    import visualize_results
    import api_discover
    import cluster_adapter
    vers["verify_results"] = verify_results.VERSION
    vers["calibrate_ms2026"] = calibrate_ms2026.VERSION
    vers["batch_run"] = batch_run.VERSION
    vers["copyscript_diff"] = copyscript_diff.VERSION
    vers["result_summary"] = result_summary.VERSION
    vers["visualize_results"] = visualize_results.VERSION
    vers["api_discover"] = api_discover.VERSION
    vers["cluster_adapter"] = cluster_adapter.VERSION
    with open(os.path.join(HERE, "launch.py"), "r", encoding="utf-8") as fh:
        m = re.search(r'"skill_version":\s*"([^"]+)"', fh.read())
        vers["launch.py"] = m.group(1) if m else None
    vals = set(vers.values())
    return record("版本号一致", len(vals) == 1 and vals == {VERSION},
                  ", ".join("%s=%s" % kv for kv in vers.items()))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Materials Studio skill 一键自检门禁 (v%s)" % VERSION)
    ap.add_argument("--quick", action="store_true", help="跳过 preflight 与 perl -c（快速迭代）")
    ap.add_argument("--json-out", help="机器可读结果 JSON 路径")
    args = ap.parse_args(argv)

    print("=== Materials Studio automation selftest v%s (%s) ===" %
          (VERSION, datetime.datetime.now().isoformat(timespec="seconds")))
    check_compile()
    if not args.quick:
        check_preflight()
        check_plsyntax()
    check_metadata_and_spec()
    check_schema()
    check_verify_logic()
    check_plout_verdict()
    check_p3_tools()
    check_p4_tools()
    check_cli()
    check_package()
    check_versions()

    nfail = sum(1 for r in RESULTS if not r["ok"])
    print("\n合计 %d 项：PASS %d，FAIL %d" % (len(RESULTS), len(RESULTS) - nfail, nfail))
    print("结论：" + ("全绿，可交付/上架" if nfail == 0 else "存在 FAIL，先修复再继续"))
    if args.json_out:
        out = os.path.abspath(os.path.expanduser(args.json_out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"version": VERSION, "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
                       "results": RESULTS, "pass": nfail == 0}, fh, ensure_ascii=False, indent=2)
        print("JSON ->", out)
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
