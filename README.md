# 即玩誌 — 自動化網頁遊戲評測網站

A site in Traditional Chinese (HK/TW) that reviews newly launched browser games. Once it is set up, it runs by itself every day.

```
每日 09:00 (HKT)
 ├─ discover.py  → finds new web games (itch.io New & Popular, itch.io Newest, Hacker News Show HN, Reddit, your manual list)
 ├─ review.py    → Claude reads each game's page and cover image, screens out non-games and adult content, and writes a zh-Hant review
 ├─ build.py     → builds a static site (home page, review pages, RSS, sitemap, installable app)
 └─ GitHub Pages → publishes it (free hosting)
```

## One-time setup (about 15 minutes)

1. **Create a GitHub repo**, e.g. `jiwanzhi`, and upload everything in this folder.
2. **Add your Claude API key**: repo → Settings → Secrets and variables → Actions → *New repository secret*, name it `ANTHROPIC_API_KEY`. Get a key at console.anthropic.com.
3. **Turn on Pages**: Settings → Pages → Source: **GitHub Actions**.
4. **Run it once**: Actions tab → `daily` → *Run workflow*. Your site appears at `https://<your-username>.github.io/jiwanzhi/`.

That's it. From then on it posts 3 new reviews every morning.

## Optional settings (Settings → Secrets and variables → Actions → *Variables*)

| Variable | Default | Meaning |
|---|---|---|
| `REVIEWS_PER_RUN` | `3` | New reviews per day |
| `AUTO_PUBLISH` | `1` | `1` = publish right away. `0` = save as draft: you open the file in `content/reviews/`, change `"status": "draft"` to `"published"`, and commit |

## Daily things you *can* do (none required)

- **Ask for a specific game**: add its URL to `data/manual.txt`. It gets reviewed first on the next run.
- **Remove a review**: delete its file in `content/reviews/`.
- **Fix wording**: edit the JSON file directly on GitHub. The site rebuilds automatically.
- See what was skipped and why in `data/skipped.json`.

## Notes

- The 3 reviews marked 「示範」 are examples written from the real game pages. They hide themselves once 3 real reviews exist.
- Cost: each review is one Claude Opus 5.5 call (`claude-opus-5-5`), about US$0.05. At 3 a day that is roughly US$4–8 a month. GitHub Pages hosting is free.
- Claude writes from the game's page and cover image. It does not play the game, and every review page says so.
- Custom domain: Settings → Pages → Custom domain. Then set `SITE_URL` in the workflow to your domain and `BASE_PATH` to `/`.
- Run locally: `pip install -r requirements.txt`, then `python scripts/discover.py`, `python scripts/review.py`, `python scripts/build.py`, and open `dist/`.
