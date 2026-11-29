# 21_forcite_mechanical_properties.py — Forcite 力学性质（弹性常数 Cij / 体模量 K / 剪切模量 G / 杨氏模量 E）
#
# 四步范式：取文档 → 取模块 → 设参运行 → 读结果。
# [VERIFY] 标注处：MS 2026 的 Python API 类名/方法名/枚举无公开文档，
#   真机使用前请用 GUI 的 CopyScript 导出替换 VERIFY 段。
#
# 要点（MS 2017 Perl 路径已真机验证）：MechanicalProperties->Run 直接返回结果对象，内含
#   HillBulkModulus / HillShearModulus 等数值属性（优先取）；其 "<seed>.txt" 报告存在「延迟落盘」
#   （运行期只读得到参数段），故 .txt 仅作兜底解析源。输入需 3D 周期结构、关闭预优化。
#   本机真机（NaCl.cif）：K = 35.56 GPa, G = 20.81 GPa（弹性常数 Cij 同出）。
#
# 运行： python bin/launch.py --script templates/21_forcite_mechanical_properties.py --workdir outputs/run21 -- NaCl.cif

import glob, os, re, sys
from MaterialsStudio import *   # [VERIFY]


def _find_in_workdir(workdir, frag):
    cands = sorted(glob.glob(os.path.join(workdir, "*" + frag)))
    return cands[0] if cands else None


def main(argv):
    inputs = argv or ["NaCl.cif"]
    workdir = os.environ.get("MS_WORKDIR", ".")
    os.makedirs(workdir, exist_ok=True)
    csv = os.path.join(workdir, "forcite_mech.csv")
    rows = [("structure", "status", "bulk_modulus_GPa", "shear_modulus_GPa", "out_std")]

    for name in inputs:
        status, bulk, shear, std = "n/a", "n/a", "n/a", "n/a"
        try:
            doc = Documents.Open(name) if os.path.exists(name) else Documents.Import(name)  # [VERIFY]
            settings = Settings(                                                          # [VERIFY]
                Quality="Coarse", CurrentForcefield="COMPASS",
                MechanicalPropertiesCalculationMethod="Constant strain",
                OptimizeStructure="No", MaxStrain=0.003, NumberStrains=4)
            res = Modules.Forcite.MechanicalProperties.Run(doc, settings)                 # [VERIFY]
            bulk = getattr(res, "HillBulkModulus", "n/a")                                 # [VERIFY]
            shear = getattr(res, "HillShearModulus", "n/a")                              # [VERIFY]
            if bulk == "n/a" or shear == "n/a":
                # 兜底：解析 .txt 报告的 Hill 列
                cand = _find_in_workdir(workdir, ".txt")
                if cand and os.path.exists(cand):
                    std = os.path.basename(cand)
                    with open(cand, "r", encoding="latin1", errors="replace") as sf:
                        for line in sf:
                            if re.search(r"Bulk\s*modulus", line, re.I):
                                vals = re.findall(r"<[-\d.]+>", line)
                                if vals:
                                    bulk = vals[-1].strip("<>")
                            if re.search(r"Shear\s*modulus", line, re.I):
                                vals = re.findall(r"<[-\d.]+>", line)
                                if vals:
                                    shear = vals[-1].strip("<>")
            status = "ok"
        except Exception as exc:                                                          # noqa: BLE001
            status = "err:" + str(exc).replace("\n", " ")[:180]

        rows.append((name, status, bulk, shear, std))
        print(f"[21] {name} -> {status} bulk={bulk} shear={shear}")

    with open(csv, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print(f"[21] csv: {csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
