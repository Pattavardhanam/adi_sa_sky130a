#!/bin/bash
# Offset vs input common mode: CM = 0.6 ... 1.2 V at three corners.
# usage: ./cm_sweep.sh [N]     N = Monte Carlo samples per point (default 20)
#        ./cm_sweep.sh summary
# Run from sim/ADI_SA. Uses mc_run.py (1 thread per simulation, 2 in parallel).
N=${1:-20}
set -e
mkdir -p results/cm
if [ "$1" != summary ]; then
  for k in tt ff ss; do
    [ -f output_off/off_SchGtK${k}mmTtVt.spi ] || cicsim run --name Sch_tpl_$k --count 1 off Sch Gt K${k}mm Tt Vt > /dev/null 2>&1
  done
  for c in "tt 27 1.8" "ss 85 1.62" "ff 85 1.98"; do set -- $c
    for cm in 0.6 0.7 0.8 0.9 1.0 1.1 1.2; do
      echo "=== $1 $2C ${3}V CM=$cm (N=$N)"
      python3 mc_run.py --template output_off/off_SchGtK${1}mmTtVt.spi --count $N --jobs 2 --vmax 20m --nc 250 \
        --vdd $3 --temp $2 --vcm $cm --out results/cm/cm_${1}_${2}_${3}_${cm}.csv | tail -2
    done
  done
fi
python3 - <<'X'
import glob,csv,statistics as s
print(f"{'corner':16s}{'CM':>5s}{'N':>4s}{'mean':>8s}{'sigma':>8s}{'|mu|+3s':>9s}  (mV)")
for f in sorted(glob.glob('results/cm/cm_*.csv'), key=lambda f:(f.split('_')[1:4], float(f.rsplit('_',1)[1][:-4]))):
    p=f[len('results/cm/cm_'):-4].split('_'); x=[float(r['off_mid_mV']) for r in csv.DictReader(open(f)) if r['off_mid_mV'] not in ('','nan')]
    c=f"{p[0]}/{p[1]}C/{p[2]}V"
    if len(x)<3: print(f"{c:16s}{p[3]:>5s}{len(x):4d}   no valid decision flip"); continue
    mu,sd=s.mean(x),s.stdev(x); w=abs(mu)+3*sd
    print(f"{c:16s}{p[3]:>5s}{len(x):4d}{mu:8.2f}{sd:8.2f}{w:9.2f}"+("   <-- FAIL" if w>5 else ""))
X
