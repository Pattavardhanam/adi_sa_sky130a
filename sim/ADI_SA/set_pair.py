#!/usr/bin/env python3
"""Set W and L of the input pair (M1, M2) in design/ADI_SA_SKY130A/ADI_SA.sch.

    python3 set_pair.py 56 1.0          # W=56 um, L=1.0 um for both
    python3 set_pair.py 75 1.34 10      # also set the finger count nf (W is the total width)
Regenerate the netlist afterwards:  cd ../../work && make xsch LIB=ADI_SA_SKY130A CELL=ADI_SA
(ad/as/pd/ps/nrd/nrs follow W through the schematic expressions.)
"""
import os
import re
import sys

W, L = sys.argv[1], sys.argv[2]
NF = sys.argv[3] if len(sys.argv) > 3 else None
sch = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../design/ADI_SA_SKY130A/ADI_SA.sch")
t = open(sch).read()
for m in ("M1", "M2"):
    pat = rf"(\{{name={m}\nL=)[^\n]*(\nW=)[^\n]*(\n)"
    t, n = re.subn(pat, rf"\g<1>{L}\g<2>{W}\g<3>", t)
    assert n == 1, f"{m} block not found"
    if NF:
        pat = rf"(\{{name={m}\nL=[^\n]*\nW=[^\n]*\nnf=)[^\n]*(\n)"
        t, n = re.subn(pat, rf"\g<1>{NF}\g<2>", t)
        assert n == 1, f"{m} nf not found"
open(sch, "w").write(t)
print(f"M1/M2 set to W={W} L={L}" + (f" nf={NF}" if NF else ""))
