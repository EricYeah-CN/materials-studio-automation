#!/usr/bin/env python
# bin/verify_results.py — v2.3.0 结果判据（P0-1；版本随 skill 同步）
#
# 背景：MS / RunMatScript 没有 BLKSTAT，且 rc=0 不代表计算成功（v1.4.0 曾把
# CASTEP 的 O 原子参考能 -2040.902 eV 误当主胞总能）。本模块把 SKILL.md 里
# 「退出码 0 + 产物存在 + 无异常 + 关键数值有效」这条纪律变成可执行检查。
#
# 判据（按优先级）：
#   1. 子进程 rc 必须为 0；
#   2. 运行日志不得含致命错误标记（SIGILL / Perl 语法 / Gateway 失败等）；
#   3. 案例日志输出成功标志，例如 [02] / [04b] / [hello]；
#   4. 对有结果 CSV 的案例：文件存在、表头齐、至少一行、指定数值字段可解析、
#      status / converged 类字段不表示失败。
#
# 用法：
#   python bin/verify_results.py --case 02_forcite_energy --workdir outputs/run1 --log outputs/run1/run.log
#   python bin/verify_results.py --workdir outputs/run1 --case 02_forcite_energy --json-out r.json
#   python bin/verify_results.py --list-specs
#
# 退出码：0=PASS，1=FAIL，2=无法判定（未知案例且无 spec/日志）。
# launch.py 跑完会自动调用本模块并把报告写到 <workdir>/verify_report.json。

import argparse
import csv
import datetime
import glob
import json
import math
import os
import re
import sys

VERSION = "2.3.0"

# 日志中一旦出现即判失败的标记（大小写敏感/不敏感混合处理）
FATAL_TOKENS = (
    "couldn't read perl script",
    "illegal instruction",
    "forrtl severe",
    "dartloader",
    "runtime error",
    "perl script failed",
    "unhandled exception",
    "gateway initialization failed",
    "materials studio error",
    "out of memory",
    "license error",
)

# status 字段里这些子串表示失败（ok_no_bonds / module_engine_ok 等以 ok 开头的例外）
BAD_STATUS_TOKENS = (
    "no_", "fail", "error", "skip", "n/a", "missing", "unsupported",
    "aborted", "died", "not_available", "none", "unknown",
)

TRUE_TOKENS = {"1", "yes", "true", "ok", "converged", "success", "y"}
FALSE_TOKENS = {"0", "0.0", "no", "false", "n/a", "na", "", "none", "not_converged"}

