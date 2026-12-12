#!/usr/bin/env bash
# Rebuild the offline copy (GitHub Pages, docs/) from the same frontend as the live app, so the two stay in step.
#   bash deploy/build_mirror.sh <job id> [<job id> ...]      # from the repository root; job folders in backend/data/jobs/
# Needs frontend/node_modules (npm ci) and the backend Python environment. Keeps docs/*.md (coverage notes).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT/frontend"
rm -rf out
NEXT_PUBLIC_BASE_PATH=/code-unza25-pothole_detector NEXT_PUBLIC_STATIC=1 NEXT_PUBLIC_PUBLIC_MODE=1 npx next build
mkdir -p "$ROOT/docs"
find "$ROOT/docs" -mindepth 1 -maxdepth 1 ! -name '*.md' -exec rm -rf {} +
cp -r out/. "$ROOT/docs/"
cd "$ROOT/backend" && python export_static.py "$@" --out "$ROOT/docs"
touch "$ROOT/docs/.nojekyll"
echo "Offline copy rebuilt in docs/ ($(du -sh "$ROOT/docs" | cut -f1))"
