# ISIT manuscript review, round 2 (2026-12-27)

Review of the ISIT version of "Belief Propagation Decoding with Beam Search for Short Classical LDPC Codes". The appendix was out of scope. The manuscript, code and results were not changed, and no new simulations were run.

- `REVIEW2_SUMMARY.md` / `REVIEW2_SUMMARY.pdf` — short summary for sharing. It lists the findings and the proposed actions. The actions are Claude's proposals and the author has not yet approved them.
- `CONSOLIDATED_REPORT.md` — start here for the full detail. It covers the P0–P3 findings, which reviewers raised each one, the simulation recommendations and a revision checklist.
- `REVIEW_OWN.md` — the coordinator's own technical review. It was written before the A–C reports were read.
- `REVIEW_A_implementation.md` — Reviewer A. Implementation check: Algorithm 1 was re-implemented and compared frame by frame against the library.
- `REVIEW_B_numerics.md` — Reviewer B. Numerical consistency and fairness, with a verification table. The analysis scripts are in `B_scripts/`. They read `RESULTS/` and are kept here for the record.
- `REVIEW_C_isit_reviewer.md` — Reviewer C. An independent ISIT-style review based only on the manuscript and the public literature.
- `REVIEWER_BRIEF_GENERAL.md` — the general instructions every reviewer received.

The top finding is P0 C1: the abstract's "approximately 40% less effort" holds only with the 5-iteration gate on aSCED. With an 8-iteration gate, BSD-256 needs 2.6x as much effort at FER 1e-3 (data: `RESULTS/isit_revision/gasced8/`).

## Follow-up (2026-12-30): P_rank in Table I

`prank/PRANK_SURVIVAL.md` answers the coauthor's questions on P_rank:
- P_rank is computed by exhaustive within-list comparison.
- The proposed wording is correct but needs four qualifiers.
- The α-fit lists differ from the P_rank lists: 14,958 lists against 616.
- Top-64 survival at the first prune is computed for every Table I score, offline and from the Table I runs.
- Survival ranks the scores the same way FER does and accounts for the Fig. 1(b) first-prune bars.

The recommendation is Claude's and has not been approved by the author.
