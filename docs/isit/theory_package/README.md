# Theory/writing package: ISIT paper "Beam-search BP decoding of short LDPC codes"

State: handoff v2 (2026-12-12), updated 2026-12-14 (EC (S1) curve in Fig. 3b, Fig. 5 ML bracket, OSD-4 n180 wording). Refreshed by `sync_package.sh` (copies from `docs/isit/` of the repo; do not edit
the copies here — changes belong in the source files).

## The paper in five lines
1. Almost all BP failures on short LDPC codes are *detected* non-convergence (≥ 89% at every tested point).
2. Ensemble decoders (AED, aSCED) fix them with many predesigned decoders, ignoring BP's state, at high cost.
3. Our beam search runs BP, and only if BP fails splits on the VN in the most unsatisfied checks, runs a BP chunk on
   each child and prunes with a training-free score S1 = Bethe free energy + 2 × clamp path metric (SCL link).
4. Pruning quality, not width, is the bottleneck: S1 needs 4–8× fewer concurrent decoders than the usual scores.
5. 5G (132,66): 0.13–0.37× the FER of aSCED-48 at 0.47–0.74× its effort (≥ 3 dB); ~2× better than aSCED-384 at low
   SNR, within 1.3× at high SNR, at 6–18% of its effort; transfers unchanged to CCSDS and the Z_c = 6 codes.

## Brief for the writing agent
Task: draft the ISIT paper text (5 pages + refs, IEEE two-column) around the figures and tables in this folder.
1. Read `ISIT_HANDOFF_beam_search.md` first (§0 decisions D1–D12 are settled — do not reopen them; §0 page-budget box;
   §1 section → claim → figure map; §2–§5 intro/prelims/decoder text; §6 results per figure; §7 conclusion; §8
   text-only results; §9 open items). Then `figures/FIGURES.md`, `figures/FIGURES_zc6.md`, `tables/TABLES.md` for
   captions, takeaways and caveats, and `meetings/` for the co-author feedback.
2. Quote numbers only from these files (see "Where the numbers come from"); keep the stated caveats (e.g. no
   gap-to-ML claim on CCSDS (256,128); OSD-4 on (256,128) and on the n = 180 code is OSD-4, not ML).
3. Use the figure/table files as they are (`\input`); report layout problems instead of editing the .tex/.dat.
4. Anything marked "author" / "author decision" in §9 (page cuts, bib keys `ye_qbeam` / `channelcodes`) is a question for the author — list it, do not decide it.
5. Deliver: the paper .tex (sections), a list of open questions, and any number you needed but did not find.

## Contents

| Path | What |
|---|---|
| `ISIT_HANDOFF_beam_search.md` | **Start here.** Paper outline: decisions D1–D12, section → claim → figure map, intro/prelims/decoder text, results per figure, text-only results, open items, page-budget flag. |
| `meetings/2026-12-11_henry.md` | Meeting notes (co-author feedback on the figures). |
| `figures/FIGURES.md` | Per figure: curve table (approach, rules, parameters, data source), draft caption, takeaway, key numbers, caveats. `FIGURES_zc6.md` (Fig. 5) is added once it exists. |
| `figures/fig_*.tex` | Includable pgfplots figures (one `tikzpicture` each). |
| `figures/isit_fig_style.tex`, `figures/zc6_scatter_style.tex` | Shared styles/macros (loaded automatically by the figures). |
| `figures/data/*.dat` | Every plotted number (header comments name the source result file); `manifest.json` = sources, low-FE and pending points. |
| `figures/preview/` | `preview_*.pdf/.png` (rendered at IEEE column width 252 pt), their `.tex` wrappers, `KITColors.tex`, `personal_colors.tex`. |
| `tables/table_rules.tex`, `tables/table_complexity.tex` | Table I and Table II as complete `table` floats. |
| `tables/TABLES.md` | Configuration, data source per cell, values, caption, takeaway, caveats. |
| `tables/preview/` | `preview_{rules,complexity}.pdf/.png` + wrappers. |
| `sync_package.sh` | Refresh script (maintainer side). |

## Figures and tables (numbering of FIGURES.md / TABLES.md)

