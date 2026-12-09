#!/usr/bin/env python3
"""Make the raw skywater-pdk models behave like the open_pdks ngspice install for
Monte Carlo: per-instance gaussian draws of every *_slope_spectre parameter,
gated by mc_mm_switch (0 for Ktt, 1 for Kttmm). Also exposes always-zero instance
parameters mm_ovr_<p> (added to the draw) so a single parameter of a single
device can be driven by hand: XM1 ... mm_ovr_vth0=3. Rewrites real copies in
$PDK_ROOT/sky130A/libs.ref/sky130_fd_pr/spice from the raw cells (idempotent)."""
import glob, os, re
R = os.environ["PDK_ROOT"] + "/sky130A/libs.ref/sky130_fd_pr/spice/"
SRC = "/home/claude/pdk_src/sky130_fd_pr/cells/"
n = 0
for f in sorted(glob.glob(R + "sky130_fd_pr__[np]fet_01v8*__*.spice")):
    b = os.path.basename(f)
    if "mismatch" in b or not re.search(r"__(tt|ff|ss|fs|sf)\.(pm3|corner)\.spice$", b):
        continue
    src = glob.glob(SRC + "*/" + b)
    if not src:
        continue
    txt = open(src[0]).read()
    ids = sorted(set(re.findall(r"^\.param\s+(\w+_slope_spectre)\s*=", txt, re.M)))
    if not ids:
        continue
    ps = [i.split("__")[-1].replace("_slope_spectre", "") for i in ids]
    ins = "".join(f".param {i} = {{mc_mm_switch*agauss(0,1.0,1)+mm_ovr_{p}}}\n" for i, p in zip(ids, ps))
    ovr = " " + " ".join(f"mm_ovr_{p} = 0" for p in ps)
    pat = r"(^\.subckt\s+sky130_fd_pr__[np]fet_01v8\s+d g s b\s*\n(?:\+\s*\n)?\.param[^\n]*?)(\n)"
    new, k = re.subn(pat, lambda m: m.group(1) + ovr + m.group(2) + ins, txt, count=1, flags=re.M)
    if k != 1:
        print("NOT PATCHED", b); continue
    if os.path.islink(f): os.remove(f)
    open(f, "w").write(new); n += 1
print("patched", n, "files")
