# 24_vamp_geometry_optimization.py — VAMP 半经验量子（AM1）几何优化
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：VAMP 不把优化后结构回写成 "<base> VAMP Geometry Optimization.xsd"；
#   优化能量落在 "<base>.out" 的 "Total energy = X eV" 行（AM1 半经验）。
#   本机真机（methane.xsd）：E = -183.229706 eV。
#
# 运行： python bin/launch.py --script templates/24_vamp_geometry_optimization.py --workdir outputs/run24 -- methane.xsd

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]

E_RE = re.compile(r"Total energy\s*=\s*(-?[\d.]+)")


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def main(argv):
    inputs = argv or ["methane.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "vamp_geoopt.csv")
    rows = [("structure", "status", "final_energy_eV", "out_xsd")]

    for name in inputs:
        status, e, ox = "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            Modules.VAMP.GeometryOptimization.Run(doc,                                    # [VERIFY]
                Settings(Hamiltonian="AM1", Quality="Medium"))
            base = os.path.splitext(os.path.basename(doc.Name))[0]
            outf = os.path.join(workdir, base + ".out")
            if not (os.path.exists(outf) and os.path.getsize(outf) > 0):
                outf = _find_in_workdir(workdir, ".out") or ""
            if not outf or not os.path.exists(outf):
                status = "no_out"
            else:
                e = "n/a"
                with open(outf, "r", encoding="latin1", errors="replace") as of:
                    for line in of:
                        m = E_RE.search(line)
                        if m:
                            e = f"{float(m.group(1)):.6f}"
                ox = os.path.basename(outf)
                status = "ok" if e != "n/a" else "no_energy"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, e, ox))
        print(f"[24] {name} -> {status} E={e} eV")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[24] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
