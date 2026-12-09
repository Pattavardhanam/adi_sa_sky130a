# Offset bench and analysis scripts (ADI_SA)

`off.spi` ramps Vid = INP-INN from -VMAX to +VMAX over NC clocks and back, samples one
decision per clock, and `off.meas` reports the Vid at which the decision flips
(`off_up`, `off_dn`). Trip point = -(input-referred offset). Ramp step = 2*VMAX/NC
(0.24 mV at the defaults, 0.16 mV with `--vmax 20m --nc 250`); sub-step values are noise.

## Standard flow (cicsim)
    cicsim run --name Sch_typical off Sch Gt Ktt Tt Vt
    cicsim run --name Sch_mc --count 30 off Sch Gt Kttmm Tt Vt     # slow: 8 threads/sim

## Scripts (run from sim/ADI_SA, after the cicsim runs have produced output_off/*.spi)
| script | what it does |
|---|---|
| `mc_run.py` | Faster Monte Carlo / corner runner: reuses a cicsim-generated run file, 1 thread per sim, 2 sims in parallel, same seeds as cicsim (sample i -> SEED=i+1). Options: `--template`, `--netlist`, `--count`, `--vdd`, `--temp`, `--vmax`, `--nc`, `--tclk`. Retries numerically aborted samples with Gear integration. |
| `set_pair.py W L` | Sets W and L of the input pair M1/M2 in the schematic; then `cd ../../work && make xsch LIB=ADI_SA_SKY130A CELL=ADI_SA`. |
| `dvt_sweep.py` | Gate-voltage (threshold-shift) sensitivity S_k of the trip point for every device. |
| `param_sweep.py` | Exact per-device, per-parameter (toxe, vth0, voff, nfactor) offset budget. **Needs the stand-in PDK patch** (`mm_ovr_*` instance parameters, `tools/standin_pdk/`); not available in the stock open_pdks models. |
| `avt_extract.py` | sigma(Vth) per geometry from the mismatch model (DC op, many seeds). |

`dvt_sweep.py` is also the library (raw-file reader, trip extraction) for the other scripts.

## Notes
- Supply/temperature overrides in `mc_run.py` replace the flow's `Vl/Vh` (1.7/1.9 V) and `Th` (125 C)
  so that the spec corners (1.62/1.98 V, -40/27/85 C) can be run.
- Run time on a 2-core machine: ~6 s per sample at `--nc 250`.
- Results of this study: `results/off_mc_cand*.csv`, `results/corners*/`, `results/mm_budget.csv`,
  `results/dvt_sensitivity.csv`, `results/avt_sigma.csv`.
