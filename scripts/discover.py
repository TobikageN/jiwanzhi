"""Find newly launched browser (HTML5/web) games and rank them.

Sources (all public, no login):
  1. itch.io "New & Popular" web games  -> best signal (new AND getting plays)
  2. itch.io "Newest" web games          -> high volume, low signal
  3. Hacker News "Show HN" posts about games (Algolia API)
  4. PTT (C_Chat searches for 網頁遊戲 / 網頁版, and the GameDesign board) - Taiwan
  5. HKGolden 高登討論區 遊戲台 - Hong Kong
     (4 and 5 are marked "region": "港台" and come first among personal-site games;
      LIHKG and Dcard block automated reading, Reddit is not used)
  6. data/manual.txt  -> any URL you paste in yourself, one per line (may be a personal site)

Safety: itch.io games are kept only if they are https links on trusted sites
(data/trusted_domains.txt). Links from Hacker News, PTT, HKGolden and data/manual.txt may also be
on a developer's own site ("personal site"), if they pass the blocklist check in
unsafe_reason() and the extra page checks in page_info().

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
# Games found automatically are listed only if hosted on these sites (or their subdomains).
# Edit data/trusted_domains.txt to add or remove sites, one per line.
DEFAULT_TRUSTED = ["itch.io", "newgrounds.com", "poki.com", "crazygames.com", "js13kgames.com"]

# Games on a developer's own site ("personal site" entries) are only taken from links
# added by hand to data/manual.txt, and must pass the extra checks in page_info().
SHARED_HOSTS = {
    "github.io": "GitHub Pages", "pages.dev": "Cloudflare Pages", "workers.dev": "Cloudflare Workers",
    "netlify.app": "Netlify", "vercel.app": "Vercel", "gitlab.io": "GitLab Pages",
    "web.app": "Firebase", "firebaseapp.com": "Firebase", "glitch.me": "Glitch",
    "tcloudbase.com": "騰訊雲", "patch.gg": "patch.gg",
}
# Free malware / phishing / scam domain lists (no key needed), refreshed once a day.
BLOCKLISTS = [f"https://raw.githubusercontent.com/blocklistproject/Lists/master/alt-version/{n}-nl.txt"
              for n in ("malware", "phishing", "scam")]
DOWNLOAD_EXT = re.compile(r"\.(exe|msi|apk|dmg|pkg|bat|cmd|scr|jar|zip|rar|7z)(\?|#|$)", re.I)


def host_of(url: str) -> str:
    m = re.match(r"^https?://([^/:?#]+)", url.strip(), re.I)
    return m.group(1).lower() if m else ""


def _under(host: str, domains) -> str | None:
    return next((d for d in domains if host == d or host.endswith("." + d)), None)


def trusted_domains() -> list[str]:
    f = DATA / "trusted_domains.txt"
    if not f.exists():
        return DEFAULT_TRUSTED
    lines = [x.strip().lower() for x in f.read_text(encoding="utf-8").splitlines()]
    return [x for x in lines if x and not x.startswith("#")]


def is_trusted(url: str) -> bool:
    return bool(_under(host_of(url), trusted_domains()))


def host_label(url: str) -> str:
    """Where the game is hosted, in words for readers: 'itch.io', 'GitHub Pages', or the site's own domain."""
    host = host_of(url)
    d = _under(host, trusted_domains())
    if d:
        return d
    d = _under(host, SHARED_HOSTS)
    if d:
        return SHARED_HOSTS[d]
    return f"開發者自設網站（{host.removeprefix('www.')}）"


_blocked: set[str] | None = None


def _blocklist() -> set[str]:
    """All domains on the lists, loaded once per run (downloaded at most once a day)."""
    global _blocked
    if _blocked is None:
        cache = DATA / ".cache"
        cache.mkdir(exist_ok=True)
        _blocked = set()
        for url in BLOCKLISTS:
            f = cache / url.rsplit("/", 1)[1]
            if not f.exists() or time.time() - f.stat().st_mtime > 86400:
                try:
                    f.write_bytes(fetch(url, timeout=120))
                except Exception as e:
                    if not f.exists():
                        raise RuntimeError(f"blocklist unavailable: {e}")
            with f.open(encoding="utf-8", errors="replace") as fh:
                _blocked.update(line.strip().lower() for line in fh if line[:1] not in "#\n")
    return _blocked


def blocklisted(host: str) -> bool:
    """True if the host or any parent domain is on a malware, phishing or scam list."""
    parts = host.split(".")
    return any(".".join(parts[i:]) in _blocklist() for i in range(len(parts) - 1))


