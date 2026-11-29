# 25_dmol3_dos_amd32.py — DMol3 单点能 + 态密度（DOS）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证，2026 同理）：CalculateDOS="Full" 触发 DOS 计算；
#   结果对象暴露 DOSChart。正确的 DOS 开关是 CalculateDOS（不是 Properties="DensityOfStates"）。
#   能量 Ef 从 .outmol 末次 SCF 行 'Ef  -232.135587Ha ...' 解析；DOS 点数从 DOSChart 经 SaveAs
#   强制落盘的 .xcd 统计 <POINT_2D> 数（规避延迟刷新）。
#   本机真机（Benzene.xsd, 32 位引擎）：Ef = -232.135587 Ha, DOS 2427 点。
#   注：AMD32「单独调 32 位引擎」的做法是 MS 2017 专属（绕过 x64 Server 的 AVX-512 SIGILL）；
#   MS 2026 走原生 Python，用下方 API 直接驱动引擎，无需该 workaround。
#
# 运行： python bin/launch.py --script templates/25_dmol3_dos_amd32.py --workdir outputs/run25 -- Benzene.xsd

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]

POINT_RE = re.compile(r'<POINT_2D\s+XY="([-\d.eE+]+),([-\d.eE+]+)"')


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def main(argv):
    inputs = argv or ["Benzene.xsd"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "dmol3_dos_amd32.csv")
    rows = [("structure", "status", "Ef_Ha", "dos_points")]

    for name in inputs:
        status, ef, dos_pts = "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            settings = Settings(Quality="Coarse", TheoryLevel="GGA", CalculateDOS="Full")    # [VERIFY]
            res = Modules.DMol3.Energy.Run(doc, settings)                                    # [VERIFY]
            base = os.path.splitext(os.path.basename(doc.Name))[0]                           # [VERIFY]

            # 能量 Ef：解析 .outmol 末次 SCF 行
            outmol = os.path.join(workdir, base + ".outmol")
            if not (os.path.exists(outmol) and os.path.getsize(outmol) > 0):
                outmol = _find_in_workdir(workdir, ".outmol") or ""
            if outmol and os.path.exists(outmol) and os.path.getsize(outmol) > 0:
                ef = "n/a"
                with open(outmol, "r", encoding="latin1", errors="replace") as fh:
                    for line in fh:
                        m = re.search(r"Ef\s+(-?[\d.]+)Ha", line)
                        if m:
                            ef = m.group(1)

            # DOS 点数：优先 DOSChart 经 SaveAs 强制落盘，兜底扫描自动命名 .xcd
            dosxcd = os.path.join(workdir, "dos_result.xcd")
            saved = False
            chart = getattr(res, "DOSChart", None)                                           # [VERIFY]
            if chart is not None:
                try:
                    chart.SaveAs("dos_result.xcd")                                            # [VERIFY]
                    saved = os.path.exists(dosxcd) and os.path.getsize(dosxcd) > 0
                except Exception:
                    saved = False
            if not saved:
                cand = _find_in_workdir(workdir, " DOS.xcd")
                if cand:
                    dosxcd = cand
            if os.path.exists(dosxcd) and os.path.getsize(dosxcd) > 0:
                n = 0
                with open(dosxcd, "r", encoding="latin1", errors="replace") as fh:
                    for line in fh:
                        if POINT_RE.search(line):
                            n += 1
                dos_pts = n
            status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, ef, dos_pts))
        print(f"[25] {name} -> {status} Ef={ef} DOSpts={dos_pts}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[25] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
