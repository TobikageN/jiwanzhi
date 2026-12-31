# 網頁遊 WebPlayLand — 自動化網頁遊戲簡介網站

Live site: https://webplayland.tobikage24.workers.dev/ (Cloudflare; the GitHub Pages copy at https://tobikagen.github.io/jiwanzhi/ is also still built)

A site in Traditional Chinese (HK/TW) that introduces newly launched browser games (descriptions only, no scores or opinions). It updates itself every day. No API key is needed.

```
Every day at 09:00, on your computer (Claude desktop app scheduled task "網頁遊每日遊戲簡介")
 ├─ scripts/discover.py     → finds new web games (itch.io New & Popular, itch.io Newest, Hacker News Show HN, Reddit, data/manual.txt)
 ├─ scripts/next_games.py   → lists the best-ranked games without an entry yet, with each game's page text
 ├─ Claude writes intros    → follows REVIEW_GUIDE.md (describe, never judge), skips non-games and adult content
 ├─ scripts/save_review.py  → checks each entry and saves it to content/reviews/
 └─ git push → GitHub Actions builds the site and publishes it to GitHub Pages
```

Uses your Claude subscription. The Claude app must be open and the computer awake and online at 09:00. If the app was closed, the task runs the next time you open it.

## Link safety

- **Found automatically**: a game is listed only if it is an `https` link on a site in `data/trusted_domains.txt` (itch.io, newgrounds.com, poki.com, crazygames.com, js13kgames.com). itch.io games that only offer a download are skipped.
- **Added by hand** (`data/manual.txt`): the game may also be on the developer's own site ("personal site": GitHub Pages, Cloudflare Pages, Netlify, Vercel or their own domain). It must still be `https` and pass extra checks:
  - its site is not on the free [Block List Project](https://github.com/blocklistproject/Lists) malware, phishing or scam lists (cached in `data/.cache`, refreshed daily);
  - the page does not ask for a password or card details, does not redirect elsewhere unsafely, and does not start a file download.
- Personal-site entries carry a 「個人網站」 badge and a safety note, and every entry shows where it is hosted (架設平台).

These run in `discover.py`, `next_games.py` and `save_review.py`, and `build.py` hides any entry that fails them.

## Adding a game yourself

Send the link to Claude, or open `data/manual.txt` on GitHub, tap the pencil icon, paste the link on a new line and commit. The next daily run introduces it first.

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
