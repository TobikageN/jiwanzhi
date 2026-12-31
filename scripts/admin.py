"""Take a game off the site, put it back, or list what is taken down.

    python scripts/admin.py hide    <game> [reason]
    python scripts/admin.py restore <game>
    python scripts/admin.py list
    python scripts/admin.py hot     <game>   (tag 熱門: pinned to the top)
    python scripts/admin.py unhot   <game>

<game> is the game's code (the part after /r/ in its address, e.g. deadfly),
its Chinese or original title, or its link. A hidden entry stays in
content/reviews with "status": "hidden", so the daily task never writes it
again, and build.py leaves it out of every page, the RSS feed and the sitemap.

Run it from the GitHub website or app (Actions > 管理遊戲 > Run workflow): only
people who can write to the repository can start that, and the site is rebuilt
straight after.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEWS = ROOT / "content" / "reviews"


def entries() -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(REVIEWS.glob("*.json"))]


def find(game: str) -> tuple[Path, dict]:
    g = game.strip().strip("/").lower()
    if "/r/" in g:  # a link to our own page
        g = g.split("/r/")[-1].split("/")[0]
    all_ = entries()
    for test in (
        lambda r: r["slug"].lower() == g,
        lambda r: g in (r.get("title_zh", "").lower(), r.get("title_original", "").lower()),
        lambda r: g.startswith("http") and r["url"].lower().rstrip("/") == g.rstrip("/"),
    ):
        hits = [(p, r) for p, r in all_ if test(r)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            names = "\n".join(f"  {r['slug']}  {r['title_zh']}" for _, r in hits)
            sys.exit(f"More than one game matches '{game}'. Use one of these codes:\n{names}")
    near = [r for _, r in all_ if len(g) >= 2 and (g in r.get("title_zh", "").lower()
            or g in r.get("title_original", "").lower() or g in r["slug"].lower())]
    hint = "".join(f"\n  {r['slug']}  {r['title_zh']}" for r in near[:10])
    sys.exit(f"No game is exactly '{game}'. Use the code after /r/ in the game's address."
             + (f" Did you mean:{hint}" if hint else ""))


def report(text: str) -> None:
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ("hide", "restore", "list", "hot", "unhot"):
        sys.exit(__doc__)
    action = sys.argv[1]
    if action == "list":
        hidden = [r for _, r in entries() if r.get("status") == "hidden"]
        report(f"### 已下架：{len(hidden)} 個\n")
        for r in hidden:
            report(f"- `{r['slug']}` {r['title_zh']}（{r.get('hidden_date', '')}）{r.get('hidden_reason', '')}")
        hot = [r for _, r in entries() if r.get("hot")]
        report(f"\n### 熱門（置頂）：{len(hot)} 個\n")
        for r in hot:
            report(f"- `{r['slug']}` {r['title_zh']}")
        return
    if len(sys.argv) < 3 or not sys.argv[2].strip():
        sys.exit("Say which game: its code, title or link.")
    path, r = find(sys.argv[2])
    if action in ("hot", "unhot"):
        want = action == "hot"
        if bool(r.get("hot")) == want:
            report(f"「{r['title_zh']}」（{r['slug']}）已經{'是' if want else '不是'}熱門。")
            return
        if want:
            r["hot"] = True
        else:
            r.pop("hot", None)
        report(f"已{'加上' if want else '取消'}「{r['title_zh']}」（{r['slug']}）的熱門標籤。網站會在幾分鐘內更新。")
    elif action == "hide":
        if r.get("status") == "hidden":
            report(f"「{r['title_zh']}」（{r['slug']}）已經下架。")
            return
        r["status"] = "hidden"
        r["hidden_reason"] = " ".join(sys.argv[3:]).strip()
        r["hidden_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        report(f"已下架「{r['title_zh']}」（{r['slug']}）。網站會在幾分鐘內更新。")
    else:
        if r.get("status") != "hidden":
            report(f"「{r['title_zh']}」（{r['slug']}）沒有下架，不需要重新上架。")
            return
        r["status"] = "published"
        r.pop("hidden_reason", None)
        r.pop("hidden_date", None)
        report(f"已重新上架「{r['title_zh']}」（{r['slug']}）。網站會在幾分鐘內更新。")
    path.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
