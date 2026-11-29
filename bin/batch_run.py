#!/usr/bin/env python
# bin/batch_run.py — v2.3.0 批量调度器（P3-3）
#
# 读任务清单 → 逐例调用 launch.py → 汇总 manifest；支持：
#   * 多结构并行（--jobs N，线程池；MS 2017 的 MatServer 单实例建议 --jobs 1~2）
#   * 失败隔离（单任务失败不阻断其余任务，最终汇总里逐条给出）
#   * 断点续跑（--resume 跳过已有 verify_report.json 且 verdict=PASS 的任务）
#   * dry-run（--dry-run 不启动任何计算，只打印将要执行的命令）
#
# 清单格式（JSON 数组或 {"tasks":[...]}）：
#   [
#     {"case": "02_forcite_energy", "args": ["Methane.xsd"]},
#     {"case": "01_forcite_geoopt", "args": ["Benzene.xsd"], "workdir": "D:/runs/bz",
#      "runmode": "flat", "np": 2, "timeout": 600}
#   ]
# 字段：case|script 二选一必填；args 为传给脚本的参数；workdir 缺省时自动在
#       --root 下按序号+案例名建立；runmode/np/timeout/retries 覆盖全局默认值。
#
# 用法：
#   python bin/batch_run.py --list tasks.json --root ~/ms_automation_outputs/batch1
#   python bin/batch_run.py --list tasks.json --root D:/runs/b1 --jobs 2 --resume \
#       --out D:/runs/b1/summary.csv --json-out D:/runs/b1/summary.json
#   python bin/batch_run.py --list tasks.json --root D:/runs/b1 --dry-run
#
# 退出码：0=全部 PASS；1=有任务 FAIL（汇总仍会写出）；2=参数/清单错误。

import argparse
import concurrent.futures
import datetime
import json
import os
import shlex
import subprocess
import sys
import time

VERSION = "2.3.0"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
PY = sys.executable
LAUNCH = os.path.join(HERE, "launch.py")
SUMMARY = os.path.join(HERE, "result_summary.py")


def load_tasks(path):
    p = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(p):
        raise ValueError("清单不存在: %s" % p)
    with open(p, "r", encoding="utf-8-sig") as fh:
        data = json.load(fh)
    tasks = data.get("tasks") if isinstance(data, dict) else data
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("清单须为非空 JSON 数组或含 tasks 数组的对象: %s" % p)
    out = []
    for i, t in enumerate(tasks, start=1):
        if not isinstance(t, dict):
            raise ValueError("第 %d 项须为对象" % i)
        case = t.get("case")
        script = t.get("script")
        if not case and not script:
            raise ValueError("第 %d 项须给 case 或 script" % i)
        out.append({
            "index": i,
            "case": case,
            "script": script,
            "args": list(t.get("args") or []),
            "workdir": t.get("workdir"),
            "runmode": t.get("runmode", "flat"),
            "np": int(t.get("np", 1)),
            "timeout": int(t.get("timeout", 0)),
            "retries": int(t.get("retries", 0)),
            "label": t.get("label") or ("%02d_%s" % (i, case or os.path.basename(script))),
        })
    return out


def build_cmd(task, root):
    wd = os.path.abspath(os.path.expanduser(
        task["workdir"] or os.path.join(root, task["label"])))
    cmd = [PY, LAUNCH]
    if task["case"]:
        cmd += ["--case", task["case"]]
    else:
        cmd += ["--script", os.path.abspath(os.path.expanduser(task["script"]))]
    cmd += ["--runmode", task["runmode"], "--np", str(task["np"]), "--workdir", wd]
    if task["timeout"]:
        cmd += ["--timeout", str(task["timeout"])]
    if task["retries"]:
        cmd += ["--retries", str(task["retries"])]
    if task["args"]:
        cmd += ["--"] + task["args"]
    return cmd, wd


def already_done(wd):
    """断点续跑判据：verify_report.json 存在且 verdict=PASS。"""
    p = os.path.join(wd, "verify_report.json")
    if not os.path.isfile(p):
        return False
    try:
        with open(p, "r", encoding="utf-8-sig") as fh:
            return json.load(fh).get("verdict") == "PASS"
    except Exception:
        return False


