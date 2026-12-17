#!/bin/bash
# Push a run report into this runner repo without merge conflicts: keep our file, reset to the remote head,
# merge run lists by id (newest wins), commit, push; retried a few times when another job pushes first.
set -u
F="$1"; MSG="$2"
cd runner-repo || exit 0
[ -f "$F" ] || exit 0
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
cp "$F" /tmp/ours.json
for i in 1 2 3 4 5; do
  git fetch -q origin main && git reset -q --hard origin/main
  python3 - "$F" <<'PY'
import json, sys, os
f = sys.argv[1]
ours = json.load(open("/tmp/ours.json"))
try:
    theirs = json.load(open(f)) if os.path.exists(f) else {}
except Exception:
    theirs = {}
if "runs" in ours and "runs" in theirs and "posts_total" not in ours:
    runs = {r.get("id"): r for r in theirs.get("runs", [])}
    runs.update({r.get("id"): r for r in ours.get("runs", [])})
    ours["runs"] = sorted(runs.values(), key=lambda r: r.get("ts", ""))[-80:]
os.makedirs(os.path.dirname(f), exist_ok=True)
json.dump(ours, open(f, "w"), ensure_ascii=False, separators=(",", ":"))
PY
  git add "$F"
  git diff --cached --quiet && exit 0
  git commit -qm "$MSG"
  git push -q origin HEAD:main && exit 0
  sleep $((i * 3))
done
exit 0
