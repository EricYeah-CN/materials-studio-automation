# 12_forcite_md_traj_analysis.py — Forcite 分子动力学 + 轨迹能量分析（NVE 能量守恒检验）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：
#   ① Dynamics 任务不接受 Ensemble 设置键（默认即 NVE）；
#   ② TrajectoryFrequency 要设成小值，短跑才能攒到 >=2 帧（Forcite Analysis 有下限）；
#   ③ 分析结果（时间-能量序列）在 2017 是 " <base> Forcite Hamiltonian.std"，
#      且要等会话收尾才写全 —— 2026 建议直接用返回对象的属性/表读取。
#
# 运行： python bin/launch.py --script templates/12_forcite_md_traj_analysis.py --workdir outputs/run12 -- NaCl.cif

import os, sys
from MaterialsStudio import *   # [VERIFY]


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "forcite_md_traj.csv")

    rows = [("structure", "status", "frames", "E_min_kcal", "E_max_kcal", "E_drift_kcal")]
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)   # [VERIFY]
        forcite = Modules.Forcite                                                        # [VERIFY]
        dyn_settings = Settings(                                                          # [VERIFY]
            Quality="Coarse",
            Forcefield="COMPASS",
            NumberOfSteps=50,
            TimeStep=1,
            TrajectoryFrequency=1,
        )
        result = forcite.Dynamics.Run(doc, dyn_settings)                                  # [VERIFY]
        frames = getattr(getattr(result, "Trajectory", None), "NumFrames", "n/a")         # [VERIFY]

        traj_doc = Documents.Open(os.path.splitext(doc.Name)[0] + ".xtd")                 # [VERIFY]
        analysis = forcite.Analysis.Run(traj_doc, Settings(Quality="Coarse", Forcefield="COMPASS"))  # [VERIFY]

        # [VERIFY] 能量序列取法：优先结果对象上的数组；退而读 study table
        energies = getattr(analysis, "Energies", None) or []
        if energies:
            emin, emax = min(energies), max(energies)
            drift = f"{emax - emin:.6f}"
            status = "ok"
        else:
            emin = emax = drift = "n/a"
            status = "no_energy_series"
        rows.append((name, status, frames, emin, emax, drift))
        print(f"[12] {name}: frames={frames} drift={drift} kcal/mol ({status})")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[12] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