| # | File | Content | Status |
|---|---|---|---|
| Fig. 1 | `fig_pruning.tex` | (a) FER vs peak decoders B per prune score, 3.0/4.0 dB; (b) error classes per score at 3.0 dB, same noise, incl. genie bar | agreed; data complete (genie B 256 done) |
| Fig. 2 | `fig_5g.tex` | 5G (132,66) FER + effort: NMSA-155, AED-11, aSCED-48/-384 (8-it. gate), Ye et al., beam B 64/256, union (dotted, journal candidate), OSD-4 | agreed; complete |
| Fig. 3a | `fig_ccsds128.tex` | CCSDS (128,64): beam B 256, NMSA-155, AED-16, ML/OSD-4, NA | agreed; complete |
| Fig. 3b | `fig_ccsds256.tex` | CCSDS (256,128): beam B 256/2048, NMSA-155, AED-32, aSCED-31, OSD-4 (2.0–3.5 dB), NA, EC (S1) | agreed; complete (EC (S1) done 12-14; B 2048 curve 2.5–4.0 dB) |
| Fig. 4 | `fig_rounds.tex` | Split-round histogram of the headline beam at 2.80 dB (FER ≈ 1e-3) | agreed; complete |
| Fig. 5 | `fig_zc6_scatter.tex` (+ optional `fig_zc6_scatter_n276.tex`) | Required Eb/N0 at FER 1e-3 vs # paths / peak B, TCOM Fig. 5 style, Z_c = 6 codes | data complete; notes in `FIGURES_zc6.md`; n276 TCOM data untraceable (handoff §6.5); dashed ML lower bound for n = 180 (12-14) |
| Table I | `table_rules.tex` | Same-noise leave-one-out ablation (split / prune score / stop) | agreed; complete |
| Table II | `table_complexity.tex` | Complexity (split fraction, effort mean/p99.9/max, peak decoders, NMSA-155, aSCED-48), no latency rows | agreed; complete |

"Pending" curves are drawn as a faded "(pending)" legend entry while draft mode is on. **Page budget:** this set
very likely exceeds 5 pages — the handoff §0 lists merge/drop candidates (author to decide).

## Including figures and tables in LaTeX

Preamble (as in the TCOM paper):
```latex
\usepackage{xcolor}
\usepackage{siunitx}                 % previews use siunitx-v2 only because the local TeX is old
\usepackage{pgf,tikz,pgfplots}
\pgfplotsset{compat=1.17}
\usepackage{pgfplotstable}           % Fig. 1b
\usepackage{booktabs}                % tables
\input{figures/preview/KITColors}    % KIT colours (kit-royalblue80, KITred, ...); personal_colors.tex is optional
\newlength{\ferfigheight}\setlength{\ferfigheight}{4.8cm}
\newcommand{\isitfigdir}{figures}    % directory that holds fig_*.tex, the style files and data/
```
Body:
```latex
\begin{figure}[t]\centering\input{\isitfigdir/fig_5g}\caption{...}\label{fig:5g}\end{figure}
\input{tables/table_rules}           % complete float with caption and \label{tab:rules}
```
- All data paths are relative to `\isitfigdir` (`\isitfigdir/data/<name>.dat`); keep the `figures/` layout of this
  package (or set `\isitfigdir` to wherever you put it). The previews in `figures/preview/` use `\isitfigdir = ..`
  and compile from inside this package.
- **Draft switch:** `isit_fig_style.tex` sets `\isitdrafttrue` when it is loaded (faded "(pending)" entries for
  missing curves). For the submission load it in the preamble and switch off:
  `\input{\isitfigdir/isit_fig_style}\isitdraftfalse` (the figures then skip reloading it). Tables: `\isittabdraftfalse` (prints `--`
  instead of red *pending*; currently no pending cells).
- Points with < 200 frame errors are circled, flagged points get a square (see FIGURES.md "Style").
- Fig. 5 uses a log2 y axis; `\def\zcsixlinear{}` before `\input` gives TCOM's linear axis.
- Bib keys used: `mandelbaum_subcode_2025`, `stuttgart_ldpc_aed`; still needed: `ye_qbeam` (arXiv:2512.07057) and
  `channelcodes` (ML database; the author's TikZ used `kldatabase` too — pick one).

## Where the numbers come from
Every number in the text should be taken from `ISIT_HANDOFF_beam_search.md`, `figures/FIGURES.md` (+ `FIGURES_zc6.md`)
or `tables/TABLES.md`, which name the source of each value (source tags and repo paths such as `RESULTS/...`; those
result files are not in this package). Do not derive new numbers from the plots; if a number is missing, list it as a
question for the author. Draft captions are in FIGURES.md / TABLES.md and in the table floats.
