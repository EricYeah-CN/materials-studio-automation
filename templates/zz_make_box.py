# zz_make_box.py — 辅助案例：把周期结构导入并另存为 Ethanol_box.xsd（供 03_forcite_md 用）
#
# 与 Perl 版 zz_make_box 同构：为避免 DSD Gateway 持久会话残留同名文档，先复制成带 PID 的
# 唯一文件名再导入；产物写 MS_WORKDIR（launch.py 传入），不污染 skill 包。
#
# [VERIFY] MS 2026 Python API 的对象名/方法名以 GUI CopyScript(Python) 导出为准；
#          本文件只保证四步骨架与 Perl 版一致，未在本机真机校准（本机无 MS 2026）。
#
# 运行： python bin/launch.py --ms 2026 --case zz_make_box --workdir <目录> -- NaCl.cif

import os
import shutil

from MaterialsStudio import *   # [VERIFY] 模块名以官方文档/CopyScript 为准


def main(argv):
    inputs = argv or ["NaCl.cif"]
    src = inputs[0]
    workdir = os.environ.get("MS_WORKDIR", ".")

    uniq = os.path.join(workdir, "%s_md_%d.cif" %
                        (os.path.splitext(os.path.basename(src))[0], os.getpid()))
    shutil.copyfile(src, uniq)

    doc = None
    try:
        doc = Documents.Import(uniq)                 # [VERIFY] 2017 是 Import；2026 待 CopyScript 确认
    except Exception:
        pass
    if doc is None:
        doc = Documents.Open(uniq)                   # [VERIFY]

    out = os.path.join(workdir, "Ethanol_box.xsd")
    doc.SaveAs(out)                                  # [VERIFY]
    print("[box] %s -> %s (periodic box for MD)" % (os.path.basename(uniq), out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
