#!/usr/bin/env python3
"""Extra report figures. Run from report/:  python3 make_figs2.py   (needs layout/ and sim results)"""
import csv, os, statistics as st, subprocess, math
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
NAVY, AMBER, GREY, LG = "#1F3A5F", "#E0A100", "#6B7280", "#d9dde3"
R = "../sim/ADI_SA/results/"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
def col(f, c="off_mid", skip=1):
    rows = list(csv.DictReader(open(f)))[skip:]
    return [float(r[c]) for r in rows if r[c] not in ("", "nan")]
# 1 histogram original vs resized
a = col(R + "off_Sch_mcval.csv", skip=0); b = col(R + "off_Sch_mc.csv")
fig, ax = plt.subplots(figsize=(6.4, 3.2))
bins = [x * 0.5 for x in range(-40, 41)]
ax.hist(a, bins=bins, color=AMBER, alpha=.85, label=f"original 10/0.18  ($\\sigma$ = {st.stdev(a):.1f} mV, N = {len(a)})")
ax.hist(b, bins=bins, color=NAVY, alpha=.9, label=f"75/1.34  ($\\sigma$ = {st.stdev(b):.2f} mV, N = {len(b)})")
for x in (-5, 5): ax.axvline(x, color=GREY, ls="--", lw=1)
ax.text(5.2, ax.get_ylim()[1] * .9, "5 mV goal", color=GREY, fontsize=8)
ax.set_xlabel("input-referred offset [mV]"); ax.set_ylabel("count"); ax.legend(frameon=False, fontsize=8)
plt.tight_layout(); plt.savefig("fig/mc_hist.pdf"); plt.close()
# 2 Pelgrom
A = [1.8, 23, 56, 101]; S = [7.51, 1.77, 1.24, 0.98]
fig, ax = plt.subplots(figsize=(5.2, 3.2))
xs = [1.5 * 1.05 ** i for i in range(0, 140)]
k = S[-1] * math.sqrt(A[-1])
ax.loglog(xs, [k / math.sqrt(x) for x in xs], color=GREY, ls="--", lw=1, label="$\\sigma\\propto 1/\\sqrt{WL}$")
ax.loglog(A, S, "o", color=NAVY, label="simulated (stand-in PDK)")
for x, y, t in zip(A, S, ["10/0.18", "36/0.65", "56/1.0", "75/1.34"]): ax.annotate(t, (x, y), textcoords="offset points", xytext=(5, 5), fontsize=8)
ax.set_xlabel("gate area per input device [$\\mu$m$^2$]"); ax.set_ylabel("offset $\\sigma$ [mV]"); ax.legend(frameon=False, fontsize=8)
ax.grid(alpha=.3, which="both"); plt.tight_layout(); plt.savefig("fig/pelgrom.pdf"); plt.close()
# 3 variance share
fig, ax = plt.subplots(figsize=(5.2, 2.2))
ax.barh(["M1/M2 input pair", "M3/M4 NMOS latch", "all others"], [98.5, 1.4, 0.1], color=[NAVY, AMBER, GREY])
for i, v in enumerate([98.5, 1.4, 0.1]): ax.text(v + 1, i, f"{v} %", va="center", fontsize=8)
ax.set_xlim(0, 115); ax.set_xlabel("share of offset variance [%]"); ax.invert_yaxis(); plt.tight_layout(); plt.savefig("fig/variance.pdf"); plt.close()
# 4 decision time vs |Vid|
vid = [7.5, 7.5, 2, 2, .5, .5, .1, .1, .02, .02]
def dtc(f): return [float(csv.DictReader(open(f)).__next__()[f"td{i}"]) if False else float(list(csv.DictReader(open(f)))[0][f"td{i}"]) for i in range(1, 11)]
sch = {"TT 27C 1.8V": R + "dt_Sch_dt_KttTtVt.csv", "SS -40C 1.7V": R + "dt_Sch_dt_KssTlVl.csv", "FF 125C 1.9V": R + "dt_Sch_dt_KffThVh.csv"}
lay = {"TT 27C 1.8V": [.579, .561, .635, .632, .706, .696, .797, .753, .820, .786],
       "SS -40C 1.7V": [.724, .693, .850, .846, 1.082, 1.054, 1.529, 1.341, 1.851, 1.551],
       "FF 125C 1.9V": [.475, .468, .504, .501, .541, .534, .609, .563, .591, .577]}
fig, ax = plt.subplots(figsize=(6.4, 3.6))
for (k, f), c in zip(sch.items(), (NAVY, AMBER, GREY)):
    d = dtc(f); ax.plot(vid, d, "o-", color=c, ms=4, lw=1, label=f"{k} schematic")
    ax.plot(vid, lay[k], "x--", color=c, ms=5, lw=1, label=f"{k} layout")
