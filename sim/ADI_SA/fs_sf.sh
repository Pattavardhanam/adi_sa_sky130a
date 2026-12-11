#!/bin/bash
# FS/SF cross corners, 4 points (fs,sf x [hot,1.62 V] [cold,1.98 V]).
# Part 1: offset, 100 MC samples each (~15 min per corner -> ~1 h).
# Part 2: decision-time bench + SR-latch check + timing check on each point (fast, nominal).
# usage: nohup ./fs_sf.sh > fs_sf.out 2>&1 &     (run from sim/ADI_SA; needs tech Vsl/Vsh/Tnh defined: run ./corners.sh summary once if unsure)
cd "$(dirname "$0")" || exit 1
POINTS=(
  "fs Tnh Vsl"
  "sf Tnh Vsl"
  "fs Tl Vsh"
  "sf Tl Vsh"
)
for c in "${POINTS[@]}"; do
  read -r k t v <<< "$c"
  n=Sch_c_${k}_${t}_${v}
  echo "=== offset $n (100 samples) $(date +%H:%M)"
  cicsim run --name "$n" --count 100 off Sch Gt "K${k}mm" "$t" "$v" --no-sha > "results/$n.log" 2>&1
done
for c in "${POINTS[@]}"; do
  read -r k t v <<< "$c"
  d=Sch_dt_${k}_${t}_${v}
  echo "=== functional $d $(date +%H:%M)"
  cicsim run --name "$d" dt Sch Gt "K${k}mm" "$t" "$v" > "results/$d.log" 2>&1
  f=$(ls output_dt/dt_SchGtK${k}mm${t}${v}.spi 2>/dev/null | head -1)
  [ -z "$f" ] && { echo "  no dt netlist found for $d"; continue; }
  echo "--- sr_check $k $t $v";    python3 sr_check.py --template "$f" 2>&1 | tail -4
  echo "--- timing_check $k $t $v"; python3 timing_check.py --template "$f" 2>&1 | grep -E "VDD|=  1.00|=  0.50 ns|edge  =  0.20|energy"
done
./corners.sh summary
echo "all done $(date +%H:%M)"
