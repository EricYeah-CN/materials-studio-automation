#!/usr/bin/env python
# bin/api_discover.py — v2.3.0 量子性质扩展的 API 发现器（P4-1）
#
# 背景：SKILL.md 黄金纪律 #1 是「API 不靠猜」。P4-1 的五个方向（声子/弹性常数/
# NMR/TDDFT/过渡态）在 MS 2017 本地 scriptingapi 里的支持程度参差不齐：
# 有的有完整任务文档（Tools->VibrationalAnalysis），有的只在模块总览里出现任务名
# （CASTEP.ElasticConstants / DMol3.TSSearch），有的完全没有（NMR、TDDFT、Phonon）。
# 本工具把「本地文档里到底有什么」变成可复核的机读报告，而不是让模型凭记忆写 API。
#
# 用法：
#   python bin/api_discover.py --list-known              # 列出内置的 P4-1 方向清单与状态
#   python bin/api_discover.py --discover                # 扫本机 API 文档，生成报告
#   python bin/api_discover.py --keyword ElasticConstants # 查某关键词的文档出处与示例
#   python bin/api_discover.py --discover --json-out api_report.json --out report.md
#
# 退出码：0=完成；1=没找到 API 文档目录；2=参数错误。

import argparse
import datetime
import html
import json
import os
import re
import sys

VERSION = "2.3.0"

# P4-1 五个方向；status 是「设计意图」，实际支持度由 --discover 扫描结果判定。
KNOWN = [
    {
        "id": "phonon",
        "name": "声子 / 振动频率",
        "keywords": ["VibrationalAnalysis", "CalculateVibrations", "Hessian", "Phonon"],
        "intent": "Tools->VibrationalAnalysis->VibrationalAnalysis->Calculate($doc)（需文档含 Hessian）",
        "note": "MS2017 有完整任务文档；需先由 DMol3/CASTEP 频率任务产出 .hessian。"
                "严格声子色散（q 点）脚本 API 未见文档，别与振动分析混为一谈。",
    },
    {
        "id": "elastic",
        "name": "弹性常数",
        "keywords": ["ElasticConstants", "Elastic Constant", "Stress"],
        "intent": "Modules->CASTEP/DMol3/DFTB->ElasticConstants->Run($doc)",
        "note": "模块总览有任务名，但任务对象与设置无独立文档；"
                "历史 castep_elastic_amd32.csv 的 Cij 全为 n/a（未校准），必须 CopyScript 后再用。",
    },
    {
        "id": "nmr",
        "name": "NMR 屏蔽 / 化学位移",
        "keywords": ["NMR", "Shielding", "ChemicalShift"],
        "intent": "（无 MS2017 脚本 API 证据）",
        "note": "本机 scriptingapi 无 NMR 相关文档；只有 GUI 任务，脚本自动化的参数名"
                "必须在 GUI Copy Script 导出后才能确认。",
    },
    {
        "id": "tddft",
        "name": "TDDFT / 激发态",
        "keywords": ["TDDFT", "Excitation", "ExcitedState", "OpticalSpectrum"],
        "intent": "（无 MS2017 脚本 API 证据）",
        "note": "本机 scriptingapi 无 TDDFT 任务文档，仅在 deprecatedscriptingfunctionality.htm 里"
                "出现废弃的结果键名 TDDFT/OptimizationReport → TDDFTOptimizationReport；"
                "不能当可用 API 写进自动案例。",
    },
    {
        "id": "ts",
        "name": "过渡态搜索",
        "keywords": ["TSSearch", "TSConfirmation", "TSOptimization", "LinearSynchronousTransit"],
        "intent": "Modules->CASTEP/DMol3/VAMP->TSSearch->Run($doc)",
        "note": "模块总览明确列出 CASTEP/DMol3/VAMP 的 TSSearch 与 CASTEP 的 TSConfirmation，"
                "但任务参数无独立文档；反应路径需结构化学先验，不能盲跑。",
    },
]


def find_api_dir(explicit=None):
    """优先用显式路径，其次 config.json 的 ms2017.client/server，最后按 D 盘常见安装找。"""
    candidates = []
    if explicit:
        candidates.append(explicit)
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import common
        c = common.get_config()
        base = (c.get("ms2017") or {}).get("client") or (c.get("ms2017") or {}).get("server")
        if base:
            candidates.append(os.path.join(base, "share", "doc", "content", "scripting", "scriptingapi"))
    except Exception:
        pass
    candidates.append(r"D:\Materials Studio 2017\Materials Studio 17.1\share\doc\content\scripting\scriptingapi")
    candidates.append(r"C:\Program Files\Materials Studio 2017\share\doc\content\scripting\scriptingapi")
    for p in candidates:
        if p and os.path.isdir(p):
            return os.path.abspath(p)
    return None


