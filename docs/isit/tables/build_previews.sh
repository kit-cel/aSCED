#!/usr/bin/env bash
# Rebuilds the ISIT tables (optional) and their local previews: preview/preview_<table>.pdf, .png (pdftoppm -r 200)
# Usage: docs/isit/tables/build_previews.sh [--data] [--collect]
#   --data     first reruns make_isit_tables.py; --collect additionally refreshes RESULTS/isit_ablation/summary.json
# Needs pdflatex (IEEEtran, siunitx-v2 in ~/texmf; booktabs, xcolor from TeX Live), poppler-utils.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
if [[ " $* " == *" --data "* ]]; then
  args=(); [[ " $* " == *" --collect "* ]] && args+=(--collect)
  "$ROOT/.venv-isit/bin/python" "$HERE/make_isit_tables.py" "${args[@]}"
fi
cd "$HERE/preview"
status=0
for f in rules complexity; do
  if pdflatex -interaction=nonstopmode -halt-on-error "preview_$f.tex" > "preview_$f.stdout" 2>&1; then
    grep -o "ISITTAB.*" "preview_$f.log" | head -1
    if grep -q "^! " "preview_$f.log"; then echo "  errors in preview_$f.log"; status=1; fi
    if grep -q "Overfull" "preview_$f.log"; then echo "  OVERFULL box in preview_$f.log:"; grep "Overfull" "preview_$f.log"; status=1; fi
    pdftoppm -r 200 -png -singlefile "preview_$f.pdf" "preview_$f"
  else
    echo "FAILED: preview_$f (see preview/preview_$f.log)"; grep -A3 "^! " "preview_$f.log" | head -20; status=1
  fi
done
rm -f ./*.aux ./*.stdout
exit $status
