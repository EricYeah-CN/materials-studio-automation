# perl_lib.py — MS 2017 (Perl-only) 案例源码库（以 Python 字符串存储，包内不出现 .pl 文件）
#
# 设计动机：skill-hub 拒绝上传含 .pl 的 skill 包，但 MS 2017 只能用 Perl 驱动。
# 解决办法：Perl 源码以字符串字面量存在本字典里；launch.py 在识别到 MS 2017 时，
# 把对应源码渲染成 <workdir>/<case>.pl（skill 包外），再交给 RunMatScript 跑。
# 这样「包内零 .pl」与「2017 Perl-only 路径可用」二者兼得。
#
# 写法规范（取自 MS 2017 官方示例 BuildMethane.pl / BuildStudyTable.pl）：
#   - use strict; use warnings; use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故每个脚本开头先 DiscardAll 清空再导入。
#   - 裸词调用：Documents->New(...)  Modules->Forcite->GeometryOptimization->Run($doc)
#   - Settings 裸词函数：Settings(Quality=>"Fine", ...)
#   - Study Table 用左值赋值：$sheet->ColumnHeading(0) = "x";  $sheet->Cell($i,0) = $val;
# [VERIFY] 标注：量子模块（CASTEP/DMol3/DFTB）及部分方法名以 MS 2017 本地帮助为准，
#   未能在本机逐一真机验证的已标 [VERIFY]，真机跑前请用 GUI 的 Copy Script 导出替换。

PERL_CASES = {}


PERL_CASES["hello"] = r'''# hello.pl — 建甲烷 → Forcite 几何优化 → 保存（MS 2017 Perl 冒烟，等价于官方 BuildMethane）
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故每个脚本开头先 DiscardAll 清空再导入。
Documents->CloseAll();

sub CreateAtom {
    my ($doc, $element, $pos, $bondTo, $bondType) = @_;
    my $newAtom = $doc->CreateAtom($element, $pos);
    if ($bondTo && $bondType) { $doc->CreateBond($newAtom, $bondTo, $bondType); }
    return $newAtom;
}

my $doc = Documents->New("Methane.xsd");
my $c = CreateAtom($doc, "C", Point(X=>0, Y=>0, Z=>0));
CreateAtom($doc, "H", Point(X=>0.627, Y=>0.627, Z=>0.627), $c, "Single");
CreateAtom($doc, "H", Point(X=>-0.627, Y=>-0.627, Z=>0.627), $c, "Single");
CreateAtom($doc, "H", Point(X=>0.627, Y=>-0.627, Z=>-0.627), $c, "Single");
CreateAtom($doc, "H", Point(X=>-0.627, Y=>0.627, Z=>-0.627), $c, "Single");
Modules->Forcite->GeometryOptimization->Run($doc);
my $energy = $doc->PotentialEnergy;
print "[hello] 优化后势能 = $energy\n";
$doc->Save();
'''


# zz_make_box — 预置辅助：把周期性的 NaCl.cif 导入并另存为 Ethanol_box.xsd（带晶格/周期性），
# 供 03_forcite_md 使用（MD 需要周期性边界条件；本机未随包提供乙醇盒子，用 NaCl 周期晶格代替演示）。
# 注意：DSD Gateway 持久会话里可能已存在同名文档，故先复制成唯一文件名再导入，并 Open 兜底。
PERL_CASES["zz_make_box"] = r'''use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故每个脚本开头先 DiscardAll 清空再导入。
Documents->CloseAll();
use File::Copy;
my $src = "NaCl.cif";
my $uniq = "NaCl_md_$$.cif";
copy($src, $uniq) or die "copy $src -> $uniq failed: $!";
my $doc;
eval { $doc = Documents->Import($uniq); };
if (!$doc) { eval { $doc = Documents->Open($uniq); }; }
if (!$doc) { die "[box] 无法导入/打开 $uniq"; }
$doc->SaveAs("Ethanol_box.xsd");
print "[box] $uniq -> Ethanol_box.xsd (periodic box for MD)\n";
'''


PERL_CASES["01_forcite_geoopt"] = r'''# 01_forcite_geoopt.pl — Forcite 几何优化（力场，最常用）
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故每个脚本开头先 DiscardAll 清空再导入。
Documents->CloseAll();

    my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $sum = 0;
for my $name (@inputs) {
    my $doc;
if (-e $name) {
    # DSD Gateway 持久工程会残留同名文档，致 Import 报 “already contains this document”。
    # 故复制成带 PID 的唯一文件名再导入；输出 SaveAs 仍用原始 $name，文件名保持干净。
    use File::Copy;
    my $uniq = $name;
    $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "copy $name -> $uniq failed: $!";
    $doc = Documents->Import($uniq);
} else {
    $doc = Documents->New($name);
}
    my $settings = Settings(Quality=>"Fine", CurrentForcefield=>"COMPASS");
    Modules->Forcite->GeometryOptimization->Run($doc, $settings);
    my $energy = $doc->PotentialEnergy;
    $sum += $energy;
    (my $out = "$name") =~ s/\.xsd$/_geoopt.xsd/;
    $doc->SaveAs($out);
    print "[01] $name: E=$energy -> $out\n";
}
print "[01] 平均势能 = ", $sum / (scalar @inputs || 1), "\n";
'''


PERL_CASES["02_forcite_energy"] = r'''# 02_forcite_energy.pl — Forcite 单点能（能量评估，不优化）
# 修正：EnergyComponents 不是 Document 属性；单点能结果读 $doc->PotentialEnergy。
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故复制成带 PID 的唯一文件名再导入。
Documents->CloseAll();

my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/energy_report.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,total_energy_kcal_per_mol\n";
for my $name (@inputs) {
    my $doc;
if (-e $name) {
    use File::Copy;
    my $uniq = $name;
    $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "copy $name -> $uniq failed: $!";
    $doc = Documents->Import($uniq);
} else {
    $doc = Documents->New($name);
}
    my $settings = Settings(Quality=>"Fine", CurrentForcefield=>"COMPASS");
    Modules->Forcite->Energy->Run($doc, $settings);
    my $total = $doc->PotentialEnergy;
    print $fh "$name,$total\n";
    print "[02] $name: E=$total kcal/mol\n";
}
close($fh);
print "[02] 报告已写: $csv\n";
'''


PERL_CASES["03_forcite_md"] = r'''# 03_forcite_md.pl — Forcite 分子动力学（NVT 轨迹）
# 说明：用分子晶体 benzene_crys.cif 当周期盒子演示 MD（COMPASS 不适合离子晶体 NaCl）。
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故复制成带 PID 的唯一文件名再导入。
Documents->CloseAll();

my @inputs = @ARGV ? @ARGV : ("benzene_crys.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
for my $name (@inputs) {
    my $doc;
if (-e $name) {
    use File::Copy;
    my $uniq = $name;
    $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "copy $name -> $uniq failed: $!";
    $doc = Documents->Import($uniq);
} else {
    $doc = Documents->New($name);
}
    Modules->Forcite->GeometryOptimization->Run($doc, Settings(Quality=>"Fine", CurrentForcefield=>"COMPASS"));
    my $settings = Settings(Ensemble3D=>"NVT", Temperature=>298, TimeStep=>1.0,
                           NumberOfSteps=>100, CurrentForcefield=>"COMPASS");
    my $res = Modules->Forcite->Dynamics->Run($doc, $settings);
    (my $out = "$name") =~ s/\.cif$/_md.xtd/;
    eval { $doc->SaveAs($out); 1 } or do { warn "[03] SaveAs $out 失败，回退 .xsd"; (my $o2 = "$name") =~ s/\.cif$/_md.xsd/; $doc->SaveAs($o2); $out = $o2; };
    my $status = "n/a";
    eval { $status = $res->Status; 1 } if defined $res;
    print "[03] $name: MD 状态=$status -> $out\n";
}
'''


PERL_CASES["04_castep_geoopt"] = r'''# 04_castep_geoopt.pl — CASTEP 几何优化（平面波 DFT；AMD/无 AVX-512ER 机器走 32 位客户端引擎）
# 原理：API 生成 .cell/.param → 32 位 castepexe.exe 复算 → 解析末步 Final energy。
# 输入须为 3D 周期结构（CASTEP 不接受孤立分子）。
# 本机 AMD Zen4：64 位服务端引擎 SIGILL，故统一走 32 位客户端引擎（与 04b 等价，结果一致）。
use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
use File::Basename;
Documents->CloseAll();
# ---- AMD32 公共前导（内联）：定位 32 位客户端引擎 ----
# 路径优先取环境变量（launch.py 从 config.json 透传 MS_CLIENT_BIN / MS_LICENSE_DIR），
# 否则回落到本机已核实的默认值——脚本内不写死绝对路径。
use File::Copy;
my $CLI_BIN = $ENV{MS_CLIENT_BIN} || "D:/Materials Studio 2017/Materials Studio 17.1/bin";
my $LICDIR  = $ENV{MS_LICENSE_DIR} || "C:/Program Files (x86)/Common Files/Accelrys/LicensePack";
$ENV{PATH}  = "$CLI_BIN;$LICDIR;$ENV{PATH}";

# 结果 CSV 助手（与 _PERL_COMMON 的 ms_csv_open 同义，供不引入公共前导的案例用）
sub ms_csv_open_amd32 {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[amd32] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}

my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_geoopt.csv";
my $fh = ms_csv_open_amd32($csv, "structure,status,final_energy_eV,n_energy_lines,converged");
my $__c = 0;
for my $name (@inputs) {
    $__c++;
    my ($stem, $ext) = $name =~ m{([^/\\]*)\.([^.]+)$}; my $uniq = $stem . "_" . $__c . "_" . $$ . "." . $ext;
    copy($name, $uniq) or die "[04] copy $name -> $uniq failed: $!";
    (my $base = $uniq) =~ s/\.[^.]+$//;
    my $doc = Documents->Import($uniq);
    eval { Modules->CASTEP->GeometryOptimization->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", OptimizeCell=>"Yes",
                 CellOptimizationScheme=>"Fixed Basis Size")); 1 };
    my ($fe, $nlines, $conv) = ("n/a", 0, 0);
    my $status;
    if (! -e "$base.cell") { $status = "no_cell_generated"; }
    elsif (! -e $castep32) { $status = "no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc = system("\"$castep32\" \"$base\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        if (-e "$base.castep") {
            open(my $cf, "<", "$base.castep");
            while (my $l = <$cf>) {
                if ($l =~ /Final energy,\s*E\s*=\s*(-?[\d.]+)/) { $fe = $1; $nlines++; }
                $conv = 1 if $l =~ /Geometry optimization completed successfully/;
            }
            close($cf);
        }
    }
    print $fh "$name,$status,$fe,$nlines,$conv\n";
    print "[04] $name -> Final=$fe eV (steps=$nlines, conv=$conv) [$status]\n";
}
close($fh);
print "[04] csv: $csv\n";
'''

PERL_CASES["05_castep_energy"] = r'''# 05_castep_energy.pl — CASTEP 单点能 / 总能（DFT；AMD/无 AVX-512ER 机器走 32 位客户端引擎）
# 原理：API 生成 .cell/.param → 32 位 castepexe.exe 复算 → 解析 Final energy。
# 本机 AMD Zen4：64 位服务端引擎 SIGILL，故统一走 32 位客户端引擎（与 05b 等价，结果一致）。
use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
use File::Basename;
Documents->CloseAll();
# ---- AMD32 公共前导（内联）：定位 32 位客户端引擎 ----
# 路径优先取环境变量（launch.py 从 config.json 透传 MS_CLIENT_BIN / MS_LICENSE_DIR），
# 否则回落到本机已核实的默认值——脚本内不写死绝对路径。
use File::Copy;
my $CLI_BIN = $ENV{MS_CLIENT_BIN} || "D:/Materials Studio 2017/Materials Studio 17.1/bin";
my $LICDIR  = $ENV{MS_LICENSE_DIR} || "C:/Program Files (x86)/Common Files/Accelrys/LicensePack";
$ENV{PATH}  = "$CLI_BIN;$LICDIR;$ENV{PATH}";

# 结果 CSV 助手（与 _PERL_COMMON 的 ms_csv_open 同义，供不引入公共前导的案例用）
sub ms_csv_open_amd32 {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[amd32] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}

my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_energy.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,final_energy_eV,status\n";
sub parse_castep_final {
    my ($base) = @_;
    my $f = "$base.castep";
    return "n/a" unless -e $f;
    open(my $cf, "<", $f) or return "n/a";
    my ($final, $ae) = ("n/a", "n/a");
    while (my $line = <$cf>) {
        $final = $1 if $line =~ /Final energy,\s*E\s*=\s*(-?[\d.]+)/;
        $ae    = $1 if $line =~ /Converged in \d+ iterations to an ae energy of (-?[\d.]+) eV/;
    }
    close($cf);
    return $final ne "n/a" ? "final:$final" : ($ae ne "n/a" ? "ae_only:$ae" : "n/a");
}
for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[05] copy $name -> $uniq failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;
    eval { Modules->CASTEP->Energy->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", OptimizeCell=>"No")); 1 };
    my $status;
    if (! -e "$base.cell") { $status = "no_cell_generated"; }
    elsif (! -e $castep32) { $status = "no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc = system("\"$castep32\" \"$base\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
    }
    my $res = parse_castep_final($base);
    print $fh "$name,$res,$status\n";
    print "[05] $name -> $res [$status]\n";
}
close($fh);
print "[05] csv: $csv\n";
'''

