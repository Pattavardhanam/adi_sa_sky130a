#!/usr/bin/env python3
"""Extract sigma(Vth) per device geometry from the SKY130 mismatch model.

Run from sim/ADI_SA after a Monte Carlo offset run exists (needed only as the
source of the corner/model include lines):
    python3 avt_extract.py [--seeds 200] [--inst 10]

Each seed is one ngspice DC-op of --inst identical, independently drawn
instances per geometry (Kttmm: mc_mm_switch=1). sigma(Vth) is the spread of
the BSIM4 instance parameter vth over all draws. A_VT(single device) =
sigma * sqrt(W*L) [mV*um]; the usual pair number is sqrt(2) larger.
Geometries: every distinct (type, W, L) in the netlist plus 1x1 um n/p.
Writes results/avt_sigma.csv.
"""
import argparse
import concurrent.futures as cf
import csv
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def geometries(netlist):
    g = {("nfet", 1.0, 1.0), ("pfet", 1.0, 1.0)}
    for ln in open(netlist):
        m = re.match(r"^XM\d+\s+\S+\s+\S+\s+\S+\s+\S+\s+(\S+)\s", ln)
        if m:
            w = float(re.search(r"\bW=([0-9.eE+-]+)", ln).group(1)) if "W=" in ln else None
            l = float(re.search(r"\bL=([0-9.eE+-]+)", ln).group(1)) if "L=" in ln else None
            g.add(("pfet" if "pfet" in m.group(1) else "nfet", w, l))
    # continuation lines carry W/L in xschem output on the same line; fall back to joined parse
    txt = open(netlist).read().replace("\n+", " ")
    for m in re.finditer(r"^XM\d+\s+\S+\s+\S+\s+\S+\s+\S+\s+(\S+)\s.*?\bW=([0-9.eE+-]+).*?\bL=([0-9.eE+-]+)", txt, re.M):
        g.add(("pfet" if "pfet" in m.group(1) else "nfet", float(m.group(2)), float(m.group(3))))
    return sorted(x for x in g if None not in x)


def build(header, geos, inst, seed):
    L = [".title avt"] + header + [f".option SEED={seed}", ".option TNOM=27", "Vdd vdd 0 1.8", "Vg g 0 0.9", "Vd d 0 0.9"]
    names = []
    for gi, (typ, w, l) in enumerate(geos):
        for j in range(inst):
            n = f"XT{gi}_{j}"
            if typ == "nfet":
                L.append(f"{n} d g 0 0 sky130_fd_pr__nfet_01v8 L={l} W={w} nf=1 mult=1")
            else:
                L.append(f"{n} d g vdd vdd sky130_fd_pr__pfet_01v8 L={l} W={w} nf=1 mult=1")
            names.append((gi, f"@m.{n.lower()}.msky130_fd_pr__{typ}_01v8[vth]"))
    L += [".control", "set filetype=ascii", "op"]
    L += [f"print {v}" for _, v in names]
    L += ["quit", ".endc", ".end"]
    return "\n".join(L) + "\n", names


def one(seed, header, geos, inst, outdir):
    txt, names = build(header, geos, inst, seed)
    fn = os.path.join(outdir, f"avt_{seed}.cir")
    open(fn, "w").write(txt)
    p = subprocess.run(["ngspice", "-b", os.path.basename(fn)], cwd=outdir, capture_output=True, text=True)
    os.remove(fn)
    vals = {}
    for m in re.finditer(r"^(@\S+\[vth\])\s*=\s*(\S+)", p.stdout, re.M):
        vals[m.group(1).lower()] = float(m.group(2))
    return [(gi, vals[v]) for gi, v in names if v in vals]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mm-template", default="output_off/off_SchGtKttmmTtVt.spi")
    ap.add_argument("--netlist", default="../../work/xsch/ADI_SA.spice")
    ap.add_argument("--seeds", type=int, default=200)
    ap.add_argument("--inst", type=int, default=10)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    os.chdir(HERE)
    outdir = os.path.dirname(a.mm_template)
    header = []
    for ln in open(a.mm_template).read().splitlines():
        if re.match(r"^\.include\s+\.\./\.\./\.\./work/xsch", ln):
            break
        if ln.startswith(".option SEED") or ln.startswith("*"):
            continue
        if ln.startswith((".param", ".include", ".lib", ".option")):
            header.append(ln)
    geos = geometries(a.netlist)
    acc = {i: [] for i in range(len(geos))}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for out in ex.map(lambda s: one(s, header, geos, a.inst, outdir), range(1, a.seeds + 1)):
            for gi, v in out:
                acc[gi].append(v)
    os.makedirs("results", exist_ok=True)
    print(f"{'type':5s} {'W':>5s} {'L':>5s} {'n':>5s} {'mean_V':>8s} {'sigma_mV':>9s} {'A_VT_1dev':>10s}")
    rows = []
    for gi, (typ, w, l) in enumerate(geos):
        x = np.array(acc[gi])
        if len(x) < 10:
            print(typ, w, l, "no data - check ngspice output"); continue
        sg = x.std(ddof=1) * 1e3
        rows.append([typ, w, l, len(x), x.mean(), sg, sg * np.sqrt(w * l)])
        print(f"{typ:5s} {w:5g} {l:5g} {len(x):5d} {x.mean():8.4f} {sg:9.3f} {sg*np.sqrt(w*l):10.3f}")
    with open("results/avt_sigma.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["type", "W", "L", "n", "mean_V", "sigma_mV", "A_VT_single_mVum"])
        wr.writerows(rows)
    print("wrote results/avt_sigma.csv")


if __name__ == "__main__":
    sys.exit(main())
