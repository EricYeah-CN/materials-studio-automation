# 04_castep_geoopt.py — CASTEP 几何优化（平面波 DFT，周期性体系）
#
# 用途：对晶体/表面/分子用 DFT 做结构优化（键长、晶胞均可松弛），求基态结构与能量。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/04_castep_geoopt.py --workdir outputs/run04 -- struct.cif

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["SiO2.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
        castep = Modules.CASTEP                             # [VERIFY]
        settings = Settings(                               # [VERIFY] 参数名以 CopyScript 为准
            Task="GeometryOptimization",
            Quality="Fine",
            XCFunctional="GGA",                            # [VERIFY] GGA/PBE 等
            SpinPolarisation="No",                        # [VERIFY]
            MaxForcePerAtom=0.01,                         # eV/Å
            UseCustomCutoffEnergy=True,                   # [VERIFY]
            CutoffEnergy=340,                             # eV
            KPointSet="Medium",                           # [VERIFY]
        )
        castep.ChangeSettings(settings)                   # [VERIFY] 两种设参写法之一
        castep.Run(doc)                                   # [VERIFY]
        energy = doc.Energy                               # [VERIFY] 总能
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_castep.castep")
        doc.SaveAs(out)                                   # [VERIFY]
        print(f"[04] {name}: CASTEP 优化后能量 = {energy} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
