#!/usr/bin/env bash
# Rebuilds the theory-agent package (this directory) from the source files in docs/isit/ (read-only copies).
# Run again whenever pending runs land / figures, tables or the handoff change:
#   docs/isit/theory_package/sync_package.sh            # copy everything
#   docs/isit/theory_package/sync_package.sh --check    # copy, then compile every preview in a scratch copy of the
#                                                       # package (proves the package is self-contained)
# Copies: handoff, meeting notes, the USED figures (fig_*.tex except the unused combined fig_ccsds.tex), their style
# files, the data/*.dat they read (+ data/manifest.json), the previews (.tex/.pdf/.png) incl. the KIT colour files,
# FIGURES.md (+ FIGURES_zc6.md if present), both tables + previews + TABLES.md; [rev 12-18] the revision results
# (revision/REVISION_RESULTS.md + REVISION_TABLES.md), the root-convergence table (RESULTS/root_conv/README.md ->
# tables/ROOT_CONV.md) and the Bethe-prior check (notes/BETHE_PRIOR_CHECK.md). No generator scripts (they need the
# repo's RESULTS/), no raw results, no binaries other than the preview PDFs/PNGs.
# Previews are copied as they are in the source; rebuild them there first (figures/build_previews.sh,
# tables/build_previews.sh) if the .tex/.dat changed.
set -euo pipefail
PKG="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$(cd "$PKG/.." && pwd)"            # docs/isit
REPO="$(cd "$SRC/../.." && pwd)"        # repo root (for RESULTS/root_conv/README.md)
FIGS=(fig_pruning fig_5g fig_ccsds128 fig_ccsds256 fig_ccsds128_ded fig_ccsds256_ded fig_rounds fig_zc6_scatter fig_zc6_scatter_n276)
PREV_FIGS=(pruning 5g ccsds128 ccsds256 ccsds128_ded ccsds256_ded rounds zc6)
PREV_TABS=(rules complexity)
# data files read by the used figures (prefixes); meta-converse bounds (_mc) are generated but not plotted
DATA_RE='^(fig1a_|fig1b_|fig5g_|figccsds128_|figccsds256_|figrounds|figzc6_).*\.dat$'
DATA_EXCL='_mc\.dat$'

copy() { install -m 0644 "$1" "$2"; }

# clean the generated part of the package (keep README.md and this script)
rm -rf "$PKG/figures" "$PKG/tables" "$PKG/meetings" "$PKG/revision" "$PKG/notes" "$PKG/ISIT_HANDOFF_beam_search.md"
mkdir -p "$PKG/figures/data" "$PKG/figures/preview" "$PKG/tables/preview" "$PKG/meetings" "$PKG/revision" "$PKG/notes"

copy "$SRC/ISIT_HANDOFF_beam_search.md" "$PKG/ISIT_HANDOFF_beam_search.md"
for m in "$SRC"/meetings/*.md; do copy "$m" "$PKG/meetings/"; done

# figures
for f in "${FIGS[@]}"; do copy "$SRC/figures/$f.tex" "$PKG/figures/"; done
for f in isit_fig_style.tex zc6_scatter_style.tex FIGURES.md; do copy "$SRC/figures/$f" "$PKG/figures/"; done
[[ -f "$SRC/figures/FIGURES_zc6.md" ]] && copy "$SRC/figures/FIGURES_zc6.md" "$PKG/figures/"
n=0
for d in "$SRC"/figures/data/*.dat; do
  b="$(basename "$d")"
  if [[ "$b" =~ $DATA_RE ]] && ! [[ "$b" =~ $DATA_EXCL ]]; then copy "$d" "$PKG/figures/data/"; n=$((n+1)); fi
done
[[ -f "$SRC/figures/data/manifest.json" ]] && copy "$SRC/figures/data/manifest.json" "$PKG/figures/data/"
for c in KITColors.tex personal_colors.tex; do copy "$SRC/figures/preview/$c" "$PKG/figures/preview/"; done
for p in "${PREV_FIGS[@]}"; do
  for ext in tex pdf png; do
    s="$SRC/figures/preview/preview_$p.$ext"
    if [[ -f "$s" ]]; then copy "$s" "$PKG/figures/preview/"; else echo "WARNING: missing $s"; fi
  done
done

# tables
for f in table_rules.tex table_complexity.tex TABLES.md; do copy "$SRC/tables/$f" "$PKG/tables/"; done
for p in "${PREV_TABS[@]}"; do
  for ext in tex pdf png; do
    s="$SRC/tables/preview/preview_$p.$ext"
    if [[ -f "$s" ]]; then copy "$s" "$PKG/tables/preview/"; else echo "WARNING: missing $s"; fi
  done
done
copy "$REPO/RESULTS/root_conv/README.md" "$PKG/tables/ROOT_CONV.md"

# ISIT revision results (2026-12-18) and the Bethe-prior check requested by the writing agent
for f in REVISION_RESULTS.md REVISION_TABLES.md; do
  if [[ -f "$SRC/revision/$f" ]]; then copy "$SRC/revision/$f" "$PKG/revision/"; else echo "WARNING: missing revision/$f"; fi
done
copy "$SRC/BETHE_PRIOR_CHECK.md" "$PKG/notes/BETHE_PRIOR_CHECK.md"

# sanity: every data file a used figure references must be in the package (missing = pending curve, draft mode)
missing=()
for f in "${FIGS[@]}"; do
  for name in $(grep -oE '(fig1a_|fig1b_|fig5g_|figccsds128_|figccsds256_|figrounds|figzc6_)[A-Za-z0-9_]*' \
                "$PKG/figures/$f.tex" | sort -u); do
    [[ "$name" =~ _$ ]] && continue                       # prefix only (comment text)
    [[ "$name" == figzc6_beam_n || "$name" == figzc6_tcom_n ]] && continue   # macro-built names
    [[ -f "$PKG/figures/data/$name.dat" ]] || missing+=("$f: $name.dat")
  done
done
echo "package: $PKG"
echo "  figures: ${#FIGS[@]} .tex, $n data files; tables: 2 (+ ROOT_CONV.md); previews: ${#PREV_FIGS[@]} figure + ${#PREV_TABS[@]} table; revision/: $(ls "$PKG/revision" | wc -l) files; notes/: $(ls "$PKG/notes" | wc -l)"
if ((${#missing[@]})); then
  echo "  data not (yet) available -> drawn as faded '(pending)' legend entries in draft mode:"
  printf '    %s\n' "${missing[@]}"
fi

if [[ "${1:-}" == "--check" ]]; then
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  cp -r "$PKG/figures" "$PKG/tables" "$TMP/"
  status=0
  for p in "${PREV_FIGS[@]}"; do
    ( cd "$TMP/figures/preview" && pdflatex -interaction=nonstopmode -halt-on-error "preview_$p.tex" >/dev/null 2>&1 ) \
      && echo "  check OK: figures/preview/preview_$p.tex" \
      || { echo "  check FAILED: preview_$p.tex"; grep -A3 '^! ' "$TMP/figures/preview/preview_$p.log" | head; status=1; }
  done
  for p in "${PREV_TABS[@]}"; do
    ( cd "$TMP/tables/preview" && pdflatex -interaction=nonstopmode -halt-on-error "preview_$p.tex" >/dev/null 2>&1 ) \
      && echo "  check OK: tables/preview/preview_$p.tex" \
      || { echo "  check FAILED: preview_$p.tex"; grep -A3 '^! ' "$TMP/tables/preview/preview_$p.log" | head; status=1; }
  done
  exit $status
fi
