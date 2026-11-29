# 13_reflex_powder_xrd.py — Reflex 粉末 X 射线衍射模拟（Cu Kα1 = 1.54178 Å）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：产物是 <base>.xcd（XCD 2D 图表，Points 是
#   2θ/强度点对）；2017 起默认 2θ 范围 5–45°、步长 0.05° → 801 个点。
#   注意 XCD 里可能有两条曲线（模拟谱 + 差值/背景），取第一条。
#
# 运行： python bin/launch.py --script templates/13_reflex_powder_xrd.py --workdir outputs/run13 -- NaCl.cif

import os, re, sys
from MaterialsStudio import *   # [VERIFY]

POINT_RE = re.compile(r'<POINT_2D\s+XY="([-\d.eE+]+),([-\d.eE+]+)"')


def parse_xcd(path):
    """取 XCD 第一条曲线的 (2θ, 强度) 点列。"""
    xs, ys, series = [], [], 0
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            if "<SERIES_2D" in line:
                series += 1
                continue
            if series >= 2:
                break
            m = POINT_RE.search(line)
            if m:
                xs.append(float(m.group(1)))
                ys.append(float(m.group(2)))
    return xs, ys


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "reflex_powder.csv")

    rows = [("structure", "status", "n_points", "peak_2theta_deg", "peak_intensity",
             "two_theta_min", "two_theta_max")]
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
        Modules.Reflex.PowderDiffraction.Run(doc)                                        # [VERIFY]
        base = os.path.splitext(os.path.basename(doc.Name))[0]                           # [VERIFY]
        xcd = os.path.join(workdir, base + ".xcd")
        if not os.path.exists(xcd):
            rows.append((name, "no_xcd", "n/a", "n/a", "n/a", "n/a", "n/a"))
            continue
        xs, ys = parse_xcd(xcd)
        if not xs:
            rows.append((name, "no_points", "n/a", "n/a", "n/a", "n/a", "n/a"))
            continue
        peak = max(range(len(ys)), key=lambda i: ys[i])
        rows.append((name, "ok", len(xs), f"{xs[peak]:.4f}", f"{ys[peak]:.1f}",
                     xs[0], xs[-1]))
        print(f"[13] {name}: {len(xs)} pts, peak 2θ={xs[peak]:.2f}° I={ys[peak]:.1f}")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[13] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
