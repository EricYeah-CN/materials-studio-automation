# 16_forcite_forcefield_screen.py — Forcite 力场筛选（同结构多力场单点能对比）
#
# 四步范式：取文档 → 取模块 → 逐力场运行 → 读 PotentialEnergy。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：力场名走设置键 CurrentForcefield，
#   不是 task 对象的方法。NaCl（Coarse）真机结果：
#     COMPASS  -752.091863 kcal/mol   ← 离子晶体唯一物理合理的负值（力场自带电荷）
#     Dreiding  +47.990934 kcal/mol   ← 无电荷项 → 库仑排斥，正值
#     Universal  -0.898783 kcal/mol
#   同一结构换力场只需重设一个键，是演示「力场选择敏感性」的最小案例。
#
# 运行： python bin/launch.py --script templates/16_forcite_forcefield_screen.py --workdir outputs/run16 -- NaCl.cif

import os, sys
from MaterialsStudio import *   # [VERIFY]

FORCEFIELDS = ("COMPASS", "Dreiding", "Universal")


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "forcite_ff_screen.csv")

    rows = [("structure", "forcefield", "energy_kcal", "status")]

    for name in inputs:
        for ff in FORCEFIELDS:
            energy, status = "n/a", "n/a"
            try:
                doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
                settings = Settings(Quality="Coarse", CurrentForcefield=ff)                      # [VERIFY]
                Modules.Forcite.Energy.Run(doc, settings)                                        # [VERIFY]
                pe = doc.PotentialEnergy                                                         # [VERIFY]
                if pe is None:
                    status = "no_energy"
                else:
                    energy = f"{pe:.6f}"
                    status = "ok"
            except Exception as exc:                                                             # noqa: BLE001
                status = "err:" + str(exc).replace("\n", " ")[:180]
            rows.append((name, ff, energy, status))
            print(f"[16] {name} [{ff}] -> E={energy} kcal/mol ({status})")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[16] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
