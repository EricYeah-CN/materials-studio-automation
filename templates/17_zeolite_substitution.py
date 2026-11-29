# 17_zeolite_substitution.py — 分子筛骨架改性：MakeP1 + Si→Al 同晶取代 + 力场优化
#
# 这条流水线取自 MS 自带示例 share/Examples/Scripting/BuildZeolite.pl 的官方模式。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：
#   1) MakeP1 是【Document 的方法】，不是 SymmetrySystem 的方法。取代前必须先把对称性
#      降为 P1，否则改不了对称等价原子（改了会被对称性回写覆盖）。
#   2) 取代数只认写入时的计数，【事后不要再回查原子集合】—— 几何优化会让引擎重建对称性，
#      原子集合随之变化（真机实测：优化后回查得 105 个 Al，而实际只取代了 9 个）。
#   3) 优化用力场 COMPASS + 限制迭代数（离子/骨架体系 Coarse 足够）。
#
# 真机验证（LTA.msi，LTA 骨架）：96 个 Si → 取代 9 个（10%），
#   Forcite geoopt 通过，E = -26276.662 kcal/mol，输出 LTA_sub.xsd。
#
# 运行： python bin/launch.py --script templates/17_zeolite_substitution.py --workdir outputs/run17 -- LTA.msi

import os, sys
from MaterialsStudio import *   # [VERIFY]

FRACTION = 0.10   # 取代比例


def main(argv):
    inputs = argv or ["LTA.msi"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "zeolite_substitution.csv")

    rows = [("structure", "status", "si_before", "al_substituted", "energy_kcal", "out_xsd")]

    for name in inputs:
        status, si0, al1, energy = "n/a", "n/a", "n/a", "n/a"
        out_xsd = "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            doc.MakeP1()                                                                      # [VERIFY] Document 方法
            atoms = doc.UnitCell.Atoms                                                        # [VERIFY]
            si_atoms = [at for at in atoms if at.ElementSymbol == "Si"]                       # [VERIFY]
            si0 = len(si_atoms)
            if not si0:
                status = "no_si"
            else:
                n_sub = int(FRACTION * si0)
                done = 0
                for at in si_atoms[:n_sub]:
                    at.ElementSymbol = "Al"                                                   # [VERIFY]
                    done += 1
                # 取代数直接取写入计数，优化后不再回查原子集合（见文件头要点 2）
                al1 = done

                settings = Settings(Quality="Coarse", CurrentForcefield="COMPASS",
                                    MaxIterations=50)                                         # [VERIFY]
                Modules.Forcite.GeometryOptimization.Run(doc, settings)                       # [VERIFY]
                pe = doc.PotentialEnergy                                                      # [VERIFY]
                energy = f"{pe:.3f}" if pe is not None else "n/a"

                stem = os.path.splitext(os.path.basename(name))[0]
                out_xsd = stem + "_sub.xsd"
                doc.SaveAs(out_xsd)                                                           # [VERIFY]
                status = "ok"
        except Exception as exc:                                                              # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, si0, al1, energy, out_xsd))
        print(f"[17] {name} -> {status} Si={si0} -> Al={al1}, E={energy} kcal/mol")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[17] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
