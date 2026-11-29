# 11_forcite_mechprops.py — Forcite 力学性质（弹性刚度常数 Cij / K / G / E）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   只在 MS 内置 MaterialsScript 帮助与「对话框 CopyScript(Python)」导出里。
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证，2026 同理）：必须关闭结构预优化
# （OptimizeStructure=False），否则离子晶体上易报 "Geometry optimization finished
# with an error condition"；输入必须是 3D 周期结构。
#
# 运行： python bin/launch.py --script templates/11_forcite_mechprops.py --workdir outputs/run11 -- NaCl.cif

import os, sys
from MaterialsStudio import *   # [VERIFY] 模块名以官方文档/CopyScript 为准


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    out_csv = os.path.join(workdir, "forcite_mechprops.csv")

    rows = [("structure", "status", "C11_GPa", "C12_GPa", "C44_GPa",
             "bulk_K_GPa", "shear_G_GPa", "young_E_GPa")]
    for name in inputs:
        doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
        forcite = Modules.Forcite                                                        # [VERIFY]
        settings = Settings(                                                             # [VERIFY]
            Quality="Coarse",
            Forcefield="COMPASS",
            OptimizeStructure=False,
        )
        forcite.MechanicalProperties.Run(doc, settings)                                  # [VERIFY]
        # [VERIFY] 弹性常数读取入口：2026 可能从结果对象或文档属性取，请以 CopyScript 为准
        c11 = getattr(doc, "C11", "n/a")
        c12 = getattr(doc, "C12", "n/a")
        c44 = getattr(doc, "C44", "n/a")
        k   = getattr(doc, "BulkModulus", "n/a")
        g   = getattr(doc, "ShearModulus", "n/a")
        e   = getattr(doc, "YoungsModulus", "n/a")
        rows.append((name, "ok", c11, c12, c44, k, g, e))
        print(f"[11] {name}: C11={c11} K={k} G={g} E={e}")

    with open(out_csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[11] csv: {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
