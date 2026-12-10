#!/bin/bash
# Spec corner sweep: TT/FF/SS x -40/27/85 C x 1.62/1.98 V (18 corners).
# usage: ./corners.sh [N]        N = Monte Carlo samples per corner (default 30)
#        ./corners.sh summary    only print the table from existing results
# Run from sim/ADI_SA. Needs cicsim on PATH, as for the normal flow.
N=${1:-30}
T=../../tech
set -e
if [ "$1" != summary ]; then
  # one-time, idempotent: add spec supply corners (1.62/1.98 V) and the 85 C temperature corner
  grep -q "lib Vsl" $T/ngspice/supply.spi || cat >> $T/ngspice/supply.spi <<'X'

.lib Vsl
.param vdda=1.62 vdde = 2.7 vddh = 10.8
.endl

.lib Vsh
.param vdda=1.98 vdde = 3.3 vddh = 13.2
.endl
X
  grep -q "^  Vsl:" $T/cicsim/cicsim.yaml || python3 - <<'X'
p='../../tech/cicsim/cicsim.yaml'
s=open(p).read()
add='''  Tnh: |
    .lib "../../../tech/ngspice/temperature.spi" Tnh
  Vsl: |
    .lib "../../../tech/ngspice/supply.spi" Vsl
  Vsh: |
    .lib "../../../tech/ngspice/supply.spi" Vsh
'''
s=s.replace("# Voltage corners\n", add+"\n# Voltage corners\n",1)
open(p,'w').write(s)
X
  for k in tt ff ss; do for t in Tl Tt Tnh; do for v in Vsl Vsh; do
    n=Sch_c_${k}_${t}_${v}
    echo "=== $n (N=$N)"
    cicsim run --name $n --count $N off Sch Gt K${k}mm $t $v --no-sha > results/$n.log 2>&1 || echo "  run reported an error, see results/$n.log"
  done; done; done
fi
python3 - <<'X'
import glob,re,statistics as s,csv,math
print(f"{'corner':24s}{'N':>4s}{'mean':>8s}{'sigma':>8s}{'|mu|+3s':>9s}{'max|x|':>8s}  (mV)")
worst=0
for f in sorted(glob.glob('results/off_Sch_c_*.csv')):
    r=list(csv.DictReader(open(f)))[1:]          # row 0 is the nominal run
    x=[float(a['off_mid']) for a in r if a['off_mid'] not in ('','nan')]
    if len(x)<5: continue
    mu,sd=s.mean(x),s.stdev(x); w=abs(mu)+3*sd; worst=max(worst,w)
    n=f[len('results/off_Sch_c_'):-4]
    print(f"{n:24s}{len(x):4d}{mu:8.2f}{sd:8.2f}{w:9.2f}{max(map(abs,x)):8.2f}"+("   <-- FAIL" if w>5 else ""))
print("worst |mu|+3sigma = %.2f mV (spec 5 mV)"%worst)
X