def run_one(task, root, dry_run=False, extra_env=None):
    cmd, wd = build_cmd(task, root)
    rec = {"label": task["label"], "case": task["case"] or task["script"],
           "workdir": wd, "cmd": cmd, "status": "PENDING", "rc": None,
           "elapsed_s": None, "note": ""}
    if dry_run:
        rec["status"] = "DRY_RUN"
        rec["note"] = " ".join(shlex.quote(c) for c in cmd)
        return rec
    os.makedirs(wd, exist_ok=True)
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=SKILL_DIR, env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=(task["timeout"] + 60 if task["timeout"] else 3600))
        rc = proc.returncode
        # 落盘单次输出，便于事后追溯
        with open(os.path.join(wd, "batch_stdout.txt"), "w", encoding="utf-8", errors="replace") as fh:
            fh.write(proc.stdout or "")
        with open(os.path.join(wd, "batch_stderr.txt"), "w", encoding="utf-8", errors="replace") as fh:
            fh.write(proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        rc = 124
        with open(os.path.join(wd, "batch_stderr.txt"), "a", encoding="utf-8", errors="replace") as fh:
            fh.write("\n[batch] 调度器超时: %s\n" % exc)
    except Exception as exc:
        rc = 99
        with open(os.path.join(wd, "batch_stderr.txt"), "w", encoding="utf-8", errors="replace") as fh:
            fh.write("[batch] 启动失败: %s\n" % exc)
    elapsed = time.time() - t0
    # verdict 以 launch.py 的退出码为准：launch.py 在结果判据 FAIL 时返回 3
    if rc == 0:
        status = "PASS"
    elif rc == 3:
        status = "VERIFY_FAIL"
    elif rc == 124:
        status = "TIMEOUT"
    else:
        status = "FAIL"
    rec.update(status=status, rc=rc, elapsed_s=round(elapsed, 2))
    return rec


def summarize(root, out, json_out):
    cmd = [PY, SUMMARY, "--root", root]
    if out:
        cmd += ["--out", out]
    if json_out:
        cmd += ["--json-out", json_out]
    try:
        proc = subprocess.run(cmd, cwd=SKILL_DIR, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return 99, str(exc)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Materials Studio 批量调度器 (v%s)" % VERSION)
    ap.add_argument("--list", required=True, help="任务清单 JSON 路径")
    ap.add_argument("--root", default=os.path.join(os.path.expanduser("~"), "ms_automation_outputs", "batch"),
                    help="批量运行根目录（默认 ~/ms_automation_outputs/batch）")
    ap.add_argument("--jobs", type=int, default=1, help="并发数（默认 1；MS 2017 建议 1~2）")
    ap.add_argument("--resume", action="store_true", help="跳过已 PASS 的任务（断点续跑）")
    ap.add_argument("--dry-run", action="store_true", help="只打印命令，不启动计算")
    ap.add_argument("--timeout", type=int, default=0, help="覆盖清单中未指定的单次超时秒数")
    ap.add_argument("--retries", type=int, default=0, help="覆盖清单中未指定的重试次数")
    ap.add_argument("--out", help="汇总 CSV 路径")
    ap.add_argument("--json-out", help="汇总 JSON 路径")
    args = ap.parse_args(argv)

    try:
        tasks = load_tasks(args.list)
    except Exception as exc:
        print("[FATAL] %s" % exc, file=sys.stderr)
        return 2

    root = os.path.abspath(os.path.expanduser(args.root))
    if not args.dry_run:
        os.makedirs(root, exist_ok=True)
    for t in tasks:
        t["timeout"] = t["timeout"] or args.timeout
        t["retries"] = t["retries"] or args.retries

    skipped = []
    if args.resume and not args.dry_run:
        todo = []
        for t in tasks:
            _, wd = build_cmd(t, root)
            if already_done(wd):
                skipped.append(t["label"])
            else:
                todo.append(t)
        tasks = todo

    print("=== batch v%s  %s ===" % (VERSION, datetime.datetime.now().isoformat(timespec="seconds")))
    print("root=%s  任务=%d  跳过=%d  并发=%d%s" %
          (root, len(tasks), len(skipped), max(1, args.jobs), "  [DRY-RUN]" if args.dry_run else ""))
    if skipped:
        print("  已跳过(PASS): " + ", ".join(skipped))

    results = []
    if args.jobs <= 1:
        for t in tasks:
            r = run_one(t, root, dry_run=args.dry_run)
            results.append(r)
            print("  [%s] %s  rc=%s  %.1fs" %
                  (r["status"], r["label"], r["rc"], r["elapsed_s"] or 0))
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futs = {pool.submit(run_one, t, root, args.dry_run): t for t in tasks}
            for fut in concurrent.futures.as_completed(futs):
                r = fut.result()
                results.append(r)
                print("  [%s] %s  rc=%s  %.1fs" %
                      (r["status"], r["label"], r["rc"], r["elapsed_s"] or 0))

    # 运行日志（机器可读）
    if not args.dry_run:
        log = os.path.join(root, "batch_runs.json")
        with open(log, "w", encoding="utf-8") as fh:
            json.dump({"version": VERSION, "root": root,
                       "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
                       "results": results}, fh, ensure_ascii=False, indent=2)
        print("批次日志 ->", log)
        rc, out = summarize(root, args.out, args.json_out)
        print("[summary] rc=%d" % rc)
        if out.strip():
            print(out.strip()[-1200:])
    else:
        for r in results:
            print("  CMD %s: %s" % (r["label"], r["note"]))

    nfail = sum(1 for r in results if r["status"] not in ("PASS", "DRY_RUN"))
    print("\n合计 %d 项：PASS %d，FAIL %d" %
          (len(results), len(results) - nfail, nfail))
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
