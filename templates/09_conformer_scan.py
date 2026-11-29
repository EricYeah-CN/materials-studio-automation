# 09_conformer_scan.py — 构象 / 扭转角扫描（力场）
#
# 用途：对选定扭转角做分步旋转扫描，每步几何优化后记录能量，得到势能曲线与最低构象。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/09_conformer_scan.py --workdir outputs/run09 -- mol.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["butane.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    # 扫描的扭转角定义（原子索引对，以 CopyScript 导出为准）  [VERIFY]
    torsion = ("C1", "C2", "C3", "C4")                   # [VERIFY] 原子标签
    csv = os.path.join(workdir, "torsion_scan.csv")
    with open(csv, "w") as fh:
        fh.write("angle_deg,energy\n")                   # [VERIFY] 列名
        for name in inputs:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
            forcite = Modules.Forcite                    # [VERIFY]
            for angle in range(0, 360, 30):
                # 设定扭转角后做受限优化  [VERIFY]
                doc.SetTorsion(torsion, angle)           # [VERIFY]
                forcite.GeometryOptimization.Run(doc, Settings(Quality="Fine"))  # [VERIFY]
                e = float(doc.PotentialEnergy)           # [VERIFY]
                fh.write(f"{angle},{e}\n")
                print(f"[09] {name}: angle={angle} E={e}")
    print(f"[09] 扭转扫描报告: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
