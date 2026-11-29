# 05_castep_energy.py — CASTEP 单点能 / 总能计算（DFT，固定构型）
#
# 用途：在固定几何下求 DFT 总能、带能、态密度（DOS）等；常用于结合能、吸附能拆分。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/05_castep_energy.py --workdir outputs/run05 -- struct.cif

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["slab.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "castep_energy.csv")
    with open(csv, "w") as fh:
        fh.write("structure,total_energy,fermi_energy\n")   # [VERIFY] 列名
        for name in inputs:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
            castep = Modules.CASTEP                          # [VERIFY]
            settings = Settings(                            # [VERIFY]
                Task="Energy",
                Quality="Fine",
                XCFunctional="GGA",
                KPointSet="Medium",
                CalculateDensityOfStates=True,              # [VERIFY] 附 DOS
                DosEnergyRange=20,                          # eV
            )
            castep.Run(doc)                                 # [VERIFY]
            total = doc.Energy                              # [VERIFY]
            fermi = doc.FermiEnergy                         # [VERIFY]
            fh.write(f"{name},{total},{fermi}\n")
            print(f"[05] {name}: E={total}, Efermi={fermi}")
    print(f"[05] 报告已写: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