def _plain(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        s = fh.read()
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def scan(api_dir, keywords, max_files=5):
    """扫描 <api_dir>/*.htm，返回命中关键词的文件与上下文摘录。"""
    hits = {}
    paths = [os.path.join(api_dir, f) for f in os.listdir(api_dir) if f.lower().endswith(".htm")]
    for p in paths:
        text = _plain(p)
        low = text.lower()
        for kw in keywords:
            if kw.lower() in low:
                m = re.search(re.escape(kw), text, re.I)
                snippet = text[max(0, m.start() - 100):m.start() + 180] if m else ""
                hits.setdefault(kw, []).append({
                    "file": os.path.basename(p),
                    "snippet": snippet[:280],
                })
    for kw in hits:
        hits[kw] = sorted(hits[kw], key=lambda d: (d["file"] != "apimodules.htm", d["file"]))[:max_files]
    return hits


def assess(status_map, keywords):
    """按命中文档的「性质」判定支持度，而不是只看命中数量。

    documented — 有以任务/工具命名的独立文档（如 apivibrationalanalysistask.htm、
                 apicalculatevibrations.htm），能据此写出可信的调用代码。
    named      — 只在模块总览 apimodules.htm / 通用属性文档出现任务名，无参数文档。
    deprecated — 只在 deprecated*.htm 出现（多半是废弃键名），不能当可用 API。
    none       — 本机文档无证据。
    """
    files = {h["file"] for v in status_map.values() for h in v}
    if not files:
        return "none"
    if all(f.lower().startswith("deprecated") for f in files):
        return "deprecated"
    generic = {"apimodules.htm", "apistress.htm", "apipressure.htm", "objresults.htm",
               "abtscripting.htm", "apiinsertfrom.htm", "apicalculate.htm"}
    core = set()
    for kw in keywords:
        core.add("api" + re.sub(r"[^a-z0-9]", "", kw.lower()) + ".htm")
    task_docs = {f for f in files if f.lower() not in generic and
                 (f.lower() in core or f.lower().startswith("apivibrational") or
                  f.lower().startswith("apicalculatevibrations"))}
    return "documented" if task_docs else "named"


def build_report(api_dir):
    rows = []
    for item in KNOWN:
        hits = scan(api_dir, item["keywords"])
        rows.append({
            "id": item["id"], "name": item["name"], "intent": item["intent"],
            "support": assess(hits, item["keywords"]), "hits": hits, "note": item["note"],
        })
    return {"version": VERSION, "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "api_dir": api_dir, "items": rows}


def render_md(rep):
    lines = ["# MS 2017 量子性质扩展：本地 API 发现报告", "",
             "生成时间：%s  " % rep["generated_at"],
             "扫描目录：`%s`  " % rep["api_dir"],
             "判定：`documented` = 有独立任务/示例文档；`named` = 仅模块总览/通用属性出现任务名；"
             "`deprecated` = 仅出现在废弃功能清单；`none` = 本机文档无证据（不可臆造 API）。", "",
             "| 方向 | 支持度 | 设计意图 | 命中文档 |", "|---|---|---|---|"]
    for r in rep["items"]:
        files = sorted({h["file"] for v in r["hits"].values() for h in v})
        lines.append("| %s | %s | `%s` | %s |" %
                     (r["name"], r["support"], r["intent"],
                      ", ".join("`%s`" % f for f in files[:5]) or "—"))
    lines += ["", "## 分方向说明与下一步", ""]
    for r in rep["items"]:
        lines.append("### %s — %s" % (r["name"], r["support"]))
        lines.append(r["note"])
        lines.append("")
        if r["support"] == "documented":
            lines.append("→ 可按本地文档示例写 Perl 案例，写完先跑 `pl_syntax.py`，再真机验证。")
        elif r["support"] == "named":
            lines.append("→ 先在 GUI 把参数点好并 **Copy Script**，用 `copyscript_diff.py` 对比参数名，"
                         "确认后写进 `perl_lib.py`；未验证前不得宣称真机通过。")
        elif r["support"] == "deprecated":
            lines.append("→ 只在废弃功能清单出现，说明接口已改名；若确需使用，请先查新键名并真机验证，"
                         "不要直接照抄废弃键名。")
        else:
            lines.append("→ 本机文档无证据，仅能作为 GUI 手动任务；不要写进自动案例库。")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="MS 脚本 API 发现器 (v%s)" % VERSION)
    ap.add_argument("--api-dir", help="scriptingapi 目录（默认自动探测本机 MS 2017）")
    ap.add_argument("--list-known", action="store_true", help="列出内置方向清单")
    ap.add_argument("--discover", action="store_true", help="扫描文档生成支持度报告")
    ap.add_argument("--keyword", help="查单个关键词的命中文档与摘录")
    ap.add_argument("--json-out", help="JSON 报告路径")
    ap.add_argument("--out", help="Markdown 报告路径")
    args = ap.parse_args(argv)

    if args.list_known:
        for k in KNOWN:
            print("%-10s %-24s kw=%s" % (k["id"], k["name"], ",".join(k["keywords"][:3])))
            print("          意图: %s" % k["intent"])
        return 0
    if not args.discover and not args.keyword:
        ap.print_help()
        return 0

    api = find_api_dir(args.api_dir)
    if not api:
        print("[api] 本机未找到 scriptingapi 文档目录；用 --api-dir 指定。", file=sys.stderr)
        return 1
    print("[api] 扫描目录: %s" % api)
    if args.keyword:
        hits = scan(api, [args.keyword])
        data = {"version": VERSION, "keyword": args.keyword, "hits": hits}
        for kw, items in hits.items():
            print("%s: %d 处" % (kw, len(items)))
            for it in items:
                print("  %s :: %s" % (it["file"], it["snippet"][:150]))
        if args.json_out:
            with open(os.path.abspath(os.path.expanduser(args.json_out)), "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            print("[api] JSON ->", args.json_out)
        return 0

    rep = build_report(api)
    md = render_md(rep)
    if args.out:
        p = os.path.abspath(os.path.expanduser(args.out))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(md)
        print("[api] Markdown ->", p)
    if args.json_out:
        p = os.path.abspath(os.path.expanduser(args.json_out))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        print("[api] JSON ->", p)
    if not args.out and not args.json_out:
        print(md)
    for r in rep["items"]:
        print("[api] %-10s %s" % (r["id"], r["support"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
