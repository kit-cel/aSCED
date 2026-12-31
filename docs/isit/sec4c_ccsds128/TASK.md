# Sec. IV-C revision: two CCSDS (128,64) studies — task text from the author (2026-12-31, verbatim)

We are revising Sec. IV-C of the ISIT paper. The existing EC
configuration will provisionally move to the journal version.

Please conduct two studies on CCSDS (128,64). You may delegate
the studies to independent subagents and run them in parallel.
The cluster currently has substantial available capacity.

Start from the existing transfer study and EC128_REPORT.md.
Preserve existing results and use separate directories for all
new experiments.

TASK 1 — Retuned BSD-2048 (Highest ISIT priority)

Determine how well BSD-2048 performs after dedicated parameter
optimization.

Keep the BSD architecture unchanged:
- B = 2048, W0 = 1024, W = 64
- Five-iteration root and child rounds
- Existing splitting rule, message inheritance and pruning score
- L_split = 30
- No completion

Compare three configurations:
1. Existing transferred 5G parameters.
2. Parameters previously optimized for BSD-256 on CCSDS
   (normalization 0.675, alpha 1, beta 5, T 130).
3. Parameters specifically optimized for BSD-2048.

Optimize the NMSA normalization factor, alpha, beta and T.
Use the previous transfer study as the starting point.
Inspect whether tuning W additionally offers a meaningful gain,
but report that separately from the fixed-W study.

Use independent validation and test frames.
Select parameters using the previous optimization criterion:
minimize geometric mean FER ratio subject to mean effort not
exceeding the transferred BSD-2048 effort at each validation SNR.
Additionally report the unconstrained performance optimum
and its effort penalty.

Validate on the existing common TEST frames at 2.0–4.0 dB.
Target at least 300 frame errors per point. Since the expected
differences are small, increase statistics where useful,
particularly around FER 1e-3 and 1e-4.

Report horizontal gains at FER 1e-2, 1e-3 and 1e-4 wherever
bracketed, including paired confidence intervals for our own
decoders. Compare against BSD-256, retuned BSD-256, BSD-2048,
BP-MBS, NN-MBS, NBP-D, existing EC and ML.

The primary question is how closely retuned BSD-2048 approaches
NN-MBS without completion.

TASK 2 — Simple BSD with completion (journal priority)

We want a completion variant that can be explained as a minimal
extension of Algorithm 1 in the ISIT manuscript.

Start with ordinary BSD, including the NMSA-5 gate, inherited BP
messages, S2, the usual stopping criterion and finite split priors.

Investigate the following two variants:

A. Completion on failure:
Run ordinary BSD. Only if no codeword was found, apply
BP-guided decimation to the remaining live paths, starting from
their current BP states.

B. Completion after exploration:
After a prescribed number of ordinary BSD splitting rounds,
apply BP-guided decimation to the surviving paths if no codeword
has been found. Do not restart from the channel.

For both variants:
- Initially consider B = 256 and 1024.
- No separate initial NMSA-32 run.
- No independent eight-iteration acceptance criterion.
- No retries or additional unpruned splitting rounds.
- Respect the specified peak number of concurrent decoders.
- Reuse the existing completion implementation where possible.
- Keep the completion mechanism and its parametrization simple.
- Establish precisely which paths enter completion and how their
  BP states and assigned bits are handled.
- Report additional latency and effort beyond ordinary BSD.
  Include a T = 155 matched-budget comparison where feasible.

Start with a screening study at 3 and 3.5 dB. Investigate the
exploration depth and completion parameters, then validate the
most promising simple configuration over 2.0–4.0 dB.

Compare against ordinary BSD at the same width, BSD-2048,
retuned BSD-2048, the existing EC, BP-MBS and NN-MBS.

In particular, investigate:
- How many no-codeword failures are recovered?
- How much of the gain of the existing EC is retained?
- Can we approach NN-MBS with fewer concurrent decoders?
- How much additional average effort and worst-case latency
  does completion require?
- Can the entire modification be explained in two sentences?

For both studies, provide reproducible configurations, source
paths, job IDs, library commits, FER and effort data, horizontal
gains, confidence intervals and updated standalone figure
previews. Keep the existing published figure data unchanged.

Commit the completed studies and refresh the read-only share.
Provide separate recommendations for ISIT and the journal.
