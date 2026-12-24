#!/usr/bin/env bash
# Save the monitor's files to the data branch (run by .github/workflows/triggers-monitor.yml from the repo root; tdata = the data branch's checkout).
#   bash aqev2/triggers/publish.sh "<what this save is>"
set -e
cd tdata
if [ -z "$(git status --porcelain)" ]; then echo "nothing new to publish"; exit 0; fi
git config user.name "aqev2-triggers"
git config user.email "aqev2-triggers@users.noreply.github.com"
if [ -f triggers_status.json ]; then git add triggers_status.json; fi
if [ -f live_status.json ]; then git add live_status.json live_levels.json; fi   # the small files the desk page reads (the connector refuses files over 1 MB)
if [ -f paper.json ]; then git add paper.json; fi   # (only ever new: created from the seed on the first run)
if [ -f money_status.json ]; then git add money_status.json; fi
if git diff --cached --quiet; then echo "nothing new to publish"; exit 0; fi
git commit -q -m "$1 $(date -u +%Y-%m-%dT%H:%MZ)"
# the desk writes paper.json and corrections.json to this branch at any time: replay our commit on top of theirs, never over it
for i in 1 2 3; do
  if git push -q origin HEAD:triggers-data; then exit 0; fi
  git pull -q --rebase origin triggers-data || { git rebase --abort || true; exit 1; }
done
exit 1
