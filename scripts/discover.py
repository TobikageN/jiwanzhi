"""Find newly launched browser (HTML5/web) games and rank them.

Sources (all public, no login):
  1. itch.io "New & Popular" web games  -> best signal (new AND getting plays)
  2. itch.io "Newest" web games          -> high volume, low signal
  3. Hacker News "Show HN" posts about games (Algolia API)
  4. Reddit r/WebGames (often rate-limited; skipped on failure)
  5. data/manual.txt  -> any URL you paste in yourself, one per line

Safety: only https links on trusted sites (data/trusted_domains.txt) are kept.

Output: data/candidates.json (merged with previous runs, ranked by score).
Run:  python scripts/discover.py
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "candidates.json"
UA = "Mozilla/5.0 (compatible; webgame-discovery/1.0)"
NOW = datetime.now(timezone.utc)
KEEP_DAYS = 45          # drop candidates older than this from the queue
POPULAR_MAX_AGE = 60    # itch "new & popular": only games created in last N days
NEWEST_MAX_AGE = 3

GAME_WORDS = re.compile(
    r"\b(game|games|play|puzzle|roguelike|platformer|arcade|idle|clicker|"
    r"multiplayer|io game|shooter|rpg|strategy|chess|wordle|tetris|sudoku)\b",
    re.I,
)


def fetch(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def norm_url(u: str) -> str:
    u = u.strip().split("#")[0].split("?")[0].rstrip("/")
    return re.sub(r"^http://", "https://", u)


def cid(url: str) -> str:
    return hashlib.sha1(norm_url(url).lower().encode()).hexdigest()[:12]


def age_days(dt: datetime | None) -> float:
    return (NOW - dt).total_seconds() / 86400 if dt else 999


def parse_rfc822(s: str | None) -> datetime | None:
    try:
        return parsedate_to_datetime(s) if s else None
    except Exception:
        return None


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", s or "")).strip()


# ---------- safety ----------
# Only games hosted on these sites (or their subdomains) are ever listed.
# Edit data/trusted_domains.txt to add or remove sites, one per line.
DEFAULT_TRUSTED = ["itch.io", "newgrounds.com", "poki.com", "crazygames.com", "js13kgames.com"]


def trusted_domains() -> list[str]:
    f = DATA / "trusted_domains.txt"
    if not f.exists():
        return DEFAULT_TRUSTED
    lines = [x.strip().lower() for x in f.read_text(encoding="utf-8").splitlines()]
    return [x for x in lines if x and not x.startswith("#")]


def unsafe_reason(url: str) -> str | None:
    """Why a game link must not be listed, or None if it passes."""
    m = re.match(r"^(https?)://([^/:?#]+)", url.strip(), re.I)
    if not m:
        return "not a web link"
    if m.group(1).lower() != "https":
        return "not https"
    host = m.group(2).lower()
    if not any(host == d or host.endswith("." + d) for d in trusted_domains()):
        return f"site not on the trusted list ({host})"
    return None


def page_info(url: str) -> tuple[str, str, bool]:
    """Return (readable page text, og:image url, playable in browser) for a game page."""
    raw = fetch(url).decode("utf-8", "replace")
    img = ""
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', raw)
    if m:
        img = html.unescape(m.group(1))
    # itch.io puts the in-browser game in an "html_embed" block; download-only pages have none.
    playable = "html_embed" in raw if ".itch.io" in url.lower() else True
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", strip_tags(raw))
    return text[:7000], img, playable


# ---------- sources ----------

def itch(feed: str, source: str, max_age: int, base: int) -> list[dict]:
    root = ET.fromstring(fetch(f"https://itch.io/games/{feed}/platform-web.xml"))
    out = []
    for it in root.iter("item"):
        g = lambda tag: (it.findtext(tag) or "").strip()
        created = parse_rfc822(g("createDate") or g("pubDate"))
        if age_days(created) > max_age:
            continue
        title_full = g("title")
        genre = re.findall(r"\[([^\]]+)\]", title_full)
        price = g("price") or "$0.00"
        free = price in ("$0.00", "") or "[Free]" in title_full
        score = base + (12 if free else 0) - age_days(created) * 0.3
        out.append({
            "id": cid(g("link")),
            "title": g("plainTitle") or title_full,
            "url": norm_url(g("link")),
            "source": source,
            "image": g("imageurl"),
            "summary": strip_tags(g("description"))[:300],
            "price": "免費" if free else price,
            "hints": [x for x in genre if not x.startswith("$") and "Off" not in x and x != "Free"],
            "created": created.isoformat() if created else None,
            "score": round(score, 1),
        })
    return out


def hacker_news() -> list[dict]:
    since = int((NOW - timedelta(days=7)).timestamp())
    url = ("https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&hitsPerPage=100"
           f"&numericFilters=created_at_i>{since},points>=8&query=game")
    hits = json.loads(fetch(url))["hits"]
    out = []
    for h in hits:
        link = h.get("url") or ""
        title = re.sub(r"^Show HN:\s*", "", h.get("title") or "")
        if not link or "github.com" in link or not GAME_WORDS.search(title + " " + (h.get("story_text") or "")):
            continue
        created = datetime.fromtimestamp(h["created_at_i"], timezone.utc)
        out.append({
            "id": cid(link), "title": title, "url": norm_url(link), "source": "Hacker News",
            "image": "", "summary": strip_tags(h.get("story_text") or "")[:300], "price": "免費",
            "hints": [], "created": created.isoformat(),
            "score": round(35 + min(h.get("points", 0), 300) / 6 - age_days(created), 1),
            "discussion": f"https://news.ycombinator.com/item?id={h['objectID']}",
        })
    return out


def reddit() -> list[dict]:
    d = json.loads(fetch("https://www.reddit.com/r/WebGames/top.json?t=week&limit=50"))
    out = []
    for c in d["data"]["children"]:
        p = c["data"]
        link = p.get("url_overridden_by_dest") or ""
        if not link or "reddit.com" in link or p.get("over_18"):
            continue
        created = datetime.fromtimestamp(p["created_utc"], timezone.utc)
        out.append({
            "id": cid(link), "title": p["title"], "url": norm_url(link), "source": "Reddit r/WebGames",
            "image": "", "summary": "", "price": "免費", "hints": [p.get("link_flair_text") or ""],
            "created": created.isoformat(),
            "score": round(30 + min(p.get("ups", 0), 600) / 15 - age_days(created), 1),
            "discussion": "https://www.reddit.com" + p["permalink"],
        })
    return out


def manual() -> list[dict]:
    f = DATA / "manual.txt"
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("http"):
            out.append({"id": cid(line), "title": "", "url": norm_url(line), "source": "手動加入",
                        "image": "", "summary": "", "price": "", "hints": [],
                        "created": NOW.isoformat(), "score": 100})  # manual picks go first
    return out


SOURCES = [
    ("itch.io 新晉熱門", lambda: itch("new-and-popular", "itch.io 新晉熱門", POPULAR_MAX_AGE, 55)),
    ("itch.io 最新", lambda: itch("newest", "itch.io 最新", NEWEST_MAX_AGE, 15)),
    ("Hacker News", hacker_news),
    ("Reddit", reddit),
    ("manual", manual),
]


def main() -> None:
    DATA.mkdir(exist_ok=True)
    old = {c["id"]: c for c in json.loads(OUT.read_text(encoding="utf-8"))} if OUT.exists() else {}
    found: dict[str, dict] = {}
    for name, fn in SOURCES:
        try:
            items = fn()
            print(f"[ok]   {name}: {len(items)}")
        except Exception as e:  # one broken source must not stop the run
            print(f"[skip] {name}: {e}")
            continue
        dropped = [c for c in items if unsafe_reason(c["url"])]
        if dropped:
            print(f"       {len(dropped)} dropped: not https or not on a trusted site")
        for c in items:
            if unsafe_reason(c["url"]):
                continue
            prev = found.get(c["id"])
            if prev:  # seen on two sources -> stronger signal
                prev["score"] = round(max(prev["score"], c["score"]) + 10, 1)
                prev.setdefault("also", []).append(c["source"])
            else:
                found[c["id"]] = c
        time.sleep(1)

    for k, c in found.items():
        if re.search(r"[一-鿿]", c["title"]) and not re.search(r"[぀-ヿ]", c["title"]):
            c["score"] = round(c["score"] + 8, 1)  # Chinese-language games suit an HK/TW audience
        c["first_seen"] = old.get(k, {}).get("first_seen", NOW.isoformat())
        old[k] = {**old.get(k, {}), **c}

    keep = [c for c in old.values()
            if age_days(datetime.fromisoformat(c["first_seen"])) <= KEEP_DAYS and not unsafe_reason(c["url"])]
    keep.sort(key=lambda c: c["score"], reverse=True)
    OUT.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(found)} found this run, {len(keep)} in queue -> {OUT.relative_to(ROOT)}")
    for c in keep[:8]:
        print(f"  {c['score']:>6}  {c['title'][:50]:<50}  {c['source']}")


if __name__ == "__main__":
    main()
