# 15_struct_geom_analysis.py — 结构几何分析（原子数 / 键数 / 分子式 / 键长 / 晶胞参数）
#
# 四步范式：取文档 → 取集合 → 统计 → 输出。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证，2026 同理）：
#   1) 键只存在于「带成键信息」的结构里。MS 自带库（share/Structures/organics/*.msi）
#      有键；纯坐标 .cif 导入后常为 0 键 —— 此时如实报 ok_no_bonds，别当成错误。
#   2) 每根键会被两端原子各数一次 → 唯一键数 = 计数 / 2。
#   3) 分子式按 Hill 记法排序：有 C 则 C 在前、H 其次、其余按字母；无 C 则全按字母。
#      排序写错会得到 H6C6 这种结果。
#   4) 对孤立分子取 Lattice3D 会抛异常，必须 try/except 包住；只有 3D 周期结构才有晶胞参数。
#
# 运行： python bin/launch.py --script templates/15_struct_geom_analysis.py --workdir outputs/run15 -- Benzene.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def hill_formula(symbols):
    """按 Hill 记法生成分子式字符串。"""
    counts = {}
    for s in symbols:
        counts[s] = counts.get(s, 0) + 1
    if "C" in counts:
        order = ["C"]
        if "H" in counts:
            order.append("H")
        order += sorted(k for k in counts if k not in ("C", "H"))
    else:
        order = sorted(counts)
    return "".join(k + (str(counts[k]) if counts[k] > 1 else "") for k in order)


def vlen(v):
    return (v.X ** 2 + v.Y ** 2 + v.Z ** 2) ** 0.5


def vangle(u, v):
    import math
    dot = u.X * v.X + u.Y * v.Y + u.Z * v.Z
    d = vlen(u) * vlen(v)
    if d == 0:
        return 0.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / d))))


def main(argv):
    inputs = argv or ["Benzene.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "struct_geom.csv")

    rows = [("structure", "status", "atoms", "bonds", "formula",
             "min_bond_A", "max_bond_A", "mean_bond_A",
             "a_A", "b_A", "c_A", "alpha_deg", "beta_deg", "gamma_deg")]

    for name in inputs:
        status, n_atoms, n_bonds, formula = "n/a", "n/a", "n/a", "n/a"
        bmin = bmax = bmean = "n/a"
        a = b = c = al = be = ga = "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            atoms = doc.UnitCell.Atoms                                                        # [VERIFY]
            symbols = [at.ElementSymbol for at in atoms]                                      # [VERIFY]
            n_atoms = len(symbols)
            formula = hill_formula(symbols)

            lengths = []
            for at in atoms:
                try:
                    bonds = at.Bonds                                                          # [VERIFY]
                except Exception:
                    continue
                for bd in bonds:
                    try:
                        lengths.append(bd.Length)                                             # [VERIFY]
                    except Exception:
                        pass
            if lengths:
                n_bonds = len(lengths) // 2
                bmin = f"{min(lengths):.4f}"
                bmax = f"{max(lengths):.4f}"
                bmean = f"{sum(lengths) / len(lengths):.4f}"
            else:
                n_bonds = 0

            # 仅周期结构有 Lattice3D；孤立分子上取它会抛异常
            try:
                _ = doc.Lattice3D                                                             # [VERIFY]
                sd = doc.SymmetrySystem.SymmetryDefinition                                    # [VERIFY]
                a = f"{vlen(sd.VectorA):.4f}"
                b = f"{vlen(sd.VectorB):.4f}"
                c = f"{vlen(sd.VectorC):.4f}"
                al = f"{vangle(sd.VectorB, sd.VectorC):.3f}"
                be = f"{vangle(sd.VectorA, sd.VectorC):.3f}"
                ga = f"{vangle(sd.VectorA, sd.VectorB):.3f}"
            except Exception:
                pass

            status = "ok" if n_bonds else "ok_no_bonds"
        except Exception as exc:                                                              # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, n_atoms, n_bonds, formula, bmin, bmax, bmean, a, b, c, al, be, ga))
        print(f"[15] {name} -> {status} atoms={n_atoms} bonds={n_bonds} "
              f"formula={formula} bond={bmin}..{bmax} A")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[15] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
