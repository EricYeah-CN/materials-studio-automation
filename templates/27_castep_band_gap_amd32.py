# 27_castep_band_gap_amd32.py — CASTEP 带隙 VBM/CBM（由 .bands 解析）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：同 26，用 Energy->Run + CalculateDOS="Full" 拿到 <seed>_DOS
#   能带子任务，32 位复算写 .bands，再从 .bands 解析价带顶(VBM)/导带底(CBM)/带隙：
#   特征值×27.211386→eV，据费米能级划分占据(≤Fermi+1e-6)与未占据取 VBM/CBM，gap=CBM−VBM。
#   本机 32 位 CASTEP 不支持 DOS 关键字，故走 BandStructure 出 .bands。
#   本机真机（NaCl.cif, 32 位引擎）：ran32_rc0, gap=5.6432 eV（VBM=-0.7271, CBM=4.9162 eV）。
#   注：AMD32「单独调 32 位引擎」是 MS 2017 专属；MS 2026 走原生 Python 直接驱动引擎，
#   下方 API 调用后解析引擎写出的 <seed>_DOS.bands / <seed>.bands 即可。
#
# 运行： python bin/launch.py --script templates/27_castep_band_gap_amd32.py --workdir outputs/run27 -- NaCl.cif

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def parse_gap(path):
    """返回 (band_gap_eV, vbm_eV, cbm_eV)。"""
    if not path or not (os.path.exists(path) and os.path.getsize(path) > 0):
        return ("n/a", "n/a", "n/a")
    fermi_ha = None
    started = False
    eigs = []
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            m = re.search(r"Fermi energy \(in atomic units\)\s*([-\d.]+)", line)
            fermi_ha = float(m.group(1)) if m else fermi_ha
            if re.match(r"^K-point", line):
                started = True
            if not started:
                continue
            if re.search(r"K-point|Spin component|Unit cell|eigenvalues|k-points|spin components|electrons|Fermi", line):
                continue
            m = re.match(r"\s*(-?[\d.]+)\s*$", line)
            if m:
                eigs.append(float(m.group(1)) * 27.211386)
    if fermi_ha is None or not eigs:
        return ("n/a", "n/a", "n/a")
    fev = fermi_ha * 27.211386
    vbm = cbm = None
    for e in eigs:
        if e <= fev + 1e-6:
            vbm = e if vbm is None or e > vbm else vbm
        else:
            cbm = e if cbm is None or e < cbm else cbm
    gap = f"{cbm - vbm:.4f}" if (vbm is not None and cbm is not None) else "n/a"
    return (gap, f"{vbm:.4f}" if vbm is not None else "n/a",
            f"{cbm:.4f}" if cbm is not None else "n/a")


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "castep_band_gap_amd32.csv")
    rows = [("structure", "status", "band_gap_eV", "vbm_eV", "cbm_eV")]

    for name in inputs:
        status, gap, vbm, cbm = "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            Modules.CASTEP.Energy.Run(doc, Settings(                                      # [VERIFY]
                Quality="Coarse", KPointQuality="Coarse", CalculateDOS="Full"))
            base = os.path.splitext(os.path.basename(doc.Name))[0]                         # [VERIFY]
            bands = os.path.join(workdir, base + "_DOS.bands")
            if not (os.path.exists(bands) and os.path.getsize(bands) > 0):
                b2 = os.path.join(workdir, base + ".bands")
                if os.path.exists(b2) and os.path.getsize(b2) > 0:
                    bands = b2
                else:
                    cand = _find_in_workdir(workdir, "_DOS.bands") or _find_in_workdir(workdir, ".bands")
                    bands = cand or bands
            if not (os.path.exists(bands) and os.path.getsize(bands) > 0):
                status = "no_bands"
            else:
                gap, vbm, cbm = parse_gap(bands)
                status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, gap, vbm, cbm))
        print(f"[27] {name} -> {status} gap={gap} VBM={vbm} CBM={cbm}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[27] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
