#!python
# bin/common.py — Materials Studio 自动化 skill 的共享配置/路径解析
#
# 设计目标（对应 Aspen skill 的 common.py）：
#   - 路径不写死在脚本里，而是「config.json → 环境变量 → 默认值」三层合并。
#   - 默认值只在下方 DEFAULTS 里出现，且对 MS 2026+ 的路径一律标注 [VERIFY]，
#     因为本机只装了 MS 2017，2026 的精确目录结构需在你机器上用 preflight 确认。
#   - 所有路径解析集中在此，launch.py / preflight.py 都从这里取。

import json
import os
import re

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_JSON = os.path.join(SKILL_DIR, "config.json")

# v1.9.0：MS 2026 Python 路径的校准标记（必须真机跑通后由 calibrate_ms2026.py 写入）
CALIB_DIR = os.path.join(os.path.expanduser("~"), ".materials-studio-automation")
CALIB_MARK = os.path.join(CALIB_DIR, "ms2026_calibrated.json")


def calibration_status():
    """返回 MS 2026 校准状态 dict。ok=True 仅表示已按流程留下证据，不代替真机结论。"""
    if not os.path.isfile(CALIB_MARK):
        return {"ok": False, "reason": "未校准：未找到 %s" % CALIB_MARK}
    try:
        with open(CALIB_MARK, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not data.get("evidence_file") or not os.path.isfile(data["evidence_file"]):
            return {"ok": False, "reason": "校准标记的证据文件不存在"}
        return {"ok": True, "data": data}
    except Exception as exc:
        return {"ok": False, "reason": "校准标记解析失败: %s" % exc}

# ---- 默认值（MS 2017 已在本机核实；MS 2026+ 标 [VERIFY] 待你确认）----------
DEFAULTS = {
    # —— MS 2017（Perl-only，本机已核实）——
    "ms2017": {
        # x64 Server：无头自动化用这个
        "server":  r"D:\Materials Studio 2017\Materials Studio 17.1 x64 Server",
        # 客户端：本地 API 文档 / 示例只在客户端安装里
        "client":  r"D:\Materials Studio 2017\Materials Studio 17.1",
    },
    # —— MS 2026+（Python + Perl 双语言）[VERIFY] ——
    # 以下目录布局为合理推测，preflight 会检测并报告真实值；请用 config.json 或
    # 环境变量覆盖为你机器上的真实路径。
    "ms2026": {
        "home":    r"D:\Materials Studio 2026\Materials Studio 26.0",          # [VERIFY]
        "server":  r"D:\Materials Studio 2026\Materials Studio 26.0 x64 Server",  # [VERIFY]
        # 内置 Python 解释器（MS 2026 自带，用于跑 .py 脚本）
        "python":  r"D:\Materials Studio 2026\Materials Studio 26.0\bin\python.exe",  # [VERIFY]
        # MaterialsStudio 模块所在目录（import MaterialsStudio 需要它在 PYTHONPATH 上）
        "python_module_path": r"D:\Materials Studio 2026\Materials Studio 26.0\lib\python",  # [VERIFY]
    },
}

# ---- 环境变量覆盖键（优先级高于 DEFAULTS，低于 config.json 对应字段）--------
ENV_KEYS = {
    "ms2017": {
        "server": "MS2017_SERVER",
        "client": "MS2017_CLIENT",
    },
    "ms2026": {
        "home": "MS2026_HOME",
        "server": "MS2026_SERVER",
        "python": "MS2026_PYTHON",
        "python_module_path": "MS2026_PY_MODULE",
    },
}


def _load_config_file():
    if os.path.isfile(CONFIG_JSON):
        try:
            with open(CONFIG_JSON, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] config.json 解析失败，回退默认值: {e}", file=__import__("sys").stderr)
    return {}


class MSConfig:
    """解析后的统一配置对象。调用方直接读属性即可。"""

    def __init__(self):
        cfg = _load_config_file()

        # ms2017
        d17 = dict(DEFAULTS["ms2017"])
        d17.update(cfg.get("ms2017", {}))
        for k, envk in ENV_KEYS["ms2017"].items():
            v = os.environ.get(envk)
            if v:
                d17[k] = v
        self.ms2017_server = d17["server"]
        self.ms2017_client = d17["client"]

        # ms2026
        d26 = dict(DEFAULTS["ms2026"])
        d26.update(cfg.get("ms2026", {}))
        for k, envk in ENV_KEYS["ms2026"].items():
            v = os.environ.get(envk)
            if v:
                d26[k] = v
        self.ms2026_home = d26["home"]
        self.ms2026_server = d26["server"]
        self.ms2026_python = d26["python"]
        self.ms2026_python_module_path = d26["python_module_path"]

    # ---- 派生路径（按本机已核实的 MS 惯例推导，2026 需 [VERIFY]）----
    @property
    def ms2017_perl(self):
        return os.path.join(self.ms2017_server, "bin", "perl.exe")

    @property
    def ms2017_perl_lib(self):
        return os.path.join(self.ms2017_server, "lib", "perl")

    @property
    def ms2017_runmatscript(self):
        return os.path.join(self.ms2017_server, "etc", "Scripting", "bin", "RunMatScript.bat")

    @property
    def ms2017_client_bin(self):
        # [v1.5.0] 客户端 bin = AMD/无 AVX-512 机器上跑量子引擎的可用解。
        # 这里是 **32 位** castepexe.exe / dmol3.exe / dftb.exe（无 -xMIC-AVX512 指令流）。
        return os.path.join(self.ms2017_client, "bin")

    @property
    def ms2017_api_doc(self):
        # 本地 API 文档只在【客户端】安装里（2017 已核实）
        return os.path.join(self.ms2017_client, "share", "doc", "content", "scripting", "scriptingapi")

    @property
    def ms2017_api_doc_client_root(self):
        return os.path.join(self.ms2017_client, "share", "doc")

    @property
    def ms2026_runmatscript(self):
        # [VERIFY] 2026 若保留 RunMatScript 则位置同 2017 惯例
        return os.path.join(self.ms2026_server, "etc", "Scripting", "bin", "RunMatScript.bat")

    # ---- 许可包候选（仅提示/自动探测）----
    @property
    def license_candidates(self):
        cands = []
        e = os.environ.get("MSI_LIC_PACK_DIR")
        if e:
            cands.append(e)
        cands += [
            # MS 2017 的 License Pack 沿用老品牌名 Accelrys（本机实测位置）
            r"C:\Program Files (x86)\Accelrys\LicensePack",
            r"C:\ProgramData\Accelrys\LicensePack",
            r"C:\Program Files (x86)\Common Files\Accelrys\LicensePack",
            r"C:\Program Files\BIOVIA\BIOVIA_LicensePack",
            r"D:\BIOVIA\BIOVIA_LicensePack",
            r"D:\Materials Studio 2017\BIOVIA_LicensePack",
        ]
        return cands

    def detect_license_dir(self):
        for c in self.license_candidates:
            if c and os.path.isdir(c):
                return c
        return ""

    def detect_installed_versions(self):
        """探测磁盘上实际存在的 MS 版本，返回 list: ["ms2017", "ms2026", ...]"""
        found = []
        if os.path.isdir(self.ms2017_server):
            found.append("ms2017")
        if os.path.isdir(self.ms2026_home) or os.path.isdir(self.ms2026_server) or os.path.isfile(self.ms2026_python):
            found.append("ms2026")
        return found

    def probe_ms2026(self):
        """[v1.9.0] 自动探测磁盘/注册表上的 MS 2026 安装，返回候选 dict 列表。

        路径仍以 config.json 为准；本函数只给出「真实候选」，供 calibrate_ms2026.py
        回填配置和 preflight 提示，避免 30 个 [VERIFY] 模板被误当可用。
        """
        found = {}

        def add(home, source):
            home = (home or "").strip().rstrip("\\/")
            if not home or not os.path.isdir(home) or home.lower() in found:
                return
            server = home + " x64 Server"
            python_exe = os.path.join(home, "bin", "python.exe")
            mod = os.path.join(home, "lib", "python")
            if not os.path.isdir(mod):
                for alt in (os.path.join(home, "bin", "python"),
                            os.path.join(home, "lib", "python3")):
                    if os.path.isdir(alt):
                        mod = alt
                        break
            found[home.lower()] = {
                "home": home,
                "server": server if os.path.isdir(server) else "",
                "python": python_exe if os.path.isfile(python_exe) else "",
                "python_module_path": mod if os.path.isdir(mod) else "",
                "source": source,
            }

        # 1) 注册表（BIOVIA / Accelrys 安装信息）
        try:
            import winreg
            roots = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\BIOVIA\Materials Studio"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\BIOVIA\Materials Studio"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\BIOVIA\Materials Studio"),
            ]
            for root, path in roots:
                try:
                    with winreg.OpenKey(root, path) as key:
                        i = 0
                        while True:
                            try:
                                _, val, _ = winreg.EnumValue(key, i)
                            except OSError:
                                break
                            i += 1
                            if isinstance(val, str) and "Materials Studio" in val:
                                add(val, "registry:" + path)
                except OSError:
                    pass
        except ImportError:
            pass

        # 2) 常见安装根目录扫描（排除 2017/17.x：只认 2024+ 或 24.x+）
        pattern = re.compile(r"Materials Studio (\d{4}|\d{2}\.\d)", re.I)
        bases = [
            "D:" + os.sep,
            os.path.join("C:" + os.sep, "Program Files", "BIOVIA"),
            os.path.join("C:" + os.sep, "Program Files"),
            os.environ.get("MS2026_HOME", ""),
        ]
        for base in bases:
            if not base or not os.path.isdir(base):
                continue
            try:
                for entry in os.listdir(base):
                    m = pattern.search(entry)
                    if not m:
                        continue
                    token = m.group(1)
                    major = int(token.split(".")[0])
                    if (major >= 2024) if "." not in token else (major >= 24):
                        add(os.path.join(base, entry), "scan:" + base)
            except OSError:
                pass
        return sorted(found.values(), key=lambda d: d["home"])

    def resolve_profile(self, preferred=None):
        """版本感知选路：探测已装版本 → 决定 Perl-only / Python-only。

        规则：
          - 2017  → Perl-only（无头 RunMatScript，MatServer COM；无 Python）
          - 2026+ → Python-only（首选；但 2026 仍保留 .pl/RunMatScript 能力，双语言原生）
        返回 dict：
          installed : 实际存在的版本列表（如 ["ms2017"] / ["ms2017","ms2026"]）
          chosen    : 选定的版本 "ms2017" / "ms2026" / None（都没装）
          language  : "perl" / "python" / None
          ext       : 该版本首选脚本后缀 ".pl" / ".py"
          perl      : {exe, lib, runmatscript, api_doc} 或 None
          python    : {exe, module_path} 或 None
          license   : 探测到的 License Pack 目录 或 ""
        """
        installed = self.detect_installed_versions()
        # 版本优先级：新版在前（2026 优先于 2017）
        order = ["ms2026", "ms2017"]
        if preferred:
            chosen = preferred if preferred in installed else None
        else:
            chosen = next((v for v in order if v in installed), None)

        profile = {
            "installed": installed,
            "chosen": chosen,
            "language": None,
            "ext": None,
            "perl": None,
            "python": None,
            "license": self.detect_license_dir(),
        }
        if chosen is None:
            return profile

        if chosen == "ms2017":
            profile["language"] = "perl"
            profile["ext"] = ".pl"
            profile["perl"] = {
                "exe": self.ms2017_perl,
                "lib": self.ms2017_perl_lib,
                "runmatscript": self.ms2017_runmatscript,
                "api_doc": self.ms2017_api_doc,
            }
        elif chosen == "ms2026":
            profile["language"] = "python"
            profile["ext"] = ".py"
            profile["python"] = {
                "exe": self.ms2026_python,
                "module_path": self.ms2026_python_module_path,
            }
            # 2026 仍保留 Perl/RunMatScript 能力
            profile["perl"] = {
                "exe": self.ms2017_perl,
                "lib": self.ms2017_perl_lib,
                "runmatscript": self.ms2026_runmatscript,
                "api_doc": os.path.join(self.ms2026_home or self.ms2026_server,
                                        "share", "doc", "content", "scripting", "scriptingapi")
                            if (self.ms2026_home or self.ms2026_server) else "",
            }
        return profile


def get_config():
    return MSConfig()


if __name__ == "__main__":
    c = get_config()
    print("ms2017_server        :", c.ms2017_server)
    print("ms2017_perl          :", c.ms2017_perl)
    print("ms2017_runmatscript  :", c.ms2017_runmatscript)
    print("ms2017_api_doc       :", c.ms2017_api_doc)
    print("ms2026_home          :", c.ms2026_home)
    print("ms2026_python        :", c.ms2026_python)
    print("ms2026_py_module     :", c.ms2026_python_module_path)
    print("detected versions    :", c.detect_installed_versions())
