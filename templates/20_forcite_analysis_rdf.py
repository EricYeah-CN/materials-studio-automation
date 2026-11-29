# 20_forcite_analysis_rdf.py — Forcite 轨迹分析：径向分布函数 RDF（先短 MD 生成轨迹，再 Analysis 任务）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：RDF 是 Analysis 的函数（非 Task 设置键），把轨迹文档作为首参传入。
#   RDFSetA/RDFSetB 留空 => 算全部原子对的总 RDF；NaCl 首峰即 Na-Cl 最近邻(~2.82 Å)。
#   MS 不会在运行期把自动命名的 "<seed> Forcite RDF.xcd" 落盘刷新（0 字节），故从结果对象的
#   RDFChart 用 SaveAs 显式序列化到指定路径（强制 flush）再解析。首峰取 r≥1.5 Å 的第一个局部极大。
#   本机真机（NaCl.cif）：500 点，Na-Cl 第一壳层 r = 2.630 Å, g = 3.034。
#
# 运行： python bin/launch.py --script templates/20_forcite_analysis_rdf.py --workdir outputs/run20 -- NaCl.cif

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]

POINT_RE = re.compile(r'<POINT_2D\s+XY="([-\d.eE+]+),([-\d.eE+]+)"')


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def parse_xcd(path):
    xs, ys = [], []
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            m = POINT_RE.search(line)
            if m:
                xs.append(float(m.group(1)))
                ys.append(float(m.group(2)))
    return xs, ys


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "forcite_rdf.csv")
    rows = [("structure", "status", "md_frames", "rdf_doc", "points", "first_peak_r", "first_peak_g")]

    for name in inputs:
        status, frames, rdoc, pts, pk_r, pk_g = "n/a", "n/a", "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            # 先跑一段短 NVT MD 生成轨迹
            Modules.Forcite.Dynamics.Run(doc, Settings(                                  # [VERIFY]
                Quality="Coarse", CurrentForcefield="COMPASS", Ensemble3D="NVT",
                Temperature=300, TimeStep=1, NumberOfSteps=60, TrajectoryFrequency=1))

            # 定位轨迹文档
            tdoc = getattr(Documents, "ActiveDocument", None)
            if tdoc is None or getattr(tdoc, "Trajectory", None) is None:
                n = getattr(Documents, "Count", 0)
                for i in range(n):
                    d = Documents.Item(i)
                    if getattr(d, "Trajectory", None) is not None:
                        tdoc = d
                        break
            if tdoc is None:
                status = "no_traj_doc"
            else:
                frames = getattr(getattr(tdoc, "Trajectory", None), "NumFrames", 0)

            # RDF：Analysis 的函数，轨迹文档作为首参
            res = Modules.Forcite.Analysis.RadialDistributionFunction(tdoc,              # [VERIFY]
                Settings(RDFBinWidth=0.02, RDFCutoff=10))
            chart = getattr(res, "RDFChart", None)                                       # [VERIFY]
            rdoc = "rdf_result.xcd"
            saved = False
            if chart is not None:
                try:
                    chart.SaveAs(rdoc)                                                   # [VERIFY] 强制 flush
                    saved = os.path.exists(os.path.join(workdir, rdoc)) and \
                            os.path.getsize(os.path.join(workdir, rdoc)) > 0
                except Exception:
                    saved = False
            if not saved:
                cand = _find_in_workdir(workdir, " Forcite RDF.xcd")
                if cand:
                    rdoc = os.path.basename(cand)
            fp = os.path.join(workdir, rdoc)
            if not (os.path.exists(fp) and os.path.getsize(fp) > 0):
                status = "no_rdf"
            else:
                xs, ys = parse_xcd(fp)
                pts = len(xs)
                if not pts:
                    status = "no_points"
                else:
                    bi = -1
                    for i in range(2, pts - 3):
                        if xs[i] < 1.5:
                            continue
                        g = ys[i]
                        if g > 1.5 and g >= ys[i-1] and g >= ys[i+1] and g >= ys[i-2] and g >= ys[i+2]:
                            bi = i
                            break
                    if bi >= 0:
                        pk_r = f"{xs[bi]:.3f}"
                        pk_g = f"{ys[bi]:.3f}"
                        status = "ok"
                    else:
                        status = "no_peak"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, frames, rdoc, pts, pk_r, pk_g))
        print(f"[20] {name} -> {status} frames={frames} RDFpts={pts} peak(r={pk_r},g={pk_g})")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[20] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
