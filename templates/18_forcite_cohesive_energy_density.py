# 18_forcite_cohesive_energy_density.py — Forcite 内聚能密度 / Hildebrand 溶解度参数 δ
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证，2026 同理）：CohesiveEnergyDensity 直接返回结果对象，
#   内含 CohesiveEnergyDensity / SolubilityParameter（Hildebrand δ）。本机真机（urea.xsd）：
#   CED = 2.124×10⁹（单位随 MS），δ = 46.0906。
#
# 运行： python bin/launch.py --script templates/18_forcite_cohesive_energy_density.py --workdir outputs/run18 -- urea.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["urea.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "forcite_ced.csv")
    rows = [("structure", "status", "cohesive_energy_density", "solubility_parameter", "ced_xsd")]

    for name in inputs:
        status, ced, sp, ox = "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            forcite = Modules.Forcite                                                        # [VERIFY]
            settings = Settings(Quality="Medium", CurrentForcefield="COMPASS")               # [VERIFY]
            res = forcite.CohesiveEnergyDensity.Run(doc, settings)                           # [VERIFY]
            ced = getattr(res, "CohesiveEnergyDensity", "n/a")
            sp  = getattr(res, "SolubilityParameter", "n/a")
            base = os.path.splitext(os.path.basename(doc.Name))[0]                           # [VERIFY]
            ox = base + " Cohesive Energy Density.std"
            ox = ox if os.path.exists(os.path.join(workdir, ox)) else base + ".xsd"
            status = "ok"
        except Exception as exc:                                                              # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, ced, sp, ox))
        print(f"[18] {name} -> {status} CED={ced} delta={sp}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[18] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
