#!/usr/bin/env python
# bin/cluster_adapter.py — v2.3.0 Linux / 集群提交适配（P4-2）
#
# 定位：把本机 Windows 上已验证的 `launch.py --case ...` 调用，翻译成可在 Linux
# 登录节点 / 队列系统上提交的命令序列与作业脚本。它**只生成、不执行**远程命令
# （本机无集群，无法真机验证，所有集群路径与命令均标 [VERIFY]）。
#
# 能力：
#   1) Windows ↔ Linux 路径映射（配置优先，支持 --map 显式覆盖）；
#   2) 生成 SLURM / PBS / 裸 shell 作业脚本（含 launcher 调用、输出目录、日志）；
#   3) 生成 ssh/scp 命令序列（上传输入 → 提交作业 → 取回结果），不自动执行；
#   4) --self-check 用 bash -n 做生成脚本的语法自检（本机 Git Bash 可用）。
#
# 用法：
#   python bin/cluster_adapter.py --probe
#   python bin/cluster_adapter.py --map-path 'D:\ms_runs\case1' --map 'D:\ms_runs=/scratch/user/ms'
#   python bin/cluster_adapter.py --gen --case 02_forcite_energy --scheduler slurm \
#       --workdir /scratch/user/runs/case1 --np 4 --out job.sh
#   python bin/cluster_adapter.py --remote --host cluster.example.org --user me \
#       --case 02_forcite_energy --workdir /scratch/user/runs/case1 --out steps.sh
#   python bin/cluster_adapter.py --self-check
#
# 退出码：0=完成；1=配置/参数错误；2=自检失败。

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

VERSION = "2.3.0"

DEFAULT_MAP = [
    # Windows 安装/工作根 → Linux 集群挂载点。[VERIFY]：须在目标集群上按实际挂载填写。
    ("D:\\ms_runs", "/scratch/$USER/ms_runs"),
    ("D:\\Materials Studio 2017", "/opt/materials-studio-2017"),
]

FETCH_TOKENS = ("verify_report.json", "run_manifest.json", "*.csv", "*.pl.out",
                "*.castep", "*.outmol", "*.bands", "*.xcd", "*.std")


def _expand(p):
    """只展开 ~ 与 Windows %VAR%；绝不展开 $VAR（那是远程 shell 的变量，如 $USER）。

    Windows 上 os.path.expanduser('/scratch/...') 会把开头的 / 当成相对于用户目录，
    曾把集群路径错变成 D:/.../PortableGit/scratch/...，必须避开。
    """
    s = p or ""
    if s.startswith("~"):
        return os.path.expanduser(s)
    return re.sub(r"%([^%]+)%", lambda m: os.environ.get(m.group(1), m.group(0)), s)


def load_cluster_config():
    """从 config.json 读 cluster 段；不存在则返回空 dict（全部走默认值 + [VERIFY]）。"""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return (json.load(fh).get("cluster") or {})
    except Exception:
        return {}


def parse_maps(explicit, cfg):
    pairs = []
    for m in explicit or []:
        if "=" not in m:
            raise ValueError("--map 格式应为 'Windows路径=Linux路径': %s" % m)
        a, b = m.split("=", 1)
        pairs.append((a.strip(), b.strip()))
    if not pairs:
        pairs = [(a, b) for a, b in (cfg.get("path_map") or DEFAULT_MAP)]
    return pairs


def to_linux(path, maps):
    """按最长前缀匹配做路径映射；未命中时把反斜杠换成正斜杠并标 [VERIFY]。"""
    p = _expand(path).strip().strip('"')
    norm = p.replace("\\", "/")
    hit = None
    for win, lin in maps:
        w = _expand(win).replace("\\", "/").rstrip("/")
        if norm.lower() == w.lower():
            hit = (w, lin)
            break
        if norm.lower().startswith(w.lower() + "/"):
            if hit is None or len(w) > len(hit[0]):
                hit = (w, lin)
    if hit:
        suffix = norm[len(hit[0]):].lstrip("/")
        return hit[1].rstrip("/") + ("/" + suffix if suffix else ""), True
    # 盘符形式 D:/... → /mnt/d/...，仅作为保守默认，必须人工确认
    m = re.match(r"^([A-Za-z]):/(.*)$", norm)
    if m:
        return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2)), False
    # 已经是 POSIX 绝对路径（如 /scratch/$USER/...）：原样保留，仍标 [VERIFY]
    if norm.startswith("/"):
        return norm, False
    return norm, False


