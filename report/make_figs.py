#!/usr/bin/env python3
"""Figures for the report from ../sim/ADI_SA/results (run from report/). Writes fig/corners.pdf, fig/cm.pdf."""
import csv, glob, os, re, statistics as st
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
NAVY, AMBER, GREY = "#1F3A5F", "#E0A100", "#6B7280"
R = "../sim/ADI_SA/results/"
def stat(f, skip_nominal):
    rows = list(csv.DictReader(open(f)))
    if skip_nominal: rows = rows[1:]
    col = "off_mid" if "off_mid" in rows[0] else "off_mid_mV"
    x = [float(r[col]) for r in rows if r[col] not in ("", "nan")]
    return st.mean(x), st.stdev(x), len(x)
# corners
items = []
for f in sorted(glob.glob(R + "off_Sch_c_*.csv")):
    mu, sd, n = stat(f, True); items.append((f[len(R) + len("off_Sch_c_"):-4], abs(mu) + 3 * sd, n))
items.sort(key=lambda t: t[1])
names = [re.sub(r"_", "/", i[0]).replace("Tnh", "85C").replace("Tt", "27C").replace("Tl", "-40C").replace("Vsl", "1.62V").replace("Vsh", "1.98V") for i in items]
fig, ax = plt.subplots(figsize=(6.4, 5.2))
ax.barh(range(len(items)), [i[1] for i in items], color=[AMBER if i[2] >= 90 else NAVY for i in items])
ax.set_yticks(range(len(items))); ax.set_yticklabels([f"{n} (N={i[2]})" for n, i in zip(names, items)], fontsize=7)
ax.axvline(5, color=GREY, ls="--", lw=1); ax.text(5.05, 0.2, "5 mV goal", color=GREY, fontsize=7)
ax.set_xlim(0, 6); ax.set_xlabel(r"$|\mu|+3\sigma$ of input offset [mV]"); ax.grid(axis="x", alpha=.3)
ax.set_title("Offset over corners (amber: N=99, navy: N=29)", fontsize=9)
plt.tight_layout(); plt.savefig("fig/corners.pdf"); plt.close()
# CM sweep
fig, ax = plt.subplots(figsize=(6, 3.4))
for (k, T, V, lab, c, m) in [("tt", "27", "1.8", "TT 27C 1.8V", NAVY, "o"), ("ss", "85", "1.62", "SS 85C 1.62V", AMBER, "s"), ("ff", "85", "1.98", "FF 85C 1.98V", GREY, "^")]:
    pts = []
    for f in glob.glob(R + f"cm/cm_{k}_{T}_{V}_*.csv"):
        cm = float(f.rsplit("_", 1)[1][:-4]); mu, sd, n = stat(f, False); pts.append((cm, abs(mu) + 3 * sd))
    pts.sort(); ax.plot(*zip(*pts), marker=m, color=c, label=lab, lw=1.3, ms=4)
ax.axhline(5, color=GREY, ls="--", lw=1); ax.axvspan(0.7, 0.9, color=AMBER, alpha=.15, lw=0)
ax.set_xlabel("input common mode [V]"); ax.set_ylabel(r"$|\mu|+3\sigma$ [mV]"); ax.legend(fontsize=7); ax.grid(alpha=.3)
ax.set_title("Offset versus input common mode (shaded: usable window 0.7-0.9 V)", fontsize=9)
plt.tight_layout(); plt.savefig("fig/cm.pdf"); plt.close()
print("ok")
