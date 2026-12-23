# Review 1, Task 1: frame-error definition (all n_v VN positions vs transmitted positions only)

Date 2026-12-23. Read-only on existing results plus small local replays (login node, ≤ 8 threads/procs). Nothing
committed. Helper scripts: `docs/isit/review1/scripts/task1_{rank,classify,nmsa_replay,ye_replay,asced_replay}.py`.

## Verdict (short)

**No performance claim in the paper needs correcting.**
1. For every code in the paper, H_I has full column rank |I|. For any *valid* decoder output, "wrong somewhere in
   [n_v]" and "wrong somewhere in I^c" are therefore the same event (§2). ML and OSD decisions on the punctured code
   C(n,k) and on C_v are in bijection, so they are unaffected too.
2. The two definitions can differ only on *invalid* outputs (syndrome ≠ 0) whose errors all sit on I. For the
   headline BSD this never happens. Among all stored frame errors there are 0 such frames: 8,040 FE of the B = 256
   headline configuration at 2.0–4.5 dB, and 15,286 FE across all stored beam runs (some share paired frames). Every
   B = 256 (T = 155) error is a *valid* wrong codeword. So **FER_all − FER_tx = 0 exactly** at 3.0 and 4.0 dB.
3. All our runners (BSD, union, NMSA-155, aSCED-48/-384, Ye et al., Z_c = 6 beam, TCOM scripts) use the
   all-positions definition. OSD-4 (5G) decides on the punctured code (transmitted positions). Because OSD always
   outputs a codeword and H_I has full rank, that is the same event. The CCSDS references have I = ∅.
4. Among the references, state-only errors appear only for NMSA-155: 1 frame at 2.0 dB (of 26,977 FE) and 1 at
   3.0 dB (of 12,409 FE), both invalid outputs, and 0 at 4.0 dB (of 7,546 FE). That is a relative FER change of
   ≤ 8e-5, invisible on any plot. aSCED-48 (5-it. gate) has 0 at 3.0 and 4.0 dB (778 + 121 FE, 860 of them invalid
   outputs), and Ye et al. has 0 (957 + 245 FE).
5. Wording fix (optional, not a claim correction): handoff §3 says "FER: error if any of the decoder's n positions
   (incl. punctured) is wrong (upper-bounds info-bit FER)". This is correct. One addition is worth making: in 5G the
   punctured VNs 0..2Z_c−1 are *systematic information bits* (the first k VNs are an information set, verified in
   §1). A transmitted-only count would therefore *not* upper-bound the info-bit FER for invalid outputs, while the
   all-positions count does.

## 1. Codes and GF(2) rank of H_I

Construction (same functions as the runners):
- **5G (132,66):** `sweeps/noir_task_runner.py:132` `build_code("H")` →
  `Codes/build_ir_vn_extended_pcm.build_ir_vn_code(num_ad_blocks=2, block_offset=0)`. That is
  `Codes/TCOM_aSCED/5G_zc=11/max_rank_5G_zc=11.npz["h"]` with columns 6Z_c..10Z_c−1 deleted, sliced to [:88, :154],
  with punctured `state_vn_indices` = 0..21.
- **H_ext:** the same plus 22 IR rows and 22 degree-1 IR VNs (154..175, punctured; `combined_puncturing`).
- **Z_c = 6 codes:** `sweeps/isit_zc6_task_runner.py:44` `build_zc6_code`
  (`Codes/TCOM_aSCED/5G_zc=6/max_rank_5G_zc=6.npz`, punctured 0..11).

The aSCED runner's H (hungry-benz `soft_asced_delta_gt1.py:67-80`) is checked bit-identical to the beam's H (printed
by the script). The OSD export's H is also identical (`RESULTS/osd4_5g/verify_isit.json`).

Output of `.venv-isit/bin/python docs/isit/review1/scripts/task1_rank.py`:

