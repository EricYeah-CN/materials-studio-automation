# 23_morphology_growth.py — Morphology 生长形貌（GrowthMorphology：附着能 / 生长扇区预测晶习）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：GrowthMorphology 运行期也可能延迟落盘，故优先从结果对象的
#   StudyTable 文档按列名读取（mphHKLIndex / mphProcArea，面积%）；.std 仅作兜底。
#   本机真机（NaCl.cif）：生长形貌 {100} 占 100%（立方体）。
#
# 运行： python bin/launch.py --script templates/23_morphology_growth.py --workdir outputs/run23 -- NaCl.cif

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
                        out.append((cur[0], float(cur[-1])))
                    except ValueError:
                        pass
                cur = []
    out.sort(key=lambda t: -t[1])
    return out


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "morphology_growth.csv")
    rows = [("structure", "status", "n_facets", "top_facet", "top_area_pct",
             "second_facet", "second_area_pct", "std")]

    for name in inputs:
        status, n, f1, a1, f2, a2, std = "n/a", "n/a", "n/a", "n/a", "n/a", "n/a", "n/a"
        res = None
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            res = Modules.Morphology.GrowthMorphology.Run(doc,                          # [VERIFY]
                Settings(Quality="Coarse", CurrentForcefield="COMPASS"))
            base = os.path.splitext(os.path.basename(doc.Name))[0]
            std = os.path.join(workdir, base + ".std")
            if not os.path.exists(std):
                status = "no_std"
            else:
                # 优先从结果对象的 StudyTable 读（hkl + % 总面族面积 mphProcArea）
                facets, pcts = [], []
                st = getattr(res, "StudyTable", None)                                   # [VERIFY]
                if st is not None:
                    nrows = getattr(st, "RowCount", 0)
                    for r in range(nrows):
                        hkl = st.Cell(r, "mphHKLIndex")                                  # [VERIFY]
                        pa = st.Cell(r, "mphProcArea")                                   # [VERIFY]
                        if hkl is not None and pa is not None:
                            facets.append(str(hkl))
                            pcts.append(float(pa))
                # 兜底：解析 .std
                if not facets and os.path.exists(std):
                    fac = parse_std_facets(std)
                    facets = [t[0] for t in fac]
                    pcts = [t[1] for t in fac]
                n = len(facets)
                if n:
                    order = sorted(range(n), key=lambda i: -pcts[i])
                    f1, a1 = facets[order[0]], f"{pcts[order[0]]:.3f}"
                    if n > 1:
                        f2, a2 = facets[order[1]], f"{pcts[order[1]]:.3f}"
                    status = "ok"
                else:
                    status = "no_facets"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, n, f1, a1, f2, a2, std))
        print(f"[23] {name} -> {status} facets={n} top={f1}({a1}%)")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[23] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
