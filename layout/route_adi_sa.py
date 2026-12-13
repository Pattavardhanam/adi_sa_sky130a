#!/usr/bin/env python3
"""Generate routing for design/ADI_SA_SKY130A/ADI_SA.mag.

Reads the placed ADI_SA.mag (use/transform lines) + the four pcell sub-cells,
adds met1/via1/met2/via2/met3 (+mcon ring ties), runs a Python connectivity
and basic-DRC self-check, and rewrites ADI_SA.mag.  Units: 1 unit = 5 nm.
usage: python3 layout/route_adi_sa.py [--check-only] [--force]
"""
import sys, os
from collections import defaultdict
from shapely.geometry import box
from shapely.ops import unary_union
from shapely.strtree import STRtree

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'design', 'ADI_SA_SKY130A')
TOP = os.path.join(D, 'ADI_SA.mag')
U = 200
def H(x): return int(round(x * U))

# ---------------------------------------------------------------- parsing
def parse_mag(path):
    layers = defaultdict(list); cur = None; uses = []
    for ln in open(path):
        t = ln.split()
        if not t: continue
        if t[0] == '<<':
            cur = t[1]; continue
        if t[0] == 'rect' and cur: layers[cur].append(tuple(int(v) for v in t[1:5]))
        elif t[0] == 'use': uses.append({'cell': t[1], 'inst': t[2], 'lines': []})
        elif uses and t[0] in ('transform', 'box', 'timestamp'):
            uses[-1]['lines'].append(ln.rstrip('\n'))
            if t[0] == 'transform':
                uses[-1]['tx'], uses[-1]['ty'] = int(t[3]), int(t[6])
    return layers, uses

_, uses = parse_mag(TOP)
# compact placement (um): rings 0.7 apart, nwell 0.6-0.8 from NMOS taps, latch devices pulled to the centre line
PLACE = {7: (0, 0), 1: (-9.155, 8.69), 2: (9.155, 8.69), 8: (-19.83, 8.69), 11: (19.83, 8.69),
         3: (-3.45, 17.38), 4: (3.45, 17.38), 5: (-3.45, 24.945), 6: (3.45, 24.945),
         9: (-8.575, 24.945), 10: (8.575, 24.945)}
for u in uses:
    n = int(u['inst'][2:]); u['tx'], u['ty'] = int(round(PLACE[n][0] * 200)), int(round(PLACE[n][1] * 200))
    u['lines'] = [('transform 1 0 %d 0 1 %d' % (u['tx'], u['ty'])) if l.split()[0] == 'transform' else l for l in u['lines']]
cells = {}
def cell(name):
    if name not in cells: cells[name] = parse_mag(os.path.join(D, name + '.mag'))[0]
    return cells[name]

# netlist: name -> (D, G, S)
NET = {
 'XM1': ('net2', 'INP', 'net1'), 'XM2': ('net3', 'INN', 'net1'),
 'XM3': ('OUTP', 'OUTN', 'net2'), 'XM4': ('OUTN', 'OUTP', 'net3'),
 'XM5': ('OUTP', 'OUTN', 'VDD'), 'XM6': ('OUTN', 'OUTP', 'VDD'),
 'XM7': ('net1', 'CLK', 'VSS'), 'XM8': ('net2', 'CLK', 'VDD'),
 'XM9': ('OUTP', 'CLK', 'VDD'), 'XM10': ('OUTN', 'CLK', 'VDD'),
 'XM11': ('net3', 'CLK', 'VDD'),
}

class Dev: pass
devs = {}
for u in uses:
    d = Dev(); d.name = u['inst']; d.cell = u['cell']; d.cx, d.cy = u['tx'], u['ty']
    cl = cell(d.cell)
    d.rects = {k: [(a + d.cx, b + d.cy, c + d.cx, e + d.cy) for a, b, c, e in v] for k, v in cl.items()}
    m1 = unary_union([box(*r) for r in d.rects.get('metal1', []) + d.rects.get('viali', [])])
    polys = list(m1.geoms) if m1.geom_type == 'MultiPolygon' else [m1]
    d.strips = sorted([tuple(int(v) for v in p.bounds) for p in polys if p.bounds[3] - p.bounds[1] > H(1.5)])
    pads = [tuple(int(v) for v in p.bounds) for p in polys if p.bounds[3] - p.bounds[1] < H(0.5)]
    d.pads_top = sorted([p for p in pads if (p[1] + p[3]) / 2 > d.cy])
    d.pads_bot = sorted([p for p in pads if (p[1] + p[3]) / 2 < d.cy])
    d.ring = unary_union([box(*r) for k in ('locali', 'nsubdiffcont', 'psubdiffcont') for r in d.rects.get(k, [])])
    devs[d.name] = d

