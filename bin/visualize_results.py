#!/usr/bin/env python
# bin/visualize_results.py — v2.3.0 结果可视化与汇总报告（P4-3）
#
# 用纯标准库把 MS 真机产物画成 SVG 曲线 + 一份汇总 HTML，不依赖 matplotlib/numpy
# （本机默认 python 没有 numpy，绘图必须零第三方依赖）。
#
# 支持的输入：
#   *.xcd    Materials Studio 二维曲线（Reflex XRD / MD 能量收敛 / RDF 等），
#            取第 1 条 <SERIES_2D>（MS 的 Reflex .xcd 常含 2 条，第 2 条是背景）。
#   *.bands  CASTEP 能带文件：k 点 + 本征值 + 费米能级（原子单位）。
#   *.csv    任意两列曲线，用 --x-col/--y-col 指定表头。
#   verify_report.json / run_manifest.json —— 汇总成 HTML 表格（可复用 result_summary）。
#
# 用法：
#   python bin/visualize_results.py --xcd NaCl.xcd --out D:/report
#   python bin/visualize_results.py --bands NaCl.bands --bands-unit ev --out D:/report
#   python bin/visualize_results.py --csv rdf.csv --x-col r_A --y-col g_r --out D:/report
#   python bin/visualize_results.py --report-root ~/ms_automation_outputs --depth 3 --out D:/report
#
# 退出码：0=至少产出一张图或一份报告；1=未解析到任何数据；2=参数/读取错误。

import argparse
import csv
import datetime
import glob
import html
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

VERSION = "2.3.0"
W, H = 820, 460
PAD_L, PAD_R, PAD_T, PAD_B = 78, 24, 62, 62
HA_TO_EV = 27.211386245988

PALETTE = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#0891b2"]


def _num(s):
    try:
        v = float(str(s).strip())
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def parse_xcd(path, series_index=0):
    """解析 MS 的 .xcd：返回 [{name, xlabel, ylabel, points:[(x,y)]}]。"""
    root = ET.parse(path).getroot()
    out = []
    for si, ser in enumerate(root.findall(".//SERIES_2D")):
        pts = []
        for p in ser.findall("POINT_2D"):
            xy = p.get("XY", "")
            parts = xy.split(",")
            if len(parts) != 2:
                continue
            x, y = _num(parts[0]), _num(parts[1])
            if x is not None and y is not None:
                pts.append((x, y))
        if not pts:
            continue
        label = ser.get("Name", "Series %d" % (si + 1))
        xlabel = ylabel = ""
        for ax in root.findall(".//AXIS_X"):
            xlabel = ax.get("Title", "")
            break
        for ax in root.findall(".//AXIS_Y"):
            ylabel = ax.get("Title", "")
            break
        out.append({"name": label, "xlabel": xlabel, "ylabel": ylabel, "points": pts})
    if series_index is None:  # --all-series
        return out
    return [out[series_index]] if series_index < len(out) else []


def parse_bands(path, unit="au"):
    """解析 CASTEP .bands：{fermi, kpoints:[(kindex, [eigenvalues])], unit}。"""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    fermi = None
    factor = HA_TO_EV if unit == "ev" else 1.0
    for line in lines:
        m = re.search(r"Fermi energy[^\d\-+]*([-+]?\d+\.?\d*)", line, re.I)
        if m:
            fermi = _num(m.group(1))
            break
    kpoints = []
    cur = None
    for line in lines:
        m = re.match(r"\s*K-point\s+(\d+)\b", line, re.I)
        if m:
            if cur and cur[1]:
                kpoints.append(cur)
            cur = (int(m.group(1)), [])
            continue
        if re.match(r"\s*Spin component\b", line, re.I):
            continue
        if cur is not None:
            v = _num(line)
            if v is not None:
                cur[1].append(v * factor)
    if cur and cur[1]:
        kpoints.append(cur)
    if fermi is not None:
        fermi *= factor
    return {"fermi": fermi, "kpoints": kpoints, "unit": unit}


def parse_csv_curve(path, xcol, ycol):
    """从 CSV 读两列；自动跳过 n/a、err: 等非数值行。"""
    pts = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames or []
        if xcol not in fields or ycol not in fields:
            raise ValueError("CSV 缺列 %s/%s，实际表头=%s" %
                             (xcol, ycol, fields))
        for row in reader:
            x, y = _num(row.get(xcol)), _num(row.get(ycol))
            if x is not None and y is not None:
                pts.append((x, y))
    return pts


