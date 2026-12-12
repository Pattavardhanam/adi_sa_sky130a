#!/usr/bin/env python3
"""Set the finger count nf of named devices in design/ADI_SA_SKY130A/ADI_SA.sch (W stays the total width).
    python3 set_nf.py M3=4 M4=4 M5=8 M6=8 M7=4
Regenerate the netlist afterwards:  cd ../../work && make xsch && make cdl"""
import os, re, sys
sch = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../design/ADI_SA_SKY130A/ADI_SA.sch")
t = open(sch).read()
for a in sys.argv[1:]:
    m, nf = a.split("=")
    t, n = re.subn(rf"(\{{name={m}\nL=[^\n]*\nW=[^\n]*\nnf=)[^\n]*(\n)", rf"\g<1>{nf}\g<2>", t)
    assert n == 1, f"{m} not found"
    print(f"{m}: nf={nf}")
open(sch, "w").write(t)
