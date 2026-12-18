# Bethe VN prior at assigned VNs: lambda + L_split (implemented) vs L_split (BP-consistent)

Date: 2026-12-17. Question from the writing agent: at commit 38c9c66, BP at an assigned VN j uses
L_j^BP = (1-2a_j) L_split, but the Bethe VN term of `bethe_msg` uses L_j^Bethe = lambda_j + (1-2a_j) L_split.

## 1. Code check
- Confirmed. `clamp_vn` sets `LLR_received[j] = +-30` (replaces the BP prior); `channel_llr` keeps lambda.
  `prune_features`: `Lprior = Lch; if clamped: Lprior += LLR_received` (Beam_Search_Decoder.cpp 1067-1078).
- Intentional as a modelling choice (code comment "model prior of the path: channel (+ clamp prior)"; handoff 4.3
  rationale "the +-30 clamp prior absorbs the clamped bits' channel likelihood"), but inconsistent with the BP
  messages the Bethe term is evaluated on. The check-side terms use BP's own messages.
- The belief-form `bethe` (f9, not used by S1) has the same prior.

## 2. Why the difference is (almost) nil
VN term: log 2cosh((P+S)/2) - log 2cosh(P/2) - sum_m log 2cosh(m/2), S = sum of check messages, P = prior.
For |P| ~ 30 and S not overturning the clamp, both cosh terms are saturated and the lambda dependence cancels
(correction ~ e^{-(|P| - |S|)}): lambda is normalised away, PM_ch is the only place it enters -> no effective
double counting. Only when BP overturns the clamp (S opposite and larger than P) does the term shift by ~lambda.

## 3. Offline comparison on identical candidate sets
Lib `feature/bethe-clamp-prior` (uncommitted, base 06e3651): new prune feature 27 `bethe_msg_cp` (prior = BP prior);
f0..26 and all decoding bit-identical to 06e3651 (unit tests; decode_batch identical on 5G 3/4 dB, CCSDS128 3.5 dB).
Dumps (5G (132,66), seed 4242 = prune-score study frames, headline B 256 beam, local, scratchpad):
first prune unpruned (fpw 128): 3.0 dB 2e5 frames, 4.0 dB 2e6; every prune on the S1 trajectory: 3.0 dB 1e5, 4.0 dB 1e6.

| dump | prune groups | median / p99.9 / max abs diff (median abs bethe ~70-77) | groups with a different kept set (alpha 1 / 2) | correct-path survival cur = cp |
|---|---|---|---|---|
| first 3.0 dB | 2402 | 2.7e-12 / 1.0e-5 / 3.4 | 0 / 2 (1 candidate each) | yes (200 groups) |
| first 4.0 dB | 473 | 7.7e-12 / 2.1e-3 / 6.9 | 4 / 2 | yes (24) |
| all 3.0 dB | 2854 | 2.1e-12 / 4.7e-6 / 3.4 | 0 / 1 | yes (162) |
| all 4.0 dB | 517 | 5.8e-12 / 8.0e-4 / 6.9 | 3 / 3 | yes (24) |

No prune decision involving the correct path changed in any dump.

## 4. alpha refit
Conditional-logit fit (same model as `offline_pooled.json`) gives the SAME alpha for both variants to 3 decimals
(1.76 / 3.31 / 1.40 / 2.16 on the four dumps; few groups at 4.0 dB). The profile likelihood is flat around 1.5-2.5
and alpha = 1 is worse in every dump (e.g. first 3.0 dB: NLL/group 3.785 at 1 vs 3.687 at 1.9). The optimum does not
move toward 1: the alpha != 1 is not caused by the prior; plausible reasons are that the Bethe term is evaluated on
scaled min-sum (not SPA) messages and that the pooled fit corrects for BP over-confidence (hypothesis, not tested).

## 5. Paired FER (job 617157, done 2026-12-17)
`sweeps/bethe_cp_fer.py` + `.sbatch`: {cur, cp} x alpha {1, 2}, identical frames (BG2 (132,66) headline config, "sanity"
stream, lib overlay bethe-cp 7b671880…), collected by `sweeps/bethe_cp_collect.py` → `RESULTS/bethe_cp/summary.json`.

| Eb/N0 | frames | FE cur a1 / cp a1 / cur a2 / cp a2 | effort (BP it./frame) |
|---|---|---|---|
| 3.0 dB | 6.0e5 | 244 / 244 / 236 / 236 | 116.16 (a1), 116.21 (a2) |
| 4.0 dB | 3.2e7 | 309 / 309 / 295 / 296 | 7.841 (all) |

Paired (only-first-wrong / only-second-wrong):
- **cur vs cp** (λ included vs clamp prior only): α 1: 0 / 0 at 3.0 and 4.0 dB; α 2: 0 / 0 at 3.0 dB, 0 / 1 at 4.0 dB.
  Effort differs on 1–21 of the frames, ratio 1 ± 1e-5. → The two formulations are FER- and effort-equivalent.
- **α 2 vs α 1**: cur 11 / 19 (3.0 dB, sign test p = 0.20), 11 / 25 (4.0 dB, p = 0.029); cp 11 / 19, 12 / 25 (p = 0.047).
  α 2 is better or equal (FER × 0.97 / 0.95), effort equal (ratio 0.9996 / 1.00002). → no refit needed; keep α = 2.
- Caveat: 3.0 dB has 236–244 FE (≥ 200, below the 300 target); the paired comparison is decided by the discordant frames.

**Conclusion.** Writing L^Bethe = L^BP (clamp prior only) in the paper is consistent with the implementation in
effect: identical decisions on 3.26e7 paired frames except one frame. Keep α = 2; no rerun of any curve is needed.
