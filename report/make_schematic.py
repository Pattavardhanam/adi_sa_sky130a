#!/usr/bin/env python3
"""Draws the StrongARM schematic (fig/schematic.pdf). Run from report/."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
NAVY, AMBER = "#1F3A5F", "#E0A100"
fig, ax = plt.subplots(figsize=(6.6, 6.2))
def line(pts, c=NAVY, lw=1.0): ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, solid_capstyle="butt")
def dot(p): ax.add_patch(Circle(p, .07, color=NAVY, zorder=5))
T = {}
def mos(name, x, y, kind, g):
    """g=+1 gate stub to the right, -1 to the left; D/S column on the other side"""
    cx = x - g * .4                              # terminal column
    line([(x, y - .5), (x, y + .5)])             # channel
    line([(x - g * .2, y - .35), (x - g * .2, y + .35)])  # gate plate
    gx = x - g * .6 if False else x + g * .55
    line([(x - g * .2, y), (x + g * .6, y)])
    if kind == "p":
        ax.add_patch(Circle((x - g * .2 + g * .09, y), .09, fc="w", ec=NAVY, lw=.8, zorder=4))
    for yy in (y - .5, y + .5): line([(x, yy), (cx, yy)])
    top, bot = (y + .8, y - .8)
    line([(cx, y + .5), (cx, top)]); line([(cx, y - .5), (cx, bot)])
    if kind == "n": T[name] = dict(D=(cx, top), S=(cx, bot), G=(x + g * .6, y))
    else: T[name] = dict(S=(cx, top), D=(cx, bot), G=(x + g * .6, y))
    ax.text(x + g * .9 * 0 - g * .75 if False else x - g * .8 + (0 if g > 0 else 0), y - .05, name, fontsize=8, ha="right" if g > 0 else "left", va="center", color="k")
X = 2.2
mos("M5", -X, 6, "p", 1); mos("M6", X, 6, "p", -1)
mos("M3", -X, 3, "n", 1); mos("M4", X, 3, "n", -1)
mos("M1", -X, 0, "n", 1); mos("M2", X, 0, "n", -1)
mos("M7", .4, -2.9, "n", 1)
mos("M8", -5.0, 3.4, "p", 1); mos("M11", 5.0, 3.4, "p", -1)
mos("M9", -4.2, 6.4, "p", 1); mos("M10", 4.2, 6.4, "p", -1)
VDD, VSS = 8.3, -4.5
line([(-6.2, VDD), (6.2, VDD)], AMBER, 2); ax.text(6.3, VDD, "VDD", va="center", fontsize=9)
line([(-1.2, VSS), (1.2, VSS)], AMBER, 2); ax.text(1.3, VSS, "VSS", va="center", fontsize=9)
for m in ("M5", "M6", "M8", "M9", "M10", "M11"): line([T[m]["S"], (T[m]["S"][0], VDD)])
line([T["M7"]["S"], (T["M7"]["S"][0], VSS)])
line([T["M5"]["D"], T["M3"]["D"]]); line([T["M6"]["D"], T["M4"]["D"]])
line([T["M3"]["S"], T["M1"]["D"]]); line([T["M4"]["S"], T["M2"]["D"]])
yn = -1.35
line([T["M1"]["S"], (T["M1"]["S"][0], yn), (T["M2"]["S"][0], yn), T["M2"]["S"]]); line([T["M7"]["D"], (T["M7"]["D"][0], yn)]); dot((0, yn))
# cross-coupling: OUTN = M4.D / M6.D -> gates of M3, M5 ; OUTP = M3.D / M5.D -> gates of M4, M6
yP, yN = 4.35, 4.75
xl, xr = -1.0, 1.0
line([(T["M3"]["D"][0], yP), (xr, yP)]); dot((T["M3"]["D"][0], yP))
line([(xr, 3.0), (xr, 6.0)]); line([T["M4"]["G"], (xr, 3.0)]); line([T["M6"]["G"], (xr, 6.0)]); dot((xr, yP))
line([(T["M4"]["D"][0], yN), (xl, yN)]); dot((T["M4"]["D"][0], yN))
line([(xl, 3.0), (xl, 6.0)]); line([T["M3"]["G"], (xl, 3.0)]); line([T["M5"]["G"], (xl, 6.0)]); dot((xl, yN))
ax.text(-3.0, yP - .28, "OUTP", fontsize=8, color="k", ha="center"); ax.text(3.0, yN + .12, "OUTN", fontsize=8, color="k", ha="center")
# MOS 8..11 to nets
line([T["M8"]["D"], (T["M8"]["D"][0], .75), (T["M3"]["S"][0], .75)]); dot((T["M3"]["S"][0], .75)); ax.text(-3.35, .95, "net2", fontsize=8, color="k")
line([T["M11"]["D"], (T["M11"]["D"][0], .75), (T["M4"]["S"][0], .75)]); dot((T["M4"]["S"][0], .75)); ax.text(2.85, .95, "net3", fontsize=8, color="k")
line([T["M9"]["D"], (T["M9"]["D"][0], yP), (T["M3"]["D"][0], yP)])
line([T["M10"]["D"], (T["M10"]["D"][0], yN), (T["M4"]["D"][0], yN)])
ax.text(.15, yn - .3, "net1", fontsize=8, color="k")
for m, lab in (("M8", "CLK"), ("M9", "CLK"), ("M10", "CLK"), ("M11", "CLK"), ("M7", "CLK"), ("M1", "INP"), ("M2", "INN")):
    p = T[m]["G"]; right = p[0] > {"M8": -5, "M9": -4.2, "M7": .4, "M1": -X}.get(m, 99) if m in ("M8", "M9", "M7", "M1") else False
    ax.text(p[0] + (.08 if right else -.08), p[1], lab, fontsize=8, color="k", ha="left" if right else "right", va="center")
ax.set_aspect("equal"); ax.axis("off"); ax.set_xlim(-6.8, 7.2); ax.set_ylim(-5, 8.8)
plt.tight_layout(); plt.savefig("fig/schematic.pdf"); print("ok")
