# ISIT figures (beam-search BP decoding): draft 7, 2026-12-18 (ISIT revision data; draft 6 of 2026-12-14 + feedback)

> **[rev 12-18] What changed in draft 7** (all numbers: `docs/isit/revision/REVISION_RESULTS.md`; every changed
> passage below is tagged **[rev 12-18]**):
> - aSCED references now use the **5-it. gate** (BP cap 5, BP *stops* at the gate, fixed iteration counter):
>   `fig5g_asced48g5.dat`, `fig5g_asced384g5.dat`, `fig1a_asced48g5_snr{30,40}.dat`. The 8-it.-gate files
>   (`fig5g_asced48g.dat`, `fig5g_asced384g.dat`, `fig1a_asced48g_snr*.dat`) are still generated (notes say SUPERSEDED)
>   and are no longer plotted. [rev 12-19] aSCED-384 (5-it. gate) is complete at all SNRs (job 617756 at
>   3.0–4.5 dB, 200–270 FE; no squares left in Fig. 2). The 8-it.-gate references were re-run with the fixed counter
>   (job 617765, not plotted): `fig5g_asced48g8f.dat`, `fig5g_asced384g8f.dat`.
> - 5G beam B 256 / B 64 / union at 3.0–4.5 dB and S1 B 32 / 64 / 256 in Fig. 1(a): new T = 155 runs (jobs
>   617202/617203); union effort now with the fixed aSCED counter and incl. S1 scoring.
> - CCSDS: (128,64) 2.0 dB added (beam B 256, NMSA-155); (256,128) B 2048 now T = 155 (T = 1000 curve kept as
>   `figccsds256_beam2048_T1000.dat`, superseded); EC 4.0 dB pooled to 300 FE.
> - Pre-revision snapshot of every .dat / manifest / figure .tex: `data_pre_revision/` (README there).
> - `data/manifest.json` has a new key `caveats` (points with an older gate/counter/budget that are not squared).

Files (this directory):

