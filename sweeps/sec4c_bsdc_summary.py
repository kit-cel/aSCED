# pylint: disable=invalid-name
"""Small summary of Task 2 (BSD + completion, CCSDS (128,64)): RESULTS/sec4c_bsdc/summary.json (+ copy in
docs/isit/sec4c_ccsds128/bsdc/summary.json) from the bit-identity check, the validation table and the TEST report
(RESULTS/sec4c_bsdc/{bitid/bitid.json, valid/valid.json, test_report.json}); core-h from sacct (CPUTimeRAW).
  .venv-isit/bin/python sweeps/sec4c_bsdc_summary.py
NOT `uv run`.
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "RESULTS/sec4c_bsdc"
JOBS = {"screen1": 622957, "screen2": 623075, "screen3": 623123, "valid": 623183, "test": 623203}


def core_h(job):
    out = subprocess.run(["sacct", "-j", str(job), "-X", "-n", "-P", "-o", "State,CPUTimeRAW"], capture_output=True,
                         text=True, check=True).stdout.split()
    st = [x.split("|") for x in out]
    return dict(job=job, tasks=len(st), completed=sum(s[0] == "COMPLETED" for s in st),
                core_h=round(sum(int(s[1]) for s in st) / 3600, 2))


def main():
    bit = json.load(open(R / "bitid/bitid.json"))
    val = json.load(open(R / "valid/valid.json"))
    rep = json.load(open(R / "test_report.json"))
    jobs = {k: core_h(v) for k, v in JOBS.items()}
    s = dict(
        study="Sec. IV-C Task 2: BSD + completion on CCSDS (128,64) (docs/isit/sec4c_ccsds128/bsdc/REPORT.md)",
        lib=dict(repo="channel-code-lib2", branch="feature/bsd-completion", commit="f6c73a986b8fbc1977aa0426d0b5ed6c4360c5ad",
                 base="06e3651", so_md5="51dac651f10bca673600d9307db34f89",
                 build=".claude/worktrees/bsd-completion/build/bsdc-cp313/pkg"),
        bit_identity=dict(verdict=bit["verdict"], points={k: dict(frames=v["frames"], fe=v["fe_base"],
                                                                  identical=all(v["identical_fields"].values()),
                                                                  published_match=all(x for kk, x in
                                                                                      v["stored_published_check"].items()
                                                                                      if isinstance(x, bool)))
                                                          for k, v in bit["points"].items()}),
        jobs=jobs, core_h_total=round(sum(j["core_h"] for j in jobs.values()), 2),
        selected=dict(B1024="B1024_B10_s0_u16", B256="B256_B10_s0_u16", B256_best="B256_B12_s0_u18"),
        rule=("after R ordinary rounds (no frozen path yet), complete every live path warm from its BP state: K steps "
              "of (hard-fix the ceil(U0/K) largest-|LLR| unassigned VNs to their sign; forced-HD check; one 5-it. BP "
              "chunk; stop the path on a codeword); output min-D codeword over completion candidates, else BSD's "
              "best live path; R 10, K 16, no settle (B256 best: R 12, K 18)"),
        validation={f"{r['config']}@{r['snr']:g}": dict(fe=r["fe"], ratio=r.get("ratio"), d_effort_pct=r.get("d_effort_pct"),
                                                        lat_max=r["lat_max"]) for r in val},
        test={}, references=dict(required_ebn0=rep["required_ebn0_refs"],
                                 literature_required_ebn0=rep["required_ebn0_literature"],
                                 points=rep["ref_points"], sources=rep["references"]),
        rt2048=rep["rt2048"] if rep["rt2048"] else "not available when this summary was written "
                                                   "(RESULTS/sec4c_rt2048/summary.json missing)")
    for c, r in rep["configs"].items():
        s["test"][c] = dict(
            spec=r["spec"], required_ebn0={k: v["paired"] for k, v in r["required_ebn0"].items()},
            points={x: {k: p[k] for k in ("frames", "fe", "paired_fe", "fer", "fer_ci95_cp", "mean_effort",
                                          "latency_mean", "latency_max", "peak", "triggered", "trig_cons",
                                          "trig_found", "trig_correct", "comp_effort_per_trig",
                                          "effort_ratio_vs_ec", "effort_ratio_vs_bsd256", "jobs")}
                    | dict(vs_same_width=p["vs_same_width_bsd"]) for x, p in r["points"].items()},
            gains_vs_refs={d: {T: (None if g is None else dict(gain=g["gain"],
                                                                ci95_paired=g["paired_multinomial"]["ci95"],
                                                                ci95_poisson=g["poisson_indep"]["ci95"]))
                               for T, g in gg.items()} for d, gg in r["gains_vs_refs"].items()},
            gains_vs_literature=r["gains_vs_literature"], ec_gain_retention=r["ec_gain_retention"])
    (R / "summary.json").write_text(json.dumps(s, indent=1))
    shutil.copyfile(R / "summary.json", ROOT / "docs/isit/sec4c_ccsds128/bsdc/summary.json")
    print("total core-h", s["core_h_total"], jobs, (R / "summary.json").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
