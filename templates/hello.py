# hello.py — MS 2026+ (Python) 最简冒烟骨架
#
# 铁律：MS 2026 起的 Python 脚本 API（类名/方法名/枚举）没有公开文档，只在 MS 内置的
#       MaterialsScript 在线帮助与「对话框 CopyScript」导出内容里。本骨架的高层四步结构
#       （取文档 → 取模块 → 设参运行 → 读结果）是稳定的，但【具体对象名与方法名】务必
#       用 GUI 的 CopyScript 导出后替换下方 VERIFY 标注处，切勿直接当可运行代码。
#
# 验证方式（在你机器上）：
#   1) MS GUI 里手动建甲烷 → Forcite GeometryOptimization 跑通；
#   2) 对话框点 "Copy Script"，选 Python，导出真实调用；
#   3) 用导出内容替换下面 VERIFY 段。
#
# 运行： python bin/launch.py --script templates/hello.py --workdir outputs/ms2026_hello

from MaterialsStudio import *   # [VERIFY] 模块名以官方文档/CopyScript 为准


def main():
    # 第 1 步：取/建结构文档  [VERIFY] 以下对象名以 CopyScript 导出为准
    doc = Documents.New("Methane.xsd")          # 或 Documents["Methane.xsd"]
    doc.CreateAtom("C", Point(X=0, Y=0, Z=0))   # [VERIFY] 原子/坐标构造写法

    # 第 2 步：取模块
    forcite = Modules.Forcite                      # [VERIFY]

    # 第 3 步：设参 + 运行
    settings = Settings(Quality="Fine")            # [VERIFY] 参数名以 CopyScript 为准
    forcite.GeometryOptimization.Run(doc, settings)   # [VERIFY]

    # 第 4 步：读结果
    energy = doc.PotentialEnergy                  # [VERIFY]
    print(f"[hello] 优化后势能 = {energy}")

    # 保存（产物写 workdir，不污染 skill 目录）
    doc.Save()                                    # [VERIFY]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
