# 06_dmol3_geoopt.py — DMol3 几何优化（LCAO-DFT，分子/团簇/周期性）
#
# 用途：与 CASTEP 互补——DMol3 用数值原子轨道，对孤立分子/团簇更快，也支持 k 点周期体系。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/06_dmol3_geoopt.py --workdir outputs/run06 -- mol.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["benzene.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
        dmol3 = Modules.DMol3                                # [VERIFY]
        settings = Settings(                                 # [VERIFY]
            Task="GeometryOptimization",
            Functional="GGA",                                # [VERIFY]
            BasisSet="DNP",                                  # [VERIFY] 双数值极化
            SpinPolarisation="Unrestricted",                 # [VERIFY] 开壳层
            Charge=0,
            Multiplicity=1,
            MaxIterations=200,
            ConvergenceTolerance=1e-5,                       # Ha
        )
        dmol3.ChangeSettings(settings)                       # [VERIFY]
        dmol3.Run(doc)                                       # [VERIFY]
        energy = doc.Energy                                  # [VERIFY]
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_dmol3.outmol")
        doc.SaveAs(out)                                      # [VERIFY]
        print(f"[06] {name}: DMol3 优化后能量 = {energy} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
