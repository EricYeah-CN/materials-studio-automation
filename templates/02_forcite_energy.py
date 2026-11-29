# 02_forcite_energy.py — Forcite 单点能（能量评估，不优化几何）
#
# 用途：在固定构型下计算力场能量（键/角/二面/范德华/静电分项），用于构象比较、扫描后评估。
# [VERIFY] 具体对象名/方法名以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/02_forcite_energy.py --workdir outputs/run02 -- 1.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["Methane.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "energy_report.csv")
    with open(csv, "w") as fh:
        fh.write("structure,total_energy,valence,vdw,electrostatic\n")   # [VERIFY] 列名
        for name in inputs:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
            forcite = Modules.Forcite                       # [VERIFY]
            settings = Settings(Quality="Fine")             # [VERIFY]
            # 单点能：Energy 任务（不优化）  [VERIFY]
            forcite.Energy.Run(doc, settings)              # [VERIFY]
            total = doc.PotentialEnergy                    # [VERIFY]
            # 分项能量读取（列名/路径以 CopyScript 为准）  [VERIFY]
            valence = doc.EnergyComponents.Valence         # [VERIFY]
            vdw = doc.EnergyComponents.VanDerWaals         # [VERIFY]
            elec = doc.EnergyComponents.Electrostatic      # [VERIFY]
            fh.write(f"{name},{total},{valence},{vdw},{elec}\n")
            print(f"[02] {name}: E={total} (val={valence}, vdw={vdw}, elec={elec})")
    print(f"[02] 报告已写: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