def to_windows(path, maps):
    p = _expand(path).strip().strip('"')
    posix = p.replace("\\", "/")
    for win, lin in maps:
        l = _expand(lin).replace("\\", "/").rstrip("/")
        # $USER 是远程 shell 变量，按一段路径分量匹配（不含 /），其余部分逐字匹配
        parts = [re.escape(x) if x else "[^/]+" for x in l.split("$USER")]
        pattern = re.compile("^" + ".*?".join(parts) + "(?:/|$)", re.I)
        m = pattern.match(posix)
        if m:
            suffix = posix[m.end():].lstrip("/")
            base = win.replace("\\", "/").rstrip("/")
            return base + ("/" + suffix if suffix else ""), True
    return posix, False


def gen_script(case, workdir, scheduler, np, extra, verify, maps):
    """生成作业脚本文本（POSIX sh）；launcher 路径与集群软件栈均标 [VERIFY]。"""
    wd, mapped = to_linux(workdir, maps)
    launch_py, _ = to_linux(
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "launch.py"), maps)
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    head = [
        "#!/bin/sh",
        "# [VERIFY] 由 cluster_adapter.py v%s 于 %s 生成" % (VERSION, stamp),
        "# 集群未在本机真机验证：MS 安装路径、许可模型、Python 解释器、队列名均需按目标机器核对。",
        "# 路径映射%s：%s -> %s" % ("命中" if mapped else "未命中(保守默认)",
                                     workdir, wd),
        "set -eu",
        "",
    ]
    if scheduler == "slurm":
        head += [
            "#SBATCH --job-name=ms_%s" % re.sub(r"[^A-Za-z0-9_-]", "_", case),
            "#SBATCH --output=%s/slurm-%%j.log" % wd,
            "#SBATCH --ntasks=%d" % np,
            "#SBATCH --time=04:00:00",
            "# [VERIFY] 按集群实际分区名取消注释并修改：",
            "#SBATCH --partition=normal",
            "",
        ]
    elif scheduler == "pbs":
        head += [
            "#PBS -N ms_%s" % re.sub(r"[^A-Za-z0-9_-]", "_", case),
            "#PBS -o %s/pbs.out" % wd,
            "#PBS -e %s/pbs.err" % wd,
            "#PBS -l select=1:ncpus=%d" % np,
            "#PBS -l walltime=04:00:00",
            "# [VERIFY] 按集群实际 queue 名取消注释并修改：",
            "#PBS -q normal",
            "",
        ]
    else:
        head += ["# scheduler=none：生成裸 shell，不写队列指令。", ""]
    cmd = ['python3 "%s" --case "%s" --workdir "%s" --np %d' %
           (launch_py, case, wd, np)]
    for e in extra or []:
        cmd.append('"%s"' % e.replace('"', '\\"'))
    if not verify:
        cmd.append("--no-verify")
    body = [
        "mkdir -p \"%s\"" % wd,
        "cd \"%s\"" % wd,
        "# [VERIFY] MS Server 的 Linux 无头入口与 Windows RunMatScript.bat 不同；",
        "# 先在目标集群把 launch.py 的引擎探测跑通（preflight.py），再用本脚本提交。",
        " ".join(cmd),
        "rc=$?",
        "echo \"[cluster_adapter] exit=$rc\"",
        "exit $rc",
        "",
    ]
    return "\n".join(head + body), wd


def gen_remote_steps(host, user, case, workdir, scheduler, local_inputs, maps):
    wd, mapped = to_linux(workdir, maps)
    remote = "%s@%s" % (user, host) if user else host
    steps = [
        "#!/bin/sh",
        "# [VERIFY] 远程命令序列仅生成、不执行；凭据/堡垒机策略按集群实际配置。",
        "set -eu",
        "",
        "# 1) 上传输入（按需取消注释）",
    ]
    for p in local_inputs or []:
        lp, _ = to_linux(p, maps)
        steps.append('# scp "%s" %s:"%s/"' % (p, remote, wd))
    steps += [
        "",
        "# 2) 提交作业",
        "# ssh %s 'mkdir -p \"%s\" && cd \"%s\" && sbatch job.sh'" % (remote, wd, wd)
        if scheduler == "slurm" else
        "# ssh %s 'mkdir -p \"%s\" && cd \"%s\" && qsub job.sh'" % (remote, wd, wd),
        "",
        "# 3) 取回结果（关键产物；完整清单见 FETCH_TOKENS）",
    ]
    for pat in FETCH_TOKENS:
        steps.append('# scp %s:"%s/%s" ./' % (remote, wd, pat))
    steps += [
        "",
        "# 4) 本地复核（结果判据不因跨平台而放宽）",
        "python bin/verify_results.py --case %s --workdir . --rc 0" % case,
        "",
    ]
    return "\n".join(steps), wd


