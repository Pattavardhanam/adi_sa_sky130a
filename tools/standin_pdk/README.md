# Stand-in SKY130A for the aicex flow (used to run the offset study without the built PDK)

The study in `sim/ADI_SA` was run in a sandbox without the open_pdks build of SKY130A. A stand-in
`$PDK_ROOT/sky130A` was assembled from public repositories; it is NOT needed on a machine that
already has the real PDK (volare/ciel). Use it only to reproduce the sandbox runs.

1. `git clone https://github.com/google/skywater-pdk-libs-sky130_fd_pr` (raw models) and
   `git clone https://github.com/StefanSchippers/xschem_sky130` (symbols).
2. `libs.tech/ngspice` -> symlink to `sky130_fd_pr/models`; `libs.ref/sky130_fd_pr/spice/` = every
   `cells/*/*.spice` linked flat, plus each `cells/<name>` directory linked next to it
   (BJT models include `../npn_*/...`); `libs.tech/xschem/sky130_fd_pr` -> `xschem_sky130/sky130_fd_pr`.
3. `PDK_ROOT=... python3 patch_mismatch.py`: the raw models carry the mismatch only as Spectre-style
   placeholders (`*_slope_spectre = 0.0`). open_pdks turns them into per-instance Gaussian draws;
   the script does the same (`mc_mm_switch*agauss(0,1,1)`) and adds always-zero `mm_ovr_<p>`
   instance parameters used by `param_sweep.py`.
4. `~/.spiceinit`: `set ngbehavior=hsa`, `set ng_nomodcheck`, `option klu`.

Validation: with this setup the 30-sample Monte Carlo of `off.spi` reproduces the committed
`results/off_Sch_mc.csv` sample for sample (24/30 identical, 6/30 one ramp step apart).
