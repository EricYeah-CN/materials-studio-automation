# 03_forcite_md.py — Forcite 分子动力学（NVT / NPT 轨迹）
#
# 用途：对体系跑 MD，产出轨迹 .xtd / 能量 .enf，用于扩散系数、径向分布函数、构象演化分析。
# [VERIFY] 具体对象名/方法名/枚举以 MS 2026 官方文档或 CopyScript(Python) 导出为准。
#
# 运行： python bin/launch.py --script templates/03_forcite_md.py --workdir outputs/run03 -- 1.xsd

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["Ethanol_box.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.New(name)  # [VERIFY]
        forcite = Modules.Forcite                        # [VERIFY]

        # 先用 Forcite 几何优化 + 退火让初构合理（可选）  [VERIFY]
        forcite.GeometryOptimization.Run(doc, Settings(Quality="Fine"))  # [VERIFY]

        # MD 设参  [VERIFY] 参数名以 CopyScript 为准
        settings = Settings(
            Ensemble="NVT",                              # [VERIFY] NVT / NPT
            Temperature=298,                             # K
            TimeStep=1.0,                               # fs
            TotalTime=100,                              # ps
            FrameOutputEvery=100,                       # 每 100 步存一帧
            EnergyDeviation=1000,                       # kcal/mol 判稳阈值
        )
        task = forcite.Dynamics.Run(doc, settings)       # [VERIFY]
        # 等任务结束 / 读状态  [VERIFY]
        status = task.Status                            # [VERIFY]
        traj = doc.Trajectory                          # [VERIFY] .xtd 轨迹
        out = os.path.join(workdir, f"{os.path.splitext(os.path.basename(name))[0]}_md.xtd")
        doc.SaveAs(out)                                 # [VERIFY]
        print(f"[03] {name}: MD 状态={status}, 轨迹->{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
