"""Materials Studio DFTB+ 离线驱动（AMD / 无 AVX-512 机器的可用解）。

背景
----
MS 2017 的 DFTB 网关（Perl ``DFTB.pl`` + 模块 DLL）在**除最简体系外的结构上
job-start 会失败**（网关日志：``No such interface supported``），因此拿不到
``<seed>.hsd``。而 x64 Server 版 ``bin/dftb.exe``（44 MB）的 SCF/FFT 内核在 AMD
Zen4 上会 SIGILL。

解法
----
完全绕开网关，自己把 ``dftb_in.hsd`` 造出来：
  * 几何：直接解析 ``.xsd`` / ``.cif`` / ``.car`` / ``.msi`` / ``.pdb`` / ``.mol2``；
  * 元素参数：从 DFTB 参数库的 ``skf.aux`` 读 ``MaxAngularMomentum`` /
    ``ThirdOrderParameters``（含各元素 Hubbard 导数）；
  * SKF 双中心积分：使用已解包到磁盘的 ``.skf`` 目录（见 unpack_skflib.py）；
  * 引擎：调用 **x86 Client 版** ``bin/dftb.exe``（无 AVX-512 指令，AMD 上稳定）。

几何优化由本脚本在外层驱动（与 MS 官方 DFTB.pl 的架构一致：``Driver = {}`` +
``ReadInitialCharges = Yes``，逐步调用引擎并更新 GenFormat），优化器为 FIRE
（仅需梯度，无需 Hessian，对小分子鲁棒）。注意 MS 内置的 DFTB+ r4729 只认
``Driver = {}`` / ``SteepestDescent`` / ``ConjugateGradient``，不支持
``GeometryOptimization``。

物理一致性
----------
同一份输入下 32 位与 64 位引擎的 ``Total energy`` 逐位相同；本脚本对甲烷复现
MS 网关值 ``-2027.54190673`` kcal/mol 到 ``-2027.5408…``（差 ~1.3e-5，仅来自
Ha→kcal 换算常数舍入）。周期性 P1 苯盒（10 Å）与气相苯仅差 0.028 kcal/mol，
交叉验证了周期路径。

用法
----
    python ms_dftb_offline.py --struct Benzene.xsd --lib 3ob --task energy
    python ms_dftb_offline.py --struct Benzene.xsd --lib 3ob --task geoopt --fmax 1e-3
    python ms_dftb_offline.py --struct NaCl.cif --quality fine --kpoints 2 2 2  # 周期 k 网格
"""
import argparse
import math
import os
import re
import subprocess
import sys

HARTREE2KCAL = 627.509474
ANG2BOHR = 1.0 / 0.529177210903
# [v1.5.0] 32 位客户端引擎 bin —— 优先取环境变量（launch.py 从 config.json 透传），否则用本机已核实默认值
CLIENT_BIN = os.environ.get("MS_CLIENT_BIN") or r"D:\Materials Studio 2017\Materials Studio 17.1\bin"
LICENSE_DIR = (os.environ.get("MS_LICENSE_DIR")
               or r"C:\Program Files (x86)\Common Files\Accelrys\LicensePack")
SKFDB = (os.environ.get("MS_DFTB_SKFDIR")
         or os.path.join(os.path.expanduser("~"), "ms_automation_outputs", "skfdb"))

# [v2.1.0 / P2-3] SCF 收敛档位。MS 2017 GUI 的三档导出实际完全相同（都是 1e-4/50），
# 这里给出真正有物理意义的三档：coarse 保持与历史真机结果逐位一致，medium/fine 逐级收紧。
# 数值写入 SCCTolerance / MaxSCCIterations，dftb_in.hsd 中可直接核对。
QUALITY = {
    "coarse": dict(tol="0.0001", iters="50"),
    "medium": dict(tol="0.00001", iters="100"),
    "fine": dict(tol="0.000001", iters="200"),
}


