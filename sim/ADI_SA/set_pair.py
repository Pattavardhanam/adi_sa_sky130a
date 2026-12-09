#!/usr/bin/env python3
"""Set W and L of the input pair (M1, M2) in design/ADI_SA_SKY130A/ADI_SA.sch.

    python3 set_pair.py 56 1.0          # W=56 um, L=1.0 um for both
Regenerate the netlist afterwards:  cd ../../work && make xsch LIB=ADI_SA_SKY130A CELL=ADI_SA
(ad/as/pd/ps/nrd/nrs follow W through the schematic expressions.)
"""
import os
import re
import sys

W, L = sys.argv[1], sys.argv[2]
sch = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../design/ADI_SA_SKY130A/ADI_SA.sch")
t = open(sch).read()
for m in ("M1", "M2"):
    pat = rf"(\{{name={m}\nL=)[^\n]*(\nW=)[^\n]*(\n)"
    t, n = re.subn(pat, rf"\g<1>{L}\g<2>{W}\g<3>", t)
    assert n == 1, f"{m} block not found"
open(sch, "w").write(t)
print(f"M1/M2 set to W={W} L={L}")
