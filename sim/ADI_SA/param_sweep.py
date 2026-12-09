#!/usr/bin/env python3
"""Exact per-device, per-parameter offset budget for the SKY130 mismatch model.

Run from sim/ADI_SA after the typical offset run exists:
    python3 param_sweep.py [--n 3] [--jobs 2]

(Instance parameter mm_ovr_<p>, added by the stand-in PDK patch, is added to the draw.)
The SKY130 Monte Carlo draws, independently per transistor instance, a
unit-normal value for each *_slope_spectre parameter (toxe, vth0, voff, and
nfactor for PMOS); the model scales it by slope/sqrt(W*L*mult). Here each
parameter of each device is instead set to +n and -n by hand (instance
override, typical corner), the offset bench is rerun, and

    s_kp = (Vtrip_mid(+n) - Vtrip_mid(-n)) / (2n)      [mV per 1-sigma draw]

is the offset contribution of that parameter on that device. Independent
draws add in quadrature, so sigma_offset^2 = sum_kp s_kp^2.
Writes results/mm_budget.csv.
"""
import argparse
import concurrent.futures as cf
import csv
import math
import os
import re
import subprocess
import sys

from dvt_sweep import parse_devices, read_raw, trips

HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS = {"nfet": ["toxe", "vth0", "voff"], "pfet": ["toxe", "vth0", "voff", "nfactor"]}


def variant(lines, dev, param, val):
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        if re.match(rf"^{dev}\s", ln, re.I):
            while i + 1 < len(lines) and lines[i + 1].startswith("+"):
                i += 1
                out.append(lines[i])
            out.append(f"+ {param}={val}")
        i += 1
    return "\n".join(out) + "\n"


def run_one(tag, netlist_txt, template_txt, outdir):
    nl = f"ADI_SA_ps_{tag}.spice"
    open(os.path.join("../../work/xsch", nl), "w").write(netlist_txt)
    txt = re.sub(r"^\.include\s+\.\./\.\./\.\./work/xsch/ADI_SA\.spice\s*$",
                 f".include ../../../work/xsch/{nl}", template_txt, flags=re.M)
    assert nl in txt
    txt = txt.replace("set num_threads=8", "set num_threads=1")
    spi, raw, log = f"ps_{tag}.spi", f"ps_{tag}.raw", f"ps_{tag}.log"
    open(os.path.join(outdir, spi), "w").write(txt)
    subprocess.run(["ngspice", "-b", "-r", raw, "-o", log, spi], cwd=outdir,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rp = os.path.join(outdir, raw)
    if not os.path.exists(rp):
        raise RuntimeError(f"{tag}: no raw file, see {outdir}/{log}")
    up, dn = trips(read_raw(rp))
    for f in (rp, os.path.join(outdir, spi), os.path.join(outdir, log), os.path.join("../../work/xsch", nl)):
        if os.path.exists(f):
            os.remove(f)
    return tag, 0.5 * (up + dn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="output_off/off_SchGtKttTtVt.spi")
    ap.add_argument("--netlist", default="../../work/xsch/ADI_SA.spice")
    ap.add_argument("--n", type=float, default=3.0, help="draw size in sigma")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", default="")
    ap.add_argument("--measured", type=float, default=7.5, help="MC sigma in mV for the comparison line")
    a = ap.parse_args()
    os.chdir(HERE)
    outdir = os.path.dirname(a.template)
    template_txt = open(a.template).read()
    devs, lines = parse_devices(a.netlist)
    sel = [d for d in devs if not a.only or d[0].upper() in a.only.upper().split(",")]
    jobs = []
    for d in sel:
        typ = "pfet" if "pfet" in d[5].lower() else "nfet"
        for p in PARAMS[typ]:
            pn = f"mm_ovr_{p}"
            for sgn, nm in ((+1, "p"), (-1, "m")):
                jobs.append((f"{d[0]}_{p}_{nm}", variant(lines, d[0], pn, sgn * a.n)))
    jobs.append(("base", "\n".join(lines) + "\n"))
    mid = {}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_one, t, nl, template_txt, outdir) for t, nl in jobs]
        for k, f in enumerate(cf.as_completed(futs), 1):
            tag, m = f.result()
            mid[tag] = m
            print(f"[{k}/{len(jobs)}] {tag}: mid={m*1e3:.3f} mV", flush=True)

    rows, tot = [], 0.0
    for d in sel:
        typ = "pfet" if "pfet" in d[5].lower() else "nfet"
        for p in PARAMS[typ]:
            s = (mid[f"{d[0]}_{p}_p"] - mid[f"{d[0]}_{p}_m"]) / (2 * a.n) * 1e3
            nl = (mid[f"{d[0]}_{p}_p"] + mid[f"{d[0]}_{p}_m"]) / 2 * 1e3
            rows.append([d[0], typ, d[6], d[7], p, s, nl])
            tot += s * s
    os.makedirs("results", exist_ok=True)
    with open("results/mm_budget.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dev", "type", "W", "L", "param", "s_mV_per_sigma", "nonlin_mV"])
        w.writerows(rows)
    print(f"\n{'dev':5s} {'W/L':>9s} {'param':8s} {'s[mV]':>7s} {'%var':>6s} {'nonlin':>7s}")
    for r in sorted(rows, key=lambda r: -r[5] ** 2)[:20]:
        print(f"{r[0]:5s} {r[2]:4g}/{r[3]:<4g} {r[4]:8s} {r[5]:7.3f} {100*r[5]**2/tot:6.1f} {r[6]:7.3f}")
    print("\nby parameter (% of variance):")
    for p in ("vth0", "voff", "toxe", "nfactor"):
        v = sum(r[5] ** 2 for r in rows if r[4] == p)
        print(f"  {p:8s} {100*v/tot:5.1f}%")
    print("by device:")
    for d in sel:
        v = sum(r[5] ** 2 for r in rows if r[0] == d[0])
        print(f"  {d[0]:5s} {100*v/tot:5.1f}%")
    print(f"\nsigma from this decomposition = {math.sqrt(tot):.2f} mV ; Monte Carlo = {a.measured:.2f} mV")


if __name__ == "__main__":
    sys.exit(main())