# case -> 校验规格
#   csv          结果 CSV 文件名（相对 workdir）
#   numeric      必须可解析为有限数的字段（所有数据行）
#   numeric_any  备选字段组（任一组全字段可解析即可）
#   flags        布尔型字段，真才算收敛（1/Yes/true/converged）
#   status       是否检查 status 字段（默认 True）
#   min_rows     最少数据行数（默认 1）
#   stdout       期望在日志中出现的成功标志（默认由 case 名推导）
#   artifacts    可选产物 glob（缺失只记 warning，不判 FAIL）
SPEC = {
    "hello": {"stdout": "[hello]", "artifacts": ["Methane.xsd"]},
    "zz_make_box": {"stdout": "[box]", "artifacts": ["Ethanol_box.xsd"]},
    "01_forcite_geoopt": {"stdout": "[01]", "artifacts": []},
    "02_forcite_energy": {
        "csv": "energy_report.csv",
        "numeric_any": [["total_energy_kcal_per_mol"], ["total_energy"]],
    },
    "03_forcite_md": {"stdout": "[03]", "artifacts": []},
    "04_castep_geoopt": {
        "csv": "castep_geoopt.csv", "numeric": ["final_energy_eV"],
        "flags": ["converged"], "artifacts": ["*.castep"],
    },
    "05_castep_energy": {
        "csv": "castep_energy.csv", "numeric": ["final_energy_eV"],
        "artifacts": ["*.castep"],
    },
    "06_dmol3_geoopt": {
        "csv": "dmol3_geoopt.csv", "numeric": ["last_ef_Ha"],
        "flags": ["scf_converged", "geom_converged"], "artifacts": ["*.outmol"],
    },
    "07_dftb_calc": {"csv": "dftb_calc.csv", "numeric": ["total_energy_kcal"]},
    "08_build_crystal": {"stdout": "[08]", "artifacts": []},
    "09_conformer_scan": {
        "csv": "torsion_scan.csv",
        "numeric": ["angle_deg", "energy_kcal_per_mol"], "min_rows": 2,
    },
    "10_batch_studytable": {"stdout": "[10]", "artifacts": ["*.std"]},
    "04b_castep_geoopt_amd32": {
        "csv": "castep_geoopt_amd32.csv", "numeric": ["final_energy_eV"],
        "flags": ["converged"], "artifacts": ["*.castep"],
    },
    "05b_castep_energy_amd32": {
        "csv": "castep_energy_amd32.csv", "numeric": ["final_energy_eV"],
        "artifacts": ["*.castep"],
    },
    "06b_dmol3_energy_amd32": {
        "csv": "dmol3_energy_amd32.csv", "numeric": ["last_ef_Ha"],
        "flags": ["scf_converged"], "artifacts": ["*.outmol"],
    },
    "06c_dmol3_geoopt_amd32": {
        "csv": "dmol3_geoopt_amd32.csv", "numeric": ["last_ef_Ha"],
        "flags": ["scf_converged", "geom_converged"], "artifacts": ["*.outmol"],
    },
    "07b_dftb_energy_amd32": {
        "csv": "dftb_energy_amd32.csv", "numeric": ["total_energy_kcal"],
    },
    "07c_dftb_geoopt_amd32": {
        "csv": "dftb_geoopt_amd32.csv", "numeric": ["total_energy_kcal"],
        "flags": ["converged"],
    },
    "11_forcite_mechprops": {
        "csv": "forcite_mechprops.csv",
        "numeric": ["C11_GPa", "C12_GPa", "C44_GPa", "bulk_K_GPa", "shear_G_GPa", "young_E_GPa"],
    },
    "12_forcite_md_traj_analysis": {
        "csv": "forcite_md_traj.csv",
        "numeric": ["frames", "analysis_rows", "E_min_kcal", "E_max_kcal"],
    },
    "13_reflex_powder_xrd": {
        "csv": "reflex_powder.csv",
        "numeric": ["n_points", "peak_2theta_deg", "peak_intensity"],
    },
    "14_morphology_bfdh": {
        "csv": "morphology_bfdh.csv", "numeric": ["n_facets", "top_area_pct"],
    },
    "15_struct_geom_analysis": {
        "csv": "struct_geom.csv",
        "numeric": ["atoms", "bonds", "min_bond_A", "max_bond_A", "mean_bond_A"],
    },
    "16_forcite_forcefield_screen": {
        "csv": "forcite_ff_screen.csv", "numeric": ["energy_kcal"],
    },
    "17_zeolite_substitution": {
        "csv": "zeolite_substitution.csv", "numeric": ["al_substituted", "energy_kcal"],
    },
    "18_forcite_cohesive_energy_density": {
        "csv": "forcite_ced.csv",
        "numeric": ["cohesive_energy_density", "solubility_parameter"],
    },
    "19_forcite_npt_dynamics": {
        "csv": "forcite_npt_md.csv", "numeric": ["frames", "vol_a_A"],
    },
    "20_forcite_analysis_rdf": {
        "csv": "forcite_rdf.csv", "numeric": ["points", "first_peak_r", "first_peak_g"],
    },
    "21_forcite_mechanical_properties": {
        "csv": "forcite_mech.csv", "numeric": ["bulk_modulus_GPa", "shear_modulus_GPa"],
    },
    "22_sorption_fixed_pressure": {
        "csv": "sorption_fp.csv", "numeric": ["loading_mol_per_uc"],
    },
    "23_morphology_growth": {
        "csv": "morphology_growth.csv", "numeric": ["n_facets", "top_area_pct"],
    },
    "24_vamp_geometry_optimization": {
        "csv": "vamp_geoopt.csv", "numeric": ["final_energy_eV"],
    },
    "25_dmol3_dos_amd32": {
        "csv": "dmol3_dos_amd32.csv", "numeric": ["Ef_Ha", "dos_points"],
    },
    "26_castep_bandstructure_amd32": {
        "csv": "castep_bandstructure_amd32.csv",
        "numeric": ["n_kpoints", "n_bands", "fermi_eV"],
    },
    "27_castep_band_gap_amd32": {
        "csv": "castep_band_gap_amd32.csv", "numeric": ["band_gap_eV", "vbm_eV", "cbm_eV"],
    },
}


def _is_finite_number(value):
    try:
        v = float(str(value).strip())
        return math.isfinite(v)
    except (TypeError, ValueError):
        return False


def _status_ok(value):
    s = str(value or "").strip().lower()
    if not s:
        return False
    if s.startswith("ok") or s.endswith("_ok") or "_ok_" in s:
        return True
    return not any(tok in s for tok in BAD_STATUS_TOKENS)


def _flag_ok(value):
    s = str(value or "").strip().lower()
    if s in TRUE_TOKENS:
        return True
    if s in FALSE_TOKENS or _is_finite_number(s) and float(s) == 0.0:
        return False
    return _is_finite_number(s) and float(s) > 0.0


