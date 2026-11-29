#!/usr/bin/env python
# bin/calibrate_ms2026.py — v2.3.0 MS 2026 路径探测与校准门禁（版本随 skill 同步）
#
# 本机没有 MS 2026，config.json 里的 2026 路径全是 [VERIFY] 推测值，templates/*.py
# 的 API 名也未经 CopyScript 校准。本工具做三件「可在本机完成」的事：
#   1. --probe            自动探测注册表/磁盘上的真实 2026 安装；
#   2. --write-config     把探测结果回填 config.json（原文件备份到用户目录）；
#   3. --list-verify      列出 .py 模板中所有 [VERIFY] 位置，作为 CopyScript 清单。
# 真机校验必须由人在装有 MS 2026 的机器上完成，再用 --mark-calibrated 留下证据；
# launch.py 检测到校准标记前会阻断 .py 分支（--allow-uncalibrated 仅调试用）。

import argparse
import datetime
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from common import CALIB_DIR, CALIB_MARK, calibration_status, get_config  # noqa: E402

VERSION = "2.3.0"


def do_probe(cfg):
    cands = cfg.probe_ms2026()
    if not cands:
        print("[probe] 未探测到 MS 2026 安装。可通过 MS2026_HOME 环境变量或 config.json 指定。")
        return []
    print("[probe] 探测到 %d 个候选：" % len(cands))
    for i, c in enumerate(cands):
        print("  [%d] home      : %s  (source=%s)" % (i, c["home"], c["source"]))
        print("      server    : %s" % (c["server"] or "(未找到)"))
        print("      python    : %s" % (c["python"] or "(未找到)"))
        print("      module    : %s" % (c["python_module_path"] or "(未找到)"))
    return cands


def do_write_config(cfg, index):
    cands = cfg.probe_ms2026()
    if not cands:
        sys.exit("[FATAL] 没有可写入的候选安装，先运行 --probe")
    if index >= len(cands):
        sys.exit("[FATAL] --index %d 越界（共 %d 个候选）" % (index, len(cands)))
    cand = cands[index]
    os.makedirs(CALIB_DIR, exist_ok=True)
    backup = os.path.join(CALIB_DIR, "config.json.bak.%s" %
                          datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    with open(os.path.join(ROOT, "config.json"), "r", encoding="utf-8") as fh:
        data = json.load(fh)
    with open(backup, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    data.setdefault("ms2026", {})
    for key in ("home", "server", "python", "python_module_path"):
        if cand[key]:
            data["ms2026"][key] = cand[key]
    with open(os.path.join(ROOT, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("[write-config] 已写入 config.json 的 ms2026 段（候选 [%d]）" % index)
    print("[write-config] 原配置备份:", backup)
    print("[write-config] 注意：路径对 ≠ API 已校准，仍需 --list-verify + CopyScript + 真机证据。")


def do_list_verify(limit):
    files = sorted(glob.glob(os.path.join(ROOT, "templates", "*.py")))
    total, listed = 0, 0
    for path in files:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        hits = [(i + 1, ln.strip()) for i, ln in enumerate(lines) if "[VERIFY]" in ln]
        if not hits:
            continue
        total += len(hits)
        print("\n%s  (%d 处)" % (os.path.basename(path), len(hits)))
        for no, text in hits[:limit]:
            print("  L%-4d %s" % (no, text[:120]))
        if len(hits) > limit:
            print("  ... 省略 %d 处" % (len(hits) - limit))
    print("\n合计 %d 个 .py 模板中 %d 处 [VERIFY]（MS 2026 API 未核实）" % (len(files), total))


def do_mark_calibrated(evidence, case, notes):
    evidence = os.path.abspath(evidence)
    if not os.path.isfile(evidence) or os.path.getsize(evidence) == 0:
        sys.exit("[FATAL] --evidence 必须是非空文件（例如真机日志/verify_report.json）：%s" % evidence)
    os.makedirs(CALIB_DIR, exist_ok=True)
    data = {
        "version": VERSION,
        "calibrated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "case": case or "(未指定)",
        "evidence_file": evidence,
        "notes": notes or "",
    }
    with open(CALIB_MARK, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    print("[mark] 已写校准标记:", CALIB_MARK)
    print("[mark] 注意：标记只表示「有人留下了证据」，launch.py 仍会对每次运行做结果判据。")


def main():
    ap = argparse.ArgumentParser(description="MS 2026 路径探测与校准门禁 (v%s)" % VERSION)
    ap.add_argument("--probe", action="store_true", help="探测注册表/磁盘上的 MS 2026 安装")
    ap.add_argument("--write-config", action="store_true", help="把探测到的候选写入 config.json")
    ap.add_argument("--index", type=int, default=0, help="--write-config 使用的候选编号（默认 0）")
    ap.add_argument("--list-verify", action="store_true", help="列出 .py 模板中的 [VERIFY] 位置")
    ap.add_argument("--per-file", type=int, default=5, help="--list-verify 每文件最多显示几处（默认 5）")
    ap.add_argument("--status", action="store_true", help="显示当前校准状态")
    ap.add_argument("--mark-calibrated", action="store_true", help="用真机证据写校准标记")
    ap.add_argument("--evidence", default=None, help="真机证据文件路径（非空日志或 verify_report.json）")
    ap.add_argument("--case", default=None, help="用于校准的案例名")
    ap.add_argument("--notes", default=None, help="校准备注")
    args = ap.parse_args()

    cfg = get_config()
    did = False
    if args.probe:
        do_probe(cfg)
        did = True
    if args.write_config:
        do_write_config(cfg, args.index)
        did = True
    if args.list_verify:
        do_list_verify(args.per_file)
        did = True
    if args.status:
        st = calibration_status()
        print("[status] ok=%s  reason=%s" %
              (st["ok"], st.get("reason") or st.get("data", {}).get("evidence_file", "")))
        did = True
    if args.mark_calibrated:
        if not args.evidence:
            sys.exit("[FATAL] --mark-calibrated 需要 --evidence <非空文件>")
        do_mark_calibrated(args.evidence, args.case, args.notes)
        did = True
    if not did:
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