| file | content |
|---|---|
| `fig_pruning.tex`, `fig_5g.tex`, `fig_ccsds128.tex`, `fig_ccsds256.tex`, `fig_rounds.tex` | includable pgfplots figures (one `tikzpicture` each; `\input` inside a `figure` env.) |
| `fig_ccsds.tex` | **unused since draft 3** (both CCSDS codes in one plot; kept for reference, previews `preview_ccsds*.{pdf,svg,png}` and `preview_ccsds_na_only.*` are stale) |
| `isit_fig_style.tex` | shared family styles + `\isitplot` macro (loaded automatically by each figure) |
| `data/*.dat` | every plotted number; whitespace separated, header row, `#` comment lines with the source file of every row |
| `data/manifest.json` | per .dat: sources, low-FE points, pending points, points from still-running jobs |
| `data/mc_validation.txt` | importance-sampling check of the meta-converse bound (output of `--validate-mc`) |
| `make_isit_figure_data.py` | builds `data/` from RESULTS/*.json + the author's TikZ files in `external_src/` (copied verbatim from the uploads) |
| `preview/preview_{pruning,5g,ccsds128,ccsds256,rounds}.tex` → `.pdf/.svg/.png` | IEEEtran conference wrappers (column width 252 pt = 3.5 in) |
| `build_previews.sh [--data]` | (re)build data and previews |

Rebuild: `docs/isit/figures/build_previews.sh --data` (python: `.venv-qb/bin/python`; TeX: pgfplots 1.18.3,
siunitx, IEEEtran from CTAN in `~/texmf`). Rerun after the pending jobs finish: curves appear automatically.

## How to include in the paper

Preamble needs (as in the TCOM paper): `xcolor`, `tikz`, `pgfplots` + `\pgfplotsset{compat=1.17}`, **`pgfplotstable`**
(Fig. 1b), `siunitx`, `\input{KITColors}`, `\ferfigheight` (4.8 cm). Then

```latex
\newcommand{\isitfigdir}{figures}      % directory holding fig_*.tex, isit_fig_style.tex and data/
\begin{figure}[t]\centering\input{figures/fig_5g}\caption{...}\label{fig:5g}\end{figure}
```

Draft mode (`\isitdrafttrue`, default in `isit_fig_style.tex`) prints a faded "(pending)" legend entry for curves
whose `.dat` does not exist yet; set `\isitdraftfalse` for submission. All figures are ≤ 252 pt wide
(measured in the previews: Fig. 1 248.0, Fig. 2 249.8, CCSDS (128,64) 246.2, CCSDS (256,128) 246.2, rounds 249.4 pt).
`data/` is shared with other figure scripts (e.g. `sweeps/isit_zc6_collect.py` → `figzc6_*.dat`); this script
only deletes/rewrites its own prefixes (`fig1a_`, `fig1b_`, `fig5g_`, `figccsds`, `figrounds`).

Bib keys used: `mandelbaum_subcode_2025`, `stuttgart_ldpc_aed` (both in the TCOM bib); **new keys needed:**
`ye_qbeam` (Ye–Wecker–Delfosse, arXiv:2512.07057) and `channelcodes` (the channel-codes database; your
`CCSDS128_64.tex` uses `channelcodes`, `ccsds_results.tikz` uses `kldatabase` — pick one).

## Style (taken from the TCOM repo `JonathanMandelbaum/aSCED_TCOM`)

- KIT colours from `KITColors.tex` (copied verbatim into `preview/`), `\ferfigheight` = 4.8 cm, pgfplots compat 1.17.
- Axis conventions of `figures/5G_LDPC/5G_LDPC_132_66.tex`: `tikzpicture[scale=0.92]`, `scale only axis`,
  x/y major grids, `yminorticks`, labels `white!15!black`, x label `$E_{\mathrm{b}}/N_0$ ($\si{dB}$)`, y label `FER`,
  legend `\scriptsize`, `draw=white!15!black`, left-aligned cells, line width 1 pt. Axis width reduced from
  0.9 to 0.79–0.83 `\columnwidth` so that the legends/labels fit the column.
- One colour + marker per decoder family, identical in every figure (`isit_fig_style.tex`):
  NMSA/BP `kit-royalblue80` × dash-dotted (TCOM colour/marker); AED `KITgreen` △ dashed (TCOM); aSCED-48/-31 `KITblue` ◇ dashed;
  aSCED-384 `KITpurple!75` pentagon dashed (TCOM marker); Ye et al. `KITbrown` ☆ dotted; OSD-4/ML black solid (TCOM);
  **beam = proposed: solid, filled markers, line width 1.2 pt**: B = 256 `KITred` ●, B = 64 `KITorange` ■,
  B = 2048 `KITcyan` ◆; beam + aSCED-48 union `KITred` ○ densely dotted; NA grey dashed, MC grey dotted.
  Fig. 1a colours = prune score (S1 = beam red, qbeam = Ye brown, #unsat grey, genie black).
- Points with < 200 FE are **circled** (`<curve>_lowfe.dat`); points with < 50 FE are not plotted; flagged points
  (e.g. under re-check, reason in the header of `<curve>_flag.dat`) get a **square**.
- Fig. 1: legends above the axes (right-aligned). Fig. 2: tall FER panel + shorter effort panel (draft-1 layout, no
  (a)/(b)), legends **inside** the FER panel: references upper right, proposed + OSD-4 lower left. CCSDS plots: one
  code per plot, per-family markers, legend inside.

## Common setup of all beam curves (Table I / D1, D6)

5G NR BG2 Z_c = 11 plain H (88 × 154, 22 punctured state VNs, k = 66, n_tx = 132, R = 1/2) or CCSDS (128,64) /
(256,128) plain H; BPSK/AWGN, random codewords, L_c = 4R·Eb/N0; NMSA 0.75 flooding, syndrome early stop; root BP 5 it.
(frames that converge never split); I = 5 it. per chunk; split rule **max_unsat** (VN in most unsatisfied checks,
all VNs incl. punctured eligible, children = ±30 prior); prune **after** the children's BP chunk, keep W; stop
**esD5K5** (accept first frozen codeword with D ≤ 5·L_c, else stop 5 rounds after the first freeze; output min-D
codeword); per-path budget **T = 155** [rev 12-18: every plotted 5G beam point is now a T = 155 run, or a T = 1000 run
with 0 frames past latency 155 (= bit-identical to T = 155): Fig. 1(a) #unsat B 128–2048, qbeam B 128/256/2048,
S1 B 128, genie B 128; the direct paired T = 105 vs T = 155 check of the headline gave identical decisions on 1e6 /
4e7 frames at 3.0 / 4.0 dB]. B = peak number of concurrent BP decoders (= 2·W0 when W0 ≥ W; verified from
`prune_stats.peak_active_paths_max` for every plotted beam row by the script). FE = any of the decoder's n positions
wrong (154 on 5G, incl. punctured). ≥ 300 FE per beam point (unless circled). Effort = BP iterations summed over all
paths, averaged over frames; "+ scored candidates" adds 1 per candidate scored by S1 (D3).

---

## Gated references: 5-iteration gate [rev 12-18] (replaces the 8-it. gate of 2026-12-10)

**[rev 12-18]** All aSCED references (aSCED-48 in Figs. 1a and 2, aSCED-384 in Fig. 2) are **BP-gated with the 5-it.
gate**, the same gate as the beam's root: initial BP runs **at most 5 it. and stops at the gate**; if it has
converged its codeword is output, otherwise the ensemble (members and caps unchanged: full parallel, members ≤ 32 it.,
ML among the converged members) decodes. Effort = BP it. actually performed (≤ 5) + member it. (each ≤ 32), no double
counting, with the **fixed lib counter** (a non-converged run counts its cap, not cap + 1; lib channel-code-lib2
`fix/bpcount-on-452b949` @e756c3e, local). Runner `sweeps/isit_gasced5_run.py`; aSCED-48 job 617182, aSCED-384
pilot 617183 (2.0/2.5 dB final), full aSCED-384 3.0–4.5 dB job 617756 (3.0 dB final: 1.055e-3, 270 FE / 2.56e5 fr,
effort 4818; [rev 12-19] 3.5 / 4.0 / 4.5 dB final: 9.02e-5 / 7.19e-6 / 5.32e-7 at 200 / 200 / 204 FE, effort 2607 / 1117 / 372). BP converged to a wrong word within 5 it. in **0** of the 1.2e8 … 4.8e3 aSCED-48 frames at
every SNR (`bp_conv_wrong` = 0), so all aSCED-48 errors are ensemble errors.
Effort: aSCED-48 1056 / 805 / 522 / 282 / 122 / 42.4 BP it./frame at 2.0–4.5 dB (ensemble on 78.0 / 60.8 / 39.9 /
21.6 / 9.2 / 3.1 % of the frames); aSCED-384 9406 / 7328 / 4818 at 2.0 / 2.5 / 3.0 dB (pilot 2624 / 1122 / 374
at 3.5–4.5 dB, too few FE for its FER). FER: aSCED-48 3.57e-3 / 4.68e-5 at 3.0 / 4.0 dB (8-it.: 3.50e-3 / 4.38e-5).

*Superseded (kept for reference):* the 8-it. gate (decision 2026-12-10): BP-32 runs first; the ensemble decodes only
if BP has not converged within 8 iterations, otherwise BP's codeword is output. FER **and** effort came from the same
run (`gate8` fields of `sweeps/isit_gasced_run.py` output). That runner let BP-32 run to the end and counted BP it.
9–33 on gated frames and cap + 1 for non-converged runs (pessimistic effort). Curves of the BP-fail / BP-32 gate are
not mixed in either.

Rationale: a short gate lets few wrong BP codewords through. Measured in the aSCED-48 runs (job 607673,
`bp_conv_wrong` − `bp_conv_wrong_slow`): BP converges to a wrong codeword **within 8 it.** at 1.5e-6 of the frames at
4.0 dB (12 of 8.1e6) and 2.4e-7 at 4.5 dB, vs **within 32 it.** 1.0e-5 / 1.5e-6 (`undetected_rate`); for the
beam's own 5-it. root gate: BP-5 converged to a wrong word in 0 / 2 / 5 / 18 frames out of 1.0e6 / 7.4e6 / 6.4e7 /
7.302e8 at 3.0 / 3.5 / 4.0 / 4.5 dB, i.e. **7.8e-8 at 4.0 dB** ([BAX] `RESULTS/beam_asced_cross`; ISIT handoff §2 (ii),
HO §4.6). So the 8-it gate is close to the beam's own gate. **Correction of draft 1:** the beam does *not*
D-test a converged root codeword — a frame whose 5-it. root BP converges is output as is and never split (lib
`Beam_Search_Decoder.cpp` ≈ l. 1744; also asserted in `sweeps/isit_trigunion_run.py`: non-split frames run ≤ the root
chunk). The esD5K5 D-test applies only to codewords frozen *after* a split. The beam therefore also inherits BP's
(5-it.) undetected errors; they are just rarer than BP-32's.

The price of the 8-it gate was effort: aSCED-48 162 / 57 / 17 / 5.8 BP it./frame at 3.0–4.5 dB (vs 36 / 12 / 5.2 /
3.6 with the BP-fail gate); aSCED-384 5593 / 3152 at 2.0 / 2.5 dB. **[rev 12-18]** The 5-it. gate sends 1.7–18× more
frames to the ensemble (gate rates 0.784 … 0.0306 vs 0.455 … 0.00174), so the aSCED effort rises (see above) while
the FER barely moves (aSCED-48 at 3.0 / 4.0 dB: 1.02 / 1.07× the 8-it. value).

## Fig. 1 — pruning (`fig_pruning.tex`)

| Legend entry | Approach | Splitting rule | Pruning rule | Stopping criterion | Parameters | Simulation setup | Data source |
|---|---|---|---|---|---|---|---|
| #unsat. checks | beam (old score) | max_unsat | #unsatisfied checks (D tie-break), after chunk | esD5K5 | W 64, W0 64/128/256/512/1024 → B 128…2048 | 5G, 3.0 / 4.0 dB, T 1000 | `RESULTS/beam_fpw/0001–0020_*/result.json` → `data/fig1a_unsat_snr{30,40}.dat` |
| qbeam [Ye] | beam with the score of Ye–Wecker–Delfosse | max_unsat | qbeam score, after chunk | esD5K5 | W 64, W0 64/128/1024 → B 128/256/2048 | 5G, T 1000 | `RESULTS/prune_qbeam/0001–0012_*` → `fig1a_qbeam_*.dat` |
| S1 (proposed) | beam | max_unsat | S1 = bethe_msg + 2·pm_ch, every prune | esD5K5 | B 32: W = W0 = 16; B 64: W = W0 = 32; B 128: W 64, W0 64; B 256: W 64, W0 128 (headline) | 5G; B 128 T 1000 (exact at T 155), B 32/64/256 T 155 [rev 12-18] | **[rev 12-18]** B 32 / 64 / 256: `RESULTS/isit_revision/beam/summary.json` points `B32@3/4`, `B64@3/4`, `B256@3/4` (jobs 617202/617203, T 155); B 128: `RESULTS/prune_scores/0001–0004` (T 1000, 0 frames past latency 155) → `fig1a_S1_*.dat` |
| genie | oracle bound (not a decoder): keeps the correct path at every prune | max_unsat | genie every prune (GA) | esD5K5 | B 128: W 64, W0 64 (T 1000); B 256: W 64, W0 128 (T 155, same-noise ablation; added automatically when present) | 5G | `RESULTS/prune_scores/0029–0032` (B 128) + `RESULTS/isit_ablation/raw/*v11_genie*_snr{3,4}` (B 256, job 609032: `0023_..._snr3`, `0024_..._snr4`) → `fig1a_genie_*.dat` |
| OSD-4 (lines) | OSD order 4 (≈ ML) | – | – | – | – | all-zero cw., ≥ 300 FE | `RESULTS/osd4_5g/snr{3.0,4.0}/result.json` → `fig1a_osd4_*.dat` |
| aSCED-48 (lines) [rev 12-18] | BP ≤ 5 it. (stops at the gate); aSCED-48 iff BP not converged | predesigned subcodes | – | ML among converged | 48 paths, NMSA ≤ 32 it., full parallel | random cw., ≥ 300 FE | `RESULTS/isit_revision/gasced5/asced48_fp/snr{3.0,4.0}.json` (job 617182) → `fig1a_asced48g5_*.dat` (old 8-it. `fig1a_asced48g_*.dat` kept, not plotted) |
| (b) bars | error class of every frame error, 3.0 dB | max_unsat | #unsat / channel LLR / SCL path metric (pm_tot) / qbeam / Bethe (bethe_msg) / S1 / genie (v11_genie, job 609032; faded "(genie)" placeholder if the run is missing), every prune | esD5K5 | **same-noise leave-one-out ablation**: W 64, W0 128 (B 256), T 155, seed 2026121030 shared by all bars | 3.0 dB, ≥ 420 FE per bar | `RESULTS/isit_ablation/raw/{0001 v00, 0005 v04, 0006 v05, 0007 v06, 0008 v07, 0009 v08, 0023 v11_genie}_*_snr3/result.json` (job isit_abl 607703) → `fig1b_decomp.dat`; OSD-4 line `fig1b_osd4.dat` |

Fig. 1b classes per error frame: **pruned at the 1st prune / pruned later** (outcome PRUNED), **not found (stop)**
(SURVIVED_NOT_FOUND; FOUND_NOT_SELECTED = 0), **ML-type** (ML_ERROR: output more likely than the transmitted word).
The ablation rows have no per-frame `oracle_trace.json`, so the first/later split of PRUNED is **approximate**:
PRUNED × `prune_loss_first_stage.error` / `loss_cause_counts.error.prune` (column `exact` = 0). The uncertainty is the
number of pruned frames that ended ML-type (e.g. S1: 213 prune losses, 193 PRUNED → first ∈ [128, 148], plotted 134).
The draft-1 version (W0 64 runs, exact classes from `oracle_trace.json`) is used automatically if the ablation
rows are missing.

**Caption (draft).** Pruning on the 5G (132,66) code. (a) FER versus the peak number of concurrent BP decoders B
for different prune scores at E_b/N_0 = 3.0 dB (filled markers, solid) and 4.0 dB (open, dashed); W = 64 except S1 at
B = 32/64 (W = W_0 = B/2). Horizontal lines: OSD-4 and aSCED-48 (ensemble only if BP has not converged within 5
iterations) [rev 12-18]. The genie keeps the transmitted path at every prune. (b) FER at 3.0 dB (B = 256, the same noise for every
score), split by why the frame failed: the correct path was pruned at the first prune; it was pruned at a later prune;
it survived, but the stop rule ended the search before it was found; or an ML-type error, i.e. the output is more
likely than the transmitted codeword, so even an ML decoder fails. The dashed line is OSD-4 (≈ ML); the ML-type part of
each bar should match it. The genie bar has no pruning losses by construction, so its errors are ML-type plus
stop-rule errors; the gap between S1 and OSD-4 is therefore roughly S1's pruned plus stop-rule parts.

**Takeaway.** Pruning quality, not width, limits the beam: with S1 the same FER needs 4–8× fewer concurrent decoders
than with the #unsat score, and B = 256 matches the old B = 2048 beam; S1 cuts the pruning losses 2–3× relative to
every other score, so that its remaining errors are mostly ML-type or stop-rule errors.

**Key observations** (`data/fig1a_*.dat`, `data/fig1b_decomp.dat`):
- **[rev 12-18]** S1 (T 155 for B 32/64/256): 3.0 dB B 32 / 64 / 128 / 256 = 1.13e-3 / 7.10e-4 / 4.89e-4 / 4.44e-4;
  4.0 dB 2.39e-5 / 1.39e-5 / 1.12e-5 / 1.01e-5 (≥ 321 FE each). Before: B 32 1.14e-3 / 2.25e-5, B 64 7.00e-4 / 1.37e-5,
  B 256 4.44e-4 / 9.43e-6 (T 1000).
- 3.0 dB: S1 B 64 = 7.10e-4 ≈ #unsat B 256 (7.02e-4); S1 B 128 = 4.89e-4 ≈ #unsat B 1024 (4.84e-4) → 4–8× smaller peak.
  4.0 dB: S1 B 128 = 1.12e-5 = #unsat B 512 (1.12e-5).
- S1 B 256 / #unsat B 2048 = 4.44e-4 / 4.25e-4 = 1.04 (3.0 dB), 1.01e-5 / 8.22e-6 = 1.23 (4.0 dB) [rev 12-18; was 1.05 / 1.15].
- At equal B = 128: S1 / #unsat = 0.53 (3.0 dB), 0.63 (4.0 dB); qbeam / #unsat = 0.94 / 1.08 (tie).
- Genie (B 128) = 3.09e-4 / 7.78e-6: 0.73 / 0.95× the #unsat B 2048 beam; OSD-4 2.25e-4 / 2.96e-6.
- (b) same noise, B 256, FER (FE): #unsat 7.74e-4 (435), channel LLR 9.75e-4 (427), SCL PM 1.00e-3 (437), qbeam
  8.22e-4 (449), Bethe 6.03e-4 (427), S1 5.00e-4 (420). Pruned frames (first + later): 308 / 340 / 351 / 328 / 248 / 193;
  ML-type 99 / 66 / 68 / 94 / 143 / 168; stop rule 28 / 21 / 18 / 27 / 36 / 59. With S1, 40% of the FER (2.0e-4) is
  ML-type ≈ OSD-4 (2.25e-4). The plain SCL path metric is the worst score.
- Genie (same noise, B 256): FER 2.99e-4 (444 FE) = ML-type 1.99e-4 (295 FE) + stop rule 1.00e-4 (149 FE), no pruning
  losses. S1 / genie = 1.67; S1 − OSD-4 = 2.7e-4 ≈ S1's pruned (2.30e-4, 193 FE) + stop-rule (0.70e-4, 59 FE) parts.
- Fig. 1a genie at B 256: 2.99e-4 (444 FE, 3.0 dB), 7.91e-6 (311 FE, 4.0 dB) vs B 128 (T 1000): 3.09e-4 / 7.78e-6.

**Caveats.** (a) S1 at B 32/64 uses W = W0, the other S1 points W = 64; [rev 12-18] B 32/64/256 are T = 155 runs, the
other Fig. 1(a) points T = 1000 runs with 0 frames past latency 155 (bit-identical to T = 155).
The S1 weight was fitted on 5G dumps at 3.0–4.0 dB (FER runs use fresh frames). (b) first/later split approximate (see
above). The ablation's S1 row (5.00e-4, 420 FE, T 155) vs the [PS] headline (4.44e-4, 432 FE, T 1000): ratio 1.12,
≈ 1.7σ — noise. [rev 12-18] The aSCED-48 horizontal lines use the 5-it. gate (3.57e-3 / 4.68e-5; 8-it. gate was
3.50e-3 / 4.38e-5).

---

## Fig. 2 — 5G (132,66): (a) FER, (b) effort (`fig_5g.tex`)

Draft-1 layout: tall FER panel (0.77 `\columnwidth` × `\ferfigheight`) over a shorter effort panel (× 0.55
`\ferfigheight`), shared x axis, no (a)/(b) labels; single column (249.8 × 237 pt). Legends inside the FER panel:
references upper right, proposed + OSD-4 lower left.

| Legend entry | Approach | Splitting rule | Pruning rule | Stopping criterion | Parameters | Simulation setup | Data source |
|---|---|---|---|---|---|---|---|
| NMSA-155 | plain BP (= the beam's root BP) | – | – | syndrome | NMSA 0.75 flooding, ≤ 155 it. | all-zero cw., ≥ 300 FE | `RESULTS/isit_baselines/bp155/5g_bg2_z11_snr*.json` `caps.155` (job 607672) → `fig5g_bp155.dat`; effort = `mean_iters` (actually run) |
| AED-11 [mandelbaum_subcode_2025] | automorphism ensemble (author) | – | – | – | 11 paths | author's TCOM data | `external_src/5G_LDPC_132_66.tex` legend `AED-$11$` → `fig5g_aed11.dat` |
| aSCED-48 [rev 12-18] | BP ≤ 5 it. (stops at the gate); aSCED-48 iff BP not converged | predesigned subcodes | – | ML among converged | 48 paths, NMSA ≤ 32 it., full parallel, fixed counter | random cw., 303–358 FE, 2.0–4.5 dB | `RESULTS/isit_revision/gasced5/asced48_fp/snr*.json` (job 617182, lib e756c3e) → `fig5g_asced48g5.dat` (cols ebn0 fer fe effort effort_bp effort_ens p_gate frames). Old 8-it. `fig5g_asced48g.dat` kept, not plotted |
| aSCED-384 [rev 12-18] | as aSCED-48, 384 paths | predesigned | – | ML among converged | 384 paths, full parallel, fixed counter | 2.0/2.5 dB 5-it. pilot (327/308 FE); 3.0–4.5 dB job 617756 (270 / 200 / 200 / 204 FE) | 2.0/2.5 dB `RESULTS/isit_revision/gasced5/asced384_fp_pilot/` (job 617183); 3.0–4.5 dB `gasced5/asced384_fp/snr*__shard*.json` (job 617756, shards pooled per SNR) → `fig5g_asced384g5.dat`. Old `fig5g_asced384g.dat` kept; [rev 12-19] 8-it. gate with the fixed counter `fig5g_asced384g8f.dat` (job 617765, not plotted) |
| Ye et al. [ye_qbeam] | quantum beam search as-is (Alg. 3) | min \|Σ LLR\| | qbeam every prune, after chunk | first codeword (tc1) | W = W0 = 128 (peak 256), hard clamp 1e6, T 155 | 2.0–4.5 dB, ≥ 311 FE | `RESULTS/isit_extension/raw/0001–0006_H_ye_asis_*` (job isit_ext 607704) → `fig5g_ye.dat` |
| Beam, B = 64 [rev 12-18] | beam | max_unsat | S1 every prune | esD5K5 | W = W0 = 32 (fixed peak 64) | all T 155 | 3.0–4.5 dB: `RESULTS/isit_revision/beam/summary.json` `B64@<snr>` (jobs 617202/617203; FER + effort incl. scoring); 2.0/2.5 dB `RESULTS/isit_extension/raw/0008, 0011_H_peak64_*` → `fig5g_beam64.dat`, `fig5g_beam64_effort.dat` |
| **Beam, B = 256** (headline) [rev 12-18] | beam | max_unsat | S1 every prune | esD5K5 | W 64, W0 128 | all T 155 | 3.0–4.5 dB (FER + effort, exact counters): `RESULTS/isit_revision/beam/summary.json` `B256@<snr>` (jobs 617202/617203); 2.0/2.5 dB: `RESULTS/isit_extension/raw/0007, 0010_H_headline_*` → `fig5g_beam256.dat`, `fig5g_beam256_effort.dat` |
| Beam₂₅₆ + aSCED-48* [rev 12-18] | effort-triggered union: aSCED-48 (ungated) also decodes iff the beam spent > 200 BP it.; output = more likely valid word | | | | X = 200 fixed a priori | fresh frames, T 155 | 3.0–4.5 dB: `RESULTS/isit_revision/beam/summary.json` `union@<snr>` `.union` (lib union-bpfix @6fbc291, fixed aSCED counter; cols `effort` = BP only, `effort_incl` = incl. S1 scoring); 2.0/2.5 dB: `RESULTS/isit_extension/trig_union/raw/snr{2,2.5}_s0.npz` (**old aSCED counter, BP only**; CAVEAT) → `fig5g_union.dat` |
| OSD-4 [rev 12-18: own over the whole range] | OSD order 4 (Fossorier–Lin; not called ML) | | | | | all-zero cw., 2.0–4.5 dB, 336 / 307 / 301 / 300 / 300 / 300 FE | `RESULTS/osd4_5g/snr{2.0,…,4.5}/result.json` (job 594005, seeds 1003–1008; verified `RESULTS/osd4_5g/verify_isit.json`) → `fig5g_osd4.dat` (same points as the Fig. 1 OSD-4 lines) |

**Caption (draft).** 5G NR LDPC code (132,66) (BG2, Z_c = 11), NMSA decoding. Top: FER; bottom: average number of BP
iterations per frame (beams: dashed = BP iterations only, solid = including one unit per candidate scored by S1).
aSCED-48/384 decode only if BP has not converged within 5 iterations (BP stops at the gate) [rev 12-18]. *Effort-triggered union with aSCED-48
(journal-extension candidate). OSD-4: own simulation (OSD order 4 [OSD method reference]) over the whole range.
Caption note (optional) [rev 12-19, final]: the beam has a lower FER than aSCED-384 up to 3.5 dB (0.42–0.70×) and
a higher FER above (1.40 / 2.09× at 4.0 / 4.5 dB), at 0.7–10% of its effort at every SNR.

**Takeaway [rev 12-18].** With B = 256 concurrent decoders the beam is within 0.15 / 0.18 / 0.27 dB of OSD-4 at FER
1e-3 / 1e-4 / 1e-5, **0.53 / 0.46 / 0.27 dB better than 5-it.-gated aSCED-48** and 0.46 / 0.50 / 0.45 dB better than
Ye et al.'s quantum beam search, at **0.065–0.23× the average effort of the gated aSCED-48 for Eb/N0 ≥ 3 dB** (0.93 /
0.47× at 2.0 / 2.5 dB). **aSCED-384 (D9) [rev 12-19, final]:** FER ratio beam / aSCED-384 (5-it. gate) 0.46 / 0.42 / 0.42 / 0.70 / 1.40 /
2.09 at 2.0–4.5 dB, at 0.104 / 0.052 / 0.025 / 0.0115 / 0.0071 / 0.0106× its effort; Eb/N0 gain +0.23 / +0.10 / −0.07 dB
at FER 1e-3 / 1e-4 / 1e-5 (crossover near 1e-5). The 5-it. gate makes aSCED-384 stronger at high SNR than the old 8-it.
points (0.63 / 1.20 / 1.39). Old draft-6 wording "within 1.3× at high SNR, at 6–18% of its effort" is NOT supported
(see handoff D9).

**Key observations** (ratios at 2.0 / 2.5 / 3.0 / 3.5 / 4.0 / 4.5 dB, from the .dat files):
**[rev 12-18/19]** (generated table: `docs/isit/revision/REVISION_TABLES.md`):
- B 256 / aSCED-48 (5-it. gate) FER = 0.217 / 0.146 / 0.124 / 0.131 / 0.216 / 0.424; effort (beam incl. scoring /
  aSCED-48) = 0.928 / 0.474 / 0.232 / 0.106 / 0.065 / 0.093. (8-it. gate, superseded: FER 0.195 … 0.371, effort 1.47 … 0.68.)
- B 256 / aSCED-384 FER = 0.462 / 0.420 / 0.421 / 0.695 / 1.404 / 2.090; effort 0.104 / 0.052 / 0.025 / 0.0115 /
  0.0071 / 0.0106. B 64 / aSCED-384 FER = 0.606 / 0.619 / 0.673 / 1.052 / 1.937 / 2.720 at 0.064 / 0.034 / 0.018 /
  0.0091 / 0.0064 / 0.0104 × its effort. aSCED-384 5-it. gate: 3.06e-2 / 6.80e-3 / 1.05e-3 / 9.02e-5 / 7.19e-6 / 5.32e-7;
  8-it. gate: 3.11e-2 / 6.38e-3 / 9.47e-4 / 1.03e-4 / 7.46e-6 / 7.83e-7 (5-it. / 8-it. = 0.98 … 1.11 up to 3.0 dB,
  0.87 / 0.96 / 0.68 at 3.5 / 4.0 / 4.5 dB).
- B 256 / OSD-4 = 1.59 / 1.66 / 1.98 / 2.20 / 3.42 / 3.11; B 256 / NMSA-155 = 0.106 / 0.059 / 0.033 / 0.025 / 0.029 / 0.022.
- Ye et al. (as-is) / B 256 = 2.6 / 3.5 / 5.1 / 6.5 / 6.3 / 7.2 (B 256 is 2.6–7.2× better at the same peak 256).
- Eb/N0 (dB) at FER 1e-3 / 1e-4 / 1e-5 (log-linear interp.): B 256 2.78 / 3.38 / 4.00; B 64 2.90 / 3.49 / 4.07; union
  2.73 / 3.29 / 3.85; aSCED-48 (5-it.) 3.32 / 3.84 / 4.27; aSCED-384 3.01* / 3.50* / 3.97*; Ye 3.24 / 3.88 / 4.45;
  AED-11 3.69 / 4.24 / 4.76; NMSA-155 3.74 / 4.32 / 4.86; OSD-4 2.63 / 3.20 / 3.73.
- Scoring overhead (solid vs dashed, B 256) = 7.9 / 6.0 / 4.4 / 2.8 / 1.1 / 0.15%.
- Union / B 256 (curve vs curve) = 0.96 / 0.87 / 0.77 / 0.67 / 0.53 / 0.56; paired on the union run's own beam
  (identical frames, 3.0–4.5 dB) 0.766 / 0.638 / 0.568 / 0.570 (rescued 104 / 204 / 308 / 247, new errors 0 / 1 / 1 / 0);
  union effort / B 256 = 1.63 / 1.65 / 1.40 / 1.08 (incl. scoring, 3.0–4.5 dB); union / OSD-4 = 1.43 … 1.82. The union
  helps little below 3 dB.

**Caveats.**
- Gated references inherit BP's undetected errors (the beam inherits BP-5's, see the gate section). [rev 12-18] With
  the 5-it. gate: 0 BP-converged-wrong frame errors in every aSCED-48 run; root-convergence table (BP-5 wrong given
  converged, 5.0 dB: 4 / 1.49e9 = 2.7e-9): `tables/ROOT_CONV.md`.
- [rev 12-19] aSCED-384 5-it. gate complete (job 617756 pooled shards; `manifest.json` `_asced384_5it_progress`).
- [rev 12-19] 8-it.-gate refresh with the fixed counter (job 617765; BP stops at 8, members cap 32, iterations counted
  once; not plotted): aSCED-48 effort 634 / 344 / 156 / 54.3 / 16.4 / 5.75, aSCED-384 5455 / 3092 / 1363 / 458 / 117 /
  24.4 at 2.0–4.5 dB (old counter 665 … 5.83 / 5593 … 25.1); FER agrees with the old 8-it. runs at every SNR
  (|z| ≤ 1.93; table in `REVISION_TABLES.md`).
- *(8-it. gate, superseded)* **aSCED-48 3.5 dB:** the original point (5.74e-4, 354 FE) was rerun (job isit_gasced35 → `gasced_rerun35`,
  4.81e-4, 323 FE). Consistency check |z| ≤ 3 passed (z = 2.30) → pooled 5.26e-4 (677 FE). Still 1.13× the pooled
  [REF] ungated 4.67e-4 (gate costs) — fine. The script pools any further consistent rerun automatically and marks
  (square) a point under re-check or with an inconsistent rerun.
- aSCED-384 (8-it gate) is complete (≥ 300 FE, 2.0–4.5 dB). The hungry-benz BP-32-gated run (draft 1) is no longer used.
- [rev 12-18] All beam points at T = 155 (3.0–4.5 dB new runs; 2.0/2.5 dB isit_extension).
- [rev 12-18] Effort counting: aSCED (5-it. gate) with the fixed counter; NMSA-155 and beams count iterations actually
  run. **Union at 2.0/2.5 dB still uses the old aSCED counter (cap + 1) and has no scoring units** (`caveats`).
- [rev 12-18] OSD-4 is now our own simulation at all six SNRs (job 594005; FER = errors / trials, the ML lower bound is
  not plotted). The literature OSD-4 points (≤ 3.0 dB) are no longer used; ours were 0.90 / 1.06 / 0.89× them at
  2.0 / 2.5 / 3.0 dB. Verification (`sweeps/osd/verify_osd4_5g_isit.py` → `RESULTS/osd4_5g/verify_isit.json`): same
  BG2 code as the beam (Z_c 11, 22 punctured VNs, 132 tx bits, k 66, sigma from R = 1/2), the projection on the
  transmitted bits is injective (rank 66) so a transmitted-bit error is a full-word error, genie mode = plain OSD-4
  frame by frame (validation job 593996 at 2/3/4 dB, fresh recheck `RESULTS/osd4_5g/validation/recheck_isit_2026-12-18.log`).
- External curves (AED-11) count all codeword positions (author); FE counts unknown.
- Union: aSCED-48 ungated on triggered frames; [rev 12-18] effort at 3.0–4.5 dB incl. the S1 scoring (`effort_incl`).

---

## Fig. 3 — CCSDS codes, one plot per code (`fig_ccsds128.tex`, `fig_ccsds256.tex`)

Two separate includable figures (each 0.77 `\columnwidth` × `\ferfigheight`), per-family markers, legend inside,
**normal approximation only** (no meta-converse; user decision). The meta-converse data
(`data/figccsds*_mc.dat`, validated in `data/mc_validation.txt`) are still generated but not plotted. The combined plot
`fig_ccsds.tex` is unused.

Common to the beam rows: S1 every prune (5G weights, not refitted), W 64, max_unsat, esD5K5, I 5, ≥ 300 FE.

**(128,64)** — `fig_ccsds128.tex`, x 2.0–5.0 dB, legend lower left.

| Legend entry | Approach | Splitting rule | Pruning rule | Stopping criterion | Parameters | Simulation setup | Data source |
|---|---|---|---|---|---|---|---|
| NMSA-155 | plain BP | – | – | syndrome | NMSA 0.75, ≤ 155 it. | all-zero cw., ≥ 300 FE, 2.0–5.0 dB | `RESULTS/isit_baselines/bp155/ccsds_128_snr*.json` `caps.155` (job 607672) + [rev 12-18] 2.0 dB `RESULTS/isit_revision/ccsds/nmsa155/` (1570 FE / 5000 fr) → `figccsds128_bp155.dat` |
| AED-16 [stuttgart_ldpc_aed] | automorphism ensemble (arXiv:2202.00287) | – | – | – | 16 paths | external | `external_src/ccsds_results.tikz` legend `$N=128$, AED-16` → `figccsds128_aed.dat` |
| Beam, B = 256 | beam (headline) | max_unsat | S1 | esD5K5 | W0 128, **T 155** | 2.0–5.0 dB | `RESULTS/budget_cap/0014–0018` (job 601610) + `RESULTS/isit_extension/raw/0014` (2.5 dB) + [rev 12-18] 2.0 dB `RESULTS/isit_revision/ccsds/beam/` (325 FE / 4606 fr, seed 2026121720) → `figccsds128_beam256.dat` |
| ML [channelcodes]/OSD-4 | ML (channel-codes database) ≤ 3.5 dB, our OSD-4 above | | | | | database 50 FE/point; OSD-4 ≥ 300 FE | `external_src/ccsds_results.tikz` `$N=128$, ML` (= `CCSDS128_64.tex`, asserted) + `RESULTS/ccsds_S1/summary.json` `osd['CCSDS128\|OSD-4\|4.0/4.5']` → `figccsds128_ml.dat` |
| Beam, B = 256, retuned [rev 12-22] | beam, per-code parameters | max_unsat | S1 (α 1) | esD5K5 | scale 0.675, β 5, **T 130**, W0 128 | TEST frames, 2.5–4.5 dB, 349–635 FE (4.5 dB 2 shards, 398 FE) | `RESULTS/isit_transfer/curves/raw/CCSDS_128_64/snr*/B256_a1_s0.675_b5_T130__shard*.json` (jobs 617121/617122) → `figccsds128_ded256.dat` (effort BP only) |
| NA | normal approximation, BI-AWGN, n 128, k 64 | | | | | computed | `normal_approx()` → `figccsds128_na.dat` |

**(256,128)** — `fig_ccsds256.tex`, x 2.0–4.0 dB, y 1e-8–1; two legend boxes so that no curve is covered: references
(NMSA-155, AED-32, aSCED-31, EC (S1)) upper right, beams + OSD-4 + NA lower left (below the NA curve).

| Legend entry | Approach | Splitting rule | Pruning rule | Stopping criterion | Parameters | Simulation setup | Data source |
|---|---|---|---|---|---|---|---|
| NMSA-155 | plain BP | – | – | syndrome | NMSA 0.75, ≤ 155 it. | all-zero cw., ≥ 300 FE, 2.0–4.0 dB | `RESULTS/isit_baselines/bp155/ccsds_256_snr*.json` `caps.155` → `figccsds256_bp155.dat` |
| AED-32 [stuttgart_ldpc_aed] | automorphism ensemble (arXiv:2202.00287) | – | – | – | 32 paths | external | `external_src/ccsds_results.tikz` legend `$N=256$, AED-32` → `figccsds256_aed.dat` |
| aSCED-31 | affine subcode ensemble (author) | predesigned | – | ML | 31 paths, ungated | author's data | `external_src/CCSDS256_128.tex` legend `aSCED-$31$` → `figccsds256_asced31.dat` |
| Beam, B = 256 | beam (headline) | max_unsat | S1 | esD5K5 | W0 128, **T 155** | 2.0–4.0 dB | `RESULTS/budget_cap/0023–0026` + `RESULTS/isit_extension/raw/0013` (2.0 dB) → `figccsds256_beam256.dat` |
| Beam, B = 2048 [rev 12-18] | beam | max_unsat | S1 | esD5K5 | W0 1024, **T 155** (curve 2.5–4.0 dB; 2.0 dB dropped) | 2.5–4.0 dB, 300–444 FE | `RESULTS/isit_revision/ccsds/b2048_t155/` (job 617177) → `figccsds256_beam2048.dat` (cols incl. effort, effort_incl). The T = 1000 curve (`RESULTS/ccsds_S1_followup/0005–0008`) is kept as `figccsds256_beam2048_T1000.dat` (superseded, not plotted) |
| EC (S1) [rev 12-18] | Ziv's explore-then-complete with our split rule and S1-pruned exploration | max_unsat | S1 on the exploration tree (R10, W 128) | completion of each leaf by BP-guided decimation; output min-D codeword | R10, W 128, MSA, gate 8 (EC's own gate, CAVEAT) | random codewords, 2.0–4.0 dB, ≥ 300 FE (4.0 dB pooled: job 609669_5 + top-up 617178, 300 FE / 1.616e9 fr, 623 core-h) | `RESULTS/isit_revision/ccsds/summary.json` series `ccsds256_ec` → `figccsds256_ec.dat` (cols effort, effort_incl) |
| OSD-4 | OSD order 4 (**not ML** on this code) | | | | | all-zero cw., genie mode, ≥ 300 FE at 2.0–3.5 dB (3.5 dB: job 609116_2); OSD-3 rows deliberately not used; 4.0 dB skipped (author) | `RESULTS/isit_osd256/summary.json` `rows[order 4]` (job isit_osd256; collected by `sweeps/isit_osd256_collect.py`; parts in `RESULTS/isit_osd256/raw/ccsds256_osd4/` and `RESULTS/ccsds_S1/osd/ccsds256_osd4/`) → `figccsds256_osd4.dat` |
| Beam, B = 256, retuned [rev 12-22] | beam, per-code parameters | max_unsat | S1 (α 1) | esD5K5 | scale 0.65, β 7.5, **T 125**, W0 128 | TEST frames, 2.0–3.5 dB, 328–1419 FE | `RESULTS/isit_transfer/curves/raw/CCSDS_256_128/snr*/B256_a1_s0.65_b7.5_T125__shard*.json` (jobs 617121/617122) → `figccsds256_ded256.dat` (effort BP only) |
| NA | normal approximation, n 256, k 128 | | | | | computed | `normal_approx()` → `figccsds256_na.dat` |

## Fig. 3' — CCSDS, own vs 5G parameters [rev 12-22] (`fig_ccsds128_ded.tex`, `fig_ccsds256_ded.tex`)

**Author 12-22: not used as a separate figure.** The own-parameter B = 256 curve is added to Fig. 3a/3b as
"Beam, $B=256$, retuned" (style `isit beam256 own`, data `figccsds{128,256}_ded256.dat`; (128,64) 2.5–4.5 dB,
(256,128) 2.0–3.5 dB). The stand-alone files below stay for reference / the journal.

Same size and style as Fig. 3a/3b. All beam curves on the same TEST frames (paired per SNR), runner
`sweeps/isit_transfer_curve_run.py`, jobs 617121/617122, written by `make_isit_figure_data.py` `fig3_dedicated()`
(shards pooled). Parameters: `docs/isit/transfer_study/selection.json` (validation stream). Effort columns = BP
iterations per frame EXCLUDING S1 scoring (not logged by this runner; not plotted).

| Legend entry | Parameters | Range | Data source |
|---|---|---|---|
| Beam, B = 256, 5G param. | α 2, scale 0.75, β 5, T 155, W0 128 / W 64 | (128,64) 2.5–4.0 dB; (256,128) 2.0–3.5 dB | `RESULTS/isit_transfer/curves/raw/<code>/snr*/B256_a2_s0.75_b5_T155__shard*.json` → `figccsds{128,256}_xfer256test.dat` |
| Beam, B = 256 / 128 / 64, own param. | (128,64): α 1, scale 0.675, β 5, T 130; (256,128): α 1, scale 0.65, β 7.5, T 125; W0/W = 128/64, 64/64, 32/32 | (128,64) 2.5–4.5 dB; (256,128) 2.0–3.5 dB | `.../B{256,128,64}_<setting>__shard*.json` → `figccsds{128,256}_ded{256,128,64}.dat` |
| ML/OSD-4, OSD-4, NA | as Fig. 3a/3b | | `figccsds128_ml`, `figccsds256_osd4`, `figccsds{128,256}_na` |

**Takeaway.** Reusing the 5G parameters works well; retuning per code still gains 0.04–0.05 dB on (128,64) and
0.05–0.07 dB on (256,128) at B = 256 (FER 0.59–0.85×) at 0.82–0.95× the BP effort; with own parameters B = 128 already
beats the 5G-parameter B = 256. No paired 5G point at (128,64) 4.5 dB; there the own B 256 (1.54e-6) equals the Fig. 3a
5G curve (1.50e-6, other frames). FE per point 262–1792.

**Bounds (method).** BPSK, σ² = 1/(2R·Eb/N0), information density i(y) = 1 − log2(1 + e^{−2y/σ²}); moments by
trapezoidal integration on a 4·10⁵-point grid over ±16σ (C = 0.49999 bit at the Shannon limit 0.187 dB, check).
NA: ε = Q((nC − k + ½ log₂ n)/√(nV)) (Polyanskiy–Poor–Verdú 2010).

**Caption (128,64), draft.** CCSDS (128,64) LDPC code. Beam with S1 prune score (weights from the 5G code), W = 64,
W_0 = 128 (B = 256), per-path budget 155 BP iterations. AED-16 from [stuttgart_ldpc_aed]; ML from [channelcodes] up
to 3.5 dB, OSD-4 above; NA: normal approximation.

**Caption (256,128), draft.** CCSDS (256,128) LDPC code. Beam as for the (128,64) code with W_0 = 128 (B = 256) and W_0 = 1024
(B = 2048). EC (S1): explore-then-complete [Ziv] with the beam's split rule and S1-pruned exploration (W = 128).
AED-32 from [stuttgart_ldpc_aed]; aSCED-31 [author]; OSD-4 (own simulation, not ML on this code);
NA: normal approximation.

**Takeaway.** Without retuning, the beam lowers the FER 4.4–350× relative to NMSA-155 on (128,64) [rev 12-18: incl. 2.0 dB] and 3–50× on (256,128),
and beats aSCED-31 2–28× on (256,128); on (128,64) it stays 14–55× above ML (0.71 dB at FER 1e-4), so on CCSDS the
beam is limited by pruning (87–100% of its errors are PRUNED, handoff §6.3), not by the stop rule.

**Key observations — (128,64)** (`figccsds128_*.dat`, 2.5 / 3.0 / 3.5 / 4.0 / 4.5 / 5.0 dB; [rev 12-18] 2.0 dB: beam
7.06e-2 (325 FE) / NMSA-155 0.314 = 0.225, effort 2465 (2811) vs NMSA-155 56.6):
- beam / NMSA-155 = 0.11 / 0.059 / 0.031 / 0.015 / 0.0075 / 0.0029; / AED-16 = 0.135 / 0.076 / 0.039 / 0.020 / 0.010 / 0.004;
  / ML-OSD-4 = 14 / 24.5 / 39 / 50 / 55 (2.5–4.5 dB).
- Eb/N0 at FER 1e-4: beam 3.76, ML 3.05, NA 2.92, AED-16 4.59, NMSA-155 4.63 dB; at 1e-5: beam 4.18, ML 3.50, NA 3.28 dB.
  [rev 12-18] Gains of the beam at FER 1e-3 / 1e-4: vs NMSA-155 +0.87 / +0.87 dB, vs AED-16 +0.80 / +0.82 dB; vs ML
  −0.74 / −0.71 / −0.68 dB (1e-3 / 1e-4 / 1e-5).
- Effort (text, T 155, BP it./frame, incl. scoring in brackets): 934 (1048) / 275 (304) / 60 (66) / 10.2 (10.7) / 2.6 / 1.6
  vs NMSA-155 30 / 13.6 / 5.6 / 2.8 / 2.0 / 1.6.

**Key observations — (256,128)** (`figccsds256_*.dat`, 2.0 / 2.5 / 3.0 / 3.5 / 4.0 dB):
- beam B 256 / aSCED-31 = 0.51 / 0.33 / 0.22 / 0.10 / 0.036; B 2048 (T 155) / aSCED-31 = – / 0.24 / 0.14 / 0.049 / 0.015
  [rev 12-18];
  B 256 / AED-32 = 0.44 / 0.26 / 0.13 / 0.066 / 0.020; / NMSA-155 = 0.34 / 0.18 / 0.095 / 0.049 / 0.019.
- Eb/N0 at FER 1e-4: B 256 3.40, B 2048 3.30, aSCED-31 3.76, AED-32 3.85, NMSA-155 3.87, EC 3.24, NA 2.26 dB (1.14 dB
  gap); at 1e-5: B 256 3.70, B 2048 3.61, EC 3.55, NA 2.55 dB. [rev 12-18] B 2048 at T 155 vs T 1000: +0.01 / 0.00 / 0.00
  dB at 1e-3 / 1e-4 / 1e-5 (FER ratio 0.94–1.08). Gains at 1e-3 / 1e-4: B 256 vs aSCED-31 +0.33 / +0.36, vs AED-32
  +0.42 / +0.45, vs NMSA-155 +0.47 / +0.47; B 2048 vs aSCED-31 +0.41 / +0.46; EC − B 256 = 0.16 / 0.16 / 0.15 dB,
  EC − B 2048 = 0.08 / 0.06 / 0.05 dB (1e-3 / 1e-4 / 1e-5).
- OSD-4 = 1.92e-2 / 3.88e-3 / 5.25e-4 / 4.68e-5 at 2.0 / 2.5 / 3.0 / 3.5 dB; beam B 256 / OSD-4 = 4.9 / 3.9 / 2.45 / 1.14 (ratio column of
  `RESULTS/isit_osd256/README.md`).
- Effort (T 155): B 256 2982 (3404) / 838 (930) / 162 (174) / 22.7 (23.5) / 4.2 vs NMSA-155 52 / 20.5 / 7.3 / 3.8 / 2.8.
  [rev 12-18] B 2048 (T 155) effort 1903 (2040) / 326 (342) / 35.7 (36.7) / 4.69 (4.71) at 2.5–4.0 dB = 2.3 / 2.0 / 1.6 /
  1.1× B 256 — now quotable. Gated aSCED-31 efforts: handoff §6.3 (**8-it. gate, old counter**; not rerun).
- EC (S1) = 5.79e-2 / 7.70e-3 / 5.17e-4 / 1.63e-5 / **1.86e-7 [rev 12-18: 4.0 dB pooled 300 FE; was 1.81e-7 at 200 FE]**;
  / beam B 256 = 0.61 / 0.50 / 0.40 / 0.31 / 0.22 at 5.9 / 7.1 / 9.6 / 11.2 / 6.0× effort (17577 / 5940 / 1557 / 255 /
  24.9 BP it./frame; incl. scoring 17879 / 6082 / 1600 / 262 / 25.6); / B 2048 (T 155) = 0.70 / 0.64 / 0.64 / 0.54
  (2.5–4.0 dB) at 3.1 / 4.8 / 7.1 / 5.3× effort; / OSD-4 = 3.02 / 1.98 / 0.98 / 0.35 (2.0–3.5 dB);
  / unpruned EC R8 0.77–0.83 at 1.3–1.9× effort (`RESULTS/isit_ec256/README.md`). B 2048 curve starts at 2.5 dB (2.0 dB dropped, handoff §9).

**Caveats.** NMSA-155 uses the all-zero codeword (symmetric decoder), the beam random codewords. AED / aSCED-31 / ML
are external (all codeword positions counted; FE counts unknown except the database ML: 50 FE per point). ML database
vs our OSD-4 at the overlap: 0.93 (3.0 dB), 0.91 (3.5 dB) → consistent join. No ML reference for (256,128): OSD-4 is **not ML** here (ML-certain errors only 7 / 1 / 0 of 364 / 315 / 307 FE)
— do not claim a gap to ML; the beam is 4.9 / 3.9 / 2.45 / 1.14× OSD-4 at 2.0 / 2.5 / 3.0 / 3.5 dB. OSD-4 at 4.0 dB is skipped (author decision); OSD-3 (available up to 4.0 dB) is beaten by the beam from 2.5 dB on and is deliberately not plotted. aSCED-31 is ungated (author's curve), the beam includes BP-5 as its root gate. NA is an
approximation for the best (n,k) code with BPSK, not code-specific. The handoff §6.3 numbers use the T = 1000 rows;
the figures use the T = 155 rows (FER ratios 0.94–1.06). [rev 12-18] EC (S1) runs with its own gate 8 and has no
budget T (listed in `manifest.json` `caveats`); the ML database curve has 50 FE per point (external).

---

## Fig. 4 — split rounds of the headline beam (`fig_rounds.tex`)

Single column (249.4 × 155 pt). x = t = number of split rounds performed (t = 0: stopped after the root BP; latency
5·(1 + R) BP it.), log y = fraction of frames: bars P(R = t), solid line P(R ≥ t) (fraction of frames reaching round
t), dashed line P(R ≥ t | frame error). Shaded region t ≥ 9, starting at the dashed vertical line between rounds 8 and 9 (just after the t = 8 bar); legend
in one row above the axis (no bar is covered); the annotation above the legend
axis gives the concurrent decoders per round. The mean decoders per round D_t is not plotted (kept in the data:
column `d_mean`).

| Curve | Decoder | Setup | Data source |
|---|---|---|---|
| P(R = t), P(R ≥ t), P(R ≥ t \| error) | headline beam: S1 every prune, W 64, W0 128 (peak 256), max_unsat, esD5K5, I 5, T 155 | 5G (132,66), Eb/N0 = 2.80 dB (FER ≈ 1e-3: log-interpolated 2.78 dB between 2.5 and 3.0 dB), 1e6 frames, 1015 FE (FER 1.015e-3), seed 2026121429 | `RESULTS/isit_rounds/rounds_perframe.dat` (← `raw/perframe_snr2.8.json`, job 609099) + `summary.json` `perframe.decoders_per_round` → `data/figrounds.dat` |

Concurrent decoders (verified from the lib by the coordinator, measured D_t in `RESULTS/isit_rounds/README.md`):
round t ≤ 8 runs ≤ 2^t decoders (fewer once paths converge and leave the beam; mean D_t = 1 / 2 / 3.0 / 5.4 / 10.4 /
20.6 / 40.9 / 107 / 237 for t = 0…8); the first prune happens at t = 8 (peak 256, cut to W = 64); every later round
runs 128 decoders (D_t = 128.0 for all t ≥ 9).

**Caption (draft).** Number of split rounds R of the beam decoder (S1, W = 64, W_0 = 128, budget 155 iterations) on
the 5G (132,66) code at E_b/N_0 = 2.8 dB (FER ≈ 10^-3, 10^6 frames). Bars: fraction of frames that stop after exactly
t rounds; lines: fraction of all frames (solid) and of the erroneous frames (dashed) that reach round t. Up to round 8
at most 2^t decoders run (fewer once paths converge); round 8 is the first prune (peak 256 decoders, cut to W = 64),
after which 128 decoders run per round (shaded, t ≥ 9). The plateau of P(R ≥ t) for t = 2…6 and the drop at t = 6 are the
stop rule (K = 5 extra rounds after the first frozen codeword, found at t = 1 in most split frames). Only 0.27% of
the frames reach the peak of 256 concurrent decoders.

**Takeaway.** The beam is BP plus a short search on most frames: 52% stop after the root BP, 30% after one round, and
only 3.6% reach the first prune (t ≥ 8) — the peak of 256 decoders is a rare event (0.27%), while error frames
concentrate in the long tail.

**Key observations** (`data/figrounds.dat`, `RESULTS/isit_rounds/summary.json`):
- P(R = 0) = 0.519, P(R = 1) = 0.297 (48.1% split frames); P(R ≥ 2) = 0.184 ≈ P(R ≥ 6) = 0.165 (plateau), P(R = 6) =
  0.094 (K = 5 stop after the first freeze at t = 1); P(R ≥ 8) = 0.036, P(R ≥ 9) = 0.022, P(R ≥ 16) = 3.7e-4; max R = 25
  (latency 130 < T 155).
- Frames with peak 256: 2705 / 1e6 = 0.27% (`frames_peak_256`); P(R ≥ 8) is larger (3.6%) because paths converge
  and leave the beam before round 8 (mean D_8 = 237).
- Error frames: all split (P(R ≥ 1 | error) = 1), 84% reach t = 8, 47% t = 13, 20% t = 16; mean effort 4979 BP it. on
  error frames vs 185 on successful ones (mean over all frames 190).

**Caveats.** One SNR only (2.80 dB, chosen for FER ≈ 1e-3; T = 155). The [ROW] run of the official runner at the same
SNR (455k frames, FER 9.55e-4) has the same distribution within noise (README). P(R = t) = 0 at t = 24 (not drawn).

---

## TODO / missing data (state of 2026-12-18 [rev 12-18]; rerun `build_previews.sh --data`)

| Figure / curve | Missing | Source when done |
|---|---|---|
| Fig. 2 union 2.0/2.5 dB | fixed aSCED counter + scoring units (old run kept, CAVEAT) | not requested |
| CCSDS (256,128) Beam B 2048 | 2.0 dB (dropped) | – |
| Fig. 1b | exact first/later split (needs per-frame oracle traces of the ablation rows) | optional; approximate split documented |
| bib | key `ye_qbeam`; ML key handled by the author | author |
| 5G x-axis | ends at 4.5 dB (no beam data at 5.0; NMSA-155 5.0 dB exists in the .dat) | change `xmax` in `fig_5g.tex` if wanted |
