# pylint: disable=invalid-name
"""Offline emulation of accept / selection rules on bethesel_replay.py records (RESULTS/bethe_select/)."""
import json

import numpy as np


class Rec:
    def __init__(self, path):
        d = np.load(path, allow_pickle=False)
        self.info = json.loads(str(d["info"]))
        self.d = {k: d[k] for k in d.files if k != "info"}
        f = self.d
        self.N = len(f["f_gidx"])
        g0 = int(f["f_gidx"][0])
        self.fidx = {int(g): i for i, g in enumerate(f["f_gidx"])}
        # group freezes / rounds per frame (arrays are in frame order)
        self.z_start = np.searchsorted(f["z_gidx"], f["f_gidx"], side="left")
        self.z_end = np.searchsorted(f["z_gidx"], f["f_gidx"], side="right")
        self.r_start = np.searchsorted(f["r_gidx"], f["f_gidx"], side="left")
        self.r_end = np.searchsorted(f["r_gidx"], f["f_gidx"], side="right")
        self.g0 = g0

    def frame(self, i):
        f = self.d
        zs = slice(self.z_start[i], self.z_end[i])
        rs = slice(self.r_start[i], self.r_end[i])
        Z = {k[2:]: f[k][zs] for k in f if k.startswith("z_")}
        R = {k[2:]: f[k][rs] for k in f if k.startswith("r_")}
        return Z, R

    def emulate(self, accept, select, frames=None):
        """accept(Z_round_subset, i) -> bool array per freeze; select: key array name or callable(Z)->scores.
        Returns per-frame dict arrays: ok, has_cw, effort, latency, nsplit, stop_round, n_distinct."""
        f = self.d
        idx = range(self.N) if frames is None else frames
        out = {k: [] for k in ("ok", "has", "effort", "latency", "nsplit", "stop_round", "nd", "sel_D_is_min")}
        for i in idx:
            Z, R = self.frame(i)
            ff = int(f["f_first_freeze"][i])
            if len(Z["round"]) == 0:
                # no codeword: failure (record ran to the budget/empty)
                out["ok"].append(False); out["has"].append(False)
                out["effort"].append(int(f["f_effort"][i])); out["latency"].append(int(f["f_latency"][i]))
                out["nsplit"].append(int(f["f_nsplit"][i])); out["stop_round"].append(-1); out["nd"].append(0)
                out["sel_D_is_min"].append(True)
                continue
            acc = accept(Z, i)
            stop = ff + 5
            if acc.any():
                stop = min(stop, int(Z["round"][np.argmax(acc)]))
            m = Z["round"] <= stop
            sc = select(Z, i)[m]
            b = int(np.argmin(sc))  # first minimum in freeze order (strict <, as the lib)
            out["ok"].append(bool(Z["correct"][m][b])); out["has"].append(True)
            out["nd"].append(len(np.unique(Z["did"][m])))
            out["sel_D_is_min"].append(bool(Z["D"][m][b] <= Z["D"][m].min()))
            if len(R["round"]):
                k = int(np.searchsorted(R["round"], stop))
                out["effort"].append(int(R["cum_effort"][k])); out["latency"].append(int(R["cum_latency"][k]))
                out["nsplit"].append(int(R["cum_nsplit"][k]))
            else:
                out["effort"].append(int(f["f_effort"][i])); out["latency"].append(int(f["f_latency"][i]))
                out["nsplit"].append(int(f["f_nsplit"][i]))
            out["stop_round"].append(stop)
        return {k: np.asarray(v) for k, v in out.items()}


def acc_D(tau):
    return lambda Z, i: Z["D"] <= tau


SEL = {
    "D": lambda Z, i: Z["D"],
    "S1": lambda Z, i: Z["s1"],
    "bethe_msg": lambda Z, i: Z["bethe"],
    "bethe+pm_ch": lambda Z, i: Z["bethe"] + Z["pm_ch"],
}
