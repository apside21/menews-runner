# Run report of MeNews for the MePlayable admin (tab «Пайплайн» -> MeNews). Runs in apside21/menews-runner after each MeNews run.
import glob, json, os, datetime as dt
from pathlib import Path

def load(p, d):
    try:
        return json.loads(Path(p).read_text("utf-8"))
    except Exception:
        return d

runs = sorted(load("state/runs.json", []), key=lambda r: r.get("time", ""))[-60:]
posts = []
for f in glob.glob("content/posts/*/*/*.json"):
    p = load(f, {})
    if not p.get("published"):
        continue
    i18n = p.get("i18n") or {}
    posts.append({"id": p.get("id"), "title": (i18n.get("en") or {}).get("title") or p.get("title", ""), "published": p.get("published"),
                  "status": p.get("status"), "category": p.get("category"), "game": p.get("game"), "langs": sorted(i18n.keys()),
                  "url": "https://menews.org/news/%s/" % (i18n.get("en") or {}).get("slug", "") if (i18n.get("en") or {}).get("slug") else ""})
posts.sort(key=lambda x: x["published"] or "")
now = dt.datetime.now(dt.timezone.utc)
def since(h):
    return sum(1 for p in posts if p["published"] and now - dt.datetime.fromisoformat(p["published"].replace("Z", "+00:00")) < dt.timedelta(hours=h))
fh = load("state/feed_health.json", {})
out = {"updated": now.isoformat(timespec="seconds"), "run_url": f"{os.environ.get('GITHUB_SERVER_URL','')}/{os.environ.get('GITHUB_REPOSITORY','')}/actions/runs/{os.environ.get('GITHUB_RUN_ID','')}",
       "job_status": os.environ.get("JOB_STATUS", ""), "posts_total": len(posts), "posts_24h": since(24), "posts_7d": since(24 * 7),
       "by_lang": {lg: sum(1 for p in posts if lg in p["langs"]) for lg in sorted({l for p in posts for l in p["langs"]})},
       "latest_posts": posts[-40:][::-1], "runs": runs[::-1],
       "feeds": {"total": len(fh), "failing": [{"name": k, "fails": v.get("fails"), "error": (v.get("error") or "")[:160], "last_ok": v.get("ok")} for k, v in fh.items() if v.get("fails") or v.get("error")]}}
Path("runner-repo/status").mkdir(parents=True, exist_ok=True)
Path("runner-repo/status/menews.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
print("menews report:", out["posts_total"], "posts,", out["posts_24h"], "in 24h,", len(out["feeds"]["failing"]), "failing feeds")
