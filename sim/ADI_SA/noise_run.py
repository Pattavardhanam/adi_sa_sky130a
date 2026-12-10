#!/usr/bin/env python3
"""Input-referred transient-noise estimate of the comparator (preview, see caveats).

Fixed differential input Vid, NC clocks, white noise voltage sources of density EN (V/sqrt(Hz))
in series with each input gate (trnoise, step NT, so the noise bandwidth is 1/(2 NT)).
The fraction of positive decisions versus Vid gives P = Phi((Vid - Vtrip)/sigma_n); sigma_n is
fitted by probit regression. EN stands in for 4kT*gamma/gm of M1/M2 (default 4.1 nV/rtHz,
gm ~ 1 mS, gamma = 1) -- this is a gate-referred model of the pair's channel noise only.

Run from sim/ADI_SA after a cicsim run has produced the template:
    python3 noise_run.py --template output_off/off_SchGtKttmmTtVt.spi --netlist ADI_SA.spice
"""
import argparse, math, os, re, subprocess, sys
import numpy as np
from dvt_sweep import read_raw

HERE = os.path.dirname(os.path.abspath(__file__))

def pwl_file(path, node, name, tstop, na, nt, rng):
    """white gaussian noise sampled every nt, linearly interpolated (pwl): ngspice's trnoise aborts at the clock edges."""
    n = int(tstop / nt) + 2
    v = rng.normal(0.0, na, n)
    with open(path, "w") as f:
        f.write(f"{name} {node} 0 pwl(\n")
        for k in range(n):
            f.write(f"+ {k*nt:.4e} {v[k]:.5e}\n")
        f.write("+ )\n")


def build(txt, vid, nc, en, nt, seed, netlist, vdd, temp, incp="nzp.inc", incn="nzn.inc"):
    t = re.sub(r"^\.include\s+\.\./\.\./\.\./work/xsch/\S+\.spice\s*$", f".include ../../../work/xsch/{netlist}", txt, flags=re.M)
    t = t.replace("set num_threads=8", f"set num_threads=1\nset rndseed={seed}")
    t = re.sub(r"^\.param NC\s*=.*$", f".param NC    = {nc}", t, flags=re.M)
    t = re.sub(r"^\.param TSTOP\s*=.*$", ".param TSTOP = {TD + NC*TCLK + TCLK}", t, flags=re.M)
    t = re.sub(r"^Vvid\s.*$", f"Vvid  vid   0    dc {vid}", t, flags=re.M)
    na = en * math.sqrt(1.0 / (2 * nt))
    t = re.sub(r"^BINP .*$", f"BINP  INP   VSS  V = {{VCM}} + v(vid)/2 + v(nzp)\n.include {incp}", t, flags=re.M)
    t = re.sub(r"^BINN .*$", f"BINN  INN   VSS  V = {{VCM}} - v(vid)/2 + v(nzn)\n.include {incn}", t, flags=re.M)
    t = t.replace(".save v(outp) v(outn) v(vid) v(dec) v(clk) v(inp) v(inn)", ".save v(dec) v(clk)")
    if vdd:
        t, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/supply\.spi" V\w\s*$', f".param vdda={vdd} vdde=3.0 vddh=12", t, flags=re.M); assert n == 1
    if temp:
        t, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/temperature\.spi" T\w\s*$', f".option TEMP={temp}", t, flags=re.M); assert n == 1
    return t

def fraction(d, nc, tclk=10e-9, td=5e-9):
    t = d["time"]; v = d["v(dec)"]
    k = np.arange(nc)
    ts = td + k * tclk + 0.5 * tclk          # after the sampling window, dec holds the decision
    return float(np.mean(np.interp(ts, t, v) > 0))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="output_off/off_SchGtKttmmTtVt.spi")
    ap.add_argument("--netlist", default="ADI_SA.spice")
    ap.add_argument("--nc", type=int, default=400)
    ap.add_argument("--en", type=float, default=4.1e-9, help="gate-referred noise density, V/rtHz")
    ap.add_argument("--nt", type=float, default=50e-12, help="noise time step (bandwidth 1/(2 nt))")
    ap.add_argument("--vids", default="-0.4,-0.2,0,0.2,0.4", help="mV, relative to --center")
    ap.add_argument("--center", type=float, default=0.0, help="mV, trip point of the nominal comparator")
    ap.add_argument("--vdd", default=""); ap.add_argument("--temp", default="")
    a = ap.parse_args(); os.chdir(HERE)
    txt = open(a.template).read(); outdir = os.path.dirname(a.template)
    pts = []
    for i, vm in enumerate(float(x) for x in a.vids.split(",")):
        vid = (a.center + vm) * 1e-3
        nm = f"noise_{i}"
        rng = np.random.default_rng(1000 + i)
        tstop = 5e-9 + (a.nc + 1) * 10e-9
        na = a.en * math.sqrt(1.0 / (2 * a.nt))
        pwl_file(f"{outdir}/{nm}_p.inc", "nzp", "Vnzp", tstop, na, a.nt, rng)
        pwl_file(f"{outdir}/{nm}_n.inc", "nzn", "Vnzn", tstop, na, a.nt, rng)
        open(f"{outdir}/{nm}.spi", "w").write(build(txt, vid, a.nc, a.en, a.nt, 100 + i, a.netlist, a.vdd, a.temp, f"{nm}_p.inc", f"{nm}_n.inc"))
        subprocess.run(["ngspice", "-b", "-r", f"{nm}.raw", "-o", f"{nm}.log", f"{nm}.spi"], cwd=outdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        d = read_raw(f"{outdir}/{nm}.raw"); p = fraction(d, a.nc)
        pts.append((vm, p)); print(f"Vid-center {vm:+.2f} mV : P(+) = {p:.3f}", flush=True)
        for e in (".spi", ".raw", ".log", "_p.inc", "_n.inc"): os.remove(f"{outdir}/{nm}{e}")
    # probit fit on points with 0 < P < 1
    from statistics import NormalDist
    nd = NormalDist(); xs = []; zs = []
    for vm, p in pts:
        if 0.02 < p < 0.98: xs.append(vm); zs.append(nd.inv_cdf(p))
    if len(xs) >= 2:
        m, c = np.polyfit(xs, zs, 1); print(f"sigma_n = {1/m*1e3:.0f} uV rms (input-referred, differential), trip shift {-c/m*1e3:+.0f} uV  [{len(xs)} usable points]")
    else:
        print("too few points in the transition region: widen --vids or lower --en")

if __name__ == "__main__":
    sys.exit(main())
