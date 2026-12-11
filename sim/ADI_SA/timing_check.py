#!/usr/bin/env python3
"""Clock timing limits and energy per decision (comparator alone, no latch).

Sweeps, one at a time, on the dt template (ten decisions per run, Vid = +-7.5, 2, 0.5, 0.1, 0.02 mV):
  eval  : clock-high (evaluate) width, reset phase long
  reset : clock-low (reset) width, evaluate 8 ns
  edge  : clock rise/fall time, evaluate 8 ns, reset 10 ns
A case passes when every decision at |Vid| >= 0.5 mV resolves (|outn-outp| > VDD/2 while the clock is high)
with the right sign.  Also prints energy per decision at the nominal 10 ns / 10 ns clock.
usage: python3 timing_check.py [--template output_dt/dt_SchGtKttmmTtVt.spi] [--vdd V --temp C]
"""
import argparse, os, re, subprocess, sys
import numpy as np
from dvt_sweep import read_raw

VIDS = [7.5, -7.5, 2, -2, 0.5, -0.5, 0.1, -0.1, 0.02, -0.02]

def run(txt, od, thi, tlo, trf, vdd, temp):
    tclk = thi + tlo + 2 * trf
    t = re.sub(r"^\.param TRF .*$", f".param TRF   = {trf:g}", txt, flags=re.M)
    t = re.sub(r"^\.param TCLK .*$", f".param TCLK  = {tclk:g}", t, flags=re.M)
    t = re.sub(r"^VCLK .*$", f"VCLK  CLK   VSS  pulse(0 {{AVDD}} {{TD}} {{TRF}} {{TRF}} {thi:g} {{TCLK}})", t, flags=re.M)
    t = re.sub(r"^\.save .*$", ".save v(outp) v(outn) v(clk) v(din) i(vdd)", t, flags=re.M)
    t = re.sub(r"^\.tran .*$", ".tran 0.01n {TSTOP} 0 0.01n", t, flags=re.M)
    t = t.replace("set num_threads=8", "set num_threads=1")
    if vdd:
        t, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/supply\.spi" V\w\s*$', f".param vdda={vdd} vdde=3.0 vddh=12", t, flags=re.M); assert n == 1
    if temp:
        t, n = re.subn(r'^\.lib "\.\./\.\./\.\./tech/ngspice/temperature\.spi" T\w\s*$', f".option TEMP={temp}", t, flags=re.M); assert n == 1
    open(f"{od}/tc_t.spi", "w").write(t)
    subprocess.run(["ngspice", "-b", "-r", "tc_t.raw", "-o", "tc_t.log", "tc_t.spi"], cwd=od, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        d = read_raw(f"{od}/tc_t.raw")
    except Exception:
        return None
    finally:
        for e in (".spi", ".raw", ".log"):
            try: os.remove(f"{od}/tc_t{e}")
            except OSError: pass
    return d, tclk

def judge(d, tclk, thi, trf, vdd):
    t, din, clk = d["time"], d["v(din)"], d["v(clk)"]
    ok = 0; n = 0; TD = 5e-9; bad = []
    for k, v in enumerate(VIDS[:6]):
        r = TD + k * tclk
        w = (t >= r + trf) & (t <= r + trf + thi)
        n += 1
        if not w.any():
            bad.append(v); continue
        x = din[w]; i = int(np.argmax(np.abs(x)))
        if abs(x[i]) > 0.5 * vdd and (x[i] > 0) == (v > 0): ok += 1
        else: bad.append(v)
    return ok, n, bad

_trapz = getattr(np, 'trapezoid', None) or np.trapz


def energy(d, tclk, vdd):
    t, i = d["time"], d["i(vdd)"]; TD = 5e-9
    es = []
    for k in range(1, 6):
        w = (t >= TD + k * tclk) & (t < TD + (k + 1) * tclk)
        es.append(-_trapz(i[w], t[w]) * vdd)
    return float(np.mean(es))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="output_dt/dt_SchGtKttmmTtVt.spi")
    ap.add_argument("--widths", default="", help="ns, comma list: replaces the eval/reset widths, e.g. 1,1.25,1.5,1.75,2")
    ap.add_argument("--vdd", default=""); ap.add_argument("--temp", default="")
    a = ap.parse_args(); os.chdir(os.path.dirname(os.path.abspath(__file__)))
    txt = open(a.template).read(); od = os.path.dirname(a.template)
    if a.vdd: vdd = float(a.vdd)
    else:
        m = re.search(r"vdda\s*=\s*([\d.]+)", txt); mv = re.search(r'supply\.spi" (V\w+)', txt)
        vdd = float(m.group(1)) if m else {"Vl": 1.7, "Vt": 1.8, "Vh": 1.9, "Vsl": 1.62, "Vsh": 1.98}.get(mv.group(1) if mv else "Vt", 1.8)
    print(f"VDD = {vdd} V")
    sweeps = {"eval  (clock high)": [(w, 10e-9, 0.1e-9) for w in (0.2e-9, 0.3e-9, 0.5e-9, 1e-9, 2e-9, 5e-9)],
              "reset (clock low) ": [(8e-9, w, 0.1e-9) for w in (0.2e-9, 0.5e-9, 1e-9, 2e-9, 5e-9)],
              "edge  (rise/fall) ": [(8e-9, 10e-9, w) for w in (0.05e-9, 0.2e-9, 0.5e-9, 1e-9, 2e-9, 4e-9)]}
    if a.widths:
        w = [float(x) * 1e-9 for x in a.widths.split(",")]
        sweeps["eval  (clock high)"] = [(x, 10e-9, 0.1e-9) for x in w]
        sweeps["reset (clock low) "] = [(8e-9, x, 0.1e-9) for x in w]
        del sweeps["edge  (rise/fall) "]
    for name, cases in sweeps.items():
        print(name)
        for thi, tlo, trf in cases:
            r = run(txt, od, thi, tlo, trf, a.vdd, a.temp)
            if r is None: print(f"   hi {thi*1e9:5.2f} ns  lo {tlo*1e9:5.2f} ns  edge {trf*1e9:4.2f} ns : simulation failed"); continue
            ok, n, bad = judge(r[0], r[1], thi, trf, vdd)
            key = {"eval": thi, "rese": tlo, "edge": trf}[name[:4]]
            print(f"   {name[:5].strip():5s} = {key*1e9:5.2f} ns : {ok}/{n} decisions correct" + ("" if not bad else f"   (wrong/unresolved at Vid = {', '.join(f'{b:+g}' for b in bad)} mV)"))
    r = run(txt, od, 10e-9, 10e-9, 0.1e-9, a.vdd, a.temp)
    e = energy(r[0], r[1], vdd)
    print(f"energy per decision at 10 ns / 10 ns clock: {e*1e15:.1f} fJ  (-> {e*5e3*1e9:.3f} nW at 5 kHz decision rate)")

if __name__ == "__main__":
    sys.exit(main())
