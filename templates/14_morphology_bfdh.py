# 14_morphology_bfdh.py — Morphology BFDH 晶体形貌预测（平衡晶习 / 面族面积）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：产物是 <base>.std（study table，
#   每行一个面族：hkl / Multiplicity / dhkl / Distance / 面积 / 面积%）。
#   NaCl 典型结果：{111} 77.6%、{200} 22.4%。
#
# 运行： python bin/launch.py --script templates/14_morphology_bfdh.py --workdir outputs/run14 -- NaCl.cif

import os, re, sys
from MaterialsStudio import *   # [VERIFY]

VALUE_RE = re.compile(r"<value[^>]*>([^<]*)</value>")


def parse_std_facets(path):
    """返回 [(hkl, area_pct), ...]（按面积% 降序）。"""
    out, cur = [], []
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            if "<system" in line:
                cur = []
                continue
            m = VALUE_RE.search(line)
            if m:
                cur.append(m.group(1))
                continue
            if "</system>" in line:
                if len(cur) >= 6:
                    try:
                        out.append((cur[0], float(cur[5])))
                    except ValueError:
                        pass
                cur = []
    out.sort(key=lambda t: -t[1])
    return out


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "morphology_bfdh.csv")

    rows = [("structure", "status", "n_facets", "top_facet", "top_area_pct",
             "second_facet", "second_area_pct")]
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
        Modules.Morphology.BFDH.Run(doc)                                                 # [VERIFY]
        base = os.path.splitext(os.path.basename(doc.Name))[0]                           # [VERIFY]
        std = os.path.join(workdir, base + ".std")
        if not os.path.exists(std):
            rows.append((name, "no_std", "n/a", "n/a", "n/a", "n/a", "n/a"))
            continue
        fac = parse_std_facets(std)
        if not fac:
            rows.append((name, "no_facets", "n/a", "n/a", "n/a", "n/a", "n/a"))
            continue
        f1, a1 = fac[0]
        f2, a2 = fac[1] if len(fac) > 1 else ("n/a", "n/a")
        rows.append((name, "ok", len(fac), f1.strip(), f"{a1:.3f}",
                     f2.strip() if isinstance(f2, str) else f2,
                     f"{a2:.3f}" if isinstance(a2, float) else a2))
        print(f"[14] {name}: {len(fac)} facets, top {f1.strip()} = {a1:.2f}%")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[14] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