def _ticks(lo, hi, n=5):
    if hi <= lo:
        mid = (lo + hi) / 2.0
        return [mid]
    return [lo + (hi - lo) * i / float(n) for i in range(n + 1)]


def _fmt(v):
    if abs(v) >= 1e4 or (0 < abs(v) < 1e-3):
        return "%.2e" % v
    return "%.4g" % v


def svg_line(series, title="", xlabel="", ylabel="", width=W, height=H):
    """series: [{name, points:[(x,y)], color?}] -> SVG 字符串（无第三方依赖）。"""
    allpts = [p for s in series for p in s["points"]]
    if not allpts:
        raise ValueError("没有可绘制的数据点")
    xs = [p[0] for p in allpts]
    ys = [p[1] for p in allpts]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    if xmin == xmax:
        xmin, xmax = xmin - 0.5, xmax + 0.5
    if ymin == ymax:
        ymin, ymax = ymin - 0.5, ymax + 0.5
    plot_w = width - PAD_L - PAD_R
    plot_h = height - PAD_T - PAD_B

    def sx(x):
        return PAD_L + (x - xmin) / (xmax - xmin) * plot_w

    def sy(y):
        return height - PAD_B - (y - ymin) / (ymax - ymin) * plot_h

    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
             'width="%d" height="%d" font-family="Segoe UI, Arial, sans-serif">' %
             (width, height, width, height)]
    parts.append('<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>' % (width, height))
    if title:
        parts.append('<text x="%d" y="28" font-size="17" font-weight="600" fill="#111827">%s</text>' %
                     (PAD_L, html.escape(title)))
    # 网格 + 刻度
    for t in _ticks(ymin, ymax):
        y = sy(t)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#e5e7eb" stroke-width="1"/>' %
                     (PAD_L, y, width - PAD_R, y))
        parts.append('<text x="%d" y="%.1f" font-size="11" fill="#6b7280" text-anchor="end">%s</text>' %
                     (PAD_L - 8, y + 4, html.escape(_fmt(t))))
    for t in _ticks(xmin, xmax):
        x = sx(t)
        parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#f3f4f6" stroke-width="1"/>' %
                     (x, PAD_T, x, height - PAD_B))
        parts.append('<text x="%.1f" y="%d" font-size="11" fill="#6b7280" text-anchor="middle">%s</text>' %
                     (x, height - PAD_B + 18, html.escape(_fmt(t))))
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#9ca3af" stroke-width="1.2"/>' %
                 (PAD_L, PAD_T, PAD_L, height - PAD_B))
    parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#9ca3af" stroke-width="1.2"/>' %
                 (PAD_L, height - PAD_B, width - PAD_R, height - PAD_B))
    if xlabel:
        parts.append('<text x="%d" y="%d" font-size="12" fill="#374151" text-anchor="middle">%s</text>' %
                     ((PAD_L + width - PAD_R) / 2, height - 16, html.escape(xlabel)))
    if ylabel:
        parts.append('<text x="16" y="%d" font-size="12" fill="#374151" transform="rotate(-90 16 %d)" '
                     'text-anchor="middle">%s</text>' %
                     ((PAD_T + height - PAD_B) / 2, (PAD_T + height - PAD_B) / 2, html.escape(ylabel)))
    # 曲线
    for i, s in enumerate(series):
        color = s.get("color") or PALETTE[i % len(PALETTE)]
        pts = " ".join("%.2f,%.2f" % (sx(x), sy(y)) for x, y in s["points"])
        parts.append('<polyline fill="none" stroke="%s" stroke-width="2" points="%s"/>' % (color, pts))
        if len(s["points"]) <= 80:
            for x, y in s["points"]:
                parts.append('<circle cx="%.2f" cy="%.2f" r="2.4" fill="%s"/>' % (sx(x), sy(y), color))
        if s.get("name") and len(series) > 1:
            parts.append('<text x="%d" y="%d" font-size="11" fill="%s">— %s</text>' %
                         (width - PAD_R - 150, PAD_T + 14 + i * 16, color, html.escape(s["name"])))
    parts.append("</svg>")
    return "\n".join(parts)


