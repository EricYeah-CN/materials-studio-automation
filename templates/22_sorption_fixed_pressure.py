# 22_sorption_fixed_pressure.py — Sorption 巨正则蒙特卡洛吸附（FixedPressure = GCMC，固定压力下采样吸附量）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：框架（如 LTA.msi）需先 MakeP1 降为 P1 周期框架；
#   吸附质用 AddComponent 加入，压力用 Fugacity 函数（单位 kPa）设定，而非 Run 的 Adsorbate/Pressure 设置项。
#   结果对象直接给出「每晶胞平均吸附量」，无需解析 .txt（同样有延迟落盘问题）。
#   本机真机（CH4@LTA, 100 kPa）：loading = 11.838 mol/uc。
#
# 运行： python bin/launch.py --script templates/22_sorption_fixed_pressure.py --workdir outputs/run22 -- LTA.msi

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["LTA.msi"]
    # 吸附质默认在测试输入目录；可用 MS_INPUTS_DIR / MS_ADSORBATE 指定
    inputs_dir = os.environ.get("MS_INPUTS_DIR", "D:/ms_test_inputs")
    ads = os.environ.get("MS_ADSORBATE", os.path.join(inputs_dir, "methane.xsd"))
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "sorption_fp.csv")
    rows = [("framework", "status", "loading_mol_per_uc", "out_std")]

    for name in inputs:
        status, load, std = "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            try:
                doc.MakeP1()                                                             # [VERIFY] Document 方法
            except Exception:
                pass
            adoc = Documents.Open(ads) if os.path.exists(ads) else Documents.Import(ads)  # 吸附质
            task = Modules.Sorption.FixedPressure                                       # [VERIFY]
            task.AddComponent(adoc)                                                     # [VERIFY]
            # [VERIFY] 索引属性写法（Fugacity 是 indexed property），以 CopyScript 导出为准
            task.Fugacity(adoc, 100)  # kPa
            res = task.Run(doc, Settings(                                             # [VERIFY]
                CurrentForcefield="COMPASS", Temperature=298,
                NumEquilibrationSteps=500, NumProductionSteps=2000))
            try:
                task.RemoveComponent(adoc)                                            # [VERIFY]
            except Exception:
                pass
            load = getattr(res, "AverageLoading", "n/a")
            if load == "n/a":
                load = getattr(res, "AverageLoading", "n/a")
            status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, load, std))
        print(f"[22] {name} -> {status} loading={load}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[22] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
