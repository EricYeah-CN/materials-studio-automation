# materials-studio-automation

Version-aware Python automation for BIOVIA Materials Studio via MaterialsScript: modeling, forcefield optimization, quantum calculations (CASTEP / DMol3 / DFTB+ / Forcite / Reflex) and batch result extraction — driven by Python on both MS 2017 (Perl-only) and MS 2026+ (native Python).

> Current version **v2.3.0**. The package ships **zero `.pl` files**: Perl sources for MS 2017 are stored as Python strings in `templates/perl_lib.py` and rendered to the workdir at run time. All 35 Perl cases pass real-machine verification (35/35 PASS, `bin/pl_syntax.py` does true `perl -c` checks using MS's bundled Perl 5.8.9 + a stub `MaterialsScript.pm`).

## Version Awareness

| MS version | Path | Engine |
|---|---|---|
| MS 2017 | Perl-only | Headless `RunMatScript.bat` via the x64 Server (MatServer COM); 32-bit client engine as the quantum-module workaround on AMD / no-AVX-512 machines |
| MS 2026+ | Native Python (`from MaterialsStudio import *`) | Bundled Python + the MaterialsStudio module directory |

Both branches share one paradigm: **get document → get module → set parameters and run → read results**.

## What's Included

- **35 verified Perl cases** (`templates/01–27` + `hello` / `zz_make_box` / batch twins): Forcite geometry optimization / energy / MD / trajectory analysis / RDF / mechanical & elastic properties / cohesive energy density / forcefield screening, CASTEP geo-opt / energy / band structure / band gap, DMol3 geo-opt / DOS, DFTB+, VAMP, crystal building, conformer scan, batch Study Table, Reflex powder XRD, morphology (BFDH + growth), structure geometry analysis, zeolite Si→Al substitution, sorption, AMD-32 variants
- **Version-aware launcher** (`bin/launch.py`): detects the MS version, picks the Perl or Python branch, renders Perl on the fly, lists cases (`--list`), supports `--timeout/--retries/--dry-run`, `--runmode project` (auto-generates `.stp` projects)
- **Result verification** (`bin/verify_results.py`, `bin/result_summary.py`): rc + log + CSV numeric/convergence-flag checks per `references/result.schema.json`; writes `run_manifest.json` / `verify_report.json` after every run
- **Engineering tools**: `bin/preflight.py` (self-check incl. 35/35 Perl syntax + 32-bit engine + SKF + metadata), `bin/selftest.py` (12-item one-click gate), `bin/batch_run.py` (parallel scheduling, failure isolation, resumable, dry-run), `bin/copyscript_diff.py` (CopyScript drift check), `bin/pl_syntax.py` (real `perl -c`), `bin/dftb_offline.py`, `bin/unpack_skflib.py`, `bin/visualize_results.py` (SVG curves + HTML summary from `.xcd`/`.bands`/CSV, stdlib only), `bin/api_discover.py` (scans 694 local API doc pages; quantum-property extensions classified documented/named/deprecated/none — no invented APIs), `bin/cluster_adapter.py` (Windows↔Linux path mapping + SLURM/PBS script generation, generate-only), `bin/calibrate_ms2026.py` (MS 2026 probing & calibration gate)
- **Evidence-based references**: `api_signatures.md`, `case-evidence.md`, `changelog.md`, `troubleshooting.md`, `ms2026_calibration.md`, `quantum_properties.md`, `gui_automation_alternatives.md`, `result.schema.json`

## Repository Layout

```
SKILL.md                    # Manual: paradigm, version matrix, pitfalls, evidence trail
config.example.json         # Copy to config.json and fill in your local MS paths
bin/                        # 15 tools (launcher, verification, batching, calibration, ...)
templates/                  # 27+8 case scripts (.py twins) + perl_lib.py (35 Perl cases as strings)
references/                 # API signatures, evidence, troubleshooting, schema, calibration
```

## Quick Start

```powershell
# 1. Configure your local Materials Studio paths
copy config.example.json config.json   # then edit the ms2017/ms2026 paths

# 2. Self-check: version detection, Perl syntax 35/35, engine, metadata
python bin/preflight.py

# 3. List available cases, then run one (version-aware branch selection)
python bin/launch.py --list
python bin/launch.py --case 01_forcite_geoopt

# 4. Results are verified automatically and summarized
python bin/result_summary.py
```

Minimal inline usage:

```python
from bin.launch import run_case
run_case("08_build_crystal", workdir="out")   # MS2017: renders .pl -> RunMatScript; MS2026: runs .py natively
```

## Key Design Decisions

- **No `.pl` files in the package** — 2017 Perl sources live in `templates/perl_lib.py` as strings; `bin/launch.py` renders them into the workdir at run time (keeps the repo clean and upload-safe).
- **Command construction is injection-safe**: argument lists + per-item quoting, `shell=False` on the Python branch; `--dry-run` for rehearsal.
- **Honest capability flags**: cases that only work on specific builds are labeled (e.g. 6 AMD-32 cases are MS-2017-only); unverified paths are marked `[VERIFY]`, never presented as working.
- **Machine-verified evidence**: every conclusion cites reproducible case scripts, rc values and log/CSV outputs.

## Requirements

- Windows + a licensed BIOVIA Materials Studio installation (2017 or 2026+; MS 2024 is not adapted)
- Python 3.x (stdlib only; no third-party dependencies)
- `config.json` filled in from `config.example.json` (local install paths)

## License

MIT — see [LICENSE](LICENSE)