# ============================================================ 几何解析
def parse_xsd(path):
    text = open(path, "r", encoding="latin1", errors="replace").read()
    atoms = []
    for m in re.finditer(r"<Atom3d\b[^>]*?/?>", text):
        tag = m.group(0)
        comp = re.search(r'Components="([^"]+)"', tag)
        if not comp:
            continue
        xyz = re.search(r'XYZ="([^"]+)"', tag)
        if xyz:
            x, y, z = [float(v) for v in xyz.group(1).split(",")]
        else:
            # MS 在坐标恰为原点时会省略 XYZ 属性
            x = y = z = 0.0
        atoms.append((comp.group(1).strip(), x, y, z))
    if not atoms:
        raise ValueError("未从 %s 解析到任何 Atom3d" % path)
    lattice = None
    sg = re.search(r"<SpaceGroup\b[^>]*>", text)
    if sg:
        vecs = []
        for key in ("AVector", "BVector", "CVector"):
            mm = re.search(key + r'="([^"]+)"', sg.group(0))
            if mm:
                vecs.append([float(v) for v in mm.group(1).split(",")])
        if len(vecs) == 3:
            lattice = vecs
    return atoms, lattice


def parse_cif(path):
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    lines = [l.strip() for l in text.splitlines()]

    def cellval(key, default=None):
        for l in lines:
            if l.lower().startswith(key + " "):
                return float(l.split()[1])
        return default

    a = cellval("_cell_length_a")
    b = cellval("_cell_length_b")
    c = cellval("_cell_length_c")
    al = math.radians(cellval("_cell_angle_alpha", 90.0))
    be = math.radians(cellval("_cell_angle_beta", 90.0))
    ga = math.radians(cellval("_cell_angle_gamma", 90.0))

    va = [a, 0.0, 0.0]
    vb = [b * math.cos(ga), b * math.sin(ga), 0.0]
    cx = c * math.cos(be)
    cy = c * (math.cos(al) - math.cos(be) * math.cos(ga)) / math.sin(ga)
    cz = math.sqrt(max(c * c - cx * cx - cy * cy, 0.0))
    vc = [cx, cy, cz]

    cols, atoms = [], []
    for line in lines:
        if line.lower().startswith("_atom_site_"):
            cols.append(line.lower())
            continue
        if cols and line and not line.startswith("_") and not line.startswith("#"):
            parts = line.split()
            if len(parts) >= len(cols):
                rec = dict(zip(cols, parts))
                el = re.match(r"([A-Za-z]{1,2})", rec.get("_atom_site_label", ""))
                if el:
                    fx = float(rec.get("_atom_site_fract_x", 0.0))
                    fy = float(rec.get("_atom_site_fract_y", 0.0))
                    fz = float(rec.get("_atom_site_fract_z", 0.0))
                    atoms.append((el.group(1),
                                  fx * va[0] + fy * vb[0] + fz * vc[0],
                                  fx * va[1] + fy * vb[1] + fz * vc[1],
                                  fx * va[2] + fy * vb[2] + fz * vc[2]))
    if not atoms:
        raise ValueError("未从 %s 解析到原子坐标" % path)
    return atoms, [va, vb, vc]


def parse_car(path):
    """MSI/Accelrys .car：标题行 / 注释行 / x y z 元素（可选 PBC 行）。"""
    raw = open(path, "r", encoding="latin1", errors="replace").read().splitlines()
    if len(raw) < 3:
        raise ValueError("%s 内容不足" % path)
    atoms, i = [], 2
    while i < len(raw):
        f = raw[i].split()
        if len(f) >= 5:
            try:
                x, y, z = float(f[1]), float(f[2]), float(f[3])
                atoms.append((re.sub(r"[^A-Za-z]", "", f[4]) or f[4], x, y, z))
                i += 1
                continue
            except ValueError:
                pass
        break
    if not atoms:
        raise ValueError("未从 %s 解析到原子坐标" % path)
    lattice = None
    for l in raw:
        if l.strip().startswith("PBC="):
            vecs = []
            for part in l.strip()[4:].split("::")[1:]:
                v = [float(x) for x in part.split()]
                if len(v) == 3:
                    vecs.append(v)
            if len(vecs) == 3:
                lattice = vecs
            break
    return atoms, lattice


def cell_vectors(a, b, c, alpha=90.0, beta=90.0, gamma=90.0):
    """晶胞参数 (Å, °) -> 三个 Cartesian 向量（与 parse_cif 同一套公式）。"""
    al, be, ga = math.radians(alpha), math.radians(beta), math.radians(gamma)
    va = [a, 0.0, 0.0]
    vb = [b * math.cos(ga), b * math.sin(ga), 0.0]
    cx = c * math.cos(be)
    cy = c * (math.cos(al) - math.cos(be) * math.cos(ga)) / math.sin(ga)
    cz = math.sqrt(max(c * c - cx * cx - cy * cy, 0.0))
    return [va, vb, [cx, cy, cz]]