ax.set_xscale("log"); ax.invert_xaxis(); ax.set_xlabel("|input difference| [mV]"); ax.set_ylabel("decision time [ns]")
ax.legend(frameon=False, fontsize=7, ncol=2); ax.grid(alpha=.3); plt.tight_layout(); plt.savefig("fig/dt_vid.pdf"); plt.close()
# 5 clock timing definition
fig, ax = plt.subplots(figsize=(6.4, 2.8))
t = [0, 1, 1.05, 3, 3.05, 5, 5.05, 7, 7.05, 9]; clk = [0, 0, 1, 1, 0, 0, 1, 1, 0, 0]
ax.plot(t, [c + 2.6 for c in clk], color=NAVY); ax.text(-.2, 3.1, "CLK", ha="right")
op = [1, 1, 1, .15, 1, 1, 1, .15, 1, 1]; on = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
ax.plot([0, 1.05, 2.6, 3.05, 5.05, 6.6, 7.05, 9], [1.3, 1.3, 1.3 - .02, 1.3, 1.3, 1.3, 1.3, 1.3], color=AMBER, lw=0)
ax.plot([0, 1.05, 1.5, 3.05, 3.2, 5.05, 5.9, 7.05, 7.3, 9], [1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3], alpha=0)
ax.plot([0, 1.05, 1.9, 2.4, 3.05, 3.2, 5.05], [1.3, 1.3, 1.3, 0.1, 0.1, 1.3, 1.3], color=AMBER); ax.text(-.2, .5, "OUTP (falls)", ha="right")
ax.plot([0, 5.05], [1.5, 1.5], color=GREY); ax.text(-.2, 1.5, "OUTN (stays high)", ha="right")
ax.annotate("", (1.05, 2.4), (3.05, 2.4), arrowprops=dict(arrowstyle="<->", color="k")); ax.text(2.05, 2.15, "evaluate\n(clock high)", ha="center", fontsize=8, va="top")
ax.annotate("", (3.05, 2.4), (5.05, 2.4), arrowprops=dict(arrowstyle="<->", color="k")); ax.text(4.05, 2.15, "reset\n(clock low)", ha="center", fontsize=8, va="top")
ax.axis("off"); plt.tight_layout(); plt.savefig("fig/clk_phases.pdf"); plt.close()
# layout plots
def parse(path, off=(0, 0), out=None, depth=0):
    out = out if out is not None else {}
    cur = None; uses = []
    d = os.path.dirname(path)
    for ln in open(path):
        t = ln.split()
        if not t: continue
        if t[0] == "<<": cur = t[1]; continue
        if t[0] == "rect" and cur: out.setdefault(cur, []).append((int(t[1]) + off[0], int(t[2]) + off[1], int(t[3]) + off[0], int(t[4]) + off[1]))
        if t[0] == "use": uses.append([t[1]])
        if t[0] == "transform" and uses: uses[-1] += [int(t[3]), int(t[6])]
    for u in uses: parse(os.path.join(d, u[0] + ".mag"), (off[0] + u[1], off[1] + u[2]), out)
    return out
FILL = {"nwell": ("#fff3d6", 1), "locali": ("#c9ced6", 1), "metal1": ("#8a8f98", .9), "metal2": (NAVY, .5), "metal3": (AMBER, .7)}
def draw(ax, lay, order):
    for l in order:
        c, a = FILL[l]
        for r in lay.get(l, []): ax.add_patch(Rectangle((r[0] / 200, r[1] / 200), (r[2] - r[0]) / 200, (r[3] - r[1]) / 200, fc=c, alpha=a, ec="none"))
    ax.set_aspect("equal"); ax.autoscale_view()
MAG = "../design/ADI_SA_SKY130A/ADI_SA.mag"
new = parse(MAG)
fig, axs = plt.subplots(1, 4, figsize=(7.4, 2.6))
stages = [["nwell", "locali"], ["nwell", "locali", "metal1"], ["nwell", "locali", "metal1", "metal2"], ["nwell", "locali", "metal1", "metal2", "metal3"]]
tt = ["devices", "+ met1 straps", "+ met2", "+ met3"]
for ax, st_, t_ in zip(axs, stages, tt):
    L = dict(new); L["metal2"] = [r for r in new.get("metal2", [])] if "metal2" in st_ else []
    draw(ax, L, st_); ax.set_xlim(-24, 24); ax.set_ylim(-8, 31); ax.set_title(t_, fontsize=8); ax.axis("off")
plt.tight_layout(); plt.savefig("fig/layout_stages.pdf"); plt.close()
# old vs new
subprocess.run("mkdir -p /tmp/oldmag && cd .. && for f in ADI_SA sky130_fd_pr__nfet_01v8_38GPW6 sky130_fd_pr__nfet_01v8_AHT3AS sky130_fd_pr__pfet_01v8_MG65QL sky130_fd_pr__pfet_01v8_MGSVCY; do git show 6c1e7d5:design/ADI_SA_SKY130A/$f.mag > /tmp/oldmag/$f.mag; done", shell=True)
old = parse("/tmp/oldmag/ADI_SA.mag")
fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.6))
for ax, L, t_ in ((axs[0], old, "first routing: 53.4 x 48.6 um"), (axs[1], new, "compact: 46.0 x 36.7 um")):
    draw(ax, L, ["nwell", "locali", "metal1", "metal2", "metal3"]); ax.set_xlim(-27, 27); ax.set_ylim(-8, 43); ax.set_title(t_, fontsize=8); ax.axis("off")
plt.tight_layout(); plt.savefig("fig/layout_old_new.pdf"); plt.close()
# zoom latch
fig, ax = plt.subplots(figsize=(5.2, 4.2))
draw(ax, new, ["nwell", "locali", "metal1", "metal2", "metal3"]); ax.set_xlim(-12, 12); ax.set_ylim(12, 31); ax.set_xlabel("x [$\\mu$m]"); ax.set_ylabel("y [$\\mu$m]")
plt.tight_layout(); plt.savefig("fig/layout_latch.pdf"); plt.close()
print("figs ok")
