# Templates and the API Discovery Workflow (v1.10.0: MS 2017 Perl + MS 2026+ Python)

## Why you cannot write MS scripts from search engines
The complete MS scripting API (class names, method names, property names, enum values) is **only
shipped with the installation media**, stored in the bundled MaterialsScript online help — no
complete public signatures exist. Snippets found online (CSDN etc.) are version-scattered and
often use wrong key names. There are exactly two correct starting points:

1. **Official examples** `D:\Materials Studio 2017\Materials Studio 17.1 x64 Server\share\Examples\Scripting\`
   — strictly matching the 2017 API; these are the "ground-truth templates". Key references:
   - `BuildMethane.pl`        build a structure + Forcite optimization
   - `BuildStudyTable.pl`      aggregate results into a Study Table
   - `ForeachDocument.pl`      iterate 3DAtomistic documents in a project
   - `DFTBEval.pl`             run DMol3/DFTB+ with `Settings(...)`, including exception-handling patterns
2. **Local API docs** `D:\Materials Studio 2017\Materials Studio 17.1\share\doc\content\scripting\scriptingapi\*.htm` (only in the **client** installation)
   — one page per object listing methods / properties / enums.

> **Zero `.pl` files in the package is a design discipline**: skill-hub rejects packages containing
> `.pl` files, so this directory stores **no `.pl` files** and has no `reference/` subdirectory.
> All MS 2017 Perl cases live as **strings** in the `PERL_CASES` dict of `templates/perl_lib.py`.

## The CopyScript starting method (do this first for every new task)
1. Open the Materials Studio GUI and set up the task parameters by hand (module, forcefield, quality...).
2. Click **Copy Script** in the calculation dialog:
   - **MS 2017 (Perl)**: the copied Perl source becomes a new case — organize it as a string entry
     `PERL_CASES["<case_name>"] = r"""..."""` in `perl_lib.py`, and register it in `PERL_CASES_META`
     (module / task / example input / description). While adapting it, add `ARGV` inputs, for-loops, Study Tables.
   - **MS 2026+ (Python)**: paste the copied Python source over the `[VERIFY]`-marked API sections of the
     same-named `templates/<case>.py`; once it runs on the real machine, record calibration evidence per
     `references/ms2026_calibration.md` via `bin/calibrate_ms2026.py --mark-calibrated`.
3. **Do not** save exported scripts as `templates/reference/*.pl` or any `.pl` in this directory — the package
   must stay at zero `.pl`. To keep an archival copy, attach the "original exported script" as a comment or
   string next to the corresponding case, or store it outside the skill package in `~/ms_automation_outputs/`.
4. After adding a Perl case, run `python bin/pl_syntax.py <case>` for a real `perl -c` syntax check
   (license-free); `python bin/launch.py --list` automatically picks up newly registered cases.

## Invocation (always use --case, not bare --script .pl)
```bash
# MS 2017: render from perl_lib.py to <workdir>/<case>.pl, then hand to RunMatScript
python bin/launch.py --case 02_forcite_energy --workdir out -- Methane.xsd

# Show the command without computing (v1.10.0)
python bin/launch.py --case 02_forcite_energy --dry-run --workdir out -- Methane.xsd

# Timeout / retry on failure (v1.10.0)
python bin/launch.py --case 05_castep_energy --timeout 1800 --retries 1 --workdir out -- NaCl.cif

# MS 2026+: bundled Python runs templates/*.py (calibration must be completed first)
python bin/launch.py --ms 2026 --case 01_forcite_geoopt --workdir out -- Methane.xsd
```
`--script PATH` still works for running external scripts in the workdir, but **new cases should always prefer `--case`**.

## flat vs project mode (RunMatScript)
- `-flat` (default): the script operates directly on files in the **working directory**; `$Documents{"x.xsd"}`
  reads .xsd files from the cwd. Best for "a batch of structures in, results out".
- `-project`: runs inside a `<script>.stp` project; the script must import external files into the project itself.
  This mode is not yet machine-verified (see SKILL.md P3-2) — try it on simple cases first.

## Real-machine verification discipline
- Syntax pre-check (license-free): `python bin/pl_syntax.py` (real `perl -c` for all Perl cases);
  single case: `python bin/pl_syntax.py 02_forcite`.
- Real run: `python bin/launch.py --case <name> --workdir <out> -- <structure file>`.
- Success criteria (automated since v1.9.0): no longer `rc=0` alone — after running, `launch.py` automatically checks
  `rc + fatal errors in run.log + key CSV values / convergence flags`, writes `verify_report.json`,
  and only `PASS` counts as success; use `--verify-only` to re-check an existing workdir.
- Artifacts go outside the skill package to `~/ms_automation_outputs`; never pollute the skill package.