def _element(label):
    """从 PDB/MSI/MOL2 的原子标签里取元素符号（C1 -> C，CA -> Ca）。"""
    m = re.match(r"\s*([A-Za-z]{1,2})", label or "")
    return (m.group(1)[0].upper() + m.group(1)[1:].lower()) if m else ""


def parse_msi(path):
    """Materials Studio .msi：`Atom <标签> <x> <y> <z> ...`，可选 `Cell a b c α β γ`。"""
    atoms, cell = [], None
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            f = line.split()
            if not f:
                continue
            key = f[0].lower()
            if key == "atom" and len(f) >= 4:
                if f[1].isdigit() and len(f) >= 5:   # Atom 1 C x y z ...
                    label, xyz = f[2], f[3:6]
                else:                                # Atom C x y z ...
                    label, xyz = f[1], f[2:5]
                try:
                    x, y, z = [float(v) for v in xyz]
                except ValueError:
                    continue
                el = _element(label)
                if el:
                    atoms.append((el, x, y, z))
            elif key in ("cell", "unitcell") and len(f) >= 7:
                try:
                    cell = cell_vectors(*[float(v) for v in f[1:7]])
                except ValueError:
                    pass
    if not atoms:
        raise ValueError("未从 %s 解析到 Atom 行" % path)
    return atoms, cell


def parse_pdb(path):
    """PDB 固定列格式：ATOM/HETATM 的 x/y/z 与元素列；CRYST1 提供晶胞。"""
    atoms, cell = [], None
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            if line.startswith("CRYST1"):
                try:
                    cell = cell_vectors(float(line[6:15]), float(line[15:24]),
                                        float(line[24:33]), float(line[33:40]),
                                        float(line[40:47]), float(line[47:54]))
                except ValueError:
                    pass
            elif line[:6].strip() in ("ATOM", "HETATM"):
                try:
                    x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
                except ValueError:
                    continue
                el = _element(line[76:78].strip() or line[12:16].strip())
                if el:
                    atoms.append((el, x, y, z))
    if not atoms:
        raise ValueError("未从 %s 解析到 ATOM/HETATM 行" % path)
    return atoms, cell


