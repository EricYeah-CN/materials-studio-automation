# forcite_geoopt_batch.py — MS 2026+ (Python) 批量几何优化 + Study Table 汇总骨架
#
# 与 templates/forcite_geoopt_batch.pl 同构，但用 Python + MaterialsStudio 模块。
# 四步范式与 MS 2017 Perl 完全一致，区别仅在外壳语法与 import 方式。
# 【具体对象名/方法名】一律 [VERIFY]，用 GUI CopyScript（Python）导出后替换。
#
# 运行： python bin/launch.py --script templates/forcite_geoopt_batch.py \
#          --workdir outputs/ms2026_run1 -- 1.xsd 2.xsd

import sys
from MaterialsStudio import *   # [VERIFY] 模块名以官方文档/CopyScript 为准


def main():
    inputs = sys.argv[1:] if len(sys.argv) > 1 else None  # RunMatScript/启动器传入的 .xsd 列表

    # 结果汇总表
    study = Documents.New("BatchOut.std")          # [VERIFY] Study Table 创建
    sheet = study.Sheets.Item(0)                  # [VERIFY]
    sheet.ColumnHeading(0, "Structure")            # [VERIFY] 列名设置写法
    sheet.ColumnHeading(1, "PotentialEnergy")      # [VERIFY] 列名设置写法

    # 输入来源：显式传入的 .xsd，或工作目录下全部 3DAtomistic 文档
    if inputs:
        docs = [Documents[name] for name in inputs]   # [VERIFY]
    else:
        docs = [d for d in Documents if d.Type == "3DAtomistic"]  # [VERIFY]

    forcite = Modules.Forcite                      # [VERIFY]

    for i, doc in enumerate(docs):
        # 第 3 步：设参 + 运行（每个结构可独立调参）
        settings = Settings(                      # [VERIFY] 参数名以 CopyScript 为准
            Quality="Fine",
            Forcefield="COMPASS",                 # [VERIFY]
        )
        forcite.GeometryOptimization.Run(doc, settings)   # [VERIFY]

        # 第 4 步：读结果写入汇总表
        energy = doc.PotentialEnergy              # [VERIFY]
        sheet.Cell(i, 0, doc)                       # [VERIFY] 单元格写入写法
        sheet.Cell(i, 1, energy)                    # [VERIFY] 单元格写入写法
        print(f"[batch] {doc.Name}: E = {energy}")

    study.Save()                                  # [VERIFY]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
