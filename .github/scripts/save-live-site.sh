#!/usr/bin/env bash
# Save a byte-exact copy of the site that is live now, for publish-pack's rollback.
# The live site is the newest unexpired `github-pages` artifact from a run that
# succeeded (a run only succeeds after its deploy; a failed publish deploys a
# `rollback` artifact, which is a copy of an earlier successful one).
#   save-live-site.sh OWNER/REPO THIS_RUN_ID OUT_DIR      (needs GH_TOKEN, actions: read)
set -euo pipefail
repo=$1 this_run=$2 out=$3
for pair in $(gh api "repos/$repo/actions/artifacts?name=github-pages&per_page=30" \
                --jq '.artifacts[] | select(.expired | not) | "\(.id):\(.workflow_run.id)"'); do
  artifact=${pair%%:*} run=${pair#*:}
  [ "$run" = "$this_run" ] && continue
  [ "$(gh api "repos/$repo/actions/runs/$run" --jq .conclusion)" = success ] || continue
  tmp=$(mktemp -d)
  gh api "repos/$repo/actions/artifacts/$artifact/zip" > "$tmp/a.zip"
  unzip -q "$tmp/a.zip" -d "$tmp"
  mkdir -p "$out"
  tar -xf "$tmp/artifact.tar" -C "$out"
  echo "saved the live site from run $run (artifact $artifact) to $out"
  exit 0
done
echo "::warning::no saved copy of the live site found; a rollback would rebuild it from the repository"
