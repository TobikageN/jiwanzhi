# 即玩誌 — 自動化網頁遊戲評測網站

Live site: https://tobikagen.github.io/jiwanzhi/

A site in Traditional Chinese (HK/TW) that reviews newly launched browser games. It updates itself every day. No API key is needed.

```
Every day at 09:00, on your computer (Claude desktop app scheduled task "即玩誌每日評測")
 ├─ scripts/discover.py     → finds new web games (itch.io New & Popular, itch.io Newest, Hacker News Show HN, Reddit, data/manual.txt)
 ├─ scripts/next_games.py   → lists the best-ranked games not yet reviewed, with each game's page text
 ├─ Claude writes reviews   → follows REVIEW_GUIDE.md, and skips non-games and adult content
 ├─ scripts/save_review.py  → checks each review and saves it to content/reviews/
 └─ git push → GitHub Actions builds the site and publishes it to GitHub Pages
```

Uses your Claude subscription. The Claude app must be open and the computer awake and online at 09:00. If the app was closed, the task runs the next time you open it.

## Things you *can* do (none required)

- **Ask for a specific game**: add its URL to `data/manual.txt`. It gets reviewed first.
- **Remove a review**: delete its file in `content/reviews/` on GitHub. The site rebuilds by itself.
- **Fix wording**: edit the review's JSON file on GitHub.
- **Change the daily count or time**: open the scheduled task in the Claude app (Scheduled section) and edit it.
- See what was skipped and why in `data/skipped.json`.

## Notes

- The 3 reviews marked 「示範」 are examples. They hide themselves once 3 real reviews exist.
- Reviews are written from each game's page and cover image. Claude does not play the games, and every review page says so.
- Optional fully cloud-based mode: `scripts/review.py` writes reviews through the Claude API instead. It needs an `ANTHROPIC_API_KEY` and is not used by default.
- Build locally: `python scripts/build.py`, then open `dist/`.
