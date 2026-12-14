# pylint: disable=invalid-name
"""Manifests of the ISIT ablation / extension runs (runner sweeps/isit_task_runner.py, lib channel-code-lib2
feature/isit-ablation off feature/beam-cap @2961076, .venv-isit). Every row = the headline beam row of
sweeps/budgetcap_manifest.csv (5G H, T = 155 -> derived from the T105 row with max_iterations 155; CCSDS T155 rows)
with the named fields changed.

Headline (D1/D6): 5G BG2 Zc 11 plain H, NMSA 0.75 flooding, I = 5 it/chunk, root gate 5 (beam_initial_iters 0),
split max_unsat (all VNs), prune after the chunk, S1 = linear {bethe_msg 1, pm_ch 2} at every prune,
W = 64, W0 = 128 (peak B = 256), esD5K5 (tc64 distinct, K 5, accept D <= 5 L_c, L_c = 2*10^(EbN0/10)),
T = 155, clamp 30, score_policy unsat_checks (freeze ranking = min D among frozen).

sweeps/isit_abl_manifest.csv (A, Table I leave-one-out; -> RESULTS/isit_ablation/raw): 5G 3.0 / 4.0 dB,
  v00 headline + v01..v10 (exactly one change each); seed per SNR shared by all variants (paired noise);
  rows 23-24 = v11 genie every prune (follow-up job).
sweeps/isit_ext_manifest.csv (-> RESULTS/isit_extension/raw):
  B  "Ye et al. as-is" (arXiv:2512.07057 Alg. 3): split min_abs_sum_llr, prune score qbeam every prune, after the
     chunk, W = W0 = 128 (peak 256), tc1 (num_results 1), clamp 1e6 (masking), T = 155; 5G 2.0..4.5 dB.
  C  5G 2.0 / 2.5 dB: headline, fixed peak 64 (W = W0 = 32), fixed peak 32 (W = W0 = 16), T = 155.
  D  CCSDS, T = 155: A (S1 W0 128) on (256,128) 2.0 dB and (128,64) 2.5 dB; G (S1 W0 1024) on (256,128) 2.0 dB.
Seeds (fresh, never used before; previous runs used 0 = random_device, 20261204, 20261207):
  A: 2026121030 (3.0 dB), 2026121040 (4.0 dB); B: 20261211NN (NN = 10*EbN0); C: 20261212NN; D: 20261213NN.
    python3 sweeps/generate_isit_manifests.py
"""
import csv
from pathlib import Path

SW = Path(__file__).resolve().parent
src = list(csv.DictReader(open(SW / "budgetcap_manifest.csv")))
FIELDS = ["variant", "group"] + list(src[0].keys()) + ["seed", "clamp_llr"]


def lc5(snr):
    return f"{5 * 2 * 10 ** (snr / 10):.6f}"


def base_row(pcm, snr):
    if pcm == "H":
        r = dict(next(x for x in src if x["pcm"] == "H" and x["config"] == "T105" and x["snr"] == "3.0"))
        r.update(max_iterations="155", config="T155")
    else:
        r = dict(next(x for x in src if x["pcm"] == pcm and x["config"] == "T155"))
    assert r["first_prune_width"] == "128" and r["beam_width"] == "64" and r["prune_score"] == "linear"
    assert r["split_policy"] == "max_unsat" and r["prune_timing"] == "after_chunk" and r["mask"] == "all"
    r.update(snr=f"{snr:.1f}", accept_max_discrepancy=lc5(snr), clamp_llr="30")
    return r


def tag(r):
    return (f"{r['pcm']}_{r['variant']}_bw{r['beam_width']}_fpw{r['first_prune_width'] or r['beam_width']}"
            f"_{r['split_policy']}_{r['prune_timing']}_{r['prune_score'] or r['score_policy']}"
            f"_tc{r['target_converged']}{'d' if r['target_converged_distinct'] == '1' else ''}"
            f"_K{r['stop_extra_rounds']}{'_es' if float(r['accept_max_discrepancy']) >= 0 else ''}"
            f"_{r['mask']}_c{r['clamp_llr']}_T{r['max_iterations']}")