| code | H | rank H | k | n (tx) | \|I\| | I | rank H_I | dim ker H_I | dim punctured code | H_I full col. rank | first k VNs = info set | I ⊂ first k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5G BG2 Z_c 11 (132,66), H | 88×154 | 88 | 66 | 132 | 22 | 0..21 | **22** | 0 | 66 | yes | yes | yes |
| 5G (132,66), H_ext | 110×176 | 110 | 66 | 132 | 44 | 0..21 ∪ 154..175 | **44** | 0 | 66 | yes | yes | no (IR VNs are parity) |
| 5G BG2 Z_c 6 (78,60) | 30×90 | 30 | 60 | 78 | 12 | 0..11 | **12** | 0 | 60 | yes | yes | yes |
| 5G BG2 Z_c 6 (180,60) | 132×192 | 132 | 60 | 180 | 12 | 0..11 | **12** | 0 | 60 | yes | yes | yes |
| 5G BG2 Z_c 6 (276,60) | 228×288 | 228 | 60 | 276 | 12 | 0..11 | **12** | 0 | 60 | yes | yes | yes |
| CCSDS (128,64) | 64×128 | 64 | 64 | 128 | 0 | – | – | 0 | 64 | trivially | yes | – |
| CCSDS (256,128) | 128×256 | 128 | 128 | 256 | 0 | – | – | 0 | 128 | trivially | yes | – |

The script asserts k − dim(punctured code) = dim ker H_I. No code fails the condition, so there is no ambiguity to
quantify. "First k VNs = info set" means rank H[:, k:] = m, i.e. the code is systematic on VNs 0..k−1.

## 2. Math

Notation: H = [H_I | H_{I^c}] after column reordering, C_v = {x : H xᵀ = 0}, and C = C_v punctured on I.

**Lemma.** The following are equivalent:
- (a) rank H_I = |I|;
- (b) no nonzero codeword of C_v is supported inside I;
- (c) the projection π: C_v → C, x ↦ x_{I^c}, is injective (so dim C = dim C_v = k);
- (d) for every x ∈ C_v, the transmitted part x_{I^c} uniquely determines x_I.

*Proof.* A word z with supp z ⊆ I lies in C_v iff H_I z_Iᵀ = 0, so ker π ≅ ker H_I, and dim ker H_I = |I| − rank H_I.
This gives (a)⇔(b)⇔(c). (c)⇔(d) is the definition of injectivity on a linear code. When (a) holds, x_I is the unique
solution of H_I x_Iᵀ = H_{I^c} x_{I^c}ᵀ. If (a) fails, the ambiguity is the coset x + ker π, of dimension
|I| − rank H_I. ∎

**Corollary (the two FE definitions coincide on valid outputs).** Let x ∈ C_v be sent and x̂ ∈ C_v be decoded, and
suppose x̂_{I^c} = x_{I^c}.
1. Then e = x̂ + x ∈ C_v with supp e ⊆ I.
2. So H_I e_Iᵀ = 0.
3. By (a), e_I = 0, so x̂ = x.

Hence 1{x̂ ≠ x} = 1{x̂_{I^c} ≠ x_{I^c}} for every codeword output. The same holds for ML: ML decoding over C_v with
L_ch,i = 0 on I is the same as ML decoding over C, because the likelihood depends only on x_{I^c} and π is a
bijection. So ML/OSD curves on C(n,k) and our curves on C_v count exactly the same events.

**Invalid outputs (H x̂ᵀ ≠ 0).** The lemma does not apply. x̂ can agree with x on I^c and differ on I. Then
FE_all = 1 and FE_tx = 0. In general FE_tx ≤ FE_all frame by frame, and

  FER_all − FER_tx = P(x̂ invalid, x̂_{I^c} = x_{I^c}, x̂_I ≠ x_I).

Such a frame is still a decoder failure: no codeword was delivered. A receiver could repair it by solving the
system above for x_I given x̂_{I^c} (unique by (a)), but that is a post-processing step outside the simulated
decoders. In 5G, I is part of the systematic information set, so a transmitted-only count would not bound the
information-bit FER for invalid outputs.

## 3. BSD: stored per-frame dumps, all frame errors classified (exact, published runs)

Sources:
- `RESULTS/isit_revision/beam/raw/snr*/<variant>__shard*.npz`: stores `e_cw` (sent word) and `e_dec` (output) for
  **every** error frame, all 154 positions. The FE count matches the JSON `fe` (asserted).