def _case_tag(case):
    if case == "zz_make_box":
        return "[box]"
    return "[" + (case or "").split("_", 1)[0] + "]"


def _scan_fatal(text, errors, label):
    low = text.lower()
    for tok in FATAL_TOKENS:
        if tok in low:
            errors.append("%s含致命错误标记: %s" % (label, tok))
            break


def _read_log(log_path, errors):
    if not log_path or not os.path.isfile(log_path):
        errors.append("缺少运行日志，无法核对 stdout 成功标志: %s" % (log_path or "(未指定)"))
        return ""
    with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    _scan_fatal(text, errors, "日志")
    return text


def _gather_script_output(workdir, case, errors):
    """[v2.2.0] RunMatScript 把脚本 print() 写到 <case>.pl.out，而子进程捕获的
    stdout（run.log）恒为 0 字节。若只看 run.log，成功标志与致命错误检查会被
    静默跳过——这是假绿。这里按「同名优先 + 通配兜底」收集所有 *.pl.out /
    *.py.out 文本，并同样做致命错误扫描。"""
    patterns = ([case + ".pl.out", case + ".py.out"] if case else []) + [
        "*.pl.out", "*.py.out"]
    parts, seen = [], set()
    for pat in patterns:
        for p in sorted(glob.glob(os.path.join(workdir, pat))):
            ap = os.path.abspath(p)
            if ap in seen:
                continue
            seen.add(ap)
            try:
                with open(p, "r", encoding="utf-8", errors="replace") as fh:
                    parts.append(fh.read())
            except OSError:
                pass
    text = "\n".join(parts)
    if text:
        _scan_fatal(text, errors, "脚本输出")
    return text


def _check_csv(case, workdir, spec, errors, metrics):
    fname = spec.get("csv")
    path = os.path.join(workdir, fname) if not os.path.isabs(fname) else fname
    if not os.path.isfile(path):
        errors.append("结果 CSV 缺失: %s" % path)
        return
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except Exception as exc:
        errors.append("结果 CSV 读取失败 %s: %s" % (path, exc))
        return
    rows = [r for r in rows if any((v or "").strip() for v in r.values())]
    min_rows = int(spec.get("min_rows", 1))
    if len(rows) < min_rows:
        errors.append("结果 CSV 数据行不足: %d < %d (%s)" % (len(rows), min_rows, fname))
        return

    fields = set()
    for r in rows:
        fields.update(k.strip() for k in r.keys() if k)
    numeric_fields = list(spec.get("numeric") or [])
    if spec.get("numeric_any") and not numeric_fields:
        numeric_fields = []
        for group in spec["numeric_any"]:
            if all(g in fields for g in group):
                numeric_fields = group
                break
        if not numeric_fields:
            errors.append("结果 CSV 缺少备选数值字段，期望其一: %s" %
                          " / ".join(",".join(g) for g in spec["numeric_any"]))
            return
    missing = [f for f in numeric_fields if f not in fields]
    if missing:
        errors.append("结果 CSV 缺少字段: %s (%s)" % (",".join(missing), fname))
        return

    for i, row in enumerate(rows, start=2):
        for f in numeric_fields:
            v = (row.get(f) or "").strip()
            if not _is_finite_number(v):
                errors.append("第 %d 行数值字段 %s 无效: %r" % (i, f, v))
        if spec.get("status", True) and "status" in fields:
            v = (row.get("status") or "").strip()
            if not _status_ok(v):
                errors.append("第 %d 行 status 表示失败: %r" % (i, v))
        for f in (spec.get("flags") or []):
            if f in fields:
                v = (row.get(f) or "").strip()
                if not _flag_ok(v):
                    errors.append("第 %d 行收敛标志 %s 未通过: %r" % (i, f, v))

    # 汇总首行关键数值，便于报告/横向比较
    metrics["csv"] = fname
    metrics["rows"] = len(rows)
    for f in numeric_fields:
        v = (rows[0].get(f) or "").strip()
        if _is_finite_number(v):
            metrics[f] = float(v)
    for f in (spec.get("flags") or []):
        if f in fields:
            metrics[f] = _flag_ok(rows[0].get(f))