NO_ES = dict(target_converged_distinct="0", stop_extra_rounds="0", accept_max_discrepancy="-1")
ABLATION = [
    ("v00_headline", {}),
    ("v01_split_minabs", dict(split_policy="min_abs_llr")),
    ("v02_no_state_split", dict(mask="normal")),
    ("v03_prune_split_time", dict(prune_timing="split_time")),
    ("v04_score_unsat", dict(prune_score="", prune_weights="", prune_stages="")),
    ("v05_score_qbeam", dict(prune_score="qbeam", prune_weights="")),
    ("v06_score_channel_llr", dict(prune_score="disc", prune_weights="")),
    ("v07_score_pm_tot", dict(prune_score="pm_tot", prune_weights="")),
    ("v08_score_bethe_msg", dict(prune_score="bethe_msg", prune_weights="")),
    ("v09_stop_tc1", dict(NO_ES, target_converged="1")),
    ("v10_stop_tc8", dict(NO_ES, target_converged="8", target_converged_distinct="1")),
]
YE = dict(NO_ES, split_policy="min_abs_sum_llr", prune_score="qbeam", prune_weights="", prune_stages="all",
          prune_timing="after_chunk", beam_width="128", first_prune_width="128", target_converged="1",
          clamp_llr="1000000")


def write(name, rows):
    for r in rows:
        r["tag"] = tag(r)
    with open(SW / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


abl = []
for snr in (3.0, 4.0):
    for v, ch in ABLATION:
        r = base_row("H", snr)
        r.update(ch, variant=v, group="A", config=v.split("_")[0], seed=str(2026121000 + int(round(10 * snr))))
        abl.append(r)
# v11 (follow-up, appended so rows 1-22 of job 607703 are unchanged): genie at every prune ([PS] "GA"): every path
# consistent with the transmitted codeword is kept first at every prune (oracle); S1 ranks the rest.
for snr in (3.0, 4.0):
    r = base_row("H", snr)
    r.update(prune_genie="1", variant="v11_genie", group="A", config="v11", seed=str(2026121000 + int(round(10 * snr))))
    abl.append(r)
# v12 (follow-up 2026-12-14, appended so rows 1-24 are unchanged): Ye-Wecker-Delfosse split rule in our decoder,
# split_policy min_abs_sum_llr = argmin |sum_t LLR_total(t)| over the path's last chunk (arXiv:2512.07057 Alg. 3);
# everything else = v00 (S1 prune, clamp 30, esD5K5); same seeds as v00 (paired noise).
for snr in (3.0, 4.0):
    r = base_row("H", snr)
    r.update(split_policy="min_abs_sum_llr", variant="v12_split_ye", group="A", config="v12",
             seed=str(2026121000 + int(round(10 * snr))))
    abl.append(r)
write("isit_abl_manifest.csv", abl)

ext = []
for snr in (2.0, 2.5, 3.0, 3.5, 4.0, 4.5):
    r = base_row("H", snr)
    r.update(YE, variant="ye_asis", group="B", config="ye", seed=str(2026121100 + int(round(10 * snr))))
    ext.append(r)
for snr in (2.0, 2.5):
    for v, w in (("headline", "64"), ("peak64", "32"), ("peak32", "16")):
        r = base_row("H", snr)
        r.update(variant=v, group="C", config=v, seed=str(2026121200 + int(round(10 * snr))))
        if v != "headline":
            r.update(beam_width=w, first_prune_width=w)
        ext.append(r)
for pcm, snr, v, w0 in (("CCSDS256", 2.0, "A_S1_W0128", "128"), ("CCSDS128", 2.5, "A_S1_W0128", "128"),
                        ("CCSDS256", 2.0, "G_S1_W01024", "1024")):
    r = base_row(pcm, snr)
    r.update(variant=v, group="D", config=v.split("_")[0], first_prune_width=w0,
             seed=str(2026121300 + int(round(10 * snr))))
    ext.append(r)
write("isit_ext_manifest.csv", ext)