def unsafe_reason(url: str, personal: bool = False) -> str | None:
    """Why a game link must not be listed, or None if it passes.

    personal=True allows a developer's own site (links added by hand), which must
    then not be on a malware/phishing/scam list."""
    m = re.match(r"^(https?)://([^/:?#]+)", url.strip(), re.I)
    if not m:
        return "not a web link"
    if m.group(1).lower() != "https":
        return "not https"
    if is_trusted(url):
        return None
    if not personal:
        return f"site not on the trusted list ({host_of(url)})"
    if DOWNLOAD_EXT.search(url):
        return "link is a file download"
    if blocklisted(host_of(url)):
        return f"site is on a malware, phishing or scam list ({host_of(url)})"
    return None


def page_info(url: str) -> tuple[str, str, str | None]:
    """Return (readable page text, og:image url, problem) for a game page.

    problem is None when the page looks safe and playable in the browser, else why not."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=25) as r:
        final = r.geturl()
        ctype = r.headers.get("Content-Type", "")
        dispo = r.headers.get("Content-Disposition", "")
        raw = r.read(3_000_000).decode("utf-8", "replace")
    img = ""
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', raw)
    if m:
        img = html.unescape(m.group(1))
    problem = None
    if "attachment" in dispo.lower() or "html" not in ctype.lower():
        problem = "link downloads a file instead of opening a web page"
    elif ".itch.io" in url.lower():
        # itch.io puts the in-browser game in an "html_embed" block; download-only pages have none.
        if "html_embed" not in raw:
            problem = "download only, not playable in the browser"
    elif not is_trusted(url):
        if not final.lower().startswith("https://"):
            problem = "page redirects to a non-https address"
        elif host_of(final) != host_of(url) and unsafe_reason(final, personal=True):
            problem = f"page redirects to an unsafe site ({host_of(final)})"
        elif re.search(r"<input[^>]+type=[\"']?password", raw, re.I):
            problem = "page asks for a password"
        elif re.search(r"cc-number|card-?number|cardnumber|\bcvv\b|\bcvc\b", raw, re.I):
            problem = "page asks for card details"
        elif re.search(r"(http-equiv=[\"']?refresh[^>]+|location(\.href)?\s*=\s*[\"'])[^\"'>]*" + DOWNLOAD_EXT.pattern, raw, re.I):
            problem = "page sends the player to a file download"
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", strip_tags(raw))
    return text[:7000], img, problem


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
            "personal": not is_trusted(link),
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
            "personal": not is_trusted(link),
            "image": "", "summary": "", "price": "免費", "hints": [p.get("link_flair_text") or ""],
            "created": created.isoformat(),
            "score": round(30 + min(p.get("ups", 0), 600) / 15 - age_days(created), 1),
            "discussion": "https://www.reddit.com" + p["permalink"],
        })
    return out


# ---------- Hong Kong / Taiwan forums ----------
# Posts where players and developers share web games they made; the game link is taken
# from the post itself. Social, video, app-store and Steam links are not games we list.
FORUM_MAX_AGE = 21
NOT_GAME_HOSTS = re.compile(
    r"(^|\.)(ptt\.cc|pttweb\.cc|imgur\.com|youtube\.com|youtu\.be|facebook\.com|fb\.watch|x\.com|"
    r"twitter\.com|instagram\.com|threads\.net|threads\.com|discord\.gg|discord\.com|play\.google\.com|"
    r"apps\.apple\.com|steampowered\.com|steamcommunity\.com|github\.com|hkgolden\.com|google\.com|"
    r"goo\.gl|wikipedia\.org|pixiv\.net|bilibili\.com|twitch\.tv|reddit\.com|gamer\.com\.tw|"
    r"lihkg\.com|patreon\.com|forms\.gle|bit\.ly|reurl\.cc|tinyurl\.com|medium\.com|linktr\.ee|"
    r"dcard\.tw|ettoday\.net|udn\.com|yahoo\.com|4gamers\.com\.tw|gnn\.gamer\.com\.tw|hk01\.com)$", re.I)
IMAGE_EXT = re.compile(r"\.(jpe?g|png|gif|webp|mp4|webm)(\?|#|$)", re.I)
FORUM_GAME_WORDS = re.compile(r"網頁|遊戲|小遊戲|html|web|試玩|game|自製|做咗|整咗|做了", re.I)


def game_link(body_html: str) -> str:
    """The first link in a post that could be a playable web game."""
    for u in re.findall(r"https?://[^\s\"'<>]+", html.unescape(body_html)):
        if IMAGE_EXT.search(u) or NOT_GAME_HOSTS.search(host_of(u)):
            continue
        return u
    return ""


def forum_item(link: str, title: str, source: str, body: str, created: datetime, base: float, discussion: str) -> dict:
    return {
        "id": cid(link), "title": title, "url": norm_url(link), "source": source,
        "personal": not is_trusted(link), "region": "港台",
        "image": "", "summary": body[:600], "price": "免費", "hints": [],
        "created": created.isoformat(), "score": round(base - age_days(created), 1),
        "discussion": discussion,
    }


def ptt() -> list[dict]:
    pages = ["https://www.ptt.cc/bbs/C_Chat/search?q=%E7%B6%B2%E9%A0%81%E9%81%8A%E6%88%B2",  # 網頁遊戲
             "https://www.ptt.cc/bbs/C_Chat/search?q=%E7%B6%B2%E9%A0%81%E7%89%88",            # 網頁版
             "https://www.ptt.cc/bbs/GameDesign/index.html"]
    posts = {}
    for page in pages:
        req = urllib.request.Request(page, headers={"User-Agent": UA, "Cookie": "over18=1"})
        raw = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
        for path, title in re.findall(r'<a href="(/bbs/[^"]+/M\.(?:\d+)\.A\.[0-9A-F]+\.html)">([^<]+)</a>', raw):
            title = html.unescape(title).strip()
            if title.startswith(("Re:", "Fw:", "[公告]", "[情報]", "[新聞]", "[請益]")) or not FORUM_GAME_WORDS.search(title):
                continue
            posts[path] = title
    out = []
    for path, title in posts.items():
        created = datetime.fromtimestamp(int(re.search(r"M\.(\d+)\.", path).group(1)), timezone.utc)
        if age_days(created) > FORUM_MAX_AGE:
            continue
        url = "https://www.ptt.cc" + path
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Cookie": "over18=1"})
        raw = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
        m = re.search(r'id="main-content"[^>]*>(.*?)(<span class="f2">※ 發信站|$)', raw, re.S)
        body_html = re.sub(r'(?s)<div class="article-metaline.*?</div>\s*</div>', " ", m.group(1) if m else "")
        link = game_link(body_html)
        if not link:
            continue
        pushes = raw.count('class="hl push-tag">推')
        body = re.sub(r"\s+", " ", strip_tags(body_html)).strip()
        board = path.split("/")[2]
        out.append(forum_item(link, re.sub(r"^\[[^\]]+\]\s*", "", title), f"PTT {board}", body,
                              created, 70 + min(pushes, 100) / 4, url))
        time.sleep(0.5)
    return out


def hkgolden() -> list[dict]:
    out = []
    for pg in (1, 2, 3):
        d = json.loads(fetch(f"https://api.hkgolden.com/v1/topics/GM/{pg}?limit=-1"))
        for t in d["data"]["list"]:
            created = datetime.fromtimestamp(t["messageDate"] / 1000, timezone.utc)
            if age_days(created) > FORUM_MAX_AGE or not re.search(r"網頁|html|web ?game|自製|做咗|整咗|試玩", t["title"], re.I):
                continue
            v = json.loads(fetch(f"https://api.hkgolden.com/v1/view/{t['id']}/1?limit=1"))["data"]
            link = game_link(v.get("content") or "")
            if not link:
                continue
            body = re.sub(r"\s+", " ", strip_tags((v.get("content") or "").replace("<br />", " "))).strip()
            out.append(forum_item(link, t["title"], "高登討論區 遊戲台", body, created,
                                  70 + min(t.get("totalReplies", 0), 100) / 4,
                                  f"https://forum.hkgolden.com/thread/{t['id']}/page/1"))
            time.sleep(0.5)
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
                        "personal": not is_trusted(line),
                        "image": "", "summary": "", "price": "", "hints": [],
                        "created": NOW.isoformat(), "score": 100})  # manual picks go first
    return out


SOURCES = [
    ("itch.io 新晉熱門", lambda: itch("new-and-popular", "itch.io 新晉熱門", POPULAR_MAX_AGE, 55)),
    ("itch.io 最新", lambda: itch("newest", "itch.io 最新", NEWEST_MAX_AGE, 15)),
    ("Hacker News", hacker_news),
    ("PTT", ptt),
    ("高登討論區", hkgolden),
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
        for c in items:
            reason = unsafe_reason(c["url"], c.get("personal", False))
            if reason:
                print(f"       dropped {c['url']}: {reason}")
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
            if age_days(datetime.fromisoformat(c["first_seen"])) <= KEEP_DAYS and not unsafe_reason(c["url"], c.get("personal", False))]
    keep.sort(key=lambda c: c["score"], reverse=True)
    OUT.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(found)} found this run, {len(keep)} in queue -> {OUT.relative_to(ROOT)}")
    for c in keep[:8]:
        print(f"  {c['score']:>6}  {c['title'][:50]:<50}  {c['source']}")


if __name__ == "__main__":
    main()
