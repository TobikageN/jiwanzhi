# 即玩誌 — 自動化網頁遊戲簡介網站

Live site: https://tobikagen.github.io/jiwanzhi/

A site in Traditional Chinese (HK/TW) that introduces newly launched browser games (descriptions only, no scores or opinions). It updates itself every day. No API key is needed.

```
Every day at 09:00, on your computer (Claude desktop app scheduled task "即玩誌每日遊戲簡介")
 ├─ scripts/discover.py     → finds new web games (itch.io New & Popular, itch.io Newest, Hacker News Show HN, Reddit, data/manual.txt)
 ├─ scripts/next_games.py   → lists the best-ranked games without an entry yet, with each game's page text
 ├─ Claude writes intros    → follows REVIEW_GUIDE.md (describe, never judge), skips non-games and adult content
 ├─ scripts/save_review.py  → checks each entry and saves it to content/reviews/
 └─ git push → GitHub Actions builds the site and publishes it to GitHub Pages
```

Uses your Claude subscription. The Claude app must be open and the computer awake and online at 09:00. If the app was closed, the task runs the next time you open it.

## Link safety

Three checks run automatically, so no unsafe link reaches the site:
- **Trusted sites only**: a game is listed only if it is hosted on a site in `data/trusted_domains.txt` (itch.io, newgrounds.com, poki.com, crazygames.com, js13kgames.com). Add or remove sites there.
- **https only**: links without a secure connection are dropped.
- **Playable in the browser**: itch.io games that only offer a download are skipped.

These run in `discover.py`, `next_games.py` and `save_review.py`, and `build.py` hides any entry that fails them.

## Things you *can* do (none required)

- **Ask for a specific game**: add its URL to `data/manual.txt`. It gets introduced first.
- **Remove an entry**: delete its file in `content/reviews/` on GitHub. The site rebuilds by itself.
- **Fix wording**: edit the entry JSON file on GitHub.
- **Change the daily count or time**: open the scheduled task in the Claude app (Scheduled section) and edit it.
- See what was skipped and why in `data/skipped.json`.

## Notes

- Entries are written only from each game's page and cover image. Claude does not play the games and gives no scores or opinions.
- Optional fully cloud-based mode: `scripts/review.py` writes the entries through the Claude API instead. It needs an `ANTHROPIC_API_KEY` and is not used by default.
- Build locally: `python scripts/build.py`, then open `dist/`.
