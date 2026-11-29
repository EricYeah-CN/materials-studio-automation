# 10_batch_studytable.py — 批量结构扫描 + Study Table 结果汇总（流水线核心）
#
# 用途：对一组 .xsd 逐个跑同一计算，把关键结果（势能/总能）写入 Study Table，再导出 CSV，
#   是「参数扫描 / 构效关系」批处理的标准收口模板。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/10_batch_studytable.py --workdir outputs/run10 -- 1.xsd 2.xsd 3.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["1.xsd", "2.xsd", "3.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)

    # 新建 Study Table 汇总表  [VERIFY]
    study = Documents.New("StudyTable.std")          # [VERIFY]
    sheet = study.StudyTable                         # [VERIFY]
    sheet.ColumnHeading(0, "Structure")              # [VERIFY] 列名
    sheet.ColumnHeading(1, "PotentialEnergy")

    forcite = Modules.Forcite                        # [VERIFY]
    for i, name in enumerate(inputs):
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
        forcite.GeometryOptimization.Run(doc, Settings(Quality="Fine"))  # [VERIFY]
        energy = doc.PotentialEnergy                 # [VERIFY]
        sheet.Cell(i, 0, name)                       # [VERIFY]
        sheet.Cell(i, 1, energy)
        print(f"[10] {name}: E={energy}")

    out = os.path.join(workdir, "batch_results.std")
    study.SaveAs(out)                               # [VERIFY]
    # 同时导出 CSV 方便外部分析  [VERIFY]
    csv = os.path.join(workdir, "batch_results.csv")
    with open(csv, "w") as fh:
        fh.write("Structure,PotentialEnergy\n")
        for i, name in enumerate(inputs):
            fh.write(f"{name},{sheet.Cell(i, 1)}\n")   # [VERIFY]
    print(f"[10] Study Table -> {out}; CSV -> {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
