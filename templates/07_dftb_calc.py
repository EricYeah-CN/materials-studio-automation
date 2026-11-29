# 07_dftb_calc.py — DFTB+ 计算（密度泛函紧束缚，近线性标度）
#
# 用途：中等至大体系的快速量子计算（几何优化/单点能/MD），精度介于力场与 DFT 之间。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/07_dftb_calc.py --workdir outputs/run07 -- struct.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["protein_ligand.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
        dftb = Modules.DFTB                              # [VERIFY] 模块名以 CopyScript 为准
        settings = Settings(                             # [VERIFY]
            Task="GeometryOptimization",
            Method="DFTB3",                             # [VERIFY] DFTB2/DFTB3
            ParameterSet="3OB",                         # [VERIFY] 参数集
            Quality="Fine",
            MaxForcePerAtom=0.01,                      # eV/Å
        )
        dftb.ChangeSettings(settings)                  # [VERIFY]
        dftb.Run(doc)                                  # [VERIFY]
        energy = doc.Energy                            # [VERIFY]
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_dftb.xsd")
        doc.SaveAs(out)                                # [VERIFY]
        print(f"[07] {name}: DFTB+ 能量 = {energy} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
