# ISIT baselines (beam-search ISIT paper, missing comparison curves)

Prepared 2026-12-10. Tables: `tables.md`; machine-readable: `summary.json` (incl. reference values read from their source files); per-point JSON with exact per-frame iteration / effort histograms in `bp155/` and `gasced/`.

## Runs

- **isit_bp155** (job 607672, 18 tasks, `sweeps/isit_bp155_array.sbatch`, `sweeps/isit_bp155_manifest.csv`, runner `sweeps/isit_bp155_run.py`, `.venv-qb`): plain BP = the beam's root BP (NMSA 0.75, flooding, syndrome early stop; `bpdet_run.make_cfg`), max 155 iterations (= beam per-path budget T) and max 32 on the same noise; 5G BG2 Zc 11 (plain H 88x154, 22 punctured) 2.0–5.0 dB, CCSDS (128,64) 2.5–5.0 dB, CCSDS (256,128) 2.0–4.0 dB, 0.5 dB steps. All-zero codeword, FE = any of n positions. >= 300 FE per cap, frame cap 1e10. Iterations corrected for two lib quirks (cap+1 for non-converged; stale count when the hard decision is a codeword -> 0).
- **isit_gasced** (job 607673, 12 tasks, `sweeps/isit_gasced_array.sbatch`, `sweeps/isit_gasced_manifest.csv`, runner `sweeps/isit_gasced_run.py`, hungry-benz `.venv` = lib @452b949 that produced [GATED], modules from hungry-benz @7c931f7): BP-32 first, aSCED-48 (48 paths, each NMSA 0.75 flooding max 32 it) behind two gates evaluated paired on the same frames — `bpfail` (ensemble iff BP did not converge) and `gate8` (iff BP not converged within 8 it). Ensembles: `fp` = full parallel + ML (the [GATED] decoder), `mpg16_tc6` = fixed_sequential groups of 16, stop at 6 converged (the [REF] FER-curve schedule). Random codewords, FE = any of 154 positions, >= 300 FE for both gates, 2.0–4.5 dB.
- **isit_gasced155** (job 607708, 12 tasks, `sweeps/isit_gasced155_array.sbatch`, runner `sweeps/isit_gasced155_run.py`): identical to isit_gasced except the per-path iteration cap = 155 (the beam's T) for every aSCED-48 member AND the gate BP (bpfail = BP-155 not converged; gate8 unchanged). Seed 20261212. Output `gasced_it155/`.
- **isit_gasced384** (job 607768, 6 tasks, `sweeps/isit_gasced384_array.sbatch`): aSCED-384 full parallel (= hungry-benz `asced384_b0`, 384 paths, members and gate BP max 32 it), gate8 and bpfail paired, stop at >= 300 gate8 FE, ungated check 1/20000, 2.0-4.5 dB, seed 20261213. Output `gasced384/`; rows `asced384_fp_it32` in table (ii), whose [GATED] columns are then the aSCED-384 cost-only run.
- **isit_gasced35** (job 607769, 2 tasks, `sweeps/isit_gasced35_array.sbatch`): fresh-seed (20261214) repeat of the 3.5 dB aSCED-48 points of isit_gasced (cap 32, both schedules, both gates); table (ii-b) reports old, new, pooled and a Poisson z-test. Output `gasced_rerun35/`.

**Paper reference gate (user decision 2026-12-10): gate8** (ensemble iff BP has not converged within 8 it.), FER and effort from the same run.

Seeds: 20261210 with sequence seeding (rules in the runners); fresh w.r.t. all earlier runs.

## Definitions to state in the paper

- Effort = BP iterations per frame summed over all BP runs. Gated aSCED rows use the lib counting of [GATED] / [REF] (a non-converged run counts 33); BP-155 rows report iterations actually run (raw lib value beside).
- [GATED] (hungry-benz `soft_asced_gated.py`) measured cost only on 5024 gated frames; its BP-fail effort = mean BP it + ensemble effort on frames where BP's output was wrong (genie gate). The new `bpfail` gate is the realizable one (BP not converged); the difference is the rare slow-converged-wrong frames (`bp_conv_wrong_slow`).
- Gated FER includes BP's undetected errors (BP converged to a wrong codeword is accepted); `ungated_fer_est` on the same frames shows what the ungated ensemble would give.

## Flags

- gasced asced384_fp_it32 2.5 bpfail: 17 FE (< 200), stop=running
- gasced asced384_fp_it32 2.5 gate8: 17 FE (< 200), stop=running
- gasced asced384_fp_it32 3.0 bpfail: 1 FE (< 200), stop=running
- gasced asced384_fp_it32 3.0 gate8: 1 FE (< 200), stop=running
- gasced asced384_fp_it32 3.5 bpfail: 6 FE (< 200), stop=running
- gasced asced384_fp_it32 3.5 gate8: 6 FE (< 200), stop=running
- gasced asced384_fp_it32 4.0 bpfail: 2 FE (< 200), stop=running
- gasced asced384_fp_it32 4.0 gate8: 2 FE (< 200), stop=running
- gasced asced384_fp_it32 4.5 bpfail: 3 FE (< 200), stop=running
- gasced asced384_fp_it32 4.5 gate8: 1 FE (< 200), stop=running
