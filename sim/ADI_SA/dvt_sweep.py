#!/usr/bin/env python3
"""Per-device input-referred sensitivity of the ADI_SA offset bench (off.spi).

Run from sim/ADI_SA after the typical offset run exists:
    cicsim run --name Sch_typical off Sch Gt Ktt Tt Vt
    python3 dvt_sweep.py [--dvt 0.02] [--jobs 2]

For every transistor Mk a DC source in series with its gate emulates a
threshold-magnitude shift dVt_k (+dvt and -dvt; + = harder to turn on, for
NMOS and PMOS alike). The bench is rerun and the trip-point midpoint
(off_up+off_dn)/2 is compared with the unshifted run:

    S_k = d(Vtrip_mid) / d(dVt_k)          [mV/mV]

Vtrip is Vid = INP-INN at which the decision flips, so the input-referred
offset is -Vtrip; only S_k^2 matters for sigma.
Writes results/dvt_sensitivity.csv. Needs numpy, ngspice on PATH, and the
same ~/.spiceinit / PDK_ROOT as the cicsim run.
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


def read_raw(fn):
    b = open(fn, "rb").read()
    i = b.index(b"Binary:\n")
    hdr = b[:i].decode("latin1").splitlines()
    nv = int(next(l for l in hdr if l.startswith("No. Variables")).split(":")[1])
    npts = int(next(l for l in hdr if l.startswith("No. Points")).split(":")[1])
    vi = hdr.index("Variables:") + 1
    names = [hdr[vi + k].split()[1].lower() for k in range(nv)]
    a = np.frombuffer(b[i + 8 : i + 8 + nv * npts * 8], dtype="<f8").reshape(npts, nv)
    return {n: a[:, k] for k, n in enumerate(names)}


def trips(d):
    """(off_up, off_dn) in V: Vid at the first decision flip going up / down.
    Same definition as off.meas, restricted to the matching half of the ramp."""
    vid, dec = d["v(vid)"], d["v(dec)"]
    pk = int(np.argmax(vid))

    def cross(k):
        f = -dec[k] / (dec[k + 1] - dec[k])
        return vid[k] + f * (vid[k + 1] - vid[k])

    up = np.where((dec[:pk] < 0) & (dec[1 : pk + 1] >= 0))[0]
    dn = np.where((dec[pk:-1] > 0) & (dec[pk + 1 :] <= 0))[0] + pk
    return (cross(up[0]) if len(up) else np.nan, cross(dn[0]) if len(dn) else np.nan)


def parse_devices(netlist):
    """Return [(name, d, g, s, b, model, W, L)] and the raw netlist lines."""
    lines = open(netlist).read().splitlines()
    devs, joined = [], []
    for ln in lines:
        if ln.startswith("+") and joined:
            joined[-1] += " " + ln[1:].strip()
        else:
            joined.append(ln)
    for ln in joined:
        if re.match(r"^XM\d+\s", ln, re.I):
            t = ln.split()
            w = float(re.search(r"\bW=([0-9.eE+-]+)", ln).group(1))
            l = float(re.search(r"\bL=([0-9.eE+-]+)", ln).group(1))
            devs.append((t[0], t[1], t[2], t[3], t[4], t[5], w, l))
    return devs, lines


def make_dvt_netlist(lines, devs, out):
    gate = {d[0]: d[2] for d in devs}
    outl, i = [], 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r"^(XM\d+)\s+(\S+)\s+(\S+)\s+(.*)$", ln, re.I)
        if m:
            name, dn, g, rest = m.groups()
            sign = "-" if "nfet" in ln.lower() else "+"
            outl.append(f"VDVT_{name} {name}_gi {g} dc {{{sign}dvt_{name}}}")
            outl.append(f"{name} {dn} {name}_gi {rest}")
        else:
            outl.append(ln)
        i += 1
    open(out, "w").write("\n".join(outl) + "\n")


def run_one(tag, shifts, template_txt, devs, outdir):
    params = " ".join(f"dvt_{d[0]}={shifts.get(d[0], 0.0)}" for d in devs)
    txt = re.sub(
        r"^\.include\s+\.\./\.\./\.\./work/xsch/ADI_SA\.spice\s*$",
        f".param {params}\n.include ../../../work/xsch/ADI_SA_dvt.spice",
        template_txt,
        flags=re.M,
    )
    assert "ADI_SA_dvt.spice" in txt, "template include line not found"
    txt = txt.replace("set num_threads=8", "set num_threads=1")  # speed only; avoids OpenMP oversubscription
    spi, raw, log = f"dvt_{tag}.spi", f"dvt_{tag}.raw", f"dvt_{tag}.log"
    open(os.path.join(outdir, spi), "w").write(txt)
    subprocess.run(["ngspice", "-b", "-r", raw, "-o", log, spi], cwd=outdir,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(os.path.join(outdir, raw)):
        raise RuntimeError(f"{tag}: no raw file, see {outdir}/{log}")
    up, dn = trips(read_raw(os.path.join(outdir, raw)))
    os.remove(os.path.join(outdir, raw))
    return tag, up, dn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default="output_off/off_SchGtKttTtVt.spi")
    ap.add_argument("--netlist", default="../../work/xsch/ADI_SA.spice")
    ap.add_argument("--dvt", type=float, default=0.020, help="gate shift in V")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", default="", help="comma list, e.g. XM1,XM3")
    a = ap.parse_args()
    os.chdir(HERE)
    outdir = os.path.dirname(a.template)
    template_txt = open(a.template).read()
    devs, lines = parse_devices(a.netlist)
    make_dvt_netlist(lines, devs, "../../work/xsch/ADI_SA_dvt.spice")
    sel = [d for d in devs if not a.only or d[0].upper() in a.only.upper().split(",")]

    jobs = [("base", {})]
    for d in sel:
        jobs.append((f"{d[0]}_p", {d[0]: +a.dvt}))
        jobs.append((f"{d[0]}_m", {d[0]: -a.dvt}))
    res = {}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(run_one, t, s, template_txt, devs, outdir) for t, s in jobs]
        for f in cf.as_completed(futs):
            tag, up, dn = f.result()
            res[tag] = (up, dn)
            print(f"done {tag}: up={up*1e3:.3f} mV dn={dn*1e3:.3f} mV", flush=True)

    mid = lambda t: 0.5 * (res[t][0] + res[t][1])
    m0 = mid("base")
    os.makedirs("results", exist_ok=True)
    rows = []
    print(f"\nbase trip midpoint {m0*1e3:.3f} mV (noise floor ~0.3 mV); dVt = +/-{a.dvt*1e3:.0f} mV")
    print(f"{'dev':5s} {'type':5s} {'W':>5s} {'L':>5s} {'S+':>7s} {'S-':>7s} {'S':>7s}")
    for d in sel:
        sp = (mid(f"{d[0]}_p") - m0) / a.dvt
        sm = (m0 - mid(f"{d[0]}_m")) / a.dvt
        s = (mid(f"{d[0]}_p") - mid(f"{d[0]}_m")) / (2 * a.dvt)
        typ = "pfet" if "pfet" in d[5].lower() else "nfet"
        rows.append([d[0], typ, d[6], d[7], sp, sm, s])
        print(f"{d[0]:5s} {typ:5s} {d[6]:5g} {d[7]:5g} {sp:7.3f} {sm:7.3f} {s:7.3f}")
    with open("results/dvt_sensitivity.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dev", "type", "W", "L", "S_plus", "S_minus", "S"])
        w.writerows(rows)
    print("wrote results/dvt_sensitivity.csv")


if __name__ == "__main__":
    sys.exit(main())
