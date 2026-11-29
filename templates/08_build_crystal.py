# 08_build_crystal.py — 晶体构建（从 CIF / 晶格参数）+ 优化
#
# 用途：从 CIF 或手工晶格参数搭建晶体，赋力场后做几何优化，得到可用于后续计算的基态晶胞。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/08_build_crystal.py --workdir outputs/run08 -- src.cif

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    for name in inputs:
        # 第 1 步：导入晶体文档  [VERIFY]
        doc = Documents.Import(name) if os.path.exists(name) else Documents.New("Crystal.xsd")  # [VERIFY]
        # 也可手工建晶格：  [VERIFY]
        # doc = Documents.New("Crystal.xsd")
        # doc.CreateLattice(LatticeParameters(a=5.64, b=5.64, c=5.64, alpha=90, beta=90, gamma=90))

        # 第 2 步：取力场模块并赋力场  [VERIFY]
        forcite = Modules.Forcite                        # [VERIFY]
        forcite.Forcefield = "COMPASS"                  # [VERIFY] 力场赋值
        forcite.AssignForcefield(doc)                   # [VERIFY]

        # 第 3 步：优化晶胞几何  [VERIFY]
        settings = Settings(Quality="Ultra-fine")        # [VERIFY]
        forcite.GeometryOptimization.Run(doc, settings)  # [VERIFY]

        # 第 4 步：读晶格常数 + 落盘  [VERIFY]
        lat = doc.Lattice.Parameters                     # [VERIFY]
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_crystal.xsd")
        doc.SaveAs(out)                                  # [VERIFY]
        print(f"[08] {name}: 晶格={lat} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
