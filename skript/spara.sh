#!/usr/bin/env bash
# Sparar nya filer på grenen "data". Flera jobb kan spara samtidigt, därför omförsök.
set -euo pipefail
cd "$1"
git add -A
git diff --cached --quiet && exit 0
git -c user.name="tunnelbanekollen" -c user.email="actions@users.noreply.github.com" commit -qm "Data $2"
for i in 1 2 3 4 5 6 7 8; do
  if git push -q origin HEAD:data; then exit 0; fi
  sleep $((RANDOM % 10 + i * 2))
  git pull -q --rebase origin data
done
exit 1
