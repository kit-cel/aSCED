# Proxy (top-k contains a wrong VN) of the CURRENT score form |L + E/d^alpha| at several alpha, on the
# decimation events of sweeps/decim_calibration.py. Run from the repo root: .venv-cal/bin/python sweeps/decim_calibration_alpha_proxy.py
import sys, json, numpy as np
sys.path.insert(0, 'sweeps'); sys.path.insert(0, '.')
import decim_calibration as D
out = {}
for pcm in ("H", "H_ext"):
    d = D.merge([D.load_events(f"RESULTS/decim_calibration/events/{pcm}_snr{s}.npz")[1] for s in ("3.5", "4")])
    lt = d["l_ch"] + d["ext"]; sat = np.abs(lt) > D.SAT
    deg = np.maximum(d["degree"], 1).astype(float)
    scores = {}
    for al in (0.0, 0.25, 0.5, 1.0, 1.5):
        scores[f"alpha {al}"] = (np.where(sat, np.inf, np.abs(d["l_ch"] + d["ext"] / deg ** al)), "normal")
    for g in (0.15, 0.25, 0.35):
        scores[f"|L + {g} E| (no degree norm)"] = (np.where(sat, np.inf, np.abs(d["l_ch"] + g * d["ext"])), "normal")
    masks = dict(normal=d["allowed"] == 1)
    r = D.ranking_metrics(d, scores, masks, np.ones(len(lt), bool))
    out[pcm] = {k: dict(p=round(v["p_contains_wrong"], 4), step0=v["by_step"].get("00", {}).get("p_contains_wrong"),
                         wrong_pick_rate=round(v["wrong_pick_rate"], 4)) for k, v in r.items()}
    for k, v in out[pcm].items(): print(pcm, k, v)
json.dump(out, open("RESULTS/decim_calibration/alpha_proxy.json", "w"), indent=1)
