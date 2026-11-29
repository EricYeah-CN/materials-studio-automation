#!/usr/bin/env python
# bin/copyscript_diff.py — v2.3.0 CopyScript 漂移检查（P3-5）
#
# 用途：把 GUI「Copy Script」导出的真实脚本与 skill 内置模板/案例做参数级对比，
#       输出 API 漂移报告——帮助 MS 2026 校准与 [VERIFY] 参数回填。
#
# 对比维度：
#   1. 模块/任务调用：Perl `Modules->Forcite->Energy->Run(...)` 与 Python
#      `Modules.Forcite.Energy.Run(...)` / `from MaterialsStudio import ...`
#   2. Settings 参数名：Perl `Quality => "Fine"`、Python `Quality="Fine"`
#   3. 自定义函数/属性方法：`$doc->PotentialEnergy` / `doc.PotentialEnergy`
#
# 用法：
#   # 导出脚本 vs 内置同名案例（默认按文件名匹配 perl_lib.py / templates/*.py）
#   python bin/copyscript_diff.py D:/gui_exports/02_forcite_energy.pl
#   # 导出脚本 vs 指定基线
#   python bin/copyscript_diff.py new.pl --baseline old.pl
#   # 对照 MS 2017 Scripting XML 校验参数名是否合法（权威来源）
#   python bin/copyscript_diff.py new.pl --api-xml "D:/.../Forcite.Scripting.xml"
#   # 输出机器可读报告
#   python bin/copyscript_diff.py new.pl --json-out drift.json
#
# 退出码：0=无漂移；1=发现漂移（报告已输出）；2=参数/读取错误。
# 注意：本工具做静态文本对比，不运行 MS、不消耗许可。

import argparse
import datetime
import glob
import json
import os
import re
import sys

VERSION = "2.3.0"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

# 提取 `Modules->Forcite->Energy->Run` 与 `Modules.Forcite.Energy.Run`
RE_MODULE = re.compile(r"Modules\s*(?:->|\.)\s*(\w+)\s*(?:->|\.)\s*(\w+)\s*(?:->|\.)\s*(\w+)")
# 提取 `Settings(...)` 调用内的参数名（Perl => 或 Python =），支持嵌套
RE_SETTINGS = re.compile(r"Settings\s*\(([^()]*)\)", re.I)
RE_KV_PERL = re.compile(r"([A-Za-z_]\w*)\s*=>")
RE_KV_PY = re.compile(r"([A-Za-z_]\w*)\s*=(?!=)")
# 提取属性/方法：`->PotentialEnergy` / `.PotentialEnergy`
# 用负向前瞻排除 `Modules->Forcite->...` 这类模块链（其后紧跟 -> 或 ( 的是方法/模块，不是属性）
RE_PROP = re.compile(r"(?:->|\.)\s*([A-Z][A-Za-z0-9_]{3,})(?![A-Za-z0-9_]|\s*(?:->|\(|\{))")

# 常见非 API 的方法名（文档对象/数据结构自带，不作为漂移信号）
NOISE = {"Save", "SaveAs", "Import", "Export", "Close", "CloseAll", "New", "Open",
         "FileName", "Name", "Count", "Length", "Value", "Items", "Item", "Get", "Set",
         "Forcite", "CASTEP", "DMol3", "DFTB", "Mesocite", "Reflex", "Modules", "Settings",
         "Energy", "Dynamics", "GeometryOptimization", "Run", "Analysis"}


def read_text(path):
    p = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(p):
        raise ValueError("文件不存在: %s" % p)
    with open(p, "r", encoding="utf-8-sig", errors="replace") as fh:
        return p, fh.read()


def parse_api(text):
    modules = sorted({"%s.%s.%s" % m for m in RE_MODULE.findall(text)})
    params = set()
    for block in RE_SETTINGS.findall(text):
        params.update(RE_KV_PERL.findall(block))
        params.update(RE_KV_PY.findall(block))
    props = sorted({x for x in RE_PROP.findall(text) if x not in NOISE})
    return {"modules": modules, "params": sorted(params), "props": props}


def baseline_for(path, explicit=None):
    """默认按导出脚本文件名与语言在内置案例里找基线：.pl → perl_lib.PERL_CASES，
    .py → templates/<base>.py。语言错配会产生大量伪漂移，故严格按扩展名优先。"""
    if explicit:
        return read_text(explicit)
    base = os.path.splitext(os.path.basename(path))[0]
    is_py = path.lower().endswith(".py")
    if not is_py:
        # Perl 导出：优先 perl_lib 的同名 Perl 案例（写法同源）
        sys.path.insert(0, os.path.join(SKILL_DIR, "templates"))
        try:
            import perl_lib
            if base in perl_lib.PERL_CASES:
                return "(perl_lib:%s)" % base, perl_lib.PERL_CASES[base]
        except Exception:
            pass
    else:
        p = os.path.join(SKILL_DIR, "templates", base + ".py")
        if os.path.isfile(p):
            return read_text(p)
    # 兜底：另一种语言的同名模板（仍可比对，但会标注）
    other = os.path.join(SKILL_DIR, "templates", base + ".py")
    if os.path.isfile(other):
        return read_text(other)
    raise ValueError("找不到基线：perl_lib['%s'] 与 templates/%s.py 均不存在，请用 --baseline 指定" %
                     (base, base))