def bash_syntax_ok(script_text):
    """用本机 bash -n 校验生成脚本语法；没有 bash 时跳过（返回 None）。"""
    bash = shutil.which("bash")
    if not bash:
        return None
    try:
        r = subprocess.run([bash, "-n"], input=script_text, text=True,
                           capture_output=True, timeout=20)
        return r.returncode == 0, (r.stderr or "").strip()
    except Exception as exc:
        return False, str(exc)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Linux/集群提交适配 (v%s，仅生成不执行)" % VERSION)
    ap.add_argument("--probe", action="store_true", help="打印本机/配置中的集群信息与 [VERIFY] 清单")
    ap.add_argument("--map-path", help="映射一个 Windows 路径到 Linux（需配 --map）")
    ap.add_argument("--map", nargs="*", default=[], help="覆盖映射 'Windows=Linux'，可多次")
    ap.add_argument("--gen", action="store_true", help="生成作业脚本")
    ap.add_argument("--remote", action="store_true", help="生成远程命令序列")
    ap.add_argument("--case", default="02_forcite_energy", help="案例名（默认 02_forcite_energy）")
    ap.add_argument("--workdir", default="/scratch/$USER/ms_runs/case1", help="集群上的工作目录")
    ap.add_argument("--scheduler", choices=["slurm", "pbs", "none"], default="slurm")
    ap.add_argument("--np", type=int, default=4, help="作业核心数（默认 4）")
    ap.add_argument("--extra", nargs="*", default=[], help="透传给脚本的额外参数（如输入文件名）")
    ap.add_argument("--local-input", nargs="*", default=[], help="需要上传的本地输入文件（只写 scp 注释）")
    ap.add_argument("--host", default="cluster.example.org", help="集群登录节点 [VERIFY]")
    ap.add_argument("--user", default="", help="集群用户名 [VERIFY]")
    ap.add_argument("--no-verify", action="store_true", help="生成脚本带 launch.py --no-verify（仅调试）")
    ap.add_argument("--out", help="输出脚本路径（不传则打印到 stdout）")
    ap.add_argument("--self-check", action="store_true", help="生成三种调度器脚本并做 bash -n 语法自检")
    args = ap.parse_args(argv)

    cfg = load_cluster_config()
    try:
        maps = parse_maps(args.map, cfg)
    except ValueError as exc:
        print("[cluster] %s" % exc, file=sys.stderr)
        return 1

    if args.probe:
        print("[cluster] skill version: %s" % VERSION)
        print("[cluster] config.json cluster 段: %s" % (json.dumps(cfg, ensure_ascii=False) if cfg else "未配置"))
        print("[cluster] 当前路径映射：")
        for w, l in maps:
            print("  %-34s -> %s" % (w, l))
        print("[cluster] [VERIFY] 清单：集群挂载点、MS Server Linux 安装与许可、"
              "python3/launch.py 可用性、队列名/分区、堡垒机与凭据策略。")
        print("[cluster] 本机无集群，所有远程命令仅生成不执行；未真机验证前不得把结果当生产运行。")
        return 0

    if args.map_path:
        lin, mapped = to_linux(args.map_path, maps)
        print("[cluster] %s -> %s (%s)" %
              (args.map_path, lin, "映射命中" if mapped else "未命中/保守默认 [VERIFY]"))
        win, back = to_windows(lin, maps)
        print("[cluster] 反向: %s -> %s (%s)" %
              (lin, win, "映射命中" if back else "未命中/保守默认 [VERIFY]"))
        return 0

    if args.self_check:
        ok_all = True
        for sched in ("slurm", "pbs", "none"):
            text, _ = gen_script("02_forcite_energy", "/scratch/$USER/ms_runs/case1",
                                 sched, 4, [], True, maps)
            res = bash_syntax_ok(text)
            status = "SKIP(无 bash)" if res is None else ("OK" if res[0] else "FAIL: %s" % res[1])
            print("[cluster] %-6s bash -n: %s" % (sched, status))
            ok_all = ok_all and (res is None or res[0])
        return 0 if ok_all else 2

    text = ""
    if args.gen:
        text, _ = gen_script(args.case, args.workdir, args.scheduler, args.np,
                             args.extra, not args.no_verify, maps)
    elif args.remote:
        text, _ = gen_remote_steps(args.host, args.user, args.case, args.workdir,
                                   args.scheduler, args.local_input, maps)
    else:
        ap.print_help()
        return 0

    if args.out:
        out = os.path.abspath(os.path.expanduser(args.out))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("[cluster] 脚本 -> %s（仅生成，未执行）" % out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