def svg_bands(data, title="CASTEP band structure"):
    """能带图：x=k 点序号，逐带连线；费米能级画红色虚线。"""
    kps = data["kpoints"]
    if not kps:
        raise ValueError("bands 文件未解析到 k 点本征值")
    nb = min(len(e) for _, e in kps)
    unit = "eV" if data["unit"] == "ev" else "Ha"
    series = []
    for b in range(nb):
        series.append({"name": "band %d" % (b + 1),
                       "points": [(k, e[b]) for k, e in kps if b < len(e)]})
    svg = svg_line(series, title, "k-point index", "E (%s)" % unit)
    if data["fermi"] is not None:
        # 在 svg 里插入费米线：按与 svg_line 完全相同的 y 范围重算坐标
        ys = [p[1] for s in series for p in s["points"]]
        ymin, ymax = min(ys), max(ys)
        if ymin == ymax:
            ymin, ymax = ymin - 0.5, ymax + 0.5
        plot_h = H - PAD_T - PAD_B
        fy = H - PAD_B - (data["fermi"] - ymin) / (ymax - ymin) * plot_h
        marker = ('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#dc2626" '
                  'stroke-width="1.4" stroke-dasharray="6 4"/>'
                  '<text x="%d" y="%.1f" font-size="11" fill="#dc2626">Ef=%s %s</text>' %
                  (PAD_L, fy, W - PAD_R, fy, PAD_L + 6, fy - 5,
                   _fmt(data["fermi"]), unit))
        svg = svg.replace("</svg>", marker + "\n</svg>")
    return svg


def find_workdirs(roots, maxdepth=3):
    found = set()
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            continue
        for depth in range(maxdepth + 1):
            pattern = os.path.join(root, *(["*"] * depth + ["verify_report.json"]))
            for p in glob.glob(pattern):
                wd = os.path.dirname(p)
                if not any(part.startswith(".") for part in wd.replace("\\", "/").split("/")):
                    found.add(wd)
    return sorted(found)


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception:
        return {}