- `RESULTS/isit_extension/trig_union/raw/snr*_s0.npz`: `i_cw` / `i_b_dec`; the count matches `agg.err_beam`
  (asserted).
- Union outputs are rebuilt from `ue_*` and `u_*` with the runner's rule; the count matches `fe_union`.

Script: `.venv-isit/bin/python docs/isit/review1/scripts/task1_classify.py`.

| run (5G (132,66), T 155 unless noted) | Eb/N0 (dB) | frames | FE (all 154) | tx bits wrong | **state-only wrong** | invalid outputs (all tx-wrong) | FER_all = FER_tx |
|---|---|---|---|---|---|---|---|
| **B256 headline** (jobs 617202/617203) | 3.0 | 1.0e6 | 444 | 444 | **0** | 0 | 4.440e-4 |
| B256 | 3.5 | 5.2e6 | 326 | 326 | 0 | 0 | 6.269e-5 |
| **B256 headline** | 4.0 | 4.0e7 | 404 | 404 | **0** | 0 | 1.010e-5 |
| B256 (2 shards) | 4.5 | 3.56e8 | 396 | 396 | 0 | 0 | 1.11e-6 |
| headline config, trig_union beam (jobs 607733 / 607753 / 607705) | 2.0 / 2.5 / 3.0 | 2e5 / 1e6 / 2e6 | 2804 / 2738 / 928 | all | 0 | 0 | 1.40e-2 / 2.74e-3 / 4.64e-4 |
| B256, T 105 | 3.0 / 4.0 | 1e6 / 4e7 | 444 / 404 | all | 0 | 1 / 1 | same |
| B64 | 3.0 / 3.5 / 4.0 / 4.5 | | 710 / 332 / 390 / 359 | all | 0 | 0 | same |
| B32 | 3.0 / 4.0 | 1e6 / 1.7e7 | 1129 / 407 | all | 0 | 24 / 14 | same |
| v02 (state VNs excluded) / v10 (tc8, 3 shards) | 4.0 / 3.0 | | 459 / 321 | all | 0 | 0 | same |
| union output (Beam₂₅₆ + aSCED-48*) | 3.0 / 3.5 / 4.0 / 4.5 | | 340 / 358 / 404 / 328 | all | 0 | 0 | same |

Observations:
- **Headline BSD-256 at T = 155:** every frame error is a valid wrong codeword. The JSON `no_cw` is 0 at every
  SNR, and the H-check agrees. By §2, every one of these errors differs from x on transmitted bits. So
  **FER_all − FER_tx = 0 at 3.0 and 4.0 dB** (and at every SNR from 2.0 to 4.5 dB).
- **Invalid outputs** occur only when the beam finds no codeword: B32 (`no_cw` = 24 / 14) and T105 (1 / 1). In
  every one of these frames, transmitted bits are wrong too.
- **No replay was needed for BSD**, because the decoded words were already stored. The `isit_iround` npz files hold
  no words and were not used.

## 4. FE definition used for each curve (code references)

