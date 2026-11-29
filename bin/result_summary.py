#!/usr/bin/env python
# bin/result_summary.py — v2.3.0 跨案例结果汇总（P2-1）
#
# 读取若干 workdir 下的 run_manifest.json + verify_report.json，按
# references/result.schema.json 的 summary_row 定义输出一张 CSV / JSON。
# 不同案例的关键指标字段不同，统一放进 key_metrics_json 列，避免伪造统一字段名。
#
# 用法：
#   python bin/result_summary.py --root ~/ms_automation_outputs --out ~/summary.csv
#   python bin/result_summary.py --workdir D:/runs/a D:/runs/b --json-out ~/summary.json
#
# 退出码：0=至少汇总到一行且无 ERROR 行；1=没有可汇总的报告；2=参数/读取错误。

import argparse
import csv
import glob
import json
import os
import sys

VERSION = "2.3.0"
COLUMNS = ["case", "workdir", "skill_version", "ms_version", "verdict", "converged",
           "elapsed_s", "input_sha256_json", "key_metrics_json"]


def find_workdirs(roots, maxdepth=4):
    """从给定根目录递归发现含 verify_report.json 的 workdir（不进入隐藏目录）。"""
    found = set()
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            continue
        for depth in range(maxdepth + 1):
            pattern = os.path.join(root, *(["*"] * depth + ["verify_report.json"]))
            for p in glob.glob(pattern):
                wd = os.path.dirname(p)
                if not any(part.startswith(".") for part in wd.replace("\\", "/").split("/")):
                    found.add(wd)
    return sorted(found)


def load_row(workdir):
    """返回一个 summary_row dict；报告损坏时返回带 verdict=ERROR 的行。"""
    vr = os.path.join(workdir, "verify_report.json")
    mf = os.path.join(workdir, "run_manifest.json")
    rep, man = {}, {}
    try:
        with open(vr, "r", encoding="utf-8-sig") as fh:
            rep = json.load(fh)
    except Exception as exc:
        rep = {"verdict": "ERROR", "errors": ["verify_report 读取失败: %s" % exc]}
    if os.path.isfile(mf):
        try:
            with open(mf, "r", encoding="utf-8-sig") as fh:
                man = json.load(fh)
        except Exception as exc:
            man = {"errors": ["manifest 读取失败: %s" % exc]}

    km = rep.get("key_metrics") or {}
    conv = rep.get("converged")
    return {
        "case": rep.get("case") or man.get("case") or os.path.basename(workdir),
        "workdir": workdir,
        "skill_version": man.get("skill_version", ""),
        "ms_version": man.get("ms_version", ""),
        "verdict": rep.get("verdict", "ERROR"),
        "converged": "true" if conv is True else ("false" if conv is False else "n/a"),
        "elapsed_s": rep.get("elapsed_s", man.get("elapsed_s", "")),
        "input_sha256_json": json.dumps(man.get("input_sha256", {}),
                                        ensure_ascii=False, sort_keys=True),
        "key_metrics_json": json.dumps(km, ensure_ascii=False, sort_keys=True),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="跨案例结果汇总 (v%s)" % VERSION)
    ap.add_argument("--workdir", nargs="*", default=[], help="直接给出含报告的 workdir")
    ap.add_argument("--root", nargs="*", default=[], help="递归发现报告的目录根")
    ap.add_argument("--depth", type=int, default=4, help="--root 递归深度（默认 4）")
    ap.add_argument("--out", help="CSV 输出路径（默认只打印）")
    ap.add_argument("--json-out", help="JSON 输出路径（可选）")
    args = ap.parse_args(argv)

    wds = set(os.path.abspath(os.path.expanduser(w)) for w in args.workdir)
    wds.update(find_workdirs(args.root, args.depth))
    if not wds:
        print("[summary] 未找到任何 verify_report.json；用 --workdir 或 --root 指定运行目录。",
              file=sys.stderr)
        return 1

    rows = [load_row(wd) for wd in sorted(wds)]
    if args.out:
        out = os.path.abspath(os.path.expanduser(args.out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(rows)
        print("[summary] CSV ->", out)
    if args.json_out:
        out = os.path.abspath(os.path.expanduser(args.json_out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        print("[summary] JSON ->", out)

    print("%-30s %-8s %-8s %s" % ("case", "verdict", "converged", "key_metrics"))
    print("-" * 100)
    for r in rows:
        print("%-30s %-8s %-8s %s" % (r["case"], r["verdict"], r["converged"],
                                      r["key_metrics_json"][:50]))
    print("-" * 100)
    n_pass = sum(1 for r in rows if r["verdict"] == "PASS")
    print("合计 %d 行：PASS %d，FAIL %d，ERROR %d"
          % (len(rows), n_pass,
             sum(1 for r in rows if r["verdict"] == "FAIL"),
             sum(1 for r in rows if r["verdict"] == "ERROR")))
    return 0 if n_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
