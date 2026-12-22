#!/usr/bin/env bash
# Rebuilds data (optional) and the local previews of the ISIT figures:
#   preview/preview_<fig>.pdf, .svg (pdftocairo -svg), .png (pdftoppm -r 200)
# Usage: docs/isit/figures/build_previews.sh [--data]   (--data first reruns make_isit_figure_data.py)
# Needs pdflatex with pgfplots (installed in ~/texmf), poppler-utils.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
if [[ "${1:-}" == "--data" ]]; then
  "$ROOT/.venv-qb/bin/python" "$HERE/make_isit_figure_data.py"
fi
cd "$HERE/preview"
status=0
for f in pruning 5g ccsds128 ccsds256 ccsds128_ded ccsds256_ded rounds zc6; do
  if pdflatex -interaction=nonstopmode -halt-on-error "preview_$f.tex" > "preview_$f.stdout" 2>&1; then
    grep -o "ISITFIG.*" "preview_$f.log" | head -1
    if grep -q "^! " "preview_$f.log"; then echo "  errors in preview_$f.log"; status=1; fi
    pdftocairo -svg "preview_$f.pdf" "preview_$f.svg"
    pdftoppm -r 200 -png -singlefile "preview_$f.pdf" "preview_$f"
  else
    echo "FAILED: preview_$f (see preview/preview_$f.log)"; grep -A3 "^! " "preview_$f.log" | head -20; status=1
  fi
done
rm -f ./*.aux ./*.stdout
exit $status