def api_xml_params(xml_path, module_name=None):
    """从 <module>.Scripting.xml 提取合法参数名（粗粒度：所有 <property name=...>）。"""
    if not xml_path:
        return None
    _, text = read_text(xml_path)
    # MS 2017 Scripting XML 用 <keyword name="..."> 声明参数名
    names = set(re.findall(r"<keyword[^>]*\bname\s*=\s*[\"']([^\"']+)", text, re.I))
    names.update(re.findall(r"<(?:property|setting)[^>]*\bname\s*=\s*[\"']([^\"']+)", text, re.I))
    return sorted(names)


def diff_sets(a, b):
    """返回 (仅 a 有, 仅 b 有, 交集)。"""
    sa, sb = set(a), set(b)
    return sorted(sa - sb), sorted(sb - sa), sorted(sa & sb)


def report(src_path, src_api, base_path, base_api, xml_params=None):
    drift = {}
    for key, label in (("modules", "模块/任务调用"), ("params", "Settings 参数"), ("props", "属性/方法")):
        added, missing, common = diff_sets(base_api[key], src_api[key])
        drift[key] = {"label": label, "added_in_export": added,
                      "missing_in_export": missing, "common": common}
    if xml_params is not None:
        drift["xml_check"] = {"total_api_params": len(xml_params),
                              "export_not_in_xml": sorted(set(src_api["params"]) - set(xml_params)),
                              "baseline_not_in_xml": sorted(set(base_api["params"]) - set(xml_params))}
    n = sum(len(drift[k]["added_in_export"]) + len(drift[k]["missing_in_export"])
            for k in ("modules", "params", "props"))
    return {"schema": "copyscript-diff/v1", "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "source": src_path, "baseline": base_path, "has_drift": n > 0,
            "drift_count": n, "drift": drift}


def print_report(rep):
    print("=== CopyScript 漂移报告 v%s ===" % VERSION)
    print("导出脚本 : %s" % rep["source"])
    print("基线     : %s" % rep["baseline"])
    for key in ("modules", "params", "props"):
        d = rep["drift"][key]
        print("\n[%s]" % d["label"])
        print("  导出新增 : %s" % (", ".join(d["added_in_export"]) or "(无)"))
        print("  导出缺失 : %s" % (", ".join(d["missing_in_export"]) or "(无)"))
        print("  共有     : %s" % (", ".join(d["common"]) or "(无)"))
    if "xml_check" in rep["drift"]:
        x = rep["drift"]["xml_check"]
        print("\n[Scripting XML 校验]  API 参数=%d" % x["total_api_params"])
        print("  导出中不在 XML : %s" % (", ".join(x["export_not_in_xml"]) or "(无)"))
        print("  基线中不在 XML : %s" % (", ".join(x["baseline_not_in_xml"]) or "(无)"))
    print("\n结论：%s（漂移 %d 处）" %
          ("存在 API 漂移，需回填 [VERIFY] 参数" if rep["has_drift"] else "无漂移，与基线一致",
           rep["drift_count"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="CopyScript 导出脚本 vs 内置模板的 API 漂移检查 (v%s)" % VERSION)
    ap.add_argument("script", help="GUI Copy Script 导出的 .pl / .py")
    ap.add_argument("--baseline", help="基线脚本（默认按文件名自动匹配内置案例）")
    ap.add_argument("--api-xml", help="可选：<Module>.Scripting.xml，用于校验参数名合法性")
    ap.add_argument("--json-out", help="机器可读报告路径")
    args = ap.parse_args(argv)

    try:
        src_path, src_text = read_text(args.script)
        base_path, base_text = baseline_for(src_path, args.baseline)
        xml_params = api_xml_params(args.api_xml)
    except Exception as exc:
        print("[FATAL] %s" % exc, file=sys.stderr)
        return 2

    rep = report(src_path, parse_api(src_text), base_path, parse_api(base_text), xml_params)
    print_report(rep)
    if args.json_out:
        out = os.path.abspath(os.path.expanduser(args.json_out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        print("JSON ->", out)
    return 1 if rep["has_drift"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
