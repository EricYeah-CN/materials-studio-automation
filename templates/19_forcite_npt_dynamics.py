# 19_forcite_npt_dynamics.py — Forcite NPT 分子动力学（与 03 的 NVT 对照；NPT 下晶胞体积会波动）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：Dynamics 跑完时轨迹 .xtd 被自动 Import 为 ActiveDocument
#   （DSD 持久会话）；此时 $doc 仍是原始晶胞文档，轨迹在 ActiveDocument 上，勿再 Import 同名文件。
#   末帧晶胞 a 轴经 SymmetryDefinition.LengthA 读取（NPT 下体积会波动）。
#   本机真机（NaCl.cif）：frames = 21，平衡晶胞 a = 5.6569 Å。
#
# 运行： python bin/launch.py --script templates/19_forcite_npt_dynamics.py --workdir outputs/run19 -- NaCl.cif

import glob, os, sys
from MaterialsStudio import *   # [VERIFY]


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "forcite_npt_md.csv")
    rows = [("structure", "status", "frames", "xtd", "vol_a_A")]

    for name in inputs:
        status, frames, xtd, va = "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            settings = Settings(                                                          # [VERIFY]
                Quality="Coarse", CurrentForcefield="COMPASS", Ensemble3D="NPT",
                Temperature=300, Pressure=0.0001, TimeStep=1, NumberOfSteps=100,
                TrajectoryFrequency=5, Thermostat="Nose", Barostat="Berendsen")
            Modules.Forcite.Dynamics.Run(doc, settings)                                   # [VERIFY]

            # 定位轨迹文档：优先 ActiveDocument，兜底扫描带 Trajectory 的文档
            tdoc = getattr(Documents, "ActiveDocument", None)
            if tdoc is None or getattr(tdoc, "Trajectory", None) is None:
                n = getattr(Documents, "Count", 0)
                for i in range(n):
                    d = Documents.Item(i)
                    if getattr(d, "Trajectory", None) is not None:
                        tdoc = d
                        break
            traj = getattr(tdoc, "Trajectory", None) if tdoc is not None else None        # [VERIFY]
            if traj is None:
                status = "no_traj"
            else:
                frames = getattr(traj, "NumFrames", "n/a")
                try:
                    traj.CurrentFrame = frames                                            # [VERIFY]
                except Exception:
                    pass
                lattice = getattr(tdoc, "SymmetryDefinition", None)                       # [VERIFY]
                va = f"{lattice.LengthA:.4f}" if lattice is not None else "n/a"
                base = os.path.splitext(os.path.basename(doc.Name))[0]
                xtd = _find_in_workdir(workdir, ".xtd") or (base + ".xtd")
                status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, frames, xtd, va))
        print(f"[19] {name} -> {status} frames={frames} a={va}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[19] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
