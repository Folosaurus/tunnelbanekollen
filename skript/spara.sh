#!/usr/bin/env bash
# Sparar nya filer på grenen "data". Flera jobb kan spara samtidigt, därför omförsök.
set -euo pipefail
cd "$1"
git config user.name "tunnelbanekollen"
git config user.email "actions@users.noreply.github.com"
git rebase --abort 2>/dev/null || true
git add -A
git diff --cached --quiet || git commit -qm "Data $2"
for i in 1 2 3 4 5 6 7 8 9 10; do
  git fetch -q origin data
  if [ -z "$(git rev-list FETCH_HEAD..HEAD)" ]; then exit 0; fi   # inget nytt att spara
  if git push -q origin HEAD:data 2>/dev/null; then exit 0; fi
  sleep $((RANDOM % 8 + i * 2))
  git fetch -q origin data
  git rebase -q FETCH_HEAD || { git rebase --abort 2>/dev/null || true; }
done
exit 1
