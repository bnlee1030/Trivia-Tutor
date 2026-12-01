#!/usr/bin/env bash
# Commit changes under the given paths and push, rebasing on top of any newer commits.
# Usage: scripts/commit_and_push.sh "message" path [path...]
set -euo pipefail
msg="$1"; shift
git config user.name "trivia-tutor-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- "$@"
if git diff --cached --quiet; then echo "Nothing to commit."; exit 0; fi
git commit -q -m "$msg"
for i in 1 2 3 4; do
  if git pull -q --rebase origin "${GITHUB_REF_NAME:-main}" && git push -q origin "HEAD:${GITHUB_REF_NAME:-main}"; then
    echo "Pushed."; exit 0
  fi
  sleep $((i * 5))
done
echo "Push failed after retries." >&2; exit 1