def html_report(out_dir, charts, workdirs, title="Materials Studio 结果报告"):
    rows = []
    for wd in workdirs:
        rep = _load_json(os.path.join(wd, "verify_report.json"))
        man = _load_json(os.path.join(wd, "run_manifest.json"))
        if not rep and not man:
            continue
        km = rep.get("key_metrics") or {}
        kms = "; ".join("%s=%s" % (k, _fmt(v) if isinstance(v, (int, float)) else v)
                        for k, v in km.items())
        rows.append((rep.get("case") or man.get("case") or os.path.basename(wd),
                     rep.get("verdict", "n/a"), man.get("ms_version", ""),
                     kms or "-", wd))
    parts = ['<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">',
             '<title>%s</title>' % html.escape(title),
             '<style>body{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#111827;background:#fff}'
             'h1{font-size:24px}h2{font-size:18px;margin-top:32px}'
             'table{border-collapse:collapse;width:100%%;font-size:13px}'
             'th,td{border:1px solid #e5e7eb;padding:7px 9px;text-align:left}'
             'th{background:#f3f4f6}code{color:#6b7280}'
             '.figs{display:flex;flex-wrap:wrap;gap:18px}.fig{flex:1 1 520px;max-width:820px}'
             '.fig svg{width:100%%;height:auto;border:1px solid #e5e7eb;border-radius:6px}'
             '.PASS{color:#059669;font-weight:600}.FAIL{color:#dc2626;font-weight:600}</style></head><body>',
             '<h1>%s</h1>' % html.escape(title),
             '<p><code>生成时间 %s · skill v%s</code></p>' %
             (datetime.datetime.now().isoformat(timespec="seconds"), VERSION)]
    if charts:
        parts.append("<h2>图表（%d）</h2><div class='figs'>" % len(charts))
        for c in charts:
            parts.append("<div class='fig'><h3>%s</h3>%s</div>" %
                         (html.escape(c["title"]), c["svg"]))
        parts.append("</div>")
    if rows:
        parts.append("<h2>运行汇总（%d）</h2><table><tr><th>案例</th><th>判定</th><th>MS</th>"
                     "<th>关键指标</th><th>目录</th></tr>" % len(rows))
        for case, verdict, ms, kms, wd in rows:
            parts.append("<tr><td>%s</td><td class='%s'>%s</td><td>%s</td><td>%s</td>"
                         "<td><code>%s</code></td></tr>" %
                         (html.escape(case), html.escape(verdict), html.escape(verdict),
                          html.escape(ms), html.escape(kms), html.escape(wd)))
        parts.append("</table>")
    if not charts and not rows:
        parts.append("<p>未解析到图表或运行报告。</p>")
    parts.append("</body></html>")
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description="MS 结果可视化与汇总报告 (v%s)" % VERSION)
    ap.add_argument("--xcd", nargs="*", default=[], help="MS .xcd 曲线文件")
    ap.add_argument("--series", type=int, default=0, help="XCD 序列下标（默认 0；-1 表示全部）")
    ap.add_argument("--bands", nargs="*", default=[], help="CASTEP .bands 文件")
    ap.add_argument("--bands-unit", choices=["au", "ev"], default="ev", help="能带能量单位（默认 ev）")
    ap.add_argument("--csv", nargs="*", default=[], help="CSV 曲线文件")
    ap.add_argument("--x-col", default="x", help="CSV 的 x 列名（默认 x）")
    ap.add_argument("--y-col", default="y", help="CSV 的 y 列名（默认 y）")
    ap.add_argument("--report-root", nargs="*", default=[], help="递归发现 verify_report.json 的目录根")
    ap.add_argument("--depth", type=int, default=3, help="--report-root 递归深度（默认 3）")
    ap.add_argument("--report-dir", nargs="*", default=[], help="直接指定含报告的 workdir")
    ap.add_argument("--out", required=True, help="输出目录（写 SVG 与 index.html）")
    ap.add_argument("--title", default="Materials Studio 结果报告")
    args = ap.parse_args(argv)

    out = os.path.abspath(os.path.expanduser(args.out))
    try:
        os.makedirs(out, exist_ok=True)
    except OSError as exc:
        print("[viz] 无法创建输出目录: %s" % exc, file=sys.stderr)
        return 2

    charts = []
    errors = []
    for p in args.xcd:
        path = os.path.abspath(os.path.expanduser(p))
        try:
            for i, s in enumerate(parse_xcd(path, -1 if args.series < 0 else args.series)):
                name = os.path.splitext(os.path.basename(path))[0]
                title = "%s%s" % (name, (" / " + s["name"]) if args.series < 0 else "")
                svg = svg_line([s], title, s["xlabel"], s["ylabel"])
                fn = "%s_series%d.svg" % (name, i) if args.series < 0 else "%s.svg" % name
                with open(os.path.join(out, fn), "w", encoding="utf-8") as fh:
                    fh.write(svg)
                charts.append({"title": title, "svg": svg, "file": fn})
                print("[viz] XCD -> %s (%d 点)" % (fn, len(s["points"])))
        except Exception as exc:
            errors.append("%s: %s" % (p, exc))
    for p in args.bands:
        path = os.path.abspath(os.path.expanduser(p))
        try:
            data = parse_bands(path, args.bands_unit)
            name = os.path.splitext(os.path.basename(path))[0]
            svg = svg_bands(data, "%s (Ef=%s %s)" %
                            (name, _fmt(data["fermi"]) if data["fermi"] is not None else "n/a",
                             "eV" if args.bands_unit == "ev" else "Ha"))
            fn = "%s_bands.svg" % name
            with open(os.path.join(out, fn), "w", encoding="utf-8") as fh:
                fh.write(svg)
            charts.append({"title": name + " 能带", "svg": svg, "file": fn})
            print("[viz] BANDS -> %s (%d k 点)" % (fn, len(data["kpoints"])))
        except Exception as exc:
            errors.append("%s: %s" % (p, exc))
    for p in args.csv:
        path = os.path.abspath(os.path.expanduser(p))
        try:
            pts = parse_csv_curve(path, args.x_col, args.y_col)
            if not pts:
                raise ValueError("没有数值行")
            name = os.path.splitext(os.path.basename(path))[0]
            svg = svg_line([{"name": name, "points": pts}], name,
                           args.x_col, args.y_col)
            fn = "%s_curve.svg" % name
            with open(os.path.join(out, fn), "w", encoding="utf-8") as fh:
                fh.write(svg)
            charts.append({"title": name, "svg": svg, "file": fn})
            print("[viz] CSV -> %s (%d 点)" % (fn, len(pts)))
        except Exception as exc:
            errors.append("%s: %s" % (p, exc))

    wds = set(os.path.abspath(os.path.expanduser(w)) for w in args.report_dir)
    wds.update(find_workdirs(args.report_root, args.depth))
    index = html_report(out, charts, sorted(wds), args.title)
    print("[viz] HTML -> %s (图表 %d，运行记录 %d)" % (index, len(charts), len(wds)))
    for e in errors:
        print("[viz] 解析失败: %s" % e, file=sys.stderr)
    if not charts and not wds:
        return 1
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
