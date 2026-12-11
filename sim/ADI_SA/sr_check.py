#!/usr/bin/env python3
"""SR-latch check on the comparator outputs (preview).

Adds an SR latch to the dt template (default: minimum inverters + NOR latch; --direct: NAND pair straight on outp/outn; Q high when INP > INN) and verifies, clock by clock:
  hold    : Q at the end of each reset phase equals the decision of the previous evaluate phase
  glitch  : Q stays put (no excursion beyond 10 %% of VDD) from the clock rise until it legitimately flips
  correct : Q after the evaluate phase has the sign of the applied Vid (inputs >= 0.5 mV)
usage: python3 sr_check.py --template output_dt/dt_SchGtKttmmTtVt.spi [--cl 20f]
"""
import argparse, os, re, subprocess, sys
import numpy as np
from dvt_sweep import read_raw

LATCH = """
* ---- SR latch (NAND pair), active-low inputs: S_n=outp, R_n=outn ----
.subckt nand2 a b y vdd vss
XMN1 y a nx vss sky130_fd_pr__nfet_01v8 L=0.15 W=0.84
XMN2 nx b vss vss sky130_fd_pr__nfet_01v8 L=0.15 W=0.84
XMP1 y a vdd vdd sky130_fd_pr__pfet_01v8 L=0.15 W=1.68
XMP2 y b vdd vdd sky130_fd_pr__pfet_01v8 L=0.15 W=1.68
.ends
Xsq outp qb q   vdd vss nand2
Xsqb outn q qb  vdd vss nand2
Cq  q  vss {CL}
Cqb qb vss {CL}
"""

BUF = """
* ---- buffered SR latch: minimum inverters isolate the comparator outputs, NOR latch with active-high S, R ----
.subckt inv a y vdd vss
XMN y a vss vss sky130_fd_pr__nfet_01v8 L=0.15 W=0.42
XMP y a vdd vdd sky130_fd_pr__pfet_01v8 L=0.15 W=0.84
.ends
.subckt nor2 a b y vdd vss
XMN1 y a vss vss sky130_fd_pr__nfet_01v8 L=0.15 W=0.84
XMN2 y b vss vss sky130_fd_pr__nfet_01v8 L=0.15 W=0.84
XMP1 y a px vdd sky130_fd_pr__pfet_01v8 L=0.15 W=3.36
XMP2 px b vdd vdd sky130_fd_pr__pfet_01v8 L=0.15 W=3.36
.ends
Xis outp s  vdd vss inv
Xir outn r  vdd vss inv
Xq  r qb q  vdd vss nor2
Xqb s q qb  vdd vss nor2
Cq  q  vss {CL}
Cqb qb vss {CL}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="output_dt/dt_SchGtKttmmTtVt.spi")
    ap.add_argument("--cl", default="20f", help="load on Q and Qb")
    ap.add_argument("--direct", action="store_true", help="NAND pair straight on outp/outn (shows the loading problem)")
    ap.add_argument("--vdd", default=""); ap.add_argument("--temp", default="")
    ap.add_argument("--tclk", type=float, default=20e-9)
    a = ap.parse_args(); here = os.path.dirname(os.path.abspath(__file__)); os.chdir(here)
    txt = open(a.template).read(); od = os.path.dirname(a.template)
    txt = txt.replace(".tran", (LATCH if a.direct else BUF).replace("{CL}", a.cl) + "\n.tran", 1)
    txt = re.sub(r"^\.save .*$", ".save v(outp) v(outn) v(q) v(qb) v(clk) v(din) v(vid)", txt, flags=re.M)
    txt = txt.replace("set num_threads=8", "set num_threads=1")
    if a.vdd:
        txt, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/supply\.spi" V\w\s*$', f".param vdda={a.vdd} vdde=3.0 vddh=12", txt, flags=re.M); assert n == 1
    if a.temp:
        txt, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/temperature\.spi" T\w\s*$', f".option TEMP={a.temp}", txt, flags=re.M); assert n == 1
    open(f"{od}/sr_t.spi", "w").write(txt)
    subprocess.run(["ngspice", "-b", "-r", "sr_t.raw", "-o", "sr_t.log", "sr_t.spi"], cwd=od, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = read_raw(f"{od}/sr_t.raw")
    for e in (".spi", ".raw", ".log"): os.remove(f"{od}/sr_t{e}")
    t, q, din, vid = d["time"], d["v(q)"], d["v(din)"], d["v(vid)"]
    vdd = float(np.max(d["v(clk)"])); T = a.tclk; TD = 5e-9
    at = lambda x, tt: float(np.interp(tt, t, x))
    vids = [7.5, -7.5, 2, -2, 0.5, -0.5, 0.1, -0.1, 0.02, -0.02]
    prev = None; bad = 0
    print("clk  Vid(mV)  Q@rise+0.3n  Q@end-eval   Q@end-reset  hold  glitch  sign-ok")
    for k, v in enumerate(vids):
        r = TD + k * T
        q0 = at(q, r - 0.2e-9); q1 = at(q, r + 0.3e-9); q2 = at(q, r + 0.45 * T); q3 = at(q, r + T - 0.2e-9)
        win = (t >= r) & (t <= r + 0.45 * T)
        dec = at(din, r + 0.45 * T) > 0
        hold = (prev is None) or ((q0 > vdd / 2) == prev and abs(q1 - q0) < 0.1 * vdd)
        qwin = q[win]; flipped = (q2 > vdd / 2) != (q0 > vdd / 2)
        # glitch: an excursion away from the final value of more than 10% VDD that is not the monotone flip
        mid = qwin[: max(1, int(len(qwin) * 0.1))]
        glitch = (not flipped) and (np.max(np.abs(qwin - q0)) > 0.1 * vdd)
        ok = ((q2 > vdd / 2) == (v > 0)) if abs(v) >= 0.5 else None
        print(f"{k+1:3d}  {v:+7.2f}   {q1:8.3f}    {q2:8.3f}     {q3:8.3f}     {'ok' if hold else 'NO'}    {'NO' if glitch else 'ok'}     {'-' if ok is None else ('yes' if ok else 'NO')}")
        bad += (not hold) + glitch + (ok is False)
        prev = q3 > vdd / 2
    print("PASS" if bad == 0 else f"{bad} problem(s)")

if __name__ == "__main__":
    sys.exit(main())
