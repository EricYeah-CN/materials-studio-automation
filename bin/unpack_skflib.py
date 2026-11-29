"""把 BIOVIA 的 .skflib 归档解包成真实文件目录。

格式（实测 3ob.skflib）：
    [Begin section]
    <file1>
    <file2>
    ...
    [End section ]
    [Begin file <name>]
    <raw bytes>
    [End file <name>]
    [Begin file <name2>] ... [End file <name2>]
    ...

用法: skflib_extract.py <skflib> <outdir>
"""
import os
import sys

BEG = b"[Begin file "
END = b"[End file "


def extract(libpath, outdir):
    data = open(libpath, "rb").read()
    os.makedirs(outdir, exist_ok=True)
    count = 0
    pos = 0
    hi = data.find(b"[End section")           # index section ends here
    pos = data.find(b"[Begin file ", hi)
    while pos != -1:
        nl = data.find(b"]\n", pos)
        name = data[pos + len(BEG):nl].decode("utf-8", "replace").strip()
        body_start = nl + 2
        endtok = END + name.encode() + b"]"
        body_end = data.find(endtok, body_start)
        if body_end == -1:
            # 二进制体里可能混入同名标记；退化为找下一个 [Begin file
            body_end = data.find(b"\n[Begin file ", body_start)
            if body_end == -1:
                body_end = len(data)
            else:
                body_end += 1
        body = data[body_start:body_end]
        out = os.path.join(outdir, name)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(body)
        count += 1
        pos = data.find(b"[Begin file ", body_end)
    return count


if __name__ == "__main__":
    lib, out = sys.argv[1], sys.argv[2]
    n = extract(lib, out)
    print("extracted", n, "files ->", out)
