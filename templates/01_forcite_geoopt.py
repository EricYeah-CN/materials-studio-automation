# 01_forcite_geoopt.py — Forcite 几何优化（力场，最常用）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   只在 MS 内置 MaterialsScript 帮助与「对话框 CopyScript(Python)」导出里。
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 运行： python bin/launch.py --script templates/01_forcite_geoopt.py --workdir outputs/run01 -- 1.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY] 模块名以官方文档/CopyScript 为准


def main(argv):
    inputs = argv or ["Methane.xsd"]            # 待优化结构（.xsd）
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)

    total_e = 0.0
    for name in inputs:
        # 第 1 步：取/建结构文档  [VERIFY]
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]

        # 第 2 步：取模块
        forcite = Modules.Forcite                        # [VERIFY]

        # 第 3 步：设参 + 运行几何优化
        settings = Settings(                              # [VERIFY] 参数名以 CopyScript 为准
            Quality="Fine",
            Forcefield="COMPASS",                        # [VERIFY] 力场名
            Charges="Forcefield assigned",               # [VERIFY]
        )
        forcite.GeometryOptimization.Run(doc, settings)  # [VERIFY]

        # 第 4 步：读结果 + 落盘
        energy = doc.PotentialEnergy                     # [VERIFY]
        total_e += float(energy)
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_geoopt.xsd")
        doc.SaveAs(out)                                  # [VERIFY]
        print(f"[01] {name}: 优化后势能 = {energy} -> {out}")

    print(f"[01] 平均势能 = {total_e / max(len(inputs), 1)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