def sx(d, i): b = d.strips[i]; return (b[0] + b[2]) // 2
def py(p): return (p[1] + p[3]) // 2

# ---------------------------------------------------------------- shapes
R = defaultdict(list)       # layer -> [(rect, net)]
def add(layer, r, net): R[layer].append((tuple(r), net))
def rect_c(cx, cy, w, h): return (cx - w // 2, cy - h // 2, cx - w // 2 + w, cy - h // 2 + h)
PAD = H(0.32); V1 = H(0.26); V2 = H(0.28); P3 = H(0.4); W2 = H(0.32)

def via1(x, y, net):
    add('metal1', rect_c(x, y, PAD, PAD), net)
    add('via1', rect_c(x, y, V1, V1), net)
    add('metal2', rect_c(x, y, PAD, PAD), net)
def via2(x, y, net):
    add('metal2', rect_c(x, y, P3, P3), net)
    add('via2', rect_c(x, y, V2, V2), net)
    add('metal3', rect_c(x, y, P3, P3), net)
def m2h(x1, x2, y, net):   # horizontal met2 between centres x1..x2 (ends padded)
    add('metal2', (min(x1, x2) - PAD // 2, y - PAD // 2, max(x1, x2) + PAD // 2, y + PAD // 2), net)
def m2v(x, y1, y2, net):
    add('metal2', (x - PAD // 2, min(y1, y2) - PAD // 2, x + PAD // 2, max(y1, y2) + PAD // 2), net)
def m3h(x1, x2, y, net, w=P3):
    add('metal3', (min(x1, x2), y - w // 2, max(x1, x2), y + w // 2), net)
def m1h(x1, x2, y1, y2, net): add('metal1', (min(x1, x2), y1, max(x1, x2), y2), net)

def bus(d, idxs, end, net):
    ys = []
    for i in idxs:
        b = d.strips[i]
        y = b[3] - H(0.16) if end == 'top' else b[1] + H(0.16)
        via1(sx(d, i), y, net); ys.append(y)
    xs = [sx(d, i) for i in idxs]
    m2h(min(xs), max(xs), ys[0], net)
    return ys[0]

def even(d): return [i for i in range(len(d.strips)) if i % 2 == 0]
def odd(d): return [i for i in range(len(d.strips)) if i % 2 == 1]

def strap(d, side, net, xlink):
    pads = d.pads_top if side == 'top' else d.pads_bot
    x1 = min(p[0] for p in pads); x2 = max(p[2] for p in pads)
    y1 = min(p[1] for p in pads); y2 = max(p[3] for p in pads)
    x1 = min(x1, xlink - PAD // 2); x2 = max(x2, xlink + PAD // 2)
    m1h(x1, x2, y1, y2, net)
    yc = (y1 + y2) // 2
    via1(xlink, yc, net)
    return yc

def gate_link(d, net, xlink):
    yt = strap(d, 'top', net, xlink); yb = strap(d, 'bot', net, xlink)
    m2v(xlink, yb, yt, net)
    return yb, yt

RINGS = defaultdict(list)   # device -> met1 pads sitting on its guard-ring li1 (same node)

def ring_tie(d, net, corner, band, jog_x):
    bb = d.ring.bounds
    seg = H(0.48)
    xc = int(bb[0]) + seg // 2 if corner == 'L' else int(bb[2]) - seg // 2
    yc = int(bb[3]) - H(0.085) if band == 'top' else int(bb[1]) + H(0.085)
    add('viali', rect_c(xc, yc, H(0.17), H(0.17)), net)
    via1(xc, yc, net)
    m2h(xc, jog_x, yc, net)
    RINGS[d.name].append(rect_c(xc, yc, PAD, PAD))
    return xc, yc

def ring_pad(d, net, corner, band):
    bb = d.ring.bounds
    seg = H(0.48)
    xc = int(bb[0]) + seg // 2 if corner == 'L' else int(bb[2]) - seg // 2
    yc = int(bb[3]) - H(0.085) if band == 'top' else int(bb[1]) + H(0.085)
    add('viali', rect_c(xc, yc, H(0.17), H(0.17)), net)
    add('metal1', rect_c(xc, yc, PAD, PAD), net)
    RINGS[d.name].append(rect_c(xc, yc, PAD, PAD))
    return xc, yc

M = lambda n: devs['XM%d' % n]

# ================================================================ routing
Y_TR1 = ((M(7).strips[0][3] - H(0.16)) + (M(1).strips[0][1] + H(0.16))) // 2
Y_NH = M(1).cy + H(4.85)
YC_P, YC_N = M(3).cy + H(3.6), M(3).cy + H(4.4)
Y_CLK = M(7).cy - H(4.5); Y_VSS = M(7).cy - H(6.5); Y_VDD = M(5).cy + H(4.6)
XTL, XTR = M(8).cx - H(2.96), M(11).cx + H(2.96)
X_LINK1 = M(1).cx - H(9.0); X_LINK2 = M(2).cx + H(9.0)
X_COLN = M(3).cx + H(2.6)
X_COLP = M(4).cx - H(2.6)

# net1
yv7 = bus(M(7), odd(M(7)), 'top', 'net1')
m2v(M(7).cx, yv7, Y_TR1, 'net1')
m2h(M(1).cx, M(2).cx, Y_TR1, 'net1')
for k in (1, 2):
    y = bus(M(k), even(M(k)), 'bot', 'net1'); m2v(M(k).cx, Y_TR1, y, 'net1')

# net2 / net3
for (a, b, c, net, dstrip) in ((1, 3, 8, 'net2', 1), (2, 4, 11, 'net3', 0)):
    ya = bus(M(a), odd(M(a)), 'top', net)
    yb = bus(M(b), even(M(b)), 'bot', net)
    m2v(M(a).cx, ya, Y_NH, net); m2h(M(a).cx, M(b).cx, Y_NH, net); m2v(M(b).cx, Y_NH, yb, net)
    xd = sx(M(c), dstrip)
    yd = bus(M(c), [dstrip], 'top', net)
    m2v(xd, yd, Y_NH, net)
    m2h(xd, M(a).cx, Y_NH, net)

# OUTP / OUTN
for (n3, n5, n9, net, xdest, yc, dstrip) in ((3, 5, 9, 'OUTP', X_COLP, YC_P, 1), (4, 6, 10, 'OUTN', X_COLN, YC_N, 0)):
    y3 = bus(M(n3), odd(M(n3)), 'top', net)
    y5 = bus(M(n5), odd(M(n5)), 'bot', net)
    m2v(M(n3).cx, y3, y5, net)
    xd = sx(M(n9), dstrip)
    y9 = bus(M(n9), [dstrip], 'bot', net)
    m2h(xd, M(n3).cx, y9, net)
    via2(M(n3).cx, yc, net); via2(xdest, yc, net)
    m3h(M(n3).cx, xdest, yc, net)
for (ds, xc, net) in (((3, 5), X_COLN, 'OUTN'), ((4, 6), X_COLP, 'OUTP')):
    ys = []
    for n in ds:
        ys += list(gate_link(M(n), net, xc))
    m2v(xc, min(ys), max(ys), net)

# inputs
gate_link(M(1), 'INP', X_LINK1)
gate_link(M(2), 'INN', X_LINK2)

# CLK
x7 = M(7).cx - H(1.5)
yb, yt = gate_link(M(7), 'CLK', x7)
m2v(x7, Y_CLK, yb, 'CLK'); via2(x7, Y_CLK, 'CLK')
via2(XTL, Y_CLK, 'CLK'); via2(XTR, Y_CLK, 'CLK')
m3h(XTL, XTR, Y_CLK, 'CLK')
for xt, ks in ((XTL, (8, 9)), (XTR, (10, 11))):
    ymax = None
    for k in ks:
        dv = M(k); p = dv.pads_top[0]; yc = py(p)
        if xt < dv.cx: m1h(xt - PAD // 2, p[2], p[1], p[3], 'CLK')
        else: m1h(p[0], xt + PAD // 2, p[1], p[3], 'CLK')
        via1(xt, yc, 'CLK')
        ymax = yc if ymax is None else max(ymax, yc)
        q = dv.pads_bot[0]
        m1h(q[0], q[2], q[1] - H(0.07), q[3], 'CLK')   # min-area patch (poly ties it to the top pad)
    m2v(xt, Y_CLK, ymax, 'CLK')

# VDD
vdd_x = []
for n in (5, 6):
    dv = M(n); y = bus(dv, even(dv), 'top', 'VDD')
    m2v(dv.cx, y, Y_VDD, 'VDD'); via2(dv.cx, Y_VDD, 'VDD'); vdd_x.append(dv.cx)
    ring_tie(dv, 'VDD', 'L' if n == 5 else 'R', 'top', dv.cx)
for n, si in ((8, 0), (9, 0), (10, 1), (11, 1)):
    dv = M(n); x = sx(dv, si)
    y = bus(dv, [si], 'top', 'VDD'); m2v(x, y, Y_VDD, 'VDD'); via2(x, Y_VDD, 'VDD'); vdd_x.append(x)
    ring_tie(dv, 'VDD', 'L' if si == 0 else 'R', 'top', x)
m3h(min(vdd_x) - H(0.2), max(vdd_x) + H(0.2), Y_VDD, 'VDD', w=H(0.6))

# VSS (M7 only; other NMOS bodies on common p-substrate)
dv = M(7); y = bus(dv, even(dv), 'bot', 'VSS'); m2v(dv.cx, y, Y_VSS, 'VSS'); via2(dv.cx, Y_VSS, 'VSS')
ring_tie(dv, 'VSS', 'R', 'bot', dv.cx)
m3h(dv.cx - H(1.5), dv.cx + H(1.5), Y_VSS, 'VSS', w=H(0.6))
# tie M1-M4 rings to VSS: M1/M2 outer-bottom corners down to the rail, M3/M4 bridged to M1/M2 in met1
vss_x = []
for a, b, ca, cb, side in ((1, 3, 'L', 'R', 'R'), (2, 4, 'R', 'L', 'L')):
    xo, yo = ring_tie(M(a), 'VSS', ca, 'bot', M(a).cx - H(8.805) + H(0.24) if ca == 'L' else M(a).cx + H(8.805) - H(0.24))
    m2v(xo, yo, Y_VSS, 'VSS'); via2(xo, Y_VSS, 'VSS'); vss_x.append(xo)
    x1, y1 = ring_pad(M(a), 'VSS', side, 'top')
    x3, y3 = ring_pad(M(b), 'VSS', 'R' if a == 1 else 'L', 'bot')
    ym = (y1 + y3) // 2
    add('metal1', (min(x1, x3) - PAD // 2, y1, max(x1, x3) + PAD // 2, y1 + PAD // 2 + 1), 'VSS') if False else None
    add('metal1', (x1 - PAD // 2, y1, x1 + PAD // 2, ym + PAD // 2), 'VSS')
    add('metal1', (min(x1, x3) - PAD // 2, ym - PAD // 2, max(x1, x3) + PAD // 2, ym + PAD // 2), 'VSS')
    add('metal1', (x3 - PAD // 2, ym, x3 + PAD // 2, y3 + PAD // 2), 'VSS')
m3h(min(vss_x), max(vss_x), Y_VSS, 'VSS', w=H(0.6))

# ================================================================ self check
shapes = []   # [layer, geom, net, termnet, inst, bounds]
for dv in devs.values():
    m1 = unary_union([box(*r) for r in dv.rects.get('metal1', []) + dv.rects.get('viali', [])])
    dn, gn, sn = NET[dv.name]
    for p in (m1.geoms if m1.geom_type == 'MultiPolygon' else [m1]):
        b = tuple(int(v) for v in p.bounds)
        if b[3] - b[1] > H(1.5):
            i = dv.strips.index(b)
            if dv.name in ('XM8', 'XM9'): role = 'S' if i == 0 else 'D'
            elif dv.name in ('XM10', 'XM11'): role = 'D' if i == 0 else 'S'
            else: role = 'S' if i % 2 == 0 else 'D'
            tag = dn if role == 'D' else sn
        else:
            tag = gn
        shapes.append(['metal1', p, None, tag, dv.name, b])
for lay in ('metal1', 'via1', 'metal2', 'via2', 'metal3'):
    for r, net in R[lay]:
        shapes.append([lay, box(*r), net, None, None, r])
N = len(shapes)
parent = list(range(N))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b): parent[find(a)] = find(b)
for lay in ('metal1', 'metal2', 'metal3'):
    ii = [i for i in range(N) if shapes[i][0] == lay]
    for x in range(len(ii)):
        for y in range(x + 1, len(ii)):
            a, b = shapes[ii[x]][1], shapes[ii[y]][1]
            if a.intersects(b) and (a.intersection(b).length > 0 or a.intersection(b).area > 0): union(ii[x], ii[y])
for (vl, lo, hi) in (('via1', 'metal1', 'metal2'), ('via2', 'metal2', 'metal3')):
    for i in range(N):
        if shapes[i][0] != vl: continue
        for lay in (lo, hi):
            hit = [j for j in range(N) if shapes[j][0] == lay and shapes[j][1].intersection(shapes[i][1]).area > 0]
            if not hit: print('ERROR via without', lay, shapes[i][5])
            for j in hit: union(i, j)
for n in (8, 9, 10, 11):      # one poly finger: top pad <-> bottom pad
    ids = [i for i in range(N) if shapes[i][4] == 'XM%d' % n and shapes[i][0] == 'metal1' and shapes[i][3] == 'CLK']
    for j in ids[1:]: union(ids[0], j)
for dn, rl in RINGS.items():
    ids = [i for i in range(N) if shapes[i][0] == 'metal1' and shapes[i][4] is None and tuple(shapes[i][5]) in set(rl)]
    for j in ids[1:]: union(ids[0], j)
comp = defaultdict(list)
for i in range(N): comp[find(i)].append(i)
errs = 0
netcomp = defaultdict(set)
for c, mem in comp.items():
    nets = {shapes[i][2] for i in mem if shapes[i][2]} | {shapes[i][3] for i in mem if shapes[i][3]}
    if len(nets) > 1: print('SHORT', nets, [shapes[i][5] for i in mem][:3]); errs += 1
    elif len(nets) == 1: netcomp[next(iter(nets))].add(c)
    else: print('FLOATING component', [shapes[i][5] for i in mem][:3]); errs += 1
for n, cs in netcomp.items():
    if len(cs) != 1:
        print('OPEN', n, len(cs))
        for c in cs: print('    ', [shapes[i][5] for i in comp[c]][:2], [shapes[i][4] for i in comp[c] if shapes[i][4]][:4])
        errs += 1
print('nets:', sorted(netcomp))

def polys_of(lay):
    g = unary_union([s[1] for s in shapes if s[0] == lay])
    return list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
RULES = {'metal1': (H(0.14), H(0.14), 3320), 'metal2': (H(0.14), H(0.14), 2704), 'metal3': (H(0.3), H(0.3), 9600)}
for lay, (sp, wd, ar) in RULES.items():
    ps = polys_of(lay)
    tree = STRtree(ps)
    for i, p in enumerate(ps):
        if p.area < ar: print('AREA', lay, p.bounds, p.area / 40000); errs += 1
        for j in tree.query(p.buffer(sp)):
            if j > i and p.distance(ps[j]) < sp - 1e-6:
                print('SPACE', lay, [round(v / U, 3) for v in p.bounds], [round(v / U, 3) for v in ps[j].bounds], round(p.distance(ps[j]) / U, 3)); errs += 1
        closed = p.buffer(sp / 2 - 0.01, join_style=2).buffer(-(sp / 2 - 0.01), join_style=2)
        if closed.difference(p).area > 1: print('NOTCH', lay, [round(v / U, 3) for v in p.bounds], closed.difference(p).area / 40000); errs += 1
        opened = p.buffer(-(wd / 2 - 0.01), join_style=2).buffer(wd / 2 - 0.01, join_style=2)
        if p.difference(opened).area > 1: print('WIDTH', lay, [round(v / U, 3) for v in p.bounds], p.difference(opened).area / 40000); errs += 1
for vl, sp in (('via1', H(0.06)), ('via2', H(0.12))):
    vs = [s[1] for s in shapes if s[0] == vl]
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            if vs[i].distance(vs[j]) < sp - 1e-6: print('VIASPACE', vl, vs[i].bounds, vs[j].bounds); errs += 1
m1u = unary_union([s[1] for s in shapes if s[0] == 'metal1']); m2u = unary_union([s[1] for s in shapes if s[0] == 'metal2'])
m3u = unary_union([s[1] for s in shapes if s[0] == 'metal3'])
for s in shapes:
    if s[0] == 'via1' and not (m1u.contains(s[1]) and m2u.contains(s[1])): print('ENCL via1', s[5]); errs += 1
    if s[0] == 'via2' and not (m2u.contains(s[1]) and m3u.contains(s[1])): print('ENCL via2', s[5]); errs += 1
for r, net in R['viali']:
    b = box(*r); ok = False
    for dv in devs.values():
        li = unary_union([box(*q) for q in dv.rects.get('locali', [])])
        cont = unary_union([box(*q) for k in ('nsubdiffcont', 'psubdiffcont', 'pdiffc', 'ndiffc', 'polycont') for q in dv.rects.get(k, [])])
        if li.contains(b) and not cont.buffer(H(0.05)).intersects(b): ok = True
    if not ok: print('MCON not on free li1', r); errs += 1
allb = unary_union([s[1] for s in shapes]).bounds
print('bbox um: %.2f x %.2f' % ((allb[2] - allb[0]) / U, (allb[3] - allb[1]) / U), [round(v / U, 2) for v in allb])
print('ERRORS:', errs, ' shapes:', {l: len(v) for l, v in R.items()})
if '--check-only' in sys.argv: sys.exit(1 if errs else 0)
if errs and '--force' not in sys.argv: sys.exit('refusing to write with errors')

# ================================================================ write
LABELS = [('VDD', 'metal3', (min(vdd_x) - H(0.2), Y_VDD - H(0.3), min(vdd_x) + H(0.4), Y_VDD + H(0.3))),
          ('VSS', 'metal3', (M(7).cx - H(1.5), Y_VSS - H(0.3), M(7).cx + H(1.5), Y_VSS + H(0.3))),
          ('OUTP', 'metal3', (M(3).cx + H(0.5), YC_P - H(0.2), M(3).cx + H(2.0), YC_P + H(0.2))),
          ('OUTN', 'metal3', (M(4).cx - H(2.0), YC_N - H(0.2), M(4).cx - H(0.5), YC_N + H(0.2))),
          ('CLK', 'metal3', (M(7).cx + H(2.0), Y_CLK - H(0.2), M(7).cx + H(4.0), Y_CLK + H(0.2))),
          ('INP', 'metal2', (X_LINK1 - H(0.16), M(1).cy - H(0.5), X_LINK1 + H(0.16), M(1).cy + H(0.5))),
          ('INN', 'metal2', (X_LINK2 - H(0.16), M(2).cy - H(0.5), X_LINK2 + H(0.16), M(2).cy + H(0.5)))]
out = ['magic', 'tech sky130A', 'magscale 1 2', 'timestamp 1797072754']
for lay in ['viali', 'metal1', 'via1', 'metal2', 'via2', 'metal3']:
    rs = sorted(set(r for r, _ in R[lay]))
    if not rs: continue
    out.append('<< %s >>' % lay)
    out += ['rect %d %d %d %d' % r for r in rs]
for u in uses:
    out += ['use %s  %s' % (u['cell'], u['inst'])] + u['lines']
out.append('<< labels >>')
for k, (n, lay, r) in enumerate(LABELS):
    out.append('flabel %s %d %d %d %d 0 FreeSans 256 0 0 0 %s' % (lay, *r, n))
    out.append('port %d nsew' % k)
out.append('<< end >>')
open(TOP, 'w').write('\n'.join(out) + '\n')
print('wrote', TOP)