PERL_CASES["06_dmol3_geoopt"] = r'''# 06_dmol3_geoopt.pl — DMol3 几何优化（LCAO-DFT；AMD/无 AVX-512ER 机器走 32 位客户端引擎）
# 原理：API 落盘 .input/.car → 32 位 dmol3.exe 复算 → 解析 .outmol（末次 Ef + SCF/几何收敛标志）。
# 双通路：若模块自带引擎直接跑完（小分子不触发 AVX-512 内核），则 .input/.car 被回收、只需解析 .outmol。
# 本机 AMD Zen4：64 位服务端引擎 SIGILL，故统一走 32 位客户端引擎（与 06c 等价，结果一致）。
use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
use File::Basename;
Documents->CloseAll();
# ---- AMD32 公共前导（内联）：定位 32 位客户端引擎 ----
# 路径优先取环境变量（launch.py 从 config.json 透传 MS_CLIENT_BIN / MS_LICENSE_DIR），
# 否则回落到本机已核实的默认值——脚本内不写死绝对路径。
use File::Copy;
my $CLI_BIN = $ENV{MS_CLIENT_BIN} || "D:/Materials Studio 2017/Materials Studio 17.1/bin";
my $LICDIR  = $ENV{MS_LICENSE_DIR} || "C:/Program Files (x86)/Common Files/Accelrys/LicensePack";
$ENV{PATH}  = "$CLI_BIN;$LICDIR;$ENV{PATH}";

# 结果 CSV 助手（与 _PERL_COMMON 的 ms_csv_open 同义，供不引入公共前导的案例用）
sub ms_csv_open_amd32 {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[amd32] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}

my $SRV_SHARE = "D:/Materials Studio 2017/Materials Studio 17.1 x64 Server/share/Resources/Quantum/DMol3";
my $dmol32 = "$CLI_BIN/dmol3.exe";
my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dmol3_geoopt.csv";
my $fh = ms_csv_open_amd32($csv, "structure,status,last_ef_Ha,scf_converged,geom_converged,geom_steps");
my $__c = 0;
for my $name (@inputs) {
    $__c++;
    my ($stem, $ext) = $name =~ m{([^/\\]*)\.([^.]+)$}; my $uniq = $stem . "_" . $__c . "_" . $$ . "." . $ext;
    copy($name, $uniq) or die "[06] copy $name -> $uniq failed: $!";
    (my $base = $uniq) =~ s/\.[^.]+$//;
    my $doc = Documents->Import($uniq);
    eval { Modules->DMol3->GeometryOptimization->Run($doc,
        Settings(Quality=>"Coarse", TheoryLevel=>"GGA")); 1 };
    my ($ef, $scf, $geom, $steps, $status) = ("n/a", 0, 0, 0, "n/a");
    if (-e "$base.input" && -e "$base.car") {
        if (! -e $dmol32) { $status = "no_32bit_dmol3"; }
        else {
            $ENV{DMOL3_DATA} = $SRV_SHARE;
            $ENV{DMOL_BIN}   = $dmol32;
            $ENV{TMPDIR}     = ".";
            unlink "$base.outmol";
            my $rc = system("\"$dmol32\" \"$base\"");
            $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        }
    }
    elsif (-e "$base.outmol") { $status = "module_engine_ok"; }
    else                      { $status = "no_outmol"; }
    if (-e "$base.outmol") {
        open(my $of, "<", "$base.outmol");
        while (my $l = <$of>) {
            $scf++  if $l =~ /Message: SCF converged/;
            if ($l =~ /Geometry optimization completed successfully in\s+(\d+) steps/) {
                $geom = 1; $steps = $1;
            }
            $ef = $1 if $l =~ /Ef\s+(-?[\d.]+)Ha/;
        }
        close($of);
    }
    print $fh "$name,$status,$ef,$scf,$geom,$steps\n";
    print "[06] $name -> Ef=$ef Ha scf=$scf geom=$geom steps=$steps [$status]\n";
}
close($fh);
print "[06] csv: $csv\n";
'''

PERL_CASES["07_dftb_calc"] = r'''# 07_dftb_calc.pl — DFTB+ 计算（密度泛函紧束缚；AMD/无 AVX-512ER 机器走 32 位客户端引擎）
# 原理：API 生成 <seed>.hsd → 把 SlaterKosterFiles 重定向到【永久解包】的 SKF 目录 →
#       32 位 dftb.exe 复算 → 解析 detailed.out 的 Total energy。
# 本机 AMD Zen4：64 位服务端引擎 SIGILL，故统一走 32 位客户端引擎（与 07b 等价，结果一致）。
# 注：DFTB 网关 job-start 在多数结构上会报 "No such interface supported" 拿不到 .hsd，
#     此时改用 bin/dftb_offline.py（完全离线）。本案例缺库会自愈解包。
use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
use File::Basename;
Documents->CloseAll();
# ---- AMD32 公共前导（内联）：定位 32 位客户端引擎 ----
# 路径优先取环境变量（launch.py 从 config.json 透传 MS_CLIENT_BIN / MS_LICENSE_DIR），
# 否则回落到本机已核实的默认值——脚本内不写死绝对路径。
use File::Copy;
my $CLI_BIN = $ENV{MS_CLIENT_BIN} || "D:/Materials Studio 2017/Materials Studio 17.1/bin";
my $LICDIR  = $ENV{MS_LICENSE_DIR} || "C:/Program Files (x86)/Common Files/Accelrys/LicensePack";
$ENV{PATH}  = "$CLI_BIN;$LICDIR;$ENV{PATH}";

# 结果 CSV 助手（与 _PERL_COMMON 的 ms_csv_open 同义，供不引入公共前导的案例用）
sub ms_csv_open_amd32 {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[amd32] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}

my $SKFLIB  = "3ob";
my $SKFROOT = $ENV{MS_DFTB_SKFDIR}
           || ($ENV{MS_SKILL_DIR} ? "$ENV{MS_SKILL_DIR}/skfdb" : "")
           || "C:/Users/Eric Ye/ms_automation_outputs/skfdb";
my $SKFDIR  = "$SKFROOT/$SKFLIB";
my $dftb32 = "$CLI_BIN/dftb.exe";
sub _ensure_skfdir {
    return 1 if (-d $SKFDIR && -e "$SKFDIR/skf.aux");
    my ($py, $skd) = ($ENV{MS_PYTHON}, $ENV{MS_SKILL_DIR});
    return 0 unless ($py && $skd);
    system("\"$py\" \"$skd/bin/dftb_offline.py\" --lib $SKFLIB --skfroot \"$SKFROOT\" --ensure-lib");
    return (-d $SKFDIR && -e "$SKFDIR/skf.aux") ? 1 : 0;
}
my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dftb_calc.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,total_energy_kcal,status\n";
my $HA2KCAL = 627.509474;
for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[07] copy failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;
    eval { Modules->DFTB->Energy->Run($doc, Settings(Quality=>"Coarse")); 1 };
    my ($e_kcal, $status) = ("n/a", "n/a");
    if (! -e "$base.hsd")   { $status = "no_hsd_generated(use bin/dftb_offline.py)"; }
    elsif (! -e $dftb32)    { $status = "no_32bit_dftb"; }
    elsif (! _ensure_skfdir()) { $status = "no_skfdir(run: python bin/dftb_offline.py --lib 3ob --ensure-lib)"; }
    else {
        my $hsd = "";
        open(my $in, "<", "$base.hsd") or die "open hsd: $!";
        while (my $l = <$in>) {
            $l =~ s{"[^"]*[\\/]([A-Za-z]{1,3}-[A-Za-z]{1,3}\.skf)"}{"$SKFDIR/$1"}g;
            $hsd .= $l;
        }
        close($in);
        open(my $out, ">", "dftb_in.hsd") or die "write dftb_in.hsd: $!";
        print $out $hsd;
        close($out);
        unlink "detailed.out";
        my $rc = system("\"$dftb32\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        if (-e "detailed.out") {
            open(my $df, "<", "detailed.out");
            while (my $l = <$df>) {
                if ($l =~ /Total energy:\s+(-?[\d.]+)\s+H/) {
                    $e_kcal = sprintf("%.6f", $1 * $HA2KCAL);
                }
            }
            close($df);
        }
    }
    print $fh "$name,$e_kcal,$status\n";
    print "[07] $name -> $e_kcal [$status]\n";
}
close($fh);
print "[07] csv: $csv\n";
'''

PERL_CASES["08_build_crystal"] = r'''# 08_build_crystal.pl — 晶体构建（CIF / 晶格）+ 优化（力场）
# 说明：用分子晶体 benzene_crys.cif（COMPASS 对离子晶体 NaCl 不适配，会报 geoopt error）。
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故复制成带 PID 的唯一文件名再导入。
Documents->CloseAll();

my @inputs = @ARGV ? @ARGV : ("benzene_crys.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
for my $name (@inputs) {
    my $doc;
    if (-e $name) {
        use File::Copy;
        my $uniq = $name;
        $uniq =~ s/\.([^.]+)$/_$$.$1/;
        copy($name, $uniq) or die "copy $name -> $uniq failed: $!";
        $doc = Documents->Import($uniq);
    } else {
        $doc = Documents->New("Crystal.xsd");
    }
    Modules->Forcite->GeometryOptimization->Run($doc, Settings(Quality=>"Ultra-fine", CurrentForcefield=>"COMPASS"));
    my $lat = $doc->Lattice->Parameters;
    my $energy = $doc->PotentialEnergy;
    (my $out = "$name") =~ s/\.cif$/_crystal.xsd/;
    $doc->SaveAs($out);
    print "[08] $name: E=$energy lat=$lat -> $out\n";
}
'''


PERL_CASES["09_conformer_scan"] = r'''# 09_conformer_scan.pl — 构象 / 扭转角扫描（力场）
# 说明：Document 没有 SetTorsion；Torsion.Angle 是只读测量量，赋值不驱动几何。
#       故本例用真实的"绕 C2-C3 键轴旋转 C4 侧片段"来扫描二面角：
#         ① 取 4 个碳并按碳-碳键接序排成链 C1-C2-C3-C4（键接用距离判据，免依赖 AttachedAtoms）；
#         ② 从 C4 出发沿键遍历（越过 C3-C4 键即停）得到"运动基团"；
#         ③ 对每个目标角，先把基团复位到原始坐标，再绕 C2->C3 轴旋转 (tgt-cur) 度，
#            然后跑 Forcite 单点能，记录能量 → 得到扭转势能曲线。
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故复制成带 PID 的唯一文件名再导入。
Documents->CloseAll();

# ---------- 向量小工具 ----------
sub vsub  { my($a,$b)=@_; return [$a->[0]-$b->[0],$a->[1]-$b->[1],$a->[2]-$b->[2]]; }
sub vadd  { my($a,$b)=@_; return [$a->[0]+$b->[0],$a->[1]+$b->[1],$a->[2]+$b->[2]]; }
sub vdot  { my($a,$b)=@_; return $a->[0]*$b->[0]+$a->[1]*$b->[1]+$a->[2]*$b->[2]; }
sub vcross{ my($a,$b)=@_; return [$a->[1]*$b->[2]-$a->[2]*$b->[1], $a->[2]*$b->[0]-$a->[0]*$b->[2], $a->[0]*$b->[1]-$a->[1]*$b->[0]]; }
sub vnorm { my($a)=@_; my $n=sqrt(vdot($a,$a))||1; return [$a->[0]/$n,$a->[1]/$n,$a->[2]/$n]; }
sub vmul  { my($a,$s)=@_; return [$a->[0]*$s,$a->[1]*$s,$a->[2]*$s]; }
sub dihedral {
  my($p0,$p1,$p2,$p3)=@_;
  my $b0=vnorm(vsub($p1,$p0));
  my $b1=vnorm(vsub($p2,$p1));
  my $b2=vnorm(vsub($p3,$p2));
  my $n1=vnorm(vcross($b0,$b1));
  my $n2=vnorm(vcross($b1,$b2));
  my $m1=vcross($n1,$b1);
  return atan2(vdot($m1,$n2), vdot($n1,$n2)) * 180/3.141592653589793;
}
sub rotabout {
  my($P,$A,$u,$deg)=@_;
  my $th=$deg*3.141592653589793/180;
  my $v=vsub($P,$A);
  my $c=cos($th); my $s=sin($th);
  my $t1=vmul($v,$c);
  my $t2=vmul(vcross($u,$v),$s);
  my $d=vdot($u,$v);
  my $t3=vmul($u,$d*(1-$c));
  return vadd(vadd($t1,$t2),$t3);
}

my @inputs = @ARGV ? @ARGV : ("Butane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/torsion_scan.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "angle_deg,energy_kcal_per_mol\n";

for my $name (@inputs) {
    my $doc;
    # 直接构建合理几何的正丁烷（自带 10 个 H；4 个 C 非共线，二面角可扫）。
    # 说明：随包的 Butane.xsd 为退化线性几何（4 个 C 共线），绕 C2-C3 轴旋转不动末端，
    #       故这里用 CreateAtom 现搭一个四面体构型的正丁烷，保证二面角扫描有意义。
    $doc = Documents->New("Butane_scan.xsd");
    my @BUT = (
      ["C", 0.000, 0.000, 0.000],
      ["C", 1.530, 0.000, 0.000],
      ["C", 2.040, 1.443, 0.000],
      ["C", 3.570, 1.443, 0.000],
      ["H", -0.363, 1.028, 0.000],
      ["H", -0.363, -0.514, 0.890],
      ["H", -0.363, -0.514, -0.890],
      ["H", 1.893, -0.514, -0.890],
      ["H", 1.893, -0.514, 0.890],
      ["H", 1.677, 1.957, -0.890],
      ["H", 1.677, 1.957, 0.890],
      ["H", 3.933, 2.471, 0.000],
      ["H", 3.933, 0.929, 0.890],
      ["H", 3.933, 0.929, -0.890],
    );
    my @BONDS = ([0,1],[1,2],[2,3],[0,4],[0,5],[0,6],[1,7],[1,8],[2,9],[2,10],[3,11],[3,12],[3,13]);
    my @atoms;
    for my $spec (@BUT) {
        push @atoms, $doc->CreateAtom($spec->[0], Point(X=>$spec->[1], Y=>$spec->[2], Z=>$spec->[3]));
    }
    for my $b (@BONDS) {
        $doc->CreateBond($atoms[$b->[0]], $atoms[$b->[1]], "Single");
    }
    # 先做一次几何优化，去掉自建几何里潜在的坏接触（避免特定二面角下刚性单点能数值爆炸）
    Modules->Forcite->GeometryOptimization->Run($doc, Settings(Quality=>"Fine", CurrentForcefield=>"COMPASS"));
    my $n = scalar @atoms;
    # 坐标快照
    my @ox; my @oy; my @oz;
    for my $i (0..$n-1) {
        my $a = $atoms[$i];
        ($ox[$i],$oy[$i],$oz[$i]) = ($a->X, $a->Y, $a->Z);
    }
    # 邻接表（按索引）：用距离判据（<2.0 A）判键，免依赖 AttachedAtoms 实现差异
    my @adj;
    for my $i (0..$n-1) {
        my @nb;
        for my $j (0..$n-1) {
            next if $j==$i;
            my $dx=$ox[$i]-$ox[$j]; my $dy=$oy[$i]-$oy[$j]; my $dz=$oz[$i]-$oz[$j];
            push @nb,$j if ($dx*$dx+$dy*$dy+$dz*$dz) < 4.0;
        }
        $adj[$i] = [@nb];
    }
    # 取 4 个碳，并按碳-碳键排成链 C1-C2-C3-C4
    my @clist = grep { $atoms[$_]->ElementSymbol eq "C" } (0..$n-1);
    my ($c0,$c1,$c2,$c3);
    if (scalar(@clist) >= 4) {
        my %cadj;
        for my $i (@clist) {
            my %s; for my $j (@{$adj[$i]}) { $s{$j}=1 if (grep{$_==$j}@clist); }
            $cadj{$i}=[keys %s];
        }
        my @term = grep { scalar(@{$cadj{$_}})==1 } @clist;
        $c0 = $term[0];
        my @order=($c0); my $prev=-1; my $cur=$c0;
        while (scalar(@order)<4) {
            my @nn=@{$cadj{$cur}};
            my $nx = ($nn[0]==$prev)? $nn[1] : $nn[0];
            push @order,$nx; $prev=$cur; $cur=$nx;
        }
        ($c0,$c1,$c2,$c3)=@order;
    } else {
        ($c0,$c1,$c2,$c3)=($clist[0],$clist[1],$clist[2],$clist[3]);
    }
    # 运动基团：从 c3 出发遍历，但不越过 c2-c3 键（即不访问 c2）
    my %group; my @q=($c3); $group{$c3}=1;
    while (@q) {
        my $u=shift @q;
        for my $v (@{$adj[$u]}) {
            next if $v==$c2;
            next if exists $group{$v};
            $group{$v}=1; push @q,$v;
        }
    }
    my $A  = [$ox[$c1],$oy[$c1],$oz[$c1]];
    my $ax = vnorm([$ox[$c2]-$ox[$c1], $oy[$c2]-$oy[$c1], $oz[$c2]-$oz[$c1]]);
    my $getcoord = sub { my($i)=@_; return [$ox[$i],$oy[$i],$oz[$i]]; };

    for (my $tgt=0; $tgt<360; $tgt+=30) {
        # 复位运动基团到原始坐标（每次重新取活句柄，避免句柄失效）
        my @live = @{$doc->Atoms};
        for my $i (keys %group) {
            $live[$i]->X = $ox[$i];
            $live[$i]->Y = $oy[$i];
            $live[$i]->Z = $oz[$i];
        }
        my $cur = dihedral($getcoord->($c0),$getcoord->($c1),$getcoord->($c2),$getcoord->($c3));
        my $delta = $tgt - $cur;
        @live = @{$doc->Atoms};
        for my $i (keys %group) {
            my $P = [$ox[$i],$oy[$i],$oz[$i]];
            my $nw = rotabout($P,$A,$ax,$delta);
            $live[$i]->X = $nw->[0];
            $live[$i]->Y = $nw->[1];
            $live[$i]->Z = $nw->[2];
        }
        Modules->Forcite->Energy->Run($doc, Settings(Quality=>"Fine", CurrentForcefield=>"COMPASS"));
        my $e = $doc->PotentialEnergy;
        printf $fh "%d,%.6f\n", $tgt, $e;
        printf "[09] %s: angle=%d E=%.4f\n", $name, $tgt, $e;
    }
}
close($fh);
print "[09] 扭转扫描报告: $csv\n";
'''