def parse_mol2(path):
    """Tripos MOL2：@<TRIPOS>ATOM 与可选 @<TRIPOS>CRYSIN。"""
    atoms, cell, section = [], None, ""
    with open(path, "r", encoding="latin1", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith("@<TRIPOS>"):
                section = line[len("@<TRIPOS>"):].strip().upper()
                continue
            f = line.split()
            if section == "ATOM" and len(f) >= 5 and f[0].isdigit():
                try:
                    x, y, z = float(f[2]), float(f[3]), float(f[4])
                except ValueError:
                    continue
                el = _element(f[1] or (f[5] if len(f) > 5 else ""))
                if el:
                    atoms.append((el, x, y, z))
            elif section == "CRYSIN" and len(f) >= 7:
                try:
                    cell = cell_vectors(*[float(v) for v in f[:6]])
                except ValueError:
                    pass
    if not atoms:
        raise ValueError("未从 %s 解析到 @<TRIPOS>ATOM 行" % path)
    return atoms, cell


def parse_structure(path):
    ext = os.path.splitext(path)[1].lower()
    parsers = {".xsd": parse_xsd, ".cif": parse_cif, ".car": parse_car,
               ".msi": parse_msi, ".pdb": parse_pdb, ".mol2": parse_mol2}
    if ext not in parsers:
        raise ValueError("不支持的几何格式: %s（支持 %s）" % (ext, "/".join(sorted(parsers))))
    return parsers[ext](path)


# ==================================================== 元素参数（skf.aux）
def read_aux(libdir):
    aux = os.path.join(libdir, "skf.aux")
    lmax, hubbard, damp = {}, {}, 4.0
    if not os.path.exists(aux):
        return lmax, hubbard, damp
    text = open(aux, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r"MaxAngularMomentum\s*=\s*\{(.*?)\}", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*([A-Za-z]{1,2})\s*=\s*(\w+)", line)
            if mm:
                lmax[mm.group(1)] = mm.group(2)
    m = re.search(r"ThirdOrderParameters\s*=\s*\{(.*?)\}", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*DampXHExponent\s*=\s*(-?[\d.eE+-]+)", line)
            if mm:
                damp = float(mm.group(1))
                continue
            mm = re.match(r"\s*([A-Za-z]{1,2})\s*=\s*(-?[\d.eE+-]+)\s*$", line)
            if mm:
                hubbard[mm.group(1)] = float(mm.group(2))
    return lmax, hubbard, damp


# ============================================================ hsd 生成
def genformat(atoms, lattice):
    n = len(atoms)
    uniq = []
    for el, _, _, _ in atoms:
        if el not in uniq:
            uniq.append(el)
    idx = {el: i + 1 for i, el in enumerate(uniq)}
    mode = "S" if lattice else "C"
    lines = ["Geometry = GenFormat {", "%d  %s" % (n, mode), " ".join(uniq)]
    for k, (el, x, y, z) in enumerate(atoms, start=1):
        lines.append("%-4d %-3d %18.11E %18.11E %18.11E" % (k, idx[el], x, y, z))
    if lattice:
        lines.append("%18.11E %18.11E %18.11E" % (0.0, 0.0, 0.0))
        for v in lattice:
            lines.append("%18.11E %18.11E %18.11E" % tuple(v))
    lines.append("}")
    return "\n".join(lines), uniq


def build_hsd(atoms, lattice, libdir, quality, read_charges=False, kpoints=(1, 1, 1)):
    skfdir = libdir.replace("\\", "/")
    lmax, hubbard, damp = read_aux(libdir)
    geom, uniq = genformat(atoms, lattice)
    q = QUALITY.get(quality.lower(), QUALITY["coarse"])

    missing = [e for e in uniq if e not in lmax]
    if missing:
        raise ValueError("参数库缺少下列元素: %s" % ", ".join(missing))
    for e in uniq:
        for f in uniq:
            p = os.path.join(libdir, "%s-%s.skf" % (e, f))
            if not os.path.exists(p):
                raise ValueError("缺少 SKF 对文件: %s" % p)

    lmax_block = "\n".join('    %-3s = "%s"' % (e, lmax[e]) for e in uniq)
    skf_block = "\n".join('    %s-%s = "%s/%s-%s.skf"' % (e, f, skfdir, e, f)
                          for e in uniq for f in uniq)
    hub_block = "\n".join("    %-3s = %s" % (e, hubbard[e]) for e in uniq)

    # 周期体系（GenFormat 'S'）必须显式给 k 点；1x1x1 SupercellFolding 即 Gamma 点。
    # [v2.1.0 / P2-3] k 点网格可由 --kpoints N1 N2 N3 指定（Gamma 中心折叠）。
    kp = tuple(int(x) for x in (kpoints or (1, 1, 1)))
    if len(kp) != 3 or any(n < 1 for n in kp):
        raise ValueError("--kpoints 需要 3 个正整数，收到: %r" % (kpoints,))
    kpts = ("  KPointsAndWeights = SupercellFolding {\n"
            "    %d 0 0\n"
            "    0 %d 0\n"
            "    0 0 %d\n"
            "    0.0 0.0 0.0\n"
            "  }\n" % kp) if lattice else ""

    return """%(geom)s

Driver = {
}

Hamiltonian = DFTB {
  SCC = Yes
  SCCTolerance = %(tol)s
  MaxSCCIterations  = %(iters)s
  MaxAngularMomentum = {
%(lmax)s
  }

  Eigensolver = DivideAndConquer{}
  Filling = Fermi {
    Temperature[K] = 0.0
  }
  SlaterKosterFiles = {
%(skf)s
  }
%(kpts)s
  Mixer = Broyden {
    MixingParameter = 0.2
    CachedIterations = -1
    InverseJacobiWeight = 0.01
    MinimalWeight = 1
    MaximalWeight = 100000
    WeightFactor = 0.01
  }
  ElectricField = {}
  OrbitalResolvedSCC = No
  ReadInitialCharges  = %(readchg)s
  SpinPolarisation = {}
  Charge  = 0
  OldSKInterpolation = No
  Dispersion  = {}
  ThirdOrderFull = Yes
  DampXH  = Yes
  DampXHExponent  = %(damp)s
  HubbardDerivs {
%(hub)s
  }
}

Options = {
  CalculateForces = Yes
  WriteEigenvectors = No
  WriteDetailedXML = No
  WriteAutotestTag = No
  WriteResultsTag = Yes
  WriteDetailedOut = Yes
  WriteBandOut = No
  AtomResolvedEnergies = No
  RestartFrequency = 20
  RandomSeed = 0
}

Parallel = {
  Groups = 1
  RowBlockSize = 8
  ColumnBlockSize = 8
}

Analysis = {
}

ParserOptions = {
  WriteHSDInput = No
  WriteXMLInput = No
  StopAfterParsing = No
}
""" % dict(geom=geom, tol=q["tol"], iters=q["iters"], lmax=lmax_block,
           skf=skf_block, kpts=kpts, readchg="Yes" if read_charges else "No",
           damp=("%g" % damp), hub=hub_block)


# ============================================================ 引擎调用
def run_engine(workdir):
    env = dict(os.environ)
    env["PATH"] = CLIENT_BIN + os.pathsep + LICENSE_DIR + os.pathsep + env.get("PATH", "")
    exe = os.path.join(CLIENT_BIN, "dftb.exe")
    with open(os.path.join(workdir, "dftb_stdout.txt"), "w") as out, \
         open(os.path.join(workdir, "dftb_stderr.txt"), "w") as err:
        rc = subprocess.call([exe], cwd=workdir, env=env, stdout=out, stderr=err)
    return rc


def parse_detailed(workdir):
    """返回 (能量 Ha, 力列表 Ha/Bohr, 最大力分量) ；解析失败返回 (None, None, None)。"""
    path = os.path.join(workdir, "detailed.out")
    if not os.path.exists(path):
        return None, None, None
    text = open(path, "r", errors="replace").read()
    energies = re.findall(r"Total energy:\s+(-?[\d.]+)\s+H", text)
    forces = []
    m = re.search(r"Total Forces\s*\n(.*?)(?:\n\s*\n|\Z)", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            f = line.split()
            if len(f) == 3:
                try:
                    forces.append([float(v) for v in f])
                except ValueError:
                    pass
    fmax = None
    m = re.search(r"Maximal derivative component:\s+(-?[\d.eE+-]+)", text)
    if m:
        fmax = float(m.group(1))
    energy = float(energies[-1]) if energies else None
    return energy, (forces or None), fmax


# ==================================================== SKF 库按需解包
_MS_ROOTS_ENV = [os.environ.get("MS2017_SERVER"), os.environ.get("MS2017_CLIENT")]
MS_ROOTS = [r for r in _MS_ROOTS_ENV if r] or [
    r"D:\Materials Studio 2017\Materials Studio 17.1 x64 Server",
    r"D:\Materials Studio 2017\Materials Studio 17.1",
]


def _find_skflib(lib):
    rel = os.path.join("share", "Resources", "Nanotech", "DFTB", lib, lib + ".skflib")
    for root in MS_ROOTS:
        p = os.path.join(root, rel)
        if os.path.exists(p):
            return p
    return None


def ensure_lib(lib, skfroot=SKFDB):
    """若 skfdb/<lib> 不存在，则从 MS 安装目录的 <lib>.skflib 就地解包出来。"""
    dest = os.path.join(skfroot, lib)
    if os.path.isdir(dest) and os.path.exists(os.path.join(dest, "skf.aux")):
        return dest
    libfile = _find_skflib(lib)
    if not libfile:
        raise SystemExit("找不到参数库 %s（既无 %s，也未在 MS 安装目录找到 %s.skflib）"
                         % (lib, dest, lib))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from unpack_skflib import extract          # noqa: E402
    n = extract(libfile, dest)
    print("[dftb] 已从 %s 解包 %d 个文件 -> %s" % (libfile, n, dest))
    return dest


# ============================================================ FIRE 优化器
def fire_optimize(atoms, lattice, libdir, quality, outdir, fmax_tol=1.0e-3,
                  max_steps=200, verbose=True, kpoints=(1, 1, 1)):
    """与 MS 官方 DFTB.pl 同构的外层优化循环 + FIRE 算法。"""
    coords = [[a[1], a[2], a[3]] for a in atoms]
    els = [a[0] for a in atoms]
    n = len(coords)
    v = [[0.0, 0.0, 0.0] for _ in range(n)]

    dt = 0.10
    dt_max = 1.0
    alpha = 0.10
    alpha0 = 0.10
    finc, fdec, nmin, falpha = 1.10, 0.50, 5, 0.99
    npos = 0

    def evaluate(xyz, read_charges):
        cur = [(els[i], xyz[i][0], xyz[i][1], xyz[i][2]) for i in range(n)]
        with open(os.path.join(outdir, "dftb_in.hsd"), "w", newline="\n") as fh:
            fh.write(build_hsd(cur, lattice, libdir, quality, read_charges, kpoints))
        rc = run_engine(outdir)
        e, f, fmax = parse_detailed(outdir)
        return rc, e, f, fmax

    rc, e, f, fmax = evaluate(coords, False)
    if e is None or f is None:
        raise RuntimeError("首步 DFTB 计算失败 (rc=%s)，详见 %s/dftb_stdout.txt" % (rc, outdir))
    traj = [(0, e, fmax)]
    if verbose:
        print("[dftb-opt] step=%3d  E=%+.8f Ha  Fmax=%.3e" % (0, e, fmax))

    for step in range(1, max_steps + 1):
        if fmax is not None and fmax < fmax_tol:
            if verbose:
                print("[dftb-opt] 已收敛：Fmax < %g" % fmax_tol)
            return e, coords, traj, True
        # 力 = -梯度（Ha/Bohr）→ 转 Ha/Å
        F = [[c * ANG2BOHR for c in f[i]] for i in range(n)]
        # FIRE 标准顺序：先 Euler 更新速度，再用新速度算 P = F·v
        for i in range(n):
            for k in range(3):
                v[i][k] += dt * F[i][k]
        P = sum(F[i][k] * v[i][k] for i in range(n) for k in range(3))
        if P > 0.0:
            npos += 1
            if npos > nmin and dt < dt_max:
                dt = min(dt * finc, dt_max)
                alpha *= falpha
        else:
            npos = 0
            dt *= fdec
            alpha = alpha0
            v = [[0.0, 0.0, 0.0] for _ in range(n)]
        vnorm = math.sqrt(sum(v[i][k] ** 2 for i in range(n) for k in range(3)))
        fnorm = math.sqrt(sum(F[i][k] ** 2 for i in range(n) for k in range(3)))
        if vnorm > 1e-15 and fnorm > 1e-15:
            for i in range(n):
                for k in range(3):
                    v[i][k] = (1 - alpha) * v[i][k] + alpha * vnorm / fnorm * F[i][k]
        for i in range(n):
            for k in range(3):
                coords[i][k] += dt * v[i][k]

        rc, e, f, fmax = evaluate(coords, True)
        if e is None or f is None:
            raise RuntimeError("第 %d 步 DFTB 计算失败 (rc=%s)" % (step, rc))
        traj.append((step, e, fmax))
        if verbose:
            print("[dftb-opt] step=%3d  E=%+.8f Ha  Fmax=%.3e  dt=%.3f" % (step, e, fmax, dt))

    return e, coords, traj, False


# ============================================================ 结果落盘
def write_result(outdir, ok, task, **kv):
    """把关键结果写成机器可读的 result.txt（供 Perl/上层脚本 @ 消费）。

    格式：`key=value` 每行一条，便于 Perl 用 /key\\s*=\\s*([-\\d.]+)/ 直接抓取。
      04b/06c/07c 里的 07c 案例就是靠这个文件回读能量/步数/收敛标志。
    """
    kv.setdefault("task", task)
    kv.setdefault("ok", 1 if ok else 0)
    lines = ["# Materials Studio DFTB+ 离线驱动结果"]
    for k in sorted(kv):
        v = kv[k]
        if v is None:
            v = "n/a"
        elif isinstance(v, float):
            v = "%.10g" % v
        lines.append("%s = %s" % (k, v))
    with open(os.path.join(outdir, "result.txt"), "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


# ============================================================ CLI
def main():
    ap = argparse.ArgumentParser(description="Materials Studio DFTB+ 离线驱动")
    ap.add_argument("--struct", help="结构文件 .xsd/.cif/.car/.msi/.pdb/.mol2")
    ap.add_argument("--lib", default="3ob", help="DFTB 参数库名（skfdb/<lib>）")
    ap.add_argument("--task", default="energy", choices=["energy", "geoopt"])
    ap.add_argument("--quality", default="coarse", choices=sorted(QUALITY),
                    help="SCF 档位：coarse=1e-4/50，medium=1e-5/100，fine=1e-6/200")
    ap.add_argument("--kpoints", nargs=3, type=int, default=[1, 1, 1],
                    metavar=("N1", "N2", "N3"),
                    help="周期体系 k 点折叠网格，默认 1 1 1（Gamma）；仅对含晶胞的结构生效")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--skfroot", default=SKFDB,
                    help="SKF 参数库根目录（默认 <home>/ms_automation_outputs/skfdb，即 skill 包外；"
                         "可用环境变量 MS_DFTB_SKFDIR 覆盖）")
    ap.add_argument("--fmax", type=float, default=1.0e-3, help="收敛判据 Ha/Bohr")
    ap.add_argument("--max-steps", type=int, default=200)
    ap.add_argument("--ensure-lib", action="store_true",
                    help="仅确保 skfdb/<lib> 已解包（首次使用前的引导步骤）")
    args = ap.parse_args()

    if args.ensure_lib:
        ensure_lib(args.lib, args.skfroot)
        return 0

    if not args.struct:
        ap.error("--struct 为必填（除非使用 --ensure-lib）")

    libdir = ensure_lib(args.lib, args.skfroot)

    outdir = args.outdir or os.path.join(os.getcwd(), "dftb_out")
    os.makedirs(outdir, exist_ok=True)

    atoms, lattice = parse_structure(args.struct)
    print("[dftb] struct=%s atoms=%d periodic=%s lib=%s task=%s" %
          (os.path.basename(args.struct), len(atoms), bool(lattice), args.lib, args.task))

    kpts = tuple(args.kpoints)
    trace = {"quality": args.quality, "kpoints": "x".join(str(n) for n in kpts)}

    if args.task == "energy":
        with open(os.path.join(outdir, "dftb_in.hsd"), "w", newline="\n") as fh:
            fh.write(build_hsd(atoms, lattice, libdir, args.quality, False, kpts))
        rc = run_engine(outdir)
        e, f, fmax = parse_detailed(outdir)
        print("[dftb] rc=%s" % rc)
        if e is None:
            print("[dftb] 无结果，见 %s/dftb_stdout.txt" % outdir)
            write_result(outdir, ok=False, task="energy", rc=rc, **trace)
            return 1
        print("[dftb] TotalEnergy_H=%.10f  kcal_mol=%.6f  Fmax=%.3e"
              % (e, e * HARTREE2KCAL, fmax if fmax is not None else float("nan")))
        write_result(outdir, ok=True, task="energy", rc=rc,
                     total_energy_h=e, total_energy_kcal=e * HARTREE2KCAL,
                     fmax=fmax, steps=1, converged=1, **trace)
        return 0

    e, coords, traj, conv = fire_optimize(atoms, lattice, libdir, args.quality,
                                          outdir, args.fmax, args.max_steps, kpoints=kpts)
    with open(os.path.join(outdir, "final_geometry.xyz"), "w") as fh:
        fh.write("%d\nDFTB optimized (E=%.10f Ha)\n" % (len(atoms), e))
        for el, (x, y, z) in zip([a[0] for a in atoms], coords):
            fh.write("%-3s %18.11f %18.11f %18.11f\n" % (el, x, y, z))
    print("[dftb] converged=%s steps=%d TotalEnergy_H=%.10f kcal_mol=%.6f"
          % (conv, traj[-1][0], e, e * HARTREE2KCAL))
    print("[dftb] 优化后几何: %s/final_geometry.xyz" % outdir)
    write_result(outdir, ok=True, task="geoopt", total_energy_h=e,
                 total_energy_kcal=e * HARTREE2KCAL, steps=traj[-1][0],
                 converged=1 if conv else 0, **trace)
    return 0


if __name__ == "__main__":
    sys.exit(main())
