"""TASK4 (review1): local re-run of the Fig. 1(b) genie bar (ablation row 23 = v11_genie, 3.0 dB, B 256, T 155,
seed 2026121030) on 8 threads, KEEPING the per-frame oracle_trace.json that sweeps/budgetcap_task_runner.py deletes.
Same lib / venv / runner as the original job 609032 (.venv-isit, channel-code-lib2 feature/isit-ablation).
With 8 instead of 32 threads, threads 0-7 draw exactly the frame streams of threads 0-7 of the original run
(mt19937(seed_seq{seed, t})), so the frames are a subset-prefix of the original run's frames, not the same 444 FE.
Output goes to --results-root (default: a scratch dir), never into RESULTS/.

  .venv-isit/bin/python docs/isit/review1/scripts/task4_genie_trace_run.py --root <beam_search worktree> --out <dir>
"""
import pathlib
import sys

args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
ROOT = pathlib.Path(args["--root"])
OUT = pathlib.Path(args["--out"])
sys.path.insert(0, str(ROOT / "sweeps"))

_unlink = pathlib.Path.unlink


def keep_trace_unlink(self, *a, **kw):
    if self.name == "oracle_trace.json":
        print(f"  (task4: keeping {self})", flush=True)
        return None
    return _unlink(self, *a, **kw)


pathlib.Path.unlink = keep_trace_unlink

sys.argv = [str(ROOT / "sweeps" / "isit_task_runner.py"), "--manifest", str(ROOT / "sweeps" / "isit_abl_manifest.csv"),
            "--row", "23", "--results-subdir", "task4_genie", "--results-root", str(OUT),
            "--target-errors", args.get("--target-errors", "300"), "--max-transmissions", "10000000000",
            "--num-threads", "8"]
import isit_task_runner  # noqa: E402

isit_task_runner.main()