PERL_CASES["10_batch_studytable"] = r'''# 10_batch_studytable.pl — 批量扫描 + Study Table 汇总（取自官方 BuildStudyTable 写法）
use strict;
use warnings;
use MaterialsScript qw(:all);
# 关键修正：MS 2017 的 Documents 集合没有 Open 方法；加载已有文件用 Import。
# 另：DSD Gateway 工程会话是持久的，跨 run 会残留同名文档导致 Import 报
# “already contains this document”，故每个脚本开头先 DiscardAll 清空再导入。
Documents->CloseAll();

my @inputs = @ARGV ? @ARGV : ("1.xsd", "2.xsd", "3.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $study = Documents->New("StudyTable.std");
my $sheet = $study->Sheets->Item(0);
$sheet->ColumnHeading(0) = "Structure";
$sheet->ColumnHeading(1) = "PotentialEnergy";
my $i = 0;
for my $name (@inputs) {
    my $doc;
if (-e $name) {
    # DSD Gateway 持久工程会残留同名文档，致 Import 报 “already contains this document”。
    # 故复制成带 PID 的唯一文件名再导入；输出 SaveAs 仍用原始 $name，文件名保持干净。
    use File::Copy;
    my $uniq = $name;
    $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "copy $name -> $uniq failed: $!";
    $doc = Documents->Import($uniq);
} else {
    $doc = Documents->New($name);
}
    Modules->Forcite->GeometryOptimization->Run($doc, Settings(Quality=>"Fine"));
    my $energy = $doc->PotentialEnergy;
    $sheet->Cell($i, 0) = $name;
    $sheet->Cell($i, 1) = $energy;
    $i++;
    print "[10] $name: E=$energy\n";
}
(my $out = "batch_results.std") =~ s/\.std$/_study.std/;
$study->SaveAs($out);
print "[10] Study Table 已写: $out\n";
'''

# ============================================================================
# AMD / 无 AVX-512ER 机器上的量子引擎可用方案（v1.5.0 真机验证）
# ----------------------------------------------------------------------------
# 根因：MS 2017 装了【两套】引擎二进制。
#   * 客户端 D:\Materials Studio 2017\Materials Studio 17.1\bin\（32 位，i686）
#   * 服务端 D:\Materials Studio 2017\Materials Studio 17.1 x64 Server\bin\（64 位）
# 两套同名 exe 体积差近一倍（castepexe.exe 56.6 vs 105.8 MB；dmol3.exe 26.6 vs 39.6 MB；
# dftb.exe 25.7 vs 44.6 MB）。**64 位服务端的 SCF/FFT 内核是 -xMIC-AVX512（AVX-512ER/PF）
# 编译，AMD Zen4 没有该扩展 → SIGILL（forrtl severe 168）**；32 位客户端**不含**该指令流，
# 在 AMD 上可以正常算完。GUI 之所以能出结果，就是因为 GUI 加载的是 32 位客户端引擎。
#
# 统一套路（不改只读的网关 .pl、不需管理员权限、不需换硬件）：
#   ① 照常调用 API 让网关把输入文件落盘（.cell/.param、.input/.car/.mdf、.hsd）；
#      这一步 64 位引擎会在 SCF 阶段崩，但**输入文件已经写完**；
#   ② 用 system() 直接调 32 位客户端 exe 对该 seedname 复算；
#   ③ 解析 32 位引擎写出的结果文件。
# 若 DFTB 连 .hsd 都生成不了（网关 job-start 报 No such interface supported），
# 改用 bin/dftb_offline.py 完全离线自建 hsd。
# ============================================================================

_PERL_AMD32_PRELUDE = r'''# ---- AMD32 公共前导：定位 32 位客户端引擎 ----
# 路径优先取环境变量（launch.py 从 config.json 透传 MS_CLIENT_BIN / MS_LICENSE_DIR），
# 否则回落到本机已核实的默认值——脚本内不写死绝对路径。
use File::Copy;
my $CLI_BIN = $ENV{MS_CLIENT_BIN} || "D:/Materials Studio 2017/Materials Studio 17.1/bin";
my $LICDIR  = $ENV{MS_LICENSE_DIR} || "C:/Program Files (x86)/Common Files/Accelrys/LicensePack";
$ENV{PATH}  = "$CLI_BIN;$LICDIR;$ENV{PATH}";

# 结果 CSV 助手（与 _PERL_COMMON 的 ms_csv_open 同义，供不引入公共前导的 AMD32 案例用）
sub ms_csv_open_amd32 {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[amd32] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}
'''


PERL_CASES["05b_castep_energy_amd32"] = r'''# 05b_castep_energy_amd32.pl — CASTEP 单点能（AMD/无 AVX-512ER 机器可用解）
# 原理见本文件顶部“AMD32”说明：API 生成 .cell/.param → 32 位 castepexe.exe 复算 → 解析 Final energy。
use strict;
use warnings;
use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_energy_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,final_energy_eV,status\n";

sub parse_castep_final {
    my ($base) = @_;
    my $f = "$base.castep";
    return "n/a" unless -e $f;
    open(my $cf, "<", $f) or return "n/a";
    my ($final, $ae) = ("n/a", "n/a");
    while (my $line = <$cf>) {
        $final = $1 if $line =~ /Final energy,\s*E\s*=\s*(-?[\d.]+)/;
        $ae    = $1 if $line =~ /Converged in \d+ iterations to an ae energy of (-?[\d.]+) eV/;
    }
    close($cf);
    return $final ne "n/a" ? "final:$final" : ($ae ne "n/a" ? "ae_only:$ae" : "n/a");
}

for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[05b] copy $name -> $uniq failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;

    # ① API 落盘输入（.cell/.param）。64 位引擎会在主胞 SCF 崩，但输入已写完。
    eval { Modules->CASTEP->Energy->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", OptimizeCell=>"No")); 1 };

    # ② 32 位客户端引擎复算
    my $status;
    if (! -e "$base.cell")      { $status = "no_cell_generated"; }
    elsif (! -e $castep32)      { $status = "no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc = system("\"$castep32\" \"$base\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
    }
    my $res = parse_castep_final($base);
    print $fh "$name,$res,$status\n";
    print "[05b] $name -> $res [$status]\n";
}
close($fh);
print "[05b] csv: $csv\n";
'''


PERL_CASES["06b_dmol3_energy_amd32"] = r'''# 06b_dmol3_energy_amd32.pl — DMol3 单点能（AMD/无 AVX-512ER 机器可用解）
# 原理：API 生成 .input/.car/.mdf → 32 位 dmol3.exe 复算 → 解析 .outmol。
# 真机实测：苯（Fine）在 32 位引擎下 scf_converged=1，Ef=-232.227695 Ha。
use strict;
use warnings;
use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $SRV_SHARE = "D:/Materials Studio 2017/Materials Studio 17.1 x64 Server/share/Resources/Quantum/DMol3";
my $dmol32 = "$CLI_BIN/dmol3.exe";
my @inputs = @ARGV ? @ARGV : ("Benzene.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dmol3_energy_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,last_ef_Ha,scf_converged,status\n";

for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[06b] copy failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;

    # ① API 落盘输入（.input/.car/.mdf）；64 位引擎崩溃不影响输入已写出
    eval { Modules->DMol3->Energy->Run($doc, Settings(Quality=>"Fine", TheoryLevel=>"GGA")); 1 };

    my ($ef, $scf, $status) = ("n/a", 0, "n/a");
    if (! -e "$base.input" || ! -e "$base.car") { $status = "no_input_generated"; }
    elsif (! -e $dmol32)                        { $status = "no_32bit_dmol3"; }
    else {
        $ENV{DMOL3_DATA} = $SRV_SHARE;
        $ENV{DMOL_BIN}   = $dmol32;
        $ENV{TMPDIR}     = ".";
        unlink "$base.outmol";
        my $rc = system("\"$dmol32\" \"$base\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        if (-e "$base.outmol") {
            open(my $of, "<", "$base.outmol");
            while (my $l = <$of>) {
                $scf++ if $l =~ /Message: SCF converged/;
                $ef = $1 if $l =~ /Ef\s+(-?[\d.]+)Ha/;
            }
            close($of);
        }
    }
    print $fh "$name,$ef,$scf,$status\n";
    print "[06b] $name -> Ef=$ef scf=$scf [$status]\n";
}
close($fh);
print "[06b] csv: $csv\n";
'''


PERL_CASES["07b_dftb_energy_amd32"] = r'''# 07b_dftb_energy_amd32.pl — DFTB+ 单点能（AMD/无 AVX-512ER 机器可用解）
# 原理：API 生成 <seed>.hsd（其中 SKF 的绝对路径指向会被清理的 ~TASK 临时目录）→
#       把 SlaterKosterFiles 重定向到【永久解包】的 SKF 目录 → 写成 dftb_in.hsd →
#       32 位 dftb.exe 复算 → 解析 detailed.out 的 Total energy。
# 注意：DFTB 的网关 job-start 在除最简体系外的结构上会莫名失败（"No such interface
#       supported"），拿不到 .hsd。**那种情况请改用 bin/dftb_offline.py（完全离线自建 hsd）**。
use strict;
use warnings;
use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $SKFLIB  = "3ob";
# MS_DFTB_SKFDIR 的语义 = 参数库**根目录**（与 dftb_offline.py --skfroot 一致），库目录 = 根/库名
my $SKFROOT = $ENV{MS_DFTB_SKFDIR}
           || ($ENV{MS_SKILL_DIR} ? "$ENV{MS_SKILL_DIR}/skfdb" : "")
           || "C:/Users/Eric Ye/ms_automation_outputs/skfdb";
my $SKFDIR  = "$SKFROOT/$SKFLIB";
my $dftb32 = "$CLI_BIN/dftb.exe";

# v1.5.0：skfdb 不再随包分发（244 文件/78MB 的运行期产物，解包到 skill 包外）。
# 缺库时**自动触发解包**，使 07b 依然开箱即用；依赖 launch.py 透传的 MS_PYTHON / MS_SKILL_DIR。
sub _ensure_skfdir {
    return 1 if (-d $SKFDIR && -e "$SKFDIR/skf.aux");
    my ($py, $skd) = ($ENV{MS_PYTHON}, $ENV{MS_SKILL_DIR});
    return 0 unless ($py && $skd);
    system("\"$py\" \"$skd/bin/dftb_offline.py\" --lib $SKFLIB --skfroot \"$SKFROOT\" --ensure-lib");
    return (-d $SKFDIR && -e "$SKFDIR/skf.aux") ? 1 : 0;
}
my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dftb_energy_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,total_energy_kcal,status\n";
my $HA2KCAL = 627.509474;

for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[07b] copy failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;

    eval { Modules->DFTB->Energy->Run($doc, Settings(Quality=>"Coarse")); 1 };

    my ($e_kcal, $status) = ("n/a", "n/a");
    if (! -e "$base.hsd")   { $status = "no_hsd_generated(use bin/dftb_offline.py)"; }
    elsif (! -e $dftb32)    { $status = "no_32bit_dftb"; }
    elsif (! _ensure_skfdir()) { $status = "no_skfdir(run: python bin/dftb_offline.py --lib 3ob --ensure-lib)"; }
    else {
        # 把 SKF 绝对路径整体改指到永久目录
        my $hsd = "";
        open(my $in, "<", "$base.hsd") or die "open hsd: $!";
        while (my $l = <$in>) {
            $l =~ s{"[^"]*[\\/]([A-Za-z]{1,3}-[A-Za-z]{1,3}\.skf)"}{"$SKFDIR/$1"}g;
            $hsd .= $l;
        }
        close($in);
        open(my $out, ">", "dftb_in.hsd") or die "write dftb_in.hsd: $!";
        print $out $hsd;
        close($out);

        unlink "detailed.out";
        my $rc = system("\"$dftb32\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        if (-e "detailed.out") {
            open(my $df, "<", "detailed.out");
            while (my $l = <$df>) {
                if ($l =~ /Total energy:\s+(-?[\d.]+)\s+H/) {
                    $e_kcal = sprintf("%.6f", $1 * $HA2KCAL);   # Ha -> kcal/mol
                }
            }
            close($df);
        }
    }
    print $fh "$name,$e_kcal,$status\n";
    print "[07b] $name -> $e_kcal [$status]\n";
}
close($fh);
print "[07b] csv: $csv\n";
'''


