#!/bin/bash
# Re-run the four borderline offset corners with 100 Monte Carlo samples each (~15 min per corner).
# usage: ./rerun100.sh        (run from sim/ADI_SA; writes results/off_Sch_c_<proc>_<T>_<V>.csv, then prints the table)
cd "$(dirname "$0")" || exit 1
CORNERS=(
  "tt Tnh Vsl"
  "ff Tnh Vsh"
  "ff Tt Vsl"
  "ss Tnh Vsl"
)
for c in "${CORNERS[@]}"; do
  read -r k t v <<< "$c"
  n=Sch_c_${k}_${t}_${v}
  echo "=== $n  (100 samples)  $(date +%H:%M)"
  cicsim run --name "$n" --count 100 off Sch Gt "K${k}mm" "$t" "$v" --no-sha > "results/$n.log" 2>&1
  echo "done $n  $(date +%H:%M)"
done
./corners.sh summary
