#!/usr/bin/env bash
# Save a byte-exact copy of the site that is live now, for publish-pack's rollback.
# Candidates are the newest unexpired `github-pages` artifacts (any run but this one,
# whatever its conclusion: a publish whose state commit was lost deployed a good site
# from a run marked failed). One is accepted only if its status.json (which carries the
# build time), catalog.json and current pack manifest are the live ones
# (`tools.publish matches-live`). A failed publish redeploys a `rollback` artifact,
# which is a copy of an earlier `github-pages` one, so that one still matches.
#   save-live-site.sh OWNER/REPO THIS_RUN_ID BASE_URL OUT_DIR   (needs GH_TOKEN, actions: read)
set -euo pipefail
repo=$1 this_run=$2 base=$3 out=$4
tries=0
for pair in $(gh api "repos/$repo/actions/artifacts?name=github-pages&per_page=30" \
                --jq '.artifacts | sort_by(.created_at) | reverse | .[] | select(.expired | not)
                      | "\(.id):\(.workflow_run.id)"'); do
  artifact=${pair%%:*} run=${pair#*:}
  [ "$run" = "$this_run" ] && continue
  tries=$((tries + 1))
  [ $tries -gt 10 ] && break
  tmp=$(mktemp -d)
  gh api "repos/$repo/actions/artifacts/$artifact/zip" > "$tmp/a.zip"
  unzip -q "$tmp/a.zip" -d "$tmp"
  mkdir -p "$tmp/site"
  tar -xf "$tmp/artifact.tar" -C "$tmp/site"
  if python -m tools.publish matches-live --base-url "$base" --site "$tmp/site"; then
    rm -rf "$out"
    mkdir -p "$(dirname "$out")"
    mv "$tmp/site" "$out"
    echo "saved the live site from run $run (artifact $artifact) to $out"
    exit 0
  fi
  rm -rf "$tmp"
done
echo "::warning::no saved artifact matches the live site; a rollback would rebuild it from the repository"