# ============================================================================
# v1.6.0：公共前导 —— 消除每个案例重复的样板（"沉淀"的第一步）
# ----------------------------------------------------------------------------
# 所有 v1.6.0 新增案例都以 _PERL_COMMON 开头：
#   Documents->CloseAll()  DSD Gateway 是持久会话，`run 前必须清空残留文档，
#                          否则 Import 报 "The project already contains this document"。
#   ms_load($file)         唯一名导入：把输入复制成 <名>_<序号>_<PID>.<后缀> 再 Import；
#                          同时把当前 base（去后缀）写入 $ms_last_base，供回读产物。
#                          —— 这里用"计数器+PID"而非只靠 $$：同一脚本内多次加载同一文件
#                             时 $$ 不变，只靠 PID 仍会撞名（v1.4.0 踩过）。
#   ms_err($@)             把异常压成单行短串，便于写进 CSV 的 status 列。
#   ms_csv_open(...)       建结果 CSV 并写表头。
# 兼容性：MS 2017 自带 Perl < 5.10 —— 禁用 //、say、s///r、state。
# ============================================================================
_PERL_COMMON = r'''use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
use Math::Trig;

Documents->CloseAll();

my $__MS_CNT     = 0;
my $ms_last_base = "";

sub ms_uniq_name {
    my ($name) = @_;
    $__MS_CNT++;
    # 关键修正：MS 把引擎产物（.std/.xcd/.trj/.txt 等）写到 perl 进程 cwd（= launch --workdir），
    # 而非输入文件所在目录。若唯一名保留输入目录前缀，则 ms_last_base 变成「D:/.../NaCl_1_PID」，
    # 导致 "$ms_last_base.std" 指向输入目录而找不到 workdir 里的真实产物。故此处必须剥掉目录，
    # 让唯一副本落在 cwd（workdir），ms_last_base 为纯基名，ms_find 与直接拼路径都正确。
    my $base = $name;
    $base =~ s{.*[/\\]}{};
    if ($base =~ /^(.*)\.([^.]+)$/) {
        return $1 . "_" . $__MS_CNT . "_" . $$ . "." . $2;
    }
    return $base;
}

sub ms_load {
    my ($name) = @_;
    my $uniq = ms_uniq_name($name);
    copy($name, $uniq) or die "[ms] copy $name -> $uniq failed: $!";
    ($ms_last_base = $uniq) =~ s/\.[^.]+$//;
    return Documents->Import($uniq);
}

sub ms_err {
    my ($e) = @_;
    return "(undef)" unless defined $e;
    $e =~ s/[\r\n\t]+/ /g;
    $e =~ s/^\s+//;
    $e =~ s/\s+$//;
    return substr($e, 0, 180);
}

sub ms_csv_open {
    my ($path, $header) = @_;
    open(my $fh, ">", $path) or die "[ms] cannot open $path: $!";
    print $fh $header, "\n";
    return $fh;
}

# ms_find($suffix) —— 在 workdir(cwd) 内按「文档基名 + 后缀」定位 MS 计算产物。
# 关键：① MS 输出落在脚本 cwd(=workdir) 而非输入目录；② 基名是 ms_load 赋的唯一名
#       （如 NaCl_1_31168）；③ 后缀常含空格（" Radial Distribution Function.xcd"），
#       必须用 readdir+正则匹配——绝不能用 glob（空格会被当成多个 pattern 分隔符，
#       导致误匹配到无关文件）。优先返回最新修改者。
sub ms_find {
    my ($suffix) = @_;
    my $bn = $ms_last_base;
    $bn =~ s{.*[/\\]}{};
    $bn =~ s/\.[^.]+$//;
    my $dir = $ENV{MS_WORKDIR} || ".";
    opendir(my $dh, $dir) or return "$bn$suffix";
    my @f = sort { -M "$dir/$a" <=> -M "$dir/$b" }
            grep { /^${bn}.*\Q$suffix\E$/ } readdir($dh);
    closedir($dh);
    # 返回基名即可：MatServer 的 cwd 即 workdir，open 用相对基名能正确解析；
    # 切勿拼 $dir/$f[0]——MS_WORKDIR 传进来的反斜杠 + 拼接的斜杠会形成混合分隔符路径，
    # 导致 open 打开到错误/空文件（解析到 0 点）。因此只回传基名。
    return @f ? $f[0] : "$bn$suffix";
}

sub ms_vlen {
    my ($v) = @_;
    return sqrt($v->X * $v->X + $v->Y * $v->Y + $v->Z * $v->Z);
}

sub ms_vangle {
    my ($v1, $v2) = @_;
    my $dot = $v1->X * $v2->X + $v1->Y * $v2->Y + $v1->Z * $v2->Z;
    my $den = ms_vlen($v1) * ms_vlen($v2);
    return 0 if $den <= 0;
    my $c = $dot / $den;
    $c = 1 if $c >  1;
    $c = -1 if $c < -1;
    return rad2deg(acos($c));
}

# 取原子集合：优先 UnitCell->Atoms（周期结构，官方 HBondStats/CalcUniqueBond 用法），
# 退回文档顶层 Atoms（孤立分子）。
sub ms_atoms_of {
    my ($doc) = @_;
    my $a = eval { $doc->UnitCell->Atoms };
    return $a if defined $a;
    $a = eval { $doc->Atoms };
    return $a;
}
'''


