#!/usr/bin/env python
# bin/pl_syntax.py — 对 perl_lib.PERL_CASES 里所有 Perl 案例做【纯语法检查】
#
# 背景（v1.6.0 新增能力）：
#   MS 2017 的服务端自带 perl.exe（5.8.9）在 <server>/bin/perl.exe，
#   但其 MaterialsScript.pm 会 `use Cfx::COM`，而 Cfx/COM/COM.dll 只能在
#   Gateway 的 COM 宿主里加载 —— 于是直接 `perl -c` 会卡在 DartLoader 报错
#   "Can't load ... COM.dll"，过去一直被认为"perl -c 不可用"。
#
# 解法：用一个**桩 MaterialsScript.pm**（只声明 import 与 %Documents/%Modules 等
#   全局，不加载任何 XS）替代真模块，`perl -c -I<桩目录>` 就退化成纯语法检查。
#   它抓不到"运行时 API 名写错"，但能抓拼写/括号/引号/use strict 等编译期错误，
#   是每次改动 perl_lib 后的第一道廉价门禁（真机跑仍是最终判据）。
#
# 用法：
#   python bin/pl_syntax.py               # 检查全部案例
#   python bin/pl_syntax.py 11 12 17      # 只检查名字含这些片段者
#   python bin/pl_syntax.py --render-to D:/tmp/pl   # 顺便把渲染结果留盘

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "templates"))

from common import get_config  # noqa: E402

STUB_PM = """package MaterialsScript;
# 语法检查用桩：不加载任何 XS，只把真模块导出的全局符号补进调用方包，
# 使 `use strict` 下的 $Documents{...} / %Modules 等引用能通过编译。
our (%Documents, %Modules, %Tools, %Commands);

sub import {
    my $pkg = caller;
    no strict 'refs';
    *{"${pkg}::Documents"} = \\%Documents;
    *{"${pkg}::Modules"}   = \\%Modules;
    *{"${pkg}::Tools"}     = \\%Tools;
    *{"${pkg}::Commands"}  = \\%Commands;
}

sub Point    { return bless {}, 'Point'; }
sub Settings { return bless {}, 'Settings'; }

1;
"""


def find_perl():
    """定位 MS 自带 perl.exe（服务端优先，其次客户端）。"""
    cfg = get_config()
    cands = []
    try:
        cands.append(os.path.join(cfg.ms2017_server, "bin", "perl.exe"))
        cands.append(os.path.join(cfg.ms2017_client, "bin", "perl.exe"))
    except Exception:
        pass
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def check_cases(names=None, render_to=None, verbose=True):
    """真实 perl -c 检查；返回 (ok_list, bad_list)。preflight.py 直接复用本函数。

    v1.9.0 重构：把原来的 main() 检查循环抽成可复用函数，避免自检工具各写一套。
    """
    perl = find_perl()
    if not perl:
        raise RuntimeError("未找到 MS 2017 的 bin/perl.exe；请检查 config.json 的 ms2017.server/client")

    import perl_lib
    names = list(names) if names else sorted(perl_lib.PERL_CASES)
    if not names:
        raise RuntimeError("没有匹配的案例")
    unknown = [n for n in names if n not in perl_lib.PERL_CASES]
    if unknown:
        raise RuntimeError("未知案例: %s" % ", ".join(unknown))

    tmp = tempfile.mkdtemp(prefix="pl_syntax_")
    with open(os.path.join(tmp, "MaterialsScript.pm"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(STUB_PM)

    ok, bad = [], []
    for n in names:
        p = os.path.join(tmp, n + ".pl")
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(perl_lib.PERL_CASES[n])
        r = subprocess.run([perl, "-I", tmp, "-c", p],
                           capture_output=True, text=True, errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        out = out.replace("\r", "")
        if r.returncode == 0 and "syntax OK" in out:
            ok.append(n)
            if verbose:
                print(f"[PASS] {n}")
        else:
            bad.append(n)
            if verbose:
                first = [l for l in out.splitlines() if l.strip()][:3]
                print(f"[FAIL] {n}")
                for l in first:
                    print(f"       {l}")

    if render_to:
        os.makedirs(render_to, exist_ok=True)
        for n in names:
            with open(os.path.join(render_to, n + ".pl"), "w",
                      encoding="utf-8", newline="\n") as fh:
                fh.write(perl_lib.PERL_CASES[n])
        if verbose:
            print(f"[info] 已渲染 {len(names)} 个 .pl -> {render_to}")

    if verbose:
        print(f"\n合计 {len(names)} 个案例：PASS {len(ok)}，FAIL {len(bad)}")
        if bad:
            print("失败：", ", ".join(bad))
    return ok, bad


def main():
    ap = argparse.ArgumentParser(description="perl -c 纯语法检查（MS 自带 perl + 桩 MaterialsScript）")
    ap.add_argument("filters", nargs="*", help="只检查名字含这些片段者")
    ap.add_argument("--render-to", default=None, help="把渲染出的 .pl 另存到该目录")
    args = ap.parse_args()

    if not find_perl():
        sys.exit("[FATAL] 未找到 MS 2017 的 bin/perl.exe；请检查 config.json 的 ms2017.server/client")

    import perl_lib
    names = sorted(perl_lib.PERL_CASES)
    if args.filters:
        names = [n for n in names if any(f in n for f in args.filters)]
    if not names:
        sys.exit("[FATAL] 没有匹配的案例")

    try:
        ok, bad = check_cases(names, render_to=args.render_to)
    except RuntimeError as exc:
        sys.exit("[FATAL] %s" % exc)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
