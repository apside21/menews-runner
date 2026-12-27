"""The watchman of the game team. He stands outside of the team: when the team itself is broken, nobody in it can tell. Every 5 minutes, a few requests only.
Something wrong -> he starts it again; still wrong at the next looks -> a letter to Claude (an issue in the private repository wakes him), at most one in three hours."""
import datetime as dt
import json
import os
import subprocess
import urllib.request

ME, HOME = os.environ["GITHUB_REPOSITORY"], "skyredregon/meplayable"
now = dt.datetime.now(dt.timezone.utc)
age = lambda s: (now - dt.datetime.fromisoformat(s.replace("Z", "+00:00"))).total_seconds() / 60


def gh(*a, pat=False):
    r = subprocess.run(["gh", *a], capture_output=True, text=True, env={**os.environ, "GH_TOKEN": os.environ["PAT" if pat else "GH_TOKEN"]})
    if r.returncode:
        print("gh", a[:3], r.stderr[:200])
    return r.stdout


def runs(w):
    return json.loads(gh("run", "list", "-R", ME, "-w", w, "--limit", "12", "--json", "databaseId,status,conclusion,createdAt,updatedAt") or "[]")


def judge(team, build, live_age, open_faults):
    """[(what is wrong, workflow to start again or None, sure: no second look needed)]"""
    out = []
    for name, rs, f in (("the shift of the team", team, "meplayable.yml"), ("the build of the game", build, "unity.yml")):
        done, busy = [r for r in rs if r["status"] == "completed" and r["conclusion"] != "cancelled"], [r for r in rs if r["status"] != "completed"]
        bad = 0
        for r in done:
            if r["conclusion"] == "success":
                break
            bad += 1
        if bad:
            out.append((f"{name} failed {bad} times in a row, last run {done[0]['databaseId']}", None if busy else f, bad >= 2))
    if live_age > 80 and not any(r["status"] == "in_progress" for r in team):
        out.append((f"the team has been silent for {int(live_age)} minutes", "meplayable.yml", live_age > 140))
    old = [f for f in open_faults if f["state"] == "claude" and age(f["first"]) > 60 * 12 and f["kind"] in ("Ошибка в игре", "Сбой конвейера")]
    if old:
        out.append((f"{len(old)} faults have been open for more than 12 hours, the oldest: {old[0]['text'][:200]}", None, True))
    return out


def main():
    try:
        d = json.load(urllib.request.urlopen(f"https://raw.githubusercontent.com/{ME}/studio-live/studio.json?{now.timestamp()}", timeout=30))
    except Exception as ex:
        d = {"at": now.isoformat(), "faults": []}
        print("live view:", ex)
    wrong = judge(runs("meplayable.yml"), runs("unity.yml"), age(d["at"]), d.get("faults") or [])
    print(json.dumps(wrong, ensure_ascii=False) if wrong else "all is well")
    if not wrong:
        return
    for _, again, _ in wrong:
        if again:
            print("started again:", again, gh("workflow", "run", again, "-R", ME))
    sure = [x for x, _, s in wrong if s]
    if not sure:
        return
    # owner, 27.12.2026: the visits of Claude Code spend his weekly limit, so nobody is called while `claude_pause` stands in pipeline/lanes.json of the private repository (the lead works in Claude Duet)
    try:
        if json.loads(gh("api", f"repos/{HOME}/contents/pipeline/lanes.json", "-H", "Accept: application/vnd.github.raw", pat=True) or "{}").get("claude_pause"):
            print("Claude is not called, his visits are paused")
            return
    except ValueError:
        pass
    # the owner has paused the visits of Claude Code (they spend his weekly limit): start again yes, wake him no
    lanes = gh("api", f"repos/{HOME}/contents/pipeline/lanes.json", "-H", "Accept: application/vnd.github.raw", pat=True)
    if not lanes or json.loads(lanes).get("claude_pause"):
        print("Claude is not called, his visits are paused:", "; ".join(sure))
        return
    last = json.loads(gh("issue", "list", "-R", HOME, "--state", "all", "--search", "in:title Письмо команды", "--limit", "5", "--json", "createdAt", pat=True) or "[]")
    if any(age(x["createdAt"]) < 180 for x in last):
        print("Claude was called less than three hours ago")
        return
    logs = "\n".join(gh("run", "view", x.rsplit(" ", 1)[1], "-R", ME, "--log-failed")[-2500:] for x in sure if "last run" in x)
    body = "# Letter of the watchman\nNEEDS CLAUDE: yes\n" + "\n".join(f"- {x}" for x in sure) + "\n\nRepair the cause first (RULES.md). End of the failed logs:\n```\n" + logs[:5000] + "\n```\n"
    gh("issue", "create", "-R", HOME, "--title", "Письмо команды для Claude: сторож, " + now.strftime("%d.%m %H:%M"), "--body", body, pat=True)
    print("called Claude")


if __name__ == "__main__":
    main()
