#!/usr/bin/env python3
"""Waveforms of internal nodes for short evaluate / short reset / slow edge cases.
usage: python3 plot_timing.py [--template ...] [--vdd V --temp C] [--out timing_waves.png]
Panels per case: CLK, outp/outn, di nodes (net2/net3), tail (net1). Vid sequence +7.5,-7.5,+2,-2,+0.5,-0.5 mV."""
import argparse, os, re, subprocess
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dvt_sweep import read_raw

def sim(txt, od, thi, tlo, trf, vdd, temp):
    tclk = thi + tlo + 2 * trf
    t = re.sub(r"^\.param TRF .*$", f".param TRF   = {trf:g}", txt, flags=re.M)
    t = re.sub(r"^\.param TCLK .*$", f".param TCLK  = {tclk:g}", t, flags=re.M)
    t = re.sub(r"^VCLK .*$", f"VCLK  CLK   VSS  pulse(0 {{AVDD}} {{TD}} {{TRF}} {{TRF}} {thi:g} {{TCLK}})", t, flags=re.M)
    t = re.sub(r"^\.save .*$", ".save v(outp) v(outn) v(clk) v(vid) v(xdut.net1) v(xdut.net2) v(xdut.net3)", t, flags=re.M)
    t = re.sub(r"^\.tran .*$", ".tran 0.005n {TSTOP} 0 0.005n", t, flags=re.M)
    t = t.replace("set num_threads=8", "set num_threads=1")
    if vdd:
        t = re.sub(r'^\.lib "\.\./\.\./\.\./tech/ngspice/supply\.spi" V\w\s*$', f".param vdda={vdd} vdde=3.0 vddh=12", t, flags=re.M)
    if temp:
        t = re.sub(r'^\.lib "\.\./\.\./\.\./tech/ngspice/temperature\.spi" T\w\s*$', f".option TEMP={temp}", t, flags=re.M)
    open(f"{od}/pt_t.spi", "w").write(t)
    subprocess.run(["ngspice", "-b", "-r", "pt_t.raw", "-o", "pt_t.log", "pt_t.spi"], cwd=od, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = read_raw(f"{od}/pt_t.raw")
    for e in (".spi", ".raw", ".log"): os.remove(f"{od}/pt_t{e}")
    return d, tclk

ap = argparse.ArgumentParser()
ap.add_argument("--template", default="output_dt/dt_SchGtKttmmTtVt.spi")
ap.add_argument("--vdd", default=""); ap.add_argument("--temp", default="")
ap.add_argument("--out", default="timing_waves.png")
a = ap.parse_args(); os.chdir(os.path.dirname(os.path.abspath(__file__)))
txt = open(a.template).read(); od = os.path.dirname(a.template)
cases = [("reference: eval 5 ns, reset 5 ns, edge 0.1 ns", 5e-9, 5e-9, 0.1e-9),
         ("short evaluate: eval 0.5 ns", 0.5e-9, 10e-9, 0.1e-9),
         ("short reset: reset 0.2 ns", 8e-9, 0.2e-9, 0.1e-9),
         ("slow edge: 2 ns", 8e-9, 10e-9, 2e-9)]
fig, ax = plt.subplots(4, len(cases), figsize=(4.2 * len(cases), 9), sharex="col")
for c, (name, thi, tlo, trf) in enumerate(cases):
    d, tclk = sim(txt, od, thi, tlo, trf, a.vdd, a.temp)
    t = d["time"] * 1e9; t0 = 5; t1 = (5e-9 + 6.2 * tclk) * 1e9
    m = (t >= t0 - 1) & (t <= t1)
    ax[0, c].set_title(name, fontsize=8)
    ax[0, c].plot(t[m], d["v(clk)"][m], "k", lw=.8); ax[0, c].set_ylabel("CLK [V]")
    ax[1, c].plot(t[m], d["v(outp)"][m], "k", lw=.8, label="outp"); ax[1, c].plot(t[m], d["v(outn)"][m], "k--", lw=.8, label="outn"); ax[1, c].set_ylabel("out [V]")
    ax[2, c].plot(t[m], d["v(xdut.net2)"][m], "k", lw=.8, label="net2 (M1 drain)"); ax[2, c].plot(t[m], d["v(xdut.net3)"][m], "k--", lw=.8, label="net3 (M2 drain)"); ax[2, c].set_ylabel("di nodes [V]")
    ax[3, c].plot(t[m], d["v(xdut.net1)"][m], "k", lw=.8); ax[3, c].set_ylabel("tail net1 [V]"); ax[3, c].set_xlabel("t [ns]")
    for r in (1, 2): ax[r, c].legend(fontsize=6, loc="center right")
    for r in range(4): ax[r, c].grid(alpha=.3)
    # print per-decision residual imbalance at the moment CLK rises (end of reset)
    tt = d["time"]; res = []
    for k in range(6):
        te = 5e-9 + k * tclk + 0.5 * trf
        i = np.searchsorted(tt, te) - 1
        res.append((d["v(outp)"][i] - d["v(outn)"][i]) * 1e3)
    print(f"{name}: outp-outn at each CLK rise [mV] = " + ", ".join(f"{x:+.1f}" for x in res))
plt.tight_layout(); plt.savefig(a.out, dpi=150); print("wrote", a.out)