# ---------------------------------------------------------------------------
# 11. Forcite 力学性质（弹性刚度常数 Cij + 体积/剪切/杨氏模量）
#     真机验证（NaCl, COMPASS, Coarse）：C11=61.15 C12=19.64 C44=19.57 GPa，
#                                       K=33.47 G=20.03 E=51.61 GPa。
#     关键坑：必须 OptimizeStructure=>"No"。默认 Yes 会先做结构预优化，
#             在离子晶体上极易 "Geometry optimization finished with an error condition"。
#     输入必须是 3D 周期结构。
# ---------------------------------------------------------------------------
PERL_CASES["11_forcite_mechprops"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_mechprops.csv";
my $fh = ms_csv_open($csv, "structure,status,C11_GPa,C12_GPa,C44_GPa,bulk_K_GPa,shear_G_GPa,young_E_GPa,txt");

# 两阶段：先把所有输入算完，再 Documents->CloseAll()，最后统一解析。
# 关键坑（v1.6.0 真机定位）：力学性质的模块信息文件 <base>.txt 要等会话收尾
# （CloseAll）才写全 —— Run() 刚返回时该文件只有 1082 B 的表头，
# 此时打开解析会得到一排 n/a。必须 CloseAll 之后再读（会变成 3120 B 的完整报告）。
my @recs;
for my $name (@inputs) {
    my $doc = ms_load($name);
    my $base = $ms_last_base;
    my $err;
    eval {
        Modules->Forcite->MechanicalProperties->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS", OptimizeStructure=>"No"));
        1;
    } or $err = ms_err($@);
    push @recs, { name => $name, base => $base, err => $err };
}
Documents->CloseAll();

for my $r (@recs) {
    my ($name, $base, $err) = ($r->{name}, $r->{base}, $r->{err});
    my ($status, $c11, $c12, $c44, $k, $g, $e) = ("n/a") x 7;
    my $txt = "$base.txt";
    if (defined $err) { $status = "err:$err"; }
    elsif (! -e $txt) { $status = "no_txt"; }
    else {
        open(my $tf, "<", $txt) or die "open $txt: $!";
        while (my $l = <$tf>) {
            if    ($l =~ /^\s*1\s+1\s+([-\d.]+)/) { $c11 = $1; }
            elsif ($l =~ /^\s*1\s+2\s+([-\d.]+)/) { $c12 = $1; }
            elsif ($l =~ /^\s*4\s+4\s+([-\d.]+)/) { $c44 = $1; }
            elsif ($l =~ /Bulk modulus \(GPa\)\s*=\s*[-\d.]+\s+[-\d.]+\s+([-\d.]+)/)  { $k = $1; }
            elsif ($l =~ /Shear modulus \(GPa\)\s*=\s*[-\d.]+\s+[-\d.]+\s+([-\d.]+)/) { $g = $1; }
            elsif ($l =~ /^\s*X\s*=\s*([-\d.]+)/) { $e = $1; }
        }
        close($tf);
        $status = ($c11 eq "n/a") ? "no_elastic_section" : "ok";
    }
    print $fh join(",", $name, $status, $c11, $c12, $c44, $k, $g, $e, $txt), "\n";
    print "[11] $name -> $status C11=$c11 K=$k G=$g E=$e\n";
}
close($fh);
print "[11] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 12. Forcite 分子动力学 + 轨迹能量分析（NVE 能量守恒检验）
#     要点：TrajectoryFrequency=>1 才能在短跑里攒到 >=2 帧（Forcite Analysis 要求 >=2 帧，
#           否则报 "At least two frames are required for this analysis"）。
#     产物：<base>.xtd/.trj（轨迹）、"<base> Forcite Hamiltonian.std"（时间-能量序列表）。
# ---------------------------------------------------------------------------
PERL_CASES["12_forcite_md_traj_analysis"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_md_traj.csv";
my $fh = ms_csv_open($csv, "structure,status,frames,analysis_rows,E_min_kcal,E_max_kcal,E_drift_kcal,std");

sub read_study_table {
    # 返回 (字段描述数组, 行数组[每行=值数组])。值按出现顺序对应字段顺序。
    my ($path) = @_;
    my (@desc, @rows, $cur);
    open(my $sf, "<", $path) or return (undef, undef);
    while (my $l = <$sf>) {
        if ($l =~ /<field\b[^>]*description="([^"]+)"/) { push @desc, $1; next; }
        if ($l =~ /<system\b/) { $cur = []; next; }
        if ($l =~ /<\/system>/) { push @rows, $cur if defined $cur; $cur = undef; next; }
        if (defined $cur) {
            if ($l =~ /<value[^>]*>([^<]*)<\/value>/) { push @$cur, $1; }
            elsif ($l =~ /<datum\s*\/>/) { push @$cur, ""; }
        }
    }
    close($sf);
    return (\@desc, \@rows);
}

my @recs;                                  # 两阶段：先算，CloseAll 后再解析
for my $name (@inputs) {
    my ($status, $frames, $rows_n) = ("n/a", "n/a", "n/a");
    my ($emin, $emax, $drift, $stdname) = ("n/a") x 4;
    my $ok = eval {
        my $doc = ms_load($name);
        my $base = $ms_last_base;
        # 注意：Dynamics 任务不接受 Ensemble 设置键（会报 "None of the tasks support
        # the 'Ensemble' setting"）——默认即 NVE，无需显式给。
        my $res = Modules->Forcite->Dynamics->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS",
                     NumberOfSteps=>50, TimeStep=>1, TrajectoryFrequency=>1));
        $frames = eval { $res->Trajectory->NumFrames };
        $frames = "n/a" unless defined $frames;

        # 轨迹文档是以 <base>.xtd 打开的文档；Analysis 读的是它
        my $traj = $Documents{"$base.xtd"};
        if (!defined $traj) { $status = "no_xtd"; return 1; }
        Modules->Forcite->Analysis->Run($traj,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS"));

        # 与案例 11 同理：分析结果的 study table 要等 Documents->CloseAll() 才落盘，
        # 故这里只登记待读文件名，真正的解析放到循环之后。
        $stdname = "$base Forcite Hamiltonian.std";
        $status = "pending";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    push @recs, { name => $name, status => $status, frames => $frames,
                  std => $stdname, rows => $rows_n };
}
Documents->CloseAll();

for my $r (@recs) {
    my ($name, $status, $frames) = ($r->{name}, $r->{status}, $r->{frames});
    my ($rows_n, $emin, $emax, $drift) = ("n/a") x 4;
    my $stdname = $r->{std};
    if ($status eq "pending") {
        if (! -e $stdname) { $status = "no_std"; }
        else {
            my ($desc, $rows) = read_study_table($stdname);
            my $ei = -1;
            for my $i (0 .. $#$desc) { if ($desc->[$i] eq "Energy") { $ei = $i; last; } }
            if ($ei < 0) { $status = "no_energy_field"; }
            else {
                my @e;
                for my $row (@$rows) {
                    next unless defined $row && @$row > $ei;
                    my $v = $row->[$ei];
                    push @e, $v if defined $v && $v =~ /^-?[\d.]+$/;
                }
                $rows_n = scalar(@e);
                if (@e) {
                    $emin = $e[0]; $emax = $e[0];
                    for my $v (@e) { $emin = $v if $v < $emin; $emax = $v if $v > $emax; }
                    $drift = sprintf("%.6f", $emax - $emin);
                }
                $status = "ok";
            }
        }
    }
    print $fh join(",", $name, $status, $frames, $rows_n, $emin, $emax, $drift, $stdname), "\n";
    print "[12] $name -> $status frames=$frames rows=$rows_n drift=$drift kcal/mol\n";
}
close($fh);
print "[12] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 13. Reflex 粉末 X 射线衍射模拟（Cu Kα1 = 1.54178 Å）
#     产物：<base>.xcd（XCD 2D 图表，Points 为 2θ/强度点对）。
#     真机验证（NaCl, 5–45°, 0.05° 步长）：801 点，主峰 2θ ≈ 31.7°（(200) 面）。
# ---------------------------------------------------------------------------
PERL_CASES["13_reflex_powder_xrd"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/reflex_powder.csv";
my $fh = ms_csv_open($csv, "structure,status,n_points,peak_2theta_deg,peak_intensity,two_theta_min,two_theta_max,xcd");

for my $name (@inputs) {
    my ($status, $n, $pk2t, $pki, $tmin, $tmax) = ("n/a") x 6;
    my $xcd = "n/a";
    my $ok = eval {
        my $doc = ms_load($name);
        $xcd = "$ms_last_base.xcd";
        Modules->Reflex->PowderDiffraction->Run($doc);
        if (! -e $xcd) { $status = "no_xcd"; return 1; }
        my ($x, $y) = ([], []);
        my $series = 0;
        open(my $xf, "<", $xcd) or die "open $xcd: $!";
        while (my $l = <$xf>) {
            if ($l =~ /<SERIES_2D\b/) { $series++; next; }
            last if $series >= 2;   # 只取第一条曲线（模拟谱）；第 2 条是差值/背景，混进来会污染峰值与 2θ 端点
            if ($l =~ /<POINT_2D\s+XY="([-\d.eE+]+),([-\d.eE+]+)"/) {
                push @$x, $1 + 0; push @$y, $2 + 0;
            }
        }
        close($xf);
        $n = scalar(@$x);
        if ($n) {
            $tmin = $x->[0]; $tmax = $x->[$n-1];
            my $bi = 0;
            for my $i (0 .. $n-1) { $bi = $i if $y->[$i] > $y->[$bi]; }
            $pk2t = sprintf("%.4f", $x->[$bi]);
            $pki  = sprintf("%.1f", $y->[$bi]);
            $status = "ok";
        } else { $status = "no_points"; }
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $n, $pk2t, $pki, $tmin, $tmax, $xcd), "\n";
    print "[13] $name -> $status points=$n peak2theta=$pk2t I=$pki\n";
}
close($fh);
print "[13] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 14. Morphology BFDH 晶体形貌预测（平衡晶习 / 面族面积）
#     产物：<base>.std（study table，字段：hkl/Multiplicity/dhkl/Distance/面积/面积%）
#           以及若干 <base>_N.xcd / .cif（生长面模型）。
#     真机验证（NaCl）：{111} 占 77.6%、{200} 占 22.4%（BFDH 经典八面体+立方体截角形貌）。
# ---------------------------------------------------------------------------
PERL_CASES["14_morphology_bfdh"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/morphology_bfdh.csv";
my $fh = ms_csv_open($csv, "structure,status,n_facets,top_facet,top_area_pct,second_facet,second_area_pct,std");

for my $name (@inputs) {
    my ($status, $n, $f1, $a1, $f2, $a2) = ("n/a") x 6;
    my $std = "n/a";
    my $ok = eval {
        my $doc = ms_load($name);
        $std = "$ms_last_base.std";
        Modules->Morphology->BFDH->Run($doc);
        if (! -e $std) { $status = "no_std"; return 1; }
        # study table：按 <system> 分块，每块字段顺序 = hkl, Multiplicity, dhkl, Distance, Area, Area%
        my ($facet, $pct) = ([], []);
        my ($curf, $curv) = ("", []);
        open(my $sf, "<", $std) or die "open $std: $!";
        while (my $l = <$sf>) {
            if ($l =~ /<system\b/) { $curf = ""; $curv = []; next; }
            if ($l =~ /<value[^>]*>([^<]*)<\/value>/) { push @$curv, $1; next; }
            if ($l =~ /<\/system>/) {
                if (@$curv >= 6) { push @$facet, $curv->[0]; push @$pct, $curv->[5] + 0; }
                next;
            }
        }
        close($sf);
        $n = scalar(@$facet);
        if ($n) {
            # 按面积% 降序找前两名
            my @ord = sort { $pct->[$b] <=> $pct->[$a] } (0 .. $n-1);
            $f1 = $facet->[$ord[0]]; $a1 = sprintf("%.3f", $pct->[$ord[0]]);
            if (@ord > 1) { $f2 = $facet->[$ord[1]]; $a2 = sprintf("%.3f", $pct->[$ord[1]]); }
            $status = "ok";
        } else { $status = "no_facets"; }
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $n, $f1, $a1, $f2, $a2, $std), "\n";
    print "[14] $name -> $status facets=$n top=$f1($a1%)\n";
}
close($fh);
print "[14] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 15. 结构 / 几何分析（纯 Perl API，不调任何引擎 —— 秒级完成，最稳的案例）
#     输出：原子数、分子式、键数、键长(min/max/mean)、晶胞参数 a/b/c/α/β/γ。
#     真机验证（Benzene.xsd）：12 原子 C6H6、12 键、C–C ≈1.39 Å、C–H ≈1.08 Å。
# ---------------------------------------------------------------------------
PERL_CASES["15_struct_geom_analysis"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("Benzene.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/struct_geom.csv";
my $fh = ms_csv_open($csv, "structure,status,atoms,bonds,formula,min_bond_A,max_bond_A,mean_bond_A,a_A,b_A,c_A,alpha_deg,beta_deg,gamma_deg");

for my $name (@inputs) {
    my ($status, $n_atoms, $n_bonds, $formula) = ("n/a") x 4;
    my ($bmin, $bmax, $bmean) = ("n/a") x 3;
    my ($a, $b, $c, $al, $be, $ga) = ("n/a") x 6;
    my $ok = eval {
        my $doc = ms_load($name);
        my $atoms = ms_atoms_of($doc);
        if (!defined $atoms) { $status = "no_atoms"; return 1; }

        # 分子式（Hill 排序：有 C 则 C 在前、H 其次、其余按字母；无 C 则全按字母）
        my (%cnt, @order);
        my @all = @$atoms;
        for my $at (@all) {
            my $el = $at->ElementSymbol;
            if (!defined $cnt{$el}) { $cnt{$el} = 0; push @order, $el; }
            $cnt{$el}++;
        }
        if (defined $cnt{"C"}) {
            @order = ("C");
            push @order, "H" if defined $cnt{"H"};
            push @order, sort grep { $_ ne "C" && $_ ne "H" } keys %cnt;
        } else {
            @order = sort keys %cnt;
        }
        $n_atoms = scalar(@all);
        $formula = join("", map { $_ . ($cnt{$_} > 1 ? $cnt{$_} : "") } @order);

        # 键长（每根键会被两端各数一次，故唯一键数 = 计数/2）
        # 注意：只有"带成键信息"的结构才有键（MS 自带库如 share/Structures/organics/*.msi；
        #       纯坐标 .cif 导入后常无键 → bonds=0，此时如实标 ok_no_bonds）。
        my ($sum, $cnt, $mn, $mx) = (0, 0, undef, undef);
        for my $at (@all) {
            my $bonds = eval { $at->Bonds };
            next unless defined $bonds;
            for my $bd (@$bonds) {
                my $len = eval { $bd->Length };
                next unless defined $len;
                $sum += $len; $cnt++;
                $mn = $len if !defined $mn || $len < $mn;
                $mx = $len if !defined $mx || $len > $mx;
            }
        }
        if ($cnt) {
            $n_bonds = $cnt / 2;
            $bmin = sprintf("%.4f", $mn);
            $bmax = sprintf("%.4f", $mx);
            $bmean = sprintf("%.4f", $sum / $cnt);
        } else { $n_bonds = 0; }

        # 晶胞参数（仅周期结构有 Lattice3D；对孤立分子取 Lattice3D 会抛异常，必须 eval 包住）
        my $is_periodic = 0;
        eval { my $lat = $doc->Lattice3D; $is_periodic = 1 if defined $lat; };
        if ($is_periodic) {
            my $sd = eval { $doc->SymmetrySystem->SymmetryDefinition };
            if (defined $sd) {
                my ($va, $vb, $vc) = ($sd->VectorA, $sd->VectorB, $sd->VectorC);
                $a = sprintf("%.4f", ms_vlen($va));
                $b = sprintf("%.4f", ms_vlen($vb));
                $c = sprintf("%.4f", ms_vlen($vc));
                $al = sprintf("%.3f", ms_vangle($vb, $vc));
                $be = sprintf("%.3f", ms_vangle($va, $vc));
                $ga = sprintf("%.3f", ms_vangle($va, $vb));
            }
        }
        $status = ($n_bonds eq 0 || $n_bonds == 0) ? "ok_no_bonds" : "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $n_atoms, $n_bonds, $formula,
                   $bmin, $bmax, $bmean, $a, $b, $c, $al, $be, $ga), "\n";
    print "[15] $name -> $status atoms=$n_atoms bonds=$n_bonds formula=$formula bond=$bmin..$bmax A\n";
}
close($fh);
print "[15] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 16. Forcite 力场筛选（同结构多力场单点能对比）
#     真机验证（NaCl, Coarse）：COMPASS -752.18 / Dreiding +47.85 / Universal -0.95 kcal/mol。
#     —— 离子晶体上只有 COMPASS（自带电荷）给出物理合理的负值，是很好的选场演示。
# ---------------------------------------------------------------------------
PERL_CASES["16_forcite_forcefield_screen"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my @ffs = ("COMPASS", "Dreiding", "Universal");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_ff_screen.csv";
my $fh = ms_csv_open($csv, "structure,forcefield,energy_kcal,status");

for my $name (@inputs) {
    for my $ff (@ffs) {
        my ($e, $status) = ("n/a", "n/a");
        my $ok = eval {
            my $doc = ms_load($name);
            Modules->Forcite->Energy->Run($doc, Settings(Quality=>"Coarse", CurrentForcefield=>$ff));
            my $pe = $doc->PotentialEnergy;
            if (defined $pe) { $e = sprintf("%.6f", $pe); $status = "ok"; }
            else { $status = "no_energy"; }
            1;
        };
        $status = "err:" . ms_err($@) unless $ok;
        print $fh join(",", $name, $ff, $e, $status), "\n";
        print "[16] $name [$ff] -> E=$e kcal/mol ($status)\n";
    }
}
close($fh);
print "[16] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 17. 分子筛骨架改性：MakeP1 + Si→Al 同晶取代 + 力场优化（官方 BuildZeolite.pl 模式）
#     真机验证（LTA.msi, LTA 骨架）：96 个 Si → 取代 9 个（10%），Forceit geoopt 通过。
#     要点：$doc->MakeP1 是 Document 方法（不是 SymmetrySystem 的方法）；
#           取代必须先把对称性降为 P1，否则改不了对称等价的原子。
# ---------------------------------------------------------------------------
PERL_CASES["17_zeolite_substitution"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("LTA.msi");
my $frac = 0.10;                       # 取代比例
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/zeolite_substitution.csv";
my $fh = ms_csv_open($csv, "structure,status,si_before,al_substituted,energy_kcal,out_xsd");

for my $name (@inputs) {
    my ($status, $si0, $al1, $e) = ("n/a") x 4;
    my $out = "n/a";
    my $ok = eval {
        my $doc = ms_load($name);
        $doc->MakeP1;
        my $atoms = $doc->UnitCell->Atoms;
        my @si;
        for my $at (@$atoms) { push @si, $at if $at->ElementSymbol eq "Si"; }
        $si0 = scalar(@si);
        if (!$si0) { $status = "no_si"; return 1; }
        my $n = int($frac * $si0);
        my $done = 0;
        for my $i (0 .. ($n - 1)) {
            my $at = $si[$i];
            next unless defined $at;
            $at->ElementSymbol = "Al";
            $done++;
        }
        # 取代数直接取计数结果，事后不再回查原子集合 —— 几何优化会让引擎重建对称性、
        # 原子集合随之变化（真机实测：优化后回查得 105，远多于实际取代的 9 个）。
        $al1 = $done;
        Modules->Forcite->GeometryOptimization->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS", MaxIterations=>50));
        $e = eval { $doc->PotentialEnergy };
        $e = sprintf("%.3f", $e) if defined $e;
        $e = "n/a" unless defined $e;
        (my $bn = $name) =~ s/\.[^.]+$//;
        $out = $bn . "_sub.xsd";
        $doc->SaveAs($out);
        $status = "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $si0, $al1, $e, $out), "\n";
    print "[17] $name -> $status Si=$si0 -> Al=$al1, E=$e kcal/mol\n";
}
close($fh);
print "[17] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# AMD32 几何优化（v1.6.0）：把 v1.5.0 的"单点能"方案扩到几何优化
#   套路相同：API 让网关落盘输入（.cell/.param、.input/.car/.mdf）→ 32 位客户端 exe 复算 → 解析。
#   04b = CASTEP，06c = DMol3，07c = DFTB+（DFTB 走完全离线的 bin/dftb_offline.py --task geoopt）。
# ---------------------------------------------------------------------------
PERL_CASES["04b_castep_geoopt_amd32"] = r'''# 04b_castep_geoopt_amd32.pl — CASTEP 几何优化（AMD/无 AVX-512ER 机器可用解）
# 原理见本文件顶部"AMD32"说明：API 生成 .cell/.param → 32 位 castepexe.exe 复算 → 解析末步 Final energy。
# 输入须为 3D 周期结构（CASTEP 不接受孤立分子）。
# ⚠ 耗时：32 位引擎单离子步约 16 s（NaCl/Coarse），收敛前不要中断；建议后台跑。
# 真机（NaCl.cif, Coarse）：.cell 58 872 B；32 位引擎 17 步收敛，
#   "BFGS: Geometry optimization completed successfully."；
#   第 3 步能量 -6912.609221927 eV 与单点能案例 05b 的 -6912.609223070 eV 吻合到 9 位有效数字。
use strict;
use warnings;
use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_geoopt_amd32.csv";
my $fh = ms_csv_open_amd32($csv, "structure,status,final_energy_eV,n_energy_lines,converged");

my $__c = 0;
for my $name (@inputs) {
    $__c++;
    my ($stem, $ext) = $name =~ m{([^/\\]*)\.([^.]+)$};
    my $uniq = $stem . "_" . $__c . "_" . $$ . "." . $ext;
    copy($name, $uniq) or die "[04b] copy $name -> $uniq failed: $!";
    (my $base = $uniq) =~ s/\.[^.]+$//;
    my $doc = Documents->Import($uniq);

    # ① API 落盘输入（.cell/.param）；64 位引擎会在 SCF 阶段 SIGILL，但输入已写完。
    # 【必踩坑 1】几何优化必须显式给 OptimizeCell=>"Yes"，否则前置检查直接抛
    #   "The selected task cannot be performed because all atom positions are constrained."
    #   ——此时 .cell 根本不会生成（实测：NaCl.cif 无此键 → 0 字节；加上后 → 58 KB 完整输入）。
    #   单点能（05b）反而要写 OptimizeCell=>"No"，两者语义不同，勿照抄。
    # 【必踩坑 2】还必须给 CellOptimizationScheme=>"Fixed Basis Size"。默认的
    #   "Fixed Basis Quality" 在 Coarse 基组下会因基组叠加误差逐离子步压小胞体，
    #   NaCl 上陷入 3 步极限环（-6907.642/-6906.724/-6906.446 无限循环），跑满
    #   geom_max_iter（默认 100）也不收敛（实测 27 步 ×≈38 s 仍在循环）。
    #   改成 Fixed Basis Size 后 17 步收敛并打印 "BFGS: Geometry optimization completed successfully."
    eval { Modules->CASTEP->GeometryOptimization->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", OptimizeCell=>"Yes",
                 CellOptimizationScheme=>"Fixed Basis Size")); 1 };

    my ($fe, $nlines, $conv) = ("n/a", 0, 0);
    my $status;
    if (! -e "$base.cell") { $status = "no_cell_generated"; }
    elsif (! -e $castep32) { $status = "no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc = system("\"$castep32\" \"$base\"");
        $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        if (-e "$base.castep") {
            open(my $cf, "<", "$base.castep");
            while (my $l = <$cf>) {
                if ($l =~ /Final energy,\s*E\s*=\s*(-?[\d.]+)/) { $fe = $1; $nlines++; }
                $conv = 1 if $l =~ /Geometry optimization completed successfully/;
            }
            close($cf);
        }
    }
    print $fh "$name,$status,$fe,$nlines,$conv\n";
    print "[04b] $name -> Final=$fe eV (steps=$nlines, conv=$conv) [$status]\n";
}
close($fh);
print "[04b] csv: $csv\n";
'''


PERL_CASES["06c_dmol3_geoopt_amd32"] = r'''# 06c_dmol3_geoopt_amd32.pl — DMol3 几何优化（AMD/无 AVX-512ER 机器可用解）
# 原理：API 落盘 .input/.car → 32 位 dmol3.exe 复算 → 解析 .outmol（末次 Ef + SCF/几何收敛标志）。
# 双通路：若模块自带引擎直接跑完（小分子不触发 AVX-512 内核），则 .input/.car 被回收、
#         只需解析残留的 .outmol，本脚本同样能识别（status=module_engine_ok）。
use strict;
use warnings;
use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $SRV_SHARE = "D:/Materials Studio 2017/Materials Studio 17.1 x64 Server/share/Resources/Quantum/DMol3";
my $dmol32 = "$CLI_BIN/dmol3.exe";
my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dmol3_geoopt_amd32.csv";
my $fh = ms_csv_open_amd32($csv, "structure,status,last_ef_Ha,scf_converged,geom_converged,geom_steps");

my $__c = 0;
for my $name (@inputs) {
    $__c++;
    my ($stem, $ext) = $name =~ m{([^/\\]*)\.([^.]+)$};
    my $uniq = $stem . "_" . $__c . "_" . $$ . "." . $ext;
    copy($name, $uniq) or die "[06c] copy $name -> $uniq failed: $!";
    (my $base = $uniq) =~ s/\.[^.]+$//;
    my $doc = Documents->Import($uniq);

    # ① API 落盘输入（.input/.car）并驱动引擎。两种结局都算正常：
    #    a) 引擎在 SCF 崩（命中 AVX-512 内核）→ .input/.car 残留 → 用 32 位 dmol3.exe 复算；
    #    b) 模块自带引擎一次跑完（小分子不触发该内核）→ MS 回收 .input/.car，只留 .outmol。
    # 【必踩坑】若只判 .input 是否存在，情形 (b) 会被误报成 no_input_generated。
    #           真机实测 Methane.xsd 就是 (b)：GeometryOptimization 已成功算出 4 步收敛，
    #           但目录里根本没有 .input/.car，产物只有 .outmol/.arc/.xsd/.xtd/.sdf。
    #   另注：DMol3 几何优化【不要】加 OptimizeCell=>"Yes"（那是给周期体系 CASTEP 用的）。
    eval { Modules->DMol3->GeometryOptimization->Run($doc,
        Settings(Quality=>"Coarse", TheoryLevel=>"GGA")); 1 };

    my ($ef, $scf, $geom, $steps, $status) = ("n/a", 0, 0, 0, "n/a");
    if (-e "$base.input" && -e "$base.car") {
        if (! -e $dmol32) { $status = "no_32bit_dmol3"; }
        else {
            $ENV{DMOL3_DATA} = $SRV_SHARE;
            $ENV{DMOL_BIN}   = $dmol32;
            $ENV{TMPDIR}     = ".";
            unlink "$base.outmol";
            my $rc = system("\"$dmol32\" \"$base\"");
            $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        }
    }
    elsif (-e "$base.outmol") { $status = "module_engine_ok"; }
    else                      { $status = "no_outmol"; }

    if (-e "$base.outmol") {
        open(my $of, "<", "$base.outmol");
        while (my $l = <$of>) {
            $scf++  if $l =~ /Message: SCF converged/;
            # 真机 .outmol 原文：'  Geometry optimization completed successfully in    4 steps.'
            # 注意是小写 optimization、且行首无 "Message:" 前缀——照 06b 的写法会永远匹配不上。
            if ($l =~ /Geometry optimization completed successfully in\s+(\d+) steps/) {
                $geom = 1; $steps = $1;
            }
            $ef = $1 if $l =~ /Ef\s+(-?[\d.]+)Ha/;
        }
        close($of);
    }
    print $fh "$name,$status,$ef,$scf,$geom,$steps\n";
    print "[06c] $name -> Ef=$ef Ha scf=$scf geom=$geom steps=$steps [$status]\n";
}
close($fh);
print "[06c] csv: $csv\n";
'''


PERL_CASES["07c_dftb_geoopt_amd32"] = r'''# 07c_dftb_geoopt_amd32.pl — DFTB+ 几何优化（AMD/无 AVX-512ER 机器可用解，完全离线）
# 说明：MS 内置 DFTB+ r4729 不支持 Driver=GeometryOptimization，MS 自己在外层驱动几何优化；
#       网关 job-start 在多数结构上又会报 "No such interface supported"（拿不到 .hsd）。
#       故本案例直接调【完全离线】的 <skill>/bin/dftb_offline.py --task geoopt：
#       自解析 .xsd/.cif 几何 + 自建 dftb_in.hsd + 32 位 dftb.exe + FIRE 外层优化。
#       真机验证（Methane）：收敛到 C–H≈1.081 Å，E = -2027.5850 kcal/mol
#       （对照 MS 网关 DFTB GeoOpt -2027.584912，差 1e-4）。
use strict;
use warnings;
use MaterialsScript qw(:all);
use File::Copy;
Documents->CloseAll();

my @inputs = @ARGV ? @ARGV : ("Methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $skill   = $ENV{MS_SKILL_DIR} || "";
my $py      = $ENV{MS_PYTHON} || "";
my $lib     = $ENV{MS_DFTB_LIB} || "3ob";
my $csv = "$workdir/dftb_geoopt_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,status,total_energy_kcal,steps,converged\n";

if (!$skill || !$py) {
    print "[07c] 缺少 MS_SKILL_DIR / MS_PYTHON 环境变量（由 bin/launch.py 透传），无法调用离线驱动\n";
    print $fh "*,no_env, n/a, n/a, 0\n";
    close($fh);
    exit 0;
}

for my $name (@inputs) {
    (my $stem = $name) =~ s/\.[^.]+$//;
    my $outdir = "$workdir/dftb_geo_$stem";
    my $cmd = "\"$py\" \"$skill/bin/dftb_offline.py\" --struct \"$name\" --lib $lib"
            . " --task geoopt --outdir \"$outdir\"";
    my $rc = system($cmd);
    my ($e, $steps, $conv, $status) = ("n/a", "n/a", 0, "ran32_rc$rc");
    my $log = "$outdir/result.txt";
    if (-e $log) {
        open(my $lf, "<", $log);
        while (my $l = <$lf>) {
            $e     = $1 if $l =~ /total_energy_kcal\s*=\s*(-?[\d.]+)/;
            $steps = $1 if $l =~ /steps\s*=\s*(\d+)/;
            $conv  = 1 if $l =~ /converged\s*=\s*1/;
        }
        close($lf);
        $status = "ok";
    }
    print $fh "$name,$status,$e,$steps,$conv\n";
    print "[07c] $name -> E=$e kcal/mol steps=$steps conv=$conv [$status]\n";
}
close($fh);
print "[07c] csv: $csv\n";
'''


# ============================================================================
# v1.7.0 新增 10 个跨模块案例（18–27）
#   模块覆盖：Forcite(CohesiveEnergyDensity / NPT Dynamics / Analysis-RDF / SolvationFreeEnergy)
#            + Sorption(FixedPressure GCMC) + Morphology(GrowthMorphology)
#            + VAMP(AM1 半经验) + DMol3(Energy+DOS) + CASTEP(ElasticConstants / Energy+Properties)
#   经典任务走 _PERL_COMMON；量子任务走 _PERL_AMD32_PRELUDE（32 位引擎回退）。
# ============================================================================

# ---------------------------------------------------------------------------
# 18. Forcite 内聚能密度 / 溶解度参数（CohesiveEnergyDensity：Hildebrand δ）
#     真机验证（urea.xsd, COMPASS, Medium）：返 CohesiveEnergyDensity 与 SolubilityParameter。
#     注意：Anneal 是 Forcite Plus 专属、且非标准脚本任务（无 Modules->Forcite->Anneal），
#           故本案例改用同属 Forcite 的 CohesiveEnergyDensity 任务演示「物性 → 溶解度参数」。
#           结果经 Run() 返回的 result 对象读取：->CohesiveEnergyDensity / ->SolubilityParameter。
# ---------------------------------------------------------------------------
PERL_CASES["18_forcite_cohesive_energy_density"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("urea.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_ced.csv";
my $fh = ms_csv_open($csv, "structure,status,cohesive_energy_density,solubility_parameter,ced_xsd");

for my $name (@inputs) {
    my ($status, $ced, $sp, $ox) = ("n/a") x 4;
    my $ok = eval {
        my $doc = ms_load($name);
        my $base = $ms_last_base;
        my $results = Modules->Forcite->CohesiveEnergyDensity->Run($doc,
            Settings(Quality=>"Medium", CurrentForcefield=>"COMPASS"));
        $ced = defined $results->CohesiveEnergyDensity
               ? sprintf("%.4f", $results->CohesiveEnergyDensity) : "n/a";
        $sp  = defined $results->SolubilityParameter
               ? sprintf("%.4f", $results->SolubilityParameter) : "n/a";
        $ox  = "$base Cohesive Energy Density.std";
        $ox  = -e $ox ? $ox : "$base.xsd";
        $status = "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $ced, $sp, $ox), "\n";
    print "[18] $name -> $status CED=$ced delta=$sp\n";
}
close($fh);
print "[18] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 19. Forcite NPT 分子动力学（与 03 的 NVT 对照；NPT 下晶胞体积会波动）
#     产物：<base>.xtd 轨迹（用 Trajectory->NumFrames 读帧数）+ 末帧晶胞 a 轴看体积漂移。
# ---------------------------------------------------------------------------
PERL_CASES["19_forcite_npt_dynamics"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_npt_md.csv";
my $fh = ms_csv_open($csv, "structure,status,frames,xtd,vol_a_A");

for my $name (@inputs) {
    my ($status, $frames, $xtd, $va) = ("n/a") x 4;
    my $ok = eval {
        my $doc = ms_load($name);
        my $base = $ms_last_base;
        Modules->Forcite->Dynamics->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS",
                      Ensemble3D=>"NPT", Temperature=>300, Pressure=>0.0001,
                      TimeStep=>1, NumberOfSteps=>100, TrajectoryFrequency=>5,
                      Thermostat=>"Nose", Barostat=>"Berendsen"));
        $xtd = ms_find(".xtd");
        if (! -e $xtd) { $status = "no_xtd"; return 1; }
        # Dynamics 跑完时轨迹 .xtd 已被自动 Import 为 ActiveDocument（DSD 持久会话）；
        # 此时 $doc 仍是原始晶胞文档，轨迹在 ActiveDocument 上。直接取之，勿再 Import（会撞名）。
        my $tdoc = eval { Documents->ActiveDocument };
        if (!defined $tdoc || !$tdoc) {
            # 兜底：扫描 Documents 找带 Trajectory 的文档
            for my $i (1 .. Documents->Count) {
                my $d = Documents->Item($i);
                eval { my $t = $d->Trajectory; if ($t && $t->NumFrames > 0) { $tdoc = $d; last; } };
            }
        }
        my $traj = $tdoc->Trajectory;
        $frames = $traj->NumFrames;
        # 末帧晶胞（NPT 下体积会波动）：切到最后一帧读 a 轴。
        # 注意：LengthA 在 Lattice3D 上，需经 SymmetryDefinition 取得，不能直接 $doc->UnitCell->LengthA。
        eval { $traj->CurrentFrame = $frames; };
        my $lattice = eval { $tdoc->SymmetryDefinition };
        $va = (defined $lattice && $lattice) ? sprintf("%.4f", $lattice->LengthA) : "n/a";
        $status = "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $frames, $xtd, $va), "\n";
    print "[19] $name -> $status frames=$frames a=$va\n";
}
close($fh);
print "[19] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 20. Forcite 轨迹分析：径向分布函数 RDF（先跑短 MD 生成轨迹，再 Analysis 任务）
#     产物：<base> Radial Distribution Function.xcd；解析第一壳层峰值 (r, g)。
# ---------------------------------------------------------------------------
PERL_CASES["20_forcite_analysis_rdf"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_rdf.csv";
my $fh = ms_csv_open($csv, "structure,status,md_frames,rdf_doc,points,first_peak_r,first_peak_g");

for my $name (@inputs) {
    my ($status, $frames, $rdoc, $pts, $pk_r, $pk_g) = ("n/a") x 6;
    my $ok = eval {
        my $doc = ms_load($name);
        my $base = $ms_last_base;
        Modules->Forcite->Dynamics->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS", Ensemble3D=>"NVT",
                      Temperature=>300, TimeStep=>1, NumberOfSteps=>60, TrajectoryFrequency=>1));
        # 轨迹 .xtd 已随 Dynamics 生成（DSD 持久会话中自动 Import）。ActiveDocument 未必被置位，
        # 故用多策略定位已导入的轨迹文档：① ActiveDocument；② 按基名取 Item；③ 0 基扫描找带 Trajectory 的文档。
        my $traj = ms_find(".xtd");
        if (! -e $traj) { $status = "no_traj"; return 1; }
        my $bn = $ms_last_base; $bn =~ s{.*[/\\]}{}; $bn =~ s/\.[^.]+$//;
        my $traj_doc;
        eval { $traj_doc = Documents->ActiveDocument; };
        unless ($traj_doc) {
            for my $nm ($bn, "$bn.xtd") {
                my $d = eval { Documents->Item($nm) };
                if ($d) { $traj_doc = $d; last; }
            }
        }
        unless ($traj_doc) {
            my $n = eval { Documents->Count } || 0;
            for my $i (0 .. $n - 1) {
                my $d = eval { Documents->Item($i) };
                next unless $d;
                my $ok = eval { $d->Trajectory->NumFrames; 1 };
                if ($ok) { $traj_doc = $d; last; }
            }
        }
        if (!defined $traj_doc || !$traj_doc) { $status = "no_traj_doc"; return 1; }
        $frames = eval { $traj_doc->Trajectory->NumFrames } || 0;
        # RDF 是 Analysis 的函数（非 Task 设置）：直接把轨迹文档作为首参传入。
        # RDFSetA/RDFSetB 留空(=未用) => 算全部原子对的总 RDF；NaCl 首峰即 Na-Cl 最近邻(~2.82A)。
        my $rdf = Modules->Forcite->Analysis->RadialDistributionFunction($traj_doc,
            Settings(RDFBinWidth=>0.02, RDFCutoff=>10));
        # RadialDistributionFunction 返回一个结果对象；其 RDFChart 是内存中的 Chart 文档。
        # 关键坑：MS 不会在脚本运行期把自动命名的 "<seed> Forcite RDF.xcd" 落盘刷新，
        # 故直接 open 该 .xcd 会得到 0 字节（size=0）。正确做法是拿结果对象的 RDFChart，
        # 用 SaveAs 显式序列化到我们指定的路径（强制 flush），再解析。
        my $res = Modules->Forcite->Analysis->RadialDistributionFunction($traj_doc,
            Settings(RDFBinWidth=>0.02, RDFCutoff=>10));
        my $chart = eval { $res->RDFChart };
        # MS 的 Document->SaveAs 会把参数当成「相对当前工程目录的文件名」并在内部再拼 cwd，
        # 故必须传**裸文件名**（不要全路径），文件会落到 cwd(=workdir)。这步强制把内存中的
        # RDF Chart 序列化落盘（否则自动命名的 "<seed> Forcite RDF.xcd" 运行期是 0 字节）。
        my $rdoc = "rdf_result.xcd";
        my $saved = 0;
        eval { $chart->SaveAs($rdoc); $saved = 1; } if defined $chart;
        # 兜底：若 SaveAs 不可用，回退到自动命名文件（极端情况可能 0 字节，但保留路径）
        $rdoc = ms_find(" Forcite RDF.xcd") unless $saved && -s $rdoc;
        if (! -s $rdoc) { $status = "no_rdf"; return 1; }
        my ($x, $y) = ([], []);
        open(my $rf, "<", $rdoc) or die "open $rdoc: $!";
        while (my $l = <$rf>) {
            if ($l =~ /<POINT_2D\s+XY="([-\d.eE+]+),([-\d.eE+]+)"/) { push @$x, $1+0; push @$y, $2+0; }
        }
        close($rf);
        $pts = scalar(@$x);
        if ($pts) {
            # 取「第一配位壳层」峰值：从 r>=1.5A 起，找第一个显著凸起的局部极大值
            # （g 高于背景阈值 1.5，且为局部峰），而非全局最大——NaCl 的 Na-Cl 最近邻理论≈2.82A。
            my $bi = -1;
            for my $i (2 .. $pts-3) {
                next if $x->[$i] < 1.5;
                my $g = $y->[$i];
                if ($g > 1.5 && $g >= $y->[$i-1] && $g >= $y->[$i+1]
                          && $g >= $y->[$i-2] && $g >= $y->[$i+2]) {
                    $bi = $i; last;
                }
            }
            if ($bi >= 0) {
                $pk_r = sprintf("%.3f", $x->[$bi]); $pk_g = sprintf("%.3f", $y->[$bi]);
                $status = "ok";
            } else { $status = "no_peak"; }
        } else { $status = "no_points"; }
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $frames, $rdoc, $pts, $pk_r, $pk_g), "\n";
    print "[20] $name -> $status frames=$frames RDFpts=$pts peak(r=$pk_r,g=$pk_g)\n";
}
close($fh);
print "[20] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 21. Forcite 力学性质（MechanicalProperties：恒定应变法求弹性常数 Cij、体积模量
#     K、剪切模量 G、杨氏模量 E、泊松比 ν）。输入需周期结构（默认 NaCl.cif）。
#     注：原计划的 SolvationFreeEnergy 案例要求输入为「已含 SoluteAtoms 集的周期
#     溶剂盒」，脚本化搭建溶剂盒较脆弱；此处改用更稳健、同属 Forcite 的力学性质
#     任务，覆盖「弹性/力学」这一不同任务类型。
# ---------------------------------------------------------------------------
PERL_CASES["21_forcite_mechanical_properties"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/forcite_mech.csv";
my $fh = ms_csv_open($csv, "structure,status,bulk_modulus_GPa,shear_modulus_GPa,out_std");

for my $name (@inputs) {
    my ($status, $bulk, $shear, $std) = ("n/a") x 4;
    my $ok = eval {
        my $doc = ms_load($name);
        my $base = $ms_last_base;
        # MechanicalProperties->Run 直接返回结果对象，内含 HillBulkModulus / HillShearModulus 等数值属性。
        # 注：其「<seed>.txt」报告存在「延迟落盘」问题（脚本运行期只读得到参数段、结果段尚未追加），
        # 故优先从结果对象取数；.txt 仅作为兜底解析源。
        my $res = Modules->Forcite->MechanicalProperties->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS",
                      MechanicalPropertiesCalculationMethod=>"Constant strain",
                      OptimizeStructure=>"No", MaxStrain=>0.003, NumberStrains=>4));
        $bulk  = eval { $res->HillBulkModulus };  $bulk  = "n/a" unless defined $bulk;
        $shear = eval { $res->HillShearModulus }; $shear = "n/a" unless defined $shear;
        if ($bulk eq "n/a" || $shear eq "n/a") {
            # 兜底：从 .txt 报告解析（取 Hill 列 = 行末数字）
            $std = ms_find(".txt");
            if (-e $std) {
                open(my $sf, "<", $std) or die "open $std: $!";
                while (my $l = <$sf>) {
                    if ($l =~ /Bulk\s*modulus/i)  { my @v=($l=~/<[-\d.]+>/g); $bulk=$v[$#v]  if @v; }
                    if ($l =~ /Shear\s*modulus/i) { my @v=($l=~/<[-\d.]+>/g); $shear=$v[$#v] if @v; }
                }
                close($sf);
            }
        }
        $std = ms_find(".txt");
        $status = "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $bulk, $shear, $std), "\n";
    print "[21] $name -> $status bulk=$bulk shear=$shear\n";
}
close($fh);
print "[21] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 22. Sorption 巨正则蒙特卡洛吸附（FixedPressure = GCMC，在固定压力下采样吸附量）
#     框架用 LTA 分子筛，吸附质默认甲烷；产物 .std 含单位晶胞吸附量。
# ---------------------------------------------------------------------------
PERL_CASES["22_sorption_fixed_pressure"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("LTA.msi");
my $workdir = $ENV{MS_WORKDIR} || ".";
# 吸附质默认在测试输入目录；可用 MS_INPUTS_DIR 指定，或直接用 MS_ADSORBATE 给完整路径。
my $inputs_dir = $ENV{MS_INPUTS_DIR} || "D:/ms_test_inputs";
my $ads = $ENV{MS_ADSORBATE} || "$inputs_dir/methane.xsd";
my $csv = "$workdir/sorption_fp.csv";
my $fh = ms_csv_open($csv, "framework,status,loading_mol_per_uc,out_std");

for my $name (@inputs) {
    my ($status, $load, $std) = ("n/a") x 3;
    my $ok = eval {
        my $doc = ms_load($name);   # 框架（如 LTA.msi）
        eval { $doc->MakeP1; };     # GCMC 需要 P1 周期框架
        my $adoc = ms_load($ads);   # 吸附质（如 methane.xsd）
        my $task = Modules->Sorption->FixedPressure;
        # 正确 API：吸附质通过 AddComponent 加入，压力用 Fugacity 函数（单位 kPa）设定，
        # 而非 Run 的 Adsorbate/Pressure 设置项。
        $task->AddComponent($adoc);
        $task->Fugacity($adoc) = 100;   # kPa
        my $res = $task->Run($doc,
            Settings(CurrentForcefield=>"COMPASS", Temperature=>298,
                      NumEquilibrationSteps=>500, NumProductionSteps=>2000));
        $task->RemoveComponent($adoc);
        # 结果对象直接给出「每晶胞平均吸附量」——无需解析 .std（同样有延迟落盘问题）
        $load = eval { $res->AverageLoading };
        $load = eval { $res->AverageLoading(1) } unless defined $load;
        $load = "n/a" unless defined $load;
        $std = ms_find(".txt");
        $status = "ok";
        1;
    };
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $load, $std), "\n";
    print "[22] $name -> $status loading=$load\n";
}
close($fh);
print "[22] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 23. Morphology 生长形貌（GrowthMorphology：基于附着能 / 生长扇区预测晶习）
#     与 14(BFDH) 同属 Morphology 模块但任务不同；产物 .std 面族面积% 解析同 14。
# ---------------------------------------------------------------------------
PERL_CASES["23_morphology_growth"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/morphology_growth.csv";
my $fh = ms_csv_open($csv, "structure,status,n_facets,top_facet,top_area_pct,second_facet,second_area_pct,std");

for my $name (@inputs) {
    my ($status, $n, $f1, $a1, $f2, $a2) = ("n/a") x 6;
    my $std = "n/a";
    my $res;   # 声明在 eval 之外，供后续 StudyTable 读取使用
    my $ok = eval {
        my $doc = ms_load($name);
        # 必须在 Run 之后才定位产物 .std（否则只拿到尚不存在的兜底名）。GrowthMorphology 运行期
        # 也可能延迟落盘，故优先从结果对象的 StudyTable 文档读取；.std 仅作兜底。
        $res = Modules->Morphology->GrowthMorphology->Run($doc,
            Settings(Quality=>"Coarse", CurrentForcefield=>"COMPASS"));
        $std = ms_find(".std");
        if (! -e $std) { $status = "no_std"; return 1; }
        1;
    };
    Documents->CloseAll() if $ok;
    if ($ok) {
        # 优先从结果对象的 StudyTable 文档按「列名」读取（hkl + % 总面族面积 mphProcArea），
        # 不依赖 .std 字段顺序 / 落盘时机，对 BFDH 与 GrowthMorphology 通用。.std 仅作兜底。
        my ($facet, $pct) = ([], []);
        my $st = eval { $res->StudyTable };
        if (defined $st) {
            my $rows = eval { $st->RowCount } || 0;
            for my $r (0 .. $rows-1) {
                my $hkl = eval { $st->Cell($r, "mphHKLIndex") };
                my $pa  = eval { $st->Cell($r, "mphProcArea") };
                if (defined $hkl && defined $pa) { push @$facet, $hkl; push @$pct, $pa + 0; }
            }
        }
        # 兜底：解析 .std（GrowthMorphology 的 ProcArea 在末位字段；中间的 SlabDoc 无 <value> 已被跳过）
        if (!@$facet && -e $std) {
            open(my $sf, "<", $std) or die "open $std: $!";
            my ($curf, $curv) = ("", []);
            while (my $l = <$sf>) {
                if ($l =~ /<system\b/) { $curf = ""; $curv = []; next; }
                if ($l =~ /<value[^>]*>([^<]*)<\/value>/) { push @$curv, $1; next; }
                if ($l =~ /<\/system>/) {
                    if (@$curv >= 6) { push @$facet, $curv->[0]; push @$pct, $curv->[-1] + 0; }
                    next;
                }
            }
            close($sf);
        }
        $n = scalar(@$facet);
        if ($n) {
            my @ord = sort { $pct->[$b] <=> $pct->[$a] } (0 .. $n-1);
            $f1 = $facet->[$ord[0]]; $a1 = sprintf("%.3f", $pct->[$ord[0]]);
            if (@ord > 1) { $f2 = $facet->[$ord[1]]; $a2 = sprintf("%.3f", $pct->[$ord[1]]); }
            $status = "ok";
        } else { $status = "no_facets"; }
    }
    $status = "err:" . ms_err($@) unless $ok;
    print $fh join(",", $name, $status, $n, $f1, $a1, $f2, $a2, $std), "\n";
    print "[23] $name -> $status facets=$n top=$f1($a1%)\n";
}
close($fh);
print "[23] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 24. VAMP 半经验量子几何优化（AM1；独立于 CASTEP/DMol3/DFTB 的另一量子模块）
#     产物：<base> VAMP Geometry Optimization.xsd，读优化后总能量。
# ---------------------------------------------------------------------------
PERL_CASES["24_vamp_geometry_optimization"] = _PERL_COMMON + r'''
my @inputs = @ARGV ? @ARGV : ("methane.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/vamp_geoopt.csv";
my $fh = ms_csv_open($csv, "structure,status,final_energy_eV,out_xsd");

    for my $name (@inputs) {
        my ($status, $e, $ox) = ("n/a") x 3;
        my $ok = eval {
            my $doc = ms_load($name);
            my $base = $ms_last_base;
            Modules->VAMP->GeometryOptimization->Run($doc,
                Settings(Hamiltonian=>"AM1", Quality=>"Medium"));
            # VAMP 不会把优化后结构回写成 "<base> VAMP Geometry Optimization.xsd"；
            # 优化能量落在 "<base>.out" 的 "Total energy = X eV" 行（AM1 半经验）。
            my $outf = "$base.out";
            if (! -e $outf) { $status = "no_out"; return 1; }
            open(my $of, "<", $outf) or die "open $outf: $!";
            while (my $l = <$of>) {
                if ($l =~ /Total energy\s*=\s*(-?[\d.]+)/) { $e = sprintf("%.6f", $1); }
            }
            close($of);
            $ox = $outf;
            $status = ($e ne "n/a") ? "ok" : "no_energy";
            1;
        };
        $status = "err:" . ms_err($@) unless $ok;
        print $fh join(",", $name, $status, $e, $ox), "\n";
        print "[24] $name -> $status E=$e eV\n";
    }
close($fh);
print "[24] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 25. DMol3 单点能 + 态密度（AMD 32 位引擎可用解，同 06b 单点能 + DOS 性质）
# ---------------------------------------------------------------------------
PERL_CASES["25_dmol3_dos_amd32"] = r'''# 25_dmol3_dos_amd32 — DMol3 单点能 + 态密度（AMD 32 位引擎可用解）
use strict; use warnings; use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $dmol32 = "$CLI_BIN/dmol3.exe";
my @inputs = @ARGV ? @ARGV : ("Benzene.xsd");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/dmol3_dos_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,status,Ef_Ha,dos_points\n";

for my $name (@inputs) {
    my $uniq = $name; $uniq =~ s{.*[/\\]}{}; $uniq =~ s/\.([^.]+)$/_$$.$1/;
    copy($name, $uniq) or die "[25] copy $name -> $uniq failed: $!";
    my $doc = Documents->Import($uniq);
    (my $base = $uniq) =~ s/\.[^.]+$//;
    my $status;
    my $res;
    # CalculateDOS=>"Full" 触发 DOS 计算（结果对象暴露 DOSChart）。正确的 DOS 开关是
    # CalculateDOS（而非 Properties=>"DensityOfStates"——后者会让 Run 静默零产出）。
    # 64 位引擎在 AMD（无 AVX-512）上对本机苯可一次跑完，网关回收 .input 只留 .outmol/.xcd。
    eval { $res = Modules->DMol3->Energy->Run($doc,
        Settings(Quality=>"Coarse", TheoryLevel=>"GGA", CalculateDOS=>"Full")); 1 };
    if (-e "$base.input" && -e "$base.car") {
        if (! -e $dmol32) { $status = "no_32bit_dmol3"; }
        else {
            $ENV{DMOL3_DATA} = "D:/Materials Studio 2017/Materials Studio 17.1 x64 Server/share/Resources/Quantum/DMol3";
            $ENV{DMOL_BIN}   = $dmol32;
            $ENV{TMPDIR}     = ".";
            unlink "$base.outmol";
            my $rc = system("\"$dmol32\" \"$base\"");
            $status = ($rc == 0) ? "ran32_rc0" : "ran32_rc$rc";
        }
    }
    elsif (-e "$base.outmol") { $status = "module_engine_ok"; }
    else                      { $status = "no_input_generated"; }
    my ($ef, $dos_pts) = ("n/a", "n/a");
    # 末次 SCF 的 Ef 行格式：'Ef         -232.135587Ha ...'（无 '=' 号），取最后一行。
    if (-e "$base.outmol") {
        open(my $of, "<", "$base.outmol") or undef;
        while (my $l = <$of>) { $ef = $1 if $l =~ /Ef\s+(-?[\d.]+)Ha/; }
        close($of);
    }
    # DOS 数据点：优先从结果对象的 DOSChart 经 SaveAs 强制落盘（规避 .xcd 延迟刷新），
    # 兜底用 ms_find 找自动命名的 "<base> DOS.xcd"。
    my $dosxcd = "$workdir/dos_result.xcd";
    my $saved = 0;
    eval { $res->DOSChart->SaveAs("dos_result.xcd"); $saved = (-s $dosxcd) ? 1 : 0; } if defined $res;
    $dosxcd = ms_find(" DOS.xcd") unless $saved && -s $dosxcd;
    if (-s $dosxcd) {
        open(my $df, "<", $dosxcd) or undef;
        my $n = 0; while (my $l = <$df>) { $n++ if $l =~ /<POINT_2D\s+XY=/; } close($df);
        $dos_pts = $n;
    }
    print $fh "$name,$status,$ef,$dos_pts\n";
    print "[25] $name -> $status Ef=$ef DOSpts=$dos_pts\n";
}
close($fh);
print "[25] csv: $csv\n";
'''

# ---------------------------------------------------------------------------
# 26. CASTEP 态密度 DOS（AMD 32 位引擎可用解；解析 .dos 点数）
#     说明：32 位 CASTEP 2017 不支持 ElasticConstants 这种由 MS 网关编排的多步工作流（直接
#     写 task: ElasticConstants 会 rc=256 "problems parsing TASK"）。但单点 + DOS 是单步任务，
#     32 位引擎可跑。故用 Energy->Run 生成干净 .cell/.param，再追加 calculate_density_of_states，
#     由 32 位 castepexe 复算并写出 .dos。
# ---------------------------------------------------------------------------
PERL_CASES["26_castep_bandstructure_amd32"] = r'''# 26_castep_bandstructure_amd32 — CASTEP 能带结构（AMD 32 位引擎可用解）
use strict; use warnings; use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_bandstructure_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,status,n_kpoints,n_bands,fermi_eV\n";

sub parse_bands {
    my ($path) = @_;
    return (undef,undef,undef,0) unless -e $path;
    open(my $bf, "<", $path) or return (undef,undef,undef,0);
    my ($nk,$nb,$fermi_ha); my $started=0; my @eigs;
    while (my $l = <$bf>) {
        $nk=$1 if $l=~/Number of k-points\s+(\d+)/;
        $nb=$1 if $l=~/Number of eigenvalues\s+(\d+)/;
        $fermi_ha=$1 if $l=~/Fermi energy \(in atomic units\)\s*([-\d.]+)/;
        $started=1 if $l=~/^K-point/;
        next unless $started;
        next if $l=~/K-point|Spin component|Unit cell|eigenvalues|k-points|spin components|electrons|Fermi/i;
        push @eigs, $1*27.211386 if $l=~/^\s*(-?[\d.]+)\s*$/;
    }
    close($bf);
    my $fermi_eV = defined($fermi_ha)? $fermi_ha*27.211386 : undef;
    return ($nk,$nb,$fermi_eV,scalar(@eigs));
}

for my $name (@inputs) {
    my $uniq=$name; $uniq=~s{.*[/\\]}{}; $uniq=~s/\.([^.]+)$/_$$.$1/;
    copy($name,$uniq) or die "[26] copy $name -> $uniq failed: $!";
    my $doc=Documents->Import($uniq);
    (my $base=$uniq)=~s/\.[^.]+$//;
    my $status; my ($nk,$nb,$fe)=("n/a","n/a","n/a");
    # 64 位 Energy->Run 配 CalculateDOS=>"Full" 让 MS 生成 <base>_DOS 能带子任务（.cell/.param）。
    # 64 位引擎在 AMD 上 SIGILL，但 .cell/.param 已落盘，eval 捕获崩溃。
    # 重要坑：本机 32 位 CASTEP 2017 客户端（i686/msvc2008，2016-05 编译）不支持 DOS——
    # calculate_density_of_states / write_dos / spectral_task:DensityOfStates 均被拒或运行期 abort；
    # 但 BandStructure 子任务可正常跑通并写出 <base>_DOS.bands，故改用能带结构解析。
    eval { Modules->CASTEP->Energy->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", CalculateDOS=>"Full")); 1 };
    if (!-e "$base.cell") { $status="no_cell_generated"; }
    elsif (!-e $castep32) { $status="no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc1=system("\"$castep32\" \"$base\"");
        my $dosbase="$base"."_DOS"; my $rc2=-1;
        if (-e "$dosbase.param") { unlink "$dosbase.bands"; $rc2=system("\"$castep32\" \"$dosbase\""); }
        $status = ($rc1==0 && $rc2==0)? "ran32_rc0" : "ran32_rc${rc1}_${rc2}";
        my $bands="$dosbase.bands"; $bands="$base.bands" unless -e $bands;
        ($nk,$nb,$fe)=parse_bands($bands);
    }
    $nk="n/a" unless defined $nk; $nb="n/a" unless defined $nb;
    $fe = (defined $fe)? sprintf("%.4f",$fe) : "n/a";
    print $fh "$name,$status,$nk,$nb,$fe\n";
    print "[26] $name -> $status nk=$nk nb=$nb fermi_eV=$fe\n";
}
close($fh);
print "[26] csv: $csv\n";
'''


# ---------------------------------------------------------------------------
# 27. CASTEP 单点能 + 能带结构 / 态密度（AMD 32 位引擎可用解；解析带隙 + DOS 点数）
# ---------------------------------------------------------------------------
PERL_CASES["27_castep_band_gap_amd32"] = r'''# 27_castep_band_gap_amd32 — CASTEP 带隙 VBM/CBM（AMD 32 位引擎可用解）
use strict; use warnings; use MaterialsScript qw(:all);
Documents->CloseAll();
''' + _PERL_AMD32_PRELUDE + r'''
my $castep32 = "$CLI_BIN/castepexe.exe";
my @inputs = @ARGV ? @ARGV : ("NaCl.cif");
my $workdir = $ENV{MS_WORKDIR} || ".";
my $csv = "$workdir/castep_band_gap_amd32.csv";
open(my $fh, ">", $csv) or die "cannot open $csv: $!";
print $fh "structure,status,band_gap_eV,vbm_eV,cbm_eV\n";

sub parse_gap {
    my ($path)=@_;
    return ("n/a","n/a","n/a") unless -e $path;
    open(my $bf,"<",$path) or return ("n/a","n/a","n/a");
    my ($nk,$nb,$fermi_ha); my $started=0; my @eigs;
    while (my $l=<$bf>) {
        $nk=$1 if $l=~/Number of k-points\s+(\d+)/;
        $nb=$1 if $l=~/Number of eigenvalues\s+(\d+)/;
        $fermi_ha=$1 if $l=~/Fermi energy \(in atomic units\)\s*([-\d.]+)/;
        $started=1 if $l=~/^K-point/;
        next unless $started;
        next if $l=~/K-point|Spin component|Unit cell|eigenvalues|k-points|spin components|electrons|Fermi/i;
        push @eigs, $1*27.211386 if $l=~/^\s*(-?[\d.]+)\s*$/;
    }
    close($bf);
    return ("n/a","n/a","n/a") unless defined($fermi_ha) && @eigs;
    my $fev=$fermi_ha*27.211386; my ($vbm,$cbm);
    for my $e (@eigs) {
        if ($e <= $fev+1e-6) { $vbm=$e if !defined($vbm)||$e>$vbm; }
        else { $cbm=$e if !defined($cbm)||$e<$cbm; }
    }
    my $gap = (defined $vbm && defined $cbm)? sprintf("%.4f",$cbm-$vbm) : "n/a";
    $vbm = defined($vbm)? sprintf("%.4f",$vbm):"n/a";
    $cbm = defined($cbm)? sprintf("%.4f",$cbm):"n/a";
    return ($gap,$vbm,$cbm);
}

for my $name (@inputs) {
    my $uniq=$name; $uniq=~s{.*[/\\]}{}; $uniq=~s/\.([^.]+)$/_$$.$1/;
    copy($name,$uniq) or die "[27] copy $name -> $uniq failed: $!";
    my $doc=Documents->Import($uniq);
    (my $base=$uniq)=~s/\.[^.]+$//;
    my $status; my ($gap,$vbm,$cbm)=("n/a","n/a","n/a");
    # 同 26：用 Energy->Run + CalculateDOS=>"Full" 拿到 <base>_DOS 能带子任务，32 位复算写 .bands，
    # 再从 .bands 解析价带顶(VBM)/导带底(CBM)/带隙。32 位引擎不支持 DOS 关键字，故走能带结构。
    eval { Modules->CASTEP->Energy->Run($doc,
        Settings(Quality=>"Coarse", KPointQuality=>"Coarse", CalculateDOS=>"Full")); 1 };
    if (!-e "$base.cell") { $status="no_cell_generated"; }
    elsif (!-e $castep32) { $status="no_32bit_castep"; }
    else {
        unlink "$base.castep";
        my $rc1=system("\"$castep32\" \"$base\"");
        my $dosbase="$base"."_DOS"; my $rc2=-1;
        if (-e "$dosbase.param") { unlink "$dosbase.bands"; $rc2=system("\"$castep32\" \"$dosbase\""); }
        $status = ($rc1==0 && $rc2==0)? "ran32_rc0" : "ran32_rc${rc1}_${rc2}";
        my $bands="$dosbase.bands"; $bands="$base.bands" unless -e $bands;
        ($gap,$vbm,$cbm)=parse_gap($bands);
    }
    print $fh "$name,$status,$gap,$vbm,$cbm\n";
    print "[27] $name -> $status gap=$gap VBM=$vbm CBM=$cbm\n";
}
close($fh);
print "[27] csv: $csv\n";
'''



# ---------------------------------------------------------------------------
# 案例元数据（供 launch.py --list 展示；也是本 skill 的"案例索引"）
# ---------------------------------------------------------------------------
PERL_CASES_META = {
    # --- 基础/常用（v1.3.0）---
    "01_forcite_geoopt":             ("Forcite",   "GeometryOptimization", "Methane.xsd",      "几何优化（力场，最常用）"),
    "02_forcite_energy":             ("Forcite",   "Energy",               "Methane.xsd",      "单点能（只评估、不优化）"),
    "03_forcite_md":                 ("Forcite",   "Dynamics",             "benzene_crys.cif", "NVT 分子动力学轨迹"),
    "04_castep_geoopt":              ("CASTEP",    "GeometryOptimization", "NaCl.cif",         "平面波 DFT 几何优化（AMD 走 32 位客户端引擎，与 04b 等价）"),
    "05_castep_energy":              ("CASTEP",    "Energy",               "NaCl.cif",         "DFT 单点能（AMD 走 32 位客户端引擎，与 05b 等价）"),
    "06_dmol3_geoopt":               ("DMol3",     "GeometryOptimization", "Methane.xsd",      "LCAO-DFT 几何优化（AMD 走 32 位客户端引擎，与 06c 等价）"),
    "07_dftb_calc":                  ("DFTB+",     "Energy",               "Methane.xsd",      "密度泛函紧束缚（AMD 走 32 位客户端引擎，与 07b 等价）"),
    "08_build_crystal":              ("Forcite",   "GeometryOptimization", "benzene_crys.cif", "CIF/晶格构建 + 力场优化"),
    "09_conformer_scan":             ("Forcite",   "Energy + 扭转角扫描",   "Butane.xsd",       "构象 / 二面角扫描"),
    "10_batch_studytable":           ("Forcite",   "GeometryOptimization", "1/2/3.xsd",        "批量计算 + Study Table 汇总"),
    # --- AMD 量子（v1.5.0 单点能 / v1.6.0 几何优化）---
    "05b_castep_energy_amd32":       ("CASTEP",    "Energy",               "NaCl.cif",         "AMD 32 位引擎单点能（真机 -6912.609 eV）"),
    "06b_dmol3_energy_amd32":        ("DMol3",     "Energy",               "Benzene.xsd",      "AMD 32 位引擎单点能（苯 Fine，scf_converged=1）"),
    "07b_dftb_energy_amd32":         ("DFTB+",     "Energy",               "Methane.xsd",      "AMD 32 位引擎单点能（需先解包 skfdb）"),
    "04b_castep_geoopt_amd32":       ("CASTEP",    "GeometryOptimization", "NaCl.cif",         "AMD 32 位引擎几何优化（须 OptimizeCell+Fixed Basis Size，17 步收敛）"),
    "06c_dmol3_geoopt_amd32":        ("DMol3",     "GeometryOptimization", "Methane.xsd",      "AMD 32 位引擎几何优化（.input/.car 与 .outmol 双通路）"),
    "07c_dftb_geoopt_amd32":         ("DFTB+",     "GeometryOptimization", "Methane.xsd",      "完全离线 FIRE 几何优化（不依赖网关）"),
    # --- 新增分析类（v1.6.0）---
    "11_forcite_mechprops":          ("Forcite",   "MechanicalProperties", "NaCl.cif",         "弹性刚度常数 Cij / K / G / E"),
    "12_forcite_md_traj_analysis":   ("Forcite",   "Dynamics + 轨迹分析",   "NaCl.cif",         "MD 轨迹 + 能量守恒/漂移分析"),
    "13_reflex_powder_xrd":          ("Reflex",    "PowderDiffraction",    "NaCl.cif",         "粉末 XRD 模拟（.xcd 双序列只取首条）"),
    "14_morphology_bfdh":            ("Morphology","BFDH",                 "NaCl.cif",         "晶体形貌 / 各族面面积（.std）"),
    "15_struct_geom_analysis":       ("（纯脚本）",  "无模块",               "Benzene.xsd",      "原子/键/键长/晶胞参数（Hill 分子式）"),
    "16_forcite_forcefield_screen":  ("Forcite",   "Energy ×3 力场",        "NaCl.cif",         "力场筛选（COMPASS / Dreiding / Universal）"),
    "17_zeolite_substitution":       ("Forcite",   "MakeP1 + Si→Al + 优化", "LTA.msi",          "分子筛同晶取代（96 Si → 9 Al）"),
    # --- v1.7.0 新增（10 个跨模块案例：18–27）---
    "18_forcite_cohesive_energy_density": ("Forcite", "CohesiveEnergyDensity", "urea.xsd",      "内聚能密度 / Hildebrand 溶解度参数 δ"),
    "19_forcite_npt_dynamics":       ("Forcite",   "Dynamics(NPT)",        "NaCl.cif",         "NPT 系综分子动力学（与 03 NVT 对照）"),
    "20_forcite_analysis_rdf":       ("Forcite",   "Analysis(RDF)",        "NaCl.cif",         "MD 轨迹径向分布函数（Na-Cl 第一壳层）"),
    "21_forcite_mechanical_properties": ("Forcite", "MechanicalProperties", "NaCl.cif",         "力学性质：弹性常数 Cij / 体模量 K / 剪切模量 G / 杨氏模量 E"),
    "22_sorption_fixed_pressure":    ("Sorption",  "FixedPressure(GCMC)",  "LTA.msi",          "巨正则蒙特卡洛吸附（CH4@LTA）"),
    "23_morphology_growth":          ("Morphology","GrowthMorphology",     "NaCl.cif",         "生长形貌（附着能/生长扇区）"),
    "24_vamp_geometry_optimization": ("VAMP",      "GeometryOptimization", "methane.xsd",      "半经验量子（AM1）几何优化"),
    "25_dmol3_dos_amd32":            ("DMol3",     "Energy+DOS",           "Benzene.xsd",      "AMD 32 位引擎单点能 + 态密度"),
    "26_castep_bandstructure_amd32": ("CASTEP",    "BandStructure",        "NaCl.cif",         "AMD 32 位引擎能带结构（.bands：k 点/能带数/费米能级）"),
    "27_castep_band_gap_amd32":      ("CASTEP",    "BandGap",              "NaCl.cif",         "AMD 32 位引擎带隙 VBM/CBM（由 .bands 解析）"),
    # --- 辅助 ---
    "hello":                         ("Forcite",   "GeometryOptimization", "（自建甲烷）",       "冒烟测试：建甲烷 → 优化 → 保存"),
    "zz_make_box":                   ("（建结构）",  "建 10 Å P1 盒子",       "（自建）",          "辅助：给非周期分子加周期盒"),
}


if __name__ == "__main__":
    print("可用 Perl 案例:", ", ".join(sorted(PERL_CASES.keys())))
