# 26_castep_bandstructure_amd32.py — CASTEP 能带结构（.bands：k 点/能带数/费米能级）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：CalculateDOS="Full" 让 MS 生成 <seed>_DOS 子计算
#   (.cell/.param)；64 位引擎在 AMD 上 SIGILL 但 .cell/.param 已落盘，改用 32 位 castepexe 对 base 与
#   _DOS 两个 seed 各跑一次，写出 <seed>_DOS.bands。本机 32 位 CASTEP 2017 不支持 DOS
#   (calculate_density_of_states / write_dos / spectral_task:DensityOfStates 均被拒或 abort)，
#   但 BandStructure 子任务可正常跑通并写出 .bands，故改走能带结构。
#   .bands 特征值单位为 Hartree（×27.211386→eV）；据 Fermi energy (in atomic units) 划分占据/未占据。
#   本机真机（NaCl.cif, 32 位引擎）：ran32_rc0, n_kpoints=4, n_bands=60, fermi_eV=4.3845。
#   注：AMD32「单独调 32 位引擎」是 MS 2017 专属；MS 2026 走原生 Python 直接驱动引擎，
#   下方 API 调用后解析引擎写出的 <seed>_DOS.bands / <seed>.bands 即可。
#
# 运行： python bin/launch.py --script templates/26_castep_bandstructure_amd32.py --workdir outputs/run26 -- NaCl.cif

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def parse_bands(path):
    """返回 (n_kpoints, n_bands, fermi_eV, n_eigenvalues)。.bands 特征值单位为 Hartree。"""
    if not path or not (os.path.exists(path) and os.path.getsize(path) > 0):
        return ("n/a", "n/a", "n/a", 0)
    nk = nb = None
    fermi_ha = None
    started = False
    eigs = []
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            m = re.search(r"Number of k-points\s+(\d+)", line)
            nk = int(m.group(1)) if m else nk
            m = re.search(r"Number of eigenvalues\s+(\d+)", line)
            nb = int(m.group(1)) if m else nb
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
    fe = f"{fermi_ha*27.211386:.4f}" if fermi_ha is not None else "n/a"
    return (nk if nk is not None else "n/a", nb if nb is not None else "n/a", fe, len(eigs))


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "castep_bandstructure_amd32.csv")
    rows = [("structure", "status", "n_kpoints", "n_bands", "fermi_eV")]

    for name in inputs:
        status, nk, nb, fe = "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            # [VERIFY] CalculateDOS="Full" 触发 _DOS 子计算（BandStructure 子任务，32 位引擎可跑）
            Modules.CASTEP.Energy.Run(doc, Settings(                                      # [VERIFY]
                Quality="Coarse", KPointQuality="Coarse", CalculateDOS="Full"))
            base = os.path.splitext(os.path.basename(doc.Name))[0]                         # [VERIFY]
            # 优先 <seed>_DOS.bands，回退 <seed>.bands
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
                nk, nb, fe, _n = parse_bands(bands)
                status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, nk, nb, fe))
        print(f"[26] {name} -> {status} nk={nk} nb={nb} fermi_eV={fe}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[26] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