| curve (paper) | runner / source | positions compared | code that decides "frame error" |
|---|---|---|---|
| BSD B 32/64/256, T 105, v02/v10 rows, union (3.0–4.5 dB) | `sweeps/isit_rev_beam_run.py` | all 154 (n_v) | `:228` `ok = np.all(dec == cw, axis=1)`; `:248` `g["fe"] += int((~ok).sum())`; JSON note `:463` "FE over all 154 positions" |
| union decision | `sweeps/isit_trigunion_run.py:54-57` `union_err` | all 154 (`a_ok` / `b_ok` as above; validity by H) | output = more likely *valid* word |
| BSD 2.0/2.5 dB, B64 2.0/2.5 dB, Fig. 1a (S1 B128, #unsat, qbeam, genie), Table I ablation, Ye et al. (`isit_extension/raw/0001–0006`), Z_c = 6 beam (Fig. 5), CCSDS beams | `sweeps/noir_task_runner.py:230` `sim = ccl.Simulation_Env(k, n, "all")`. n = number of H columns: 154, 176 for H_ext, n+12 for Z_c = 6. CCSDS: `sweeps/beamscan_task_runner.py:81` | all n_v | see the Simulation_Env note below |
| NMSA-155 (Fig. 2) | `sweeps/isit_bp155_run.py` (all-zero codeword) | all 154 | `:138` `err = np.flatnonzero(x.any(axis=1))`; docstring `:11` |
| aSCED-48 / -384, 5-it. gate (Figs. 1a, 2) | `sweeps/isit_gasced5_run.py` | all 154 | `:125` / `:138` `ok = np.array_equal(np.array(<dec>.get_codeword())[:n], cw)` with n = 154 (`:78`); `:146` `frame_errors += int(not ok)`; JSON `fe_rule` (`:230`) "output != transmitted codeword on any of the 154 decoder positions" |
| OSD-4, 5G (Figs. 1, 2) | `sweeps/osd/osd4_array.sbatch:21` (`--G G_tx.txt --H H_tx.txt`: the punctured code, 66×132); `sweeps/osd/osd.cpp:172-180` | **transmitted 132 only** | genie mode `osd_error = better \|\| z_mrb_weight > order`, a codeword decision; the output is always a codeword. Equivalence already verified: `sweeps/osd/verify_osd4_5g_isit.py` → `RESULTS/osd4_5g/verify_isit.json` (`rank_H_punctured_cols` 22, `projection_injective` true) |
| OSD-4, CCSDS (Fig. 3) | `osd.cpp` on the full CCSDS G/H | all n (I = ∅) | same |
| TCOM Z_c = 6 ensembles / NMSA / AED (Fig. 5) | TCOM script `/home/pj9034/aSCED/reproduce_fig5_scatter_plot_zc6_5G_LDPC.py` | all n_v | `:385`, `:790`, `:847` `Simulation_Env(k, n, "all")`. Our NMSA sanity check reproduces TCOM within 0.013 dB (`RESULTS/isit_zc6/README.md:42`) |
| AED-11 (Fig. 2, external) | author's TCOM data (`external_src/5G_LDPC_132_66.tex`) | all positions per the author (FIGURES.md, Fig. 2 notes) | TCOM script `reproduce_fig3_RL_zc11_asced_5G_LDPC.py:276`, `:308` uses `"all"`. **Not verified** that the published curve came from this script |
| OSD-2 (ML) n78 and OSD-4 n180 lines (Fig. 5, author) | author | unknown | immaterial: OSD outputs codewords and H_I has full rank (§1) |
| CCSDS AED-16/32, aSCED-31, ML database (Fig. 3) | external | unknown | immaterial: I = ∅ (no punctured VNs), so the two definitions are identical by construction |

**Simulation_Env note.** In the lib, `src/Simulation_Env.cpp:427-434` maps `"all"` to `num_bits_to_compare = n`.
Lines `:97-99` compare the decoded and sent bits over that range, and `:156-160` count a frame error if at least one
bit differs. The code is the same in `isit-ablation` (06e3651) and `union-bpfix` (6fbc291). `puncturing()`
(`:481-509`) only erases LLRs and lowers n_transmitted (the rate); it does not change the comparison range.

### 4.1 NMSA-155: local replay
Fresh frames; decoder, code and channel identical to the bp155 runner (`bpdet_run.build_code` / `make_cfg`). Command:
`.venv-qb/bin/python docs/isit/review1/scripts/task1_nmsa_replay.py` (seed 20261223, all-zero codeword).

| Eb/N0 (dB) | frames | FE (all) | state-only (all invalid) | invalid outputs | FER_all | FER_tx | relative difference |
|---|---|---|---|---|---|---|---|
| 2.0 | 2e5 | 26,977 | **1** | 26,780 | 0.134885 | 0.134880 | 3.7e-5 |
| 3.0 | 1e6 | 12,409 | **1** | 12,242 | 1.2409e-2 | 1.2408e-2 | 8.1e-5 |
| 4.0 | 2e7 | 7,546 | **0** | 7,328 | 3.773e-4 | 3.773e-4 | 0 |

These FERs are consistent with the plotted NMSA-155 curve: from the B256/NMSA ratios 0.033 (3 dB) and 0.029
(4 dB), NMSA-155 ≈ 1.35e-2 and ≈ 3.5e-4.

### 4.2 Ye et al. (as-is): local replay
Fresh frames; manifest row of `sweeps/isit_ext_manifest.csv`, built through the runner chain, `.venv-isit`. Command:
`.venv-isit/bin/python docs/isit/review1/scripts/task1_ye_replay.py`.

| Eb/N0 (dB) | frames | FE | state-only | invalid outputs | FER_all = FER_tx | published |
|---|---|---|---|---|---|---|
| 3.0 | 4e5 | 957 | 0 | 0 | 2.39e-3 | 2.25e-3 (422 FE, `isit_extension/raw/0003`) |
| 4.0 | 4e6 | 245 | 0 | 0 | 6.13e-5 | ≈ 6.4e-5 (6.3 × B256) |

### 4.3 aSCED-48 (5-it. gate): local replay
Fresh frames, seed 20261223; the runner's own gate BP, ensemble, encoder and LLRs (imported); lib bpcount-fix
e756c3e. Command: `hungry-benz-b765c0/.venv/bin/python docs/isit/review1/scripts/task1_asced_replay.py --procs 8`.

| Eb/N0 (dB) | frames | FE (all 154) | tx bits wrong | state-only | invalid outputs (ensemble not converged) | valid wrong outputs | FER_all = FER_tx | published (job 617182) |
|---|---|---|---|---|---|---|---|---|
| 3.0 | 2e5 | 778 | 778 | **0** | 748 | 30 | 3.89e-3 | 3.57e-3 (358 FE) |
| 4.0 | 3e6 | 121 | 121 | **0** | 112 | 9 | 4.03e-5 | 4.68e-5 (335 FE) |

About 96% of aSCED-48 errors are invalid outputs, so this is the case where the definitions *could* differ. In
practice, every one of these outputs is wrong on transmitted bits.

## 5. Answer to the reviewer (suggested text)

"For all codes considered, the columns of H indexed by the untransmitted VNs are linearly independent
(rank H_I = |I|: 22 for (132,66), 44 for the IR-extended matrix, 12 for the Z_c = 6 codes). Hence no nonzero
codeword is supported on I, and a decoded *codeword* agrees with the transmitted codeword on all n_v positions iff
it agrees on the n transmitted positions. Our FER (any of the n_v positions wrong) and the transmitted-positions FER
used for ML/OSD references therefore coincide for every codeword output. They can differ only for non-codeword
outputs that are wrong exclusively on untransmitted positions. For the proposed decoder at B = 256 every frame error
is a (wrong) codeword, so the two FERs are identical. For the BP/aSCED references we measured a relative difference
below 1e-4. Since the punctured 5G VNs are systematic information bits, the all-positions definition is the one that
upper-bounds the information-bit FER."

## 6. Not verified / remaining uncertainties
- **External curves** (AED-11, CCSDS AED-16/32, aSCED-31, ML database, the author's OSD-2/OSD-4 lines in Fig. 5):
  the FE definition comes from the author's statement or the TCOM scripts, not from the code that produced the
  published numbers. This is irrelevant for CCSDS (I = ∅) and for OSD/ML outputs (codewords + full rank). For AED-11,
  a transmitted-only count could lower its FER only through invalid outputs with state-only errors. For NMSA and
  aSCED-48 those are ≤ 1e-4 relative; AED itself was not checked.
- **Z_c = 6 beam (Fig. 5):** no stored decoded words. Full rank (§1) makes valid-codeword errors equivalent. Invalid
  outputs were not classified; on (132,66), none of the beam's invalid outputs were state-only.
- **aSCED-384:** not replayed. It uses the same decoder family and output rule as aSCED-48, so 0 state-only errors
  are expected but not measured.
- **Statistics:** §4.1–4.3 use fresh frames (statistical, roughly 120–27,000 FE per point; the 4 dB aSCED point has
  only 121 FE). §3 is exact on the published runs' own error frames.
- **H_ext:** rank verified, but no H_ext beam dumps were classified (H_ext is an ablation only).