def verify_case(case, workdir, log=None, rc=0, require_log=False,
                elapsed_s=None, manifest=None):
    """返回校验报告 dict。verdict: PASS / FAIL。

    v2.1.0：报告挂到 result.schema.json，并给出 converged / key_metrics /
    elapsed_s，使不同案例的报告能直接横向汇总。
    """
    errors, warnings, checks = [], [], []
    metrics = {}
    spec = SPEC.get(case)
    workdir = os.path.abspath(workdir or ".")

    if not os.path.isdir(workdir):
        errors.append("工作目录不存在: %s" % workdir)
    if rc is not None and int(rc) != 0:
        errors.append("引擎退出码非 0: rc=%s" % rc)

    log_text = ""
    if spec or require_log or log:
        if log and os.path.isfile(log):
            log_text = _read_log(log, errors)
        elif require_log:
            errors.append("运行日志缺失: %s" % (log or "(未指定)"))
        # [v2.2.0] 合并 RunMatScript 的脚本 stdout（<case>.pl.out）。
        # run.log 只捕获引擎启动输出（通常 0 字节），脚本 print() 全落在 *.pl.out，
        # 不合并会令成功标志/致命错误检查形同虚设。
        script_out = _gather_script_output(workdir, case, errors)
        if script_out:
            log_text = (log_text + "\n" if log_text else "") + script_out

    if spec:
        checks.append("spec=%s" % case)
        tag = spec.get("stdout") or _case_tag(case)
        if tag not in log_text:
            errors.append("日志缺少成功标志 %s（run.log + *.pl.out 均未出现）" % tag)
        if spec.get("csv"):
            _check_csv(case, workdir, spec, errors, metrics)
        for pat in (spec.get("artifacts") or []):
            if not glob.glob(os.path.join(workdir, pat)):
                warnings.append("未找到可选产物: %s" % pat)
    else:
        checks.append("spec=generic(未知案例，仅通用检查)")
        warnings.append("案例 %s 未登记校验规格；只检查 rc/日志致命错误，建议补 SPEC" % case)

    # 收敛标志：只要 spec 声明过 flags，就以全部 flags 为真作为收敛；未声明则为未知
    flags = [f for f in (spec or {}).get("flags", []) if f in metrics]
    converged = (all(bool(metrics[f]) for f in flags) if flags else None)

    # 关键指标：数值型指标（排除纯计数 rows），供跨案例汇总
    key_metrics = {k: v for k, v in metrics.items()
                   if k != "rows" and isinstance(v, (int, float)) and math.isfinite(v)}

    return {
        "schema": "result.schema.json#/definitions/verify_report",
        "case": case,
        "workdir": workdir,
        "verdict": "FAIL" if errors else "PASS",
        "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "launch_rc": rc,
        "elapsed_s": elapsed_s if elapsed_s is not None else (manifest or {}).get("elapsed_s"),
        "converged": converged,
        "key_metrics": key_metrics,
        "spec": spec is not None,
        "checks": checks,
        "metrics": metrics,
        "errors": errors,
        "warnings": warnings,
    }


def print_report(rep):
    print("[verify] %s : %s" % (rep["case"] or "(未指定)", rep["verdict"]))
    for c in rep["checks"]:
        print("  check :", c)
    if rep["metrics"]:
        print("  metrics:", json.dumps(rep["metrics"], ensure_ascii=False, sort_keys=True))
    for w in rep["warnings"]:
        print("  WARN  :", w)
    for e in rep["errors"]:
        print("  ERROR :", e)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Materials Studio 结果判据校验 (v%s)" % VERSION)
    ap.add_argument("--case", default=None, help="案例名（对应 launch.py --case）")
    ap.add_argument("--workdir", default=".", help="运行工作目录（默认当前目录）")
    ap.add_argument("--log", default=None, help="运行日志路径（默认 <workdir>/run.log）")
    ap.add_argument("--rc", type=int, default=0, help="引擎退出码（默认 0）")
    ap.add_argument("--json-out", default=None, help="JSON 报告路径（默认 <workdir>/verify_report.json）")
    ap.add_argument("--no-json", action="store_true", help="不写 JSON 报告")
    ap.add_argument("--list-specs", action="store_true", help="列出已登记校验规格的案例后退出")
    args = ap.parse_args(argv)

    if args.list_specs:
        for name in sorted(SPEC):
            print("%-40s %s" % (name, SPEC[name].get("csv") or "(stdout only)"))
        print("共 %d 个案例已登记校验规格" % len(SPEC))
        return 0

    log = args.log or os.path.join(os.path.abspath(args.workdir), "run.log")
    rep = verify_case(args.case, args.workdir, log=log, rc=args.rc, require_log=False)
    print_report(rep)
    if not args.no_json:
        out = args.json_out or os.path.join(os.path.abspath(args.workdir), "verify_report.json")
        try:
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=2)
            print("[verify] JSON 报告:", out)
        except Exception as exc:
            print("[verify] 写 JSON 报告失败: %s" % exc, file=sys.stderr)

    if rep["verdict"] == "FAIL":
        return 1
    if not rep["spec"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
