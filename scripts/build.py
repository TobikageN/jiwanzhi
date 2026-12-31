"""Build the static site from content/reviews/*.json into dist/.

Env:
  SITE_URL   full address of the site, e.g. https://you.github.io/jiwanzhi  (for RSS/sitemap)
  BASE_PATH  path the site is served under, e.g. /jiwanzhi/  (default "/")
Run:  python scripts/build.py
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = "即玩誌"
TAGLINE = "每日精選最新網頁遊戲・打開瀏覽器就玩"
SITE_URL = os.environ.get("SITE_URL", "https://example.github.io").rstrip("/")
BASE = "/" + os.environ.get("BASE_PATH", "/").strip("/") + "/"
BASE = BASE.replace("//", "/")


def load() -> list[dict]:
    items = []
    for p in sorted((ROOT / "content" / "reviews").glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("status") in ("published", "demo"):
            items.append(r)
    if sum(r["status"] == "published" for r in items) >= 3:  # real reviews take over from the demos
        items = [r for r in items if r["status"] == "published"]
    items.sort(key=lambda r: (r["date"], r["score"]), reverse=True)
    return items


def cover(r: dict) -> str:
    """Inline style for a cover: the game's image, or a gradient when it has none."""
    if r.get("image"):
        return f"background-image:url('{e(r['image'])}')"
    return "background-image:linear-gradient(135deg,#ff5d73,#6ad7ff)"


def vclass(v: str) -> str:
    return {"強烈推介": "", "值得一試": "v2"}.get(v, "v3")


def page(title: str, body: str, desc: str = TAGLINE, image: str = "", path: str = "") -> str:
    full = f"{title}｜{SITE}" if title != SITE else f"{SITE}｜{TAGLINE}"
    og_img = f'<meta property="og:image" content="{e(image)}">' if image else ""
    return f"""<!doctype html>
<html lang="zh-Hant" data-base="{BASE}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(full)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}/{path}">
{og_img}
<meta name="theme-color" content="#0e1020">
<link rel="icon" href="{BASE}icon.svg" type="image/svg+xml">
<link rel="manifest" href="{BASE}manifest.webmanifest">
<link rel="alternate" type="application/rss+xml" title="{SITE}" href="{BASE}feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700;900&family=Noto+Serif+TC:wght@700;900&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}style.css">
</head>
<body>
<header class="top"><div class="wrap">
  <a class="logo" href="{BASE}"><span class="mark">即</span><span>{SITE}<br><small>PLAY NOW</small></span></a>
  <nav><a href="{BASE}">最新評測</a><a href="{BASE}about/">關於</a><a href="{BASE}feed.xml">RSS</a></nav>
</div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
  <span>© {datetime.now().year} {SITE}・{TAGLINE}</span>
  <span>遊戲版權屬各開發者所有，本站只作介紹及連結。</span>
</div></footer>
<script src="{BASE}app.js" defer></script>
</body>
</html>"""


def demo_badge(r: dict) -> str:
    return '<span class="demo">示範</span>' if r.get("status") == "demo" else ""


def card(r: dict) -> str:
    text = " ".join([r["title_zh"], r["title_original"], r["one_liner"], " ".join(r.get("tags", []))]).lower()
    return f"""<a class="card" href="{BASE}r/{r['slug']}/" data-genre="{e(r['genre'])}" data-text="{e(text)}">
  <div class="cover" style="{cover(r)}"><span class="score">{r['score']:.1f}</span></div>
  <div class="body">
    <h3>{e(r['title_zh'])}</h3>
    <p>{e(r['one_liner'])}</p>
    <div class="meta"><span class="tag">{e(r['genre'])}</span><span class="verdict {vclass(r['verdict'])}">{e(r['verdict'])}</span>{demo_badge(r)}<span style="margin-left:auto">{r['date'][5:].replace('-', '/')}</span></div>
  </div>
</a>"""


def index(items: list[dict]) -> str:
    if not items:
        return page(SITE, '<p class="empty">第一批評測準備中，請稍後再來。</p>')
    f = items[0]
    genres = ["全部"] + sorted({r["genre"] for r in items})
    chips = "".join(f'<button class="chip{" on" if g == "全部" else ""}" data-genre="{e(g)}">{e(g)}</button>' for g in genres)
    body = f"""<section class="hero">
  <h1>今日<em>即開即玩</em>的新遊戲</h1>
  <p>我們每天從 itch.io、Hacker News 等地方搜羅最新上架的網頁遊戲，挑出值得玩的寫成評測。不用下載、不用安裝，手機電腦都能玩。</p>
</section>
<a class="feature" href="{BASE}r/{f['slug']}/">
  <div class="cover" style="{cover(f)}"></div>
  <div class="body">
    <span class="verdict {vclass(f['verdict'])}">今日焦點・{e(f['verdict'])}</span> {demo_badge(f)}
    <h2>{e(f['title_zh'])}</h2>
    <p class="oneliner" style="margin:0 0 10px">{e(f['one_liner'])}</p>
    <div class="scorebox"><div class="ring" style="--p:{f['score']*10:.0f}"><span>{f['score']:.1f}</span></div>
    <div><span class="tag">{e(f['genre'])}</span><br><small style="color:var(--muted)">{e(f['devices'])}・{e(f['play_time'])}</small></div></div>
  </div>
</a>
<div class="tools">{chips}<input id="q" class="search" type="search" placeholder="搜尋遊戲…" aria-label="搜尋遊戲"></div>
<div class="grid" id="grid">{''.join(card(r) for r in items)}</div>
<p class="empty" id="empty" style="display:none">找不到相關遊戲。</p>"""
    return page(SITE, body, image=f["image"])


def review_page(r: dict, items: list[dict]) -> str:
    paras = "".join(f"<p>{e(p)}</p>" for p in r["body"])
    pros = "".join(f"<li>{e(x)}</li>" for x in r["pros"])
    cons = "".join(f"<li>{e(x)}</li>" for x in r["cons"])
    tags = " ".join(f'<span class="tag">{e(t)}</span>' for t in r.get("tags", []))
    related = [x for x in items if x["slug"] != r["slug"] and x["genre"] == r["genre"]][:3] \
        or [x for x in items if x["slug"] != r["slug"]][:3]
    disc = f'・<a href="{e(r["discussion"])}" rel="noopener" target="_blank" style="text-decoration:underline">原討論串</a>' if r.get("discussion") else ""
    body = f"""<section class="review-head">
  <div class="cover" style="{cover(r)}"></div>
  <div>
    <span class="verdict {vclass(r['verdict'])}">{e(r['verdict'])}</span> <span class="tag">{e(r['genre'])}</span> {demo_badge(r)}
    <h1>{e(r['title_zh'])}</h1>
    <div class="orig">{e(r['title_original'])}</div>
    <p class="oneliner">{e(r['one_liner'])}</p>
    <div class="scorebox"><div class="ring" style="--p:{r['score']*10:.0f}"><span>{r['score']:.1f}</span></div>
      <div><b>推介指數</b><br><small style="color:var(--muted)">滿分 10 分</small></div></div>
    <a class="btn" href="{e(r['url'])}" rel="noopener" target="_blank">▶ 立即試玩</a>
  </div>
</section>
<div class="article">
  <div class="facts">
    <div class="fact"><b>價格</b>{e(r.get('price') or '—')}</div>
    <div class="fact"><b>裝置</b>{e(r['devices'])}</div>
    <div class="fact"><b>遊玩時間</b>{e(r['play_time'])}</div>
    <div class="fact"><b>語言</b>{e(r['languages'])}</div>
  </div>
  <h2>評測</h2>
  {paras}
  <h2>怎樣玩</h2>
  <p>{e(r['how_to_play'])}</p>
  <h2>優點與缺點</h2>
  <div class="pc"><div class="pros"><h3>＋ 優點</h3><ul>{pros}</ul></div><div class="cons"><h3>－ 缺點</h3><ul>{cons}</ul></div></div>
  <h2>適合誰玩</h2>
  <p>{e(r['best_for'])}</p>
  <p>{tags}</p>
  <p class="note">發佈於 {r['date']}・發現自 {e(r['source'])}{disc}<br>
  本文由 AI 根據遊戲官方頁面資料整理撰寫，並經本站篩選；實際玩法以遊戲本身為準。遊戲由第三方開發者提供，連結會開啟外部網站。</p>
</div>
<section class="related"><h2>你可能也喜歡</h2><div class="grid">{''.join(card(x) for x in related)}</div></section>"""
    return page(r["title_zh"], body, desc=r["one_liner"], image=r["image"], path=f"r/{r['slug']}/")


def about() -> str:
    body = f"""<div class="article" style="padding-top:30px">
<h1 style="font:900 34px var(--serif)">關於{SITE}</h1>
<p>{SITE}專門介紹「打開瀏覽器就能玩」的網頁遊戲（HTML5／Web 遊戲）。每天我們會自動搜羅 itch.io、Hacker News 等平台上剛推出或人氣急升的新遊戲，篩走非遊戲、成人內容和無法直接在瀏覽器玩的作品，再為值得一玩的寫成繁體中文評測。</p>
<h2>推介指數怎樣計？</h2>
<p>推介指數（1–10 分）綜合遊戲頁面所呈現的完成度、創意和吸引力。<b>強烈推介</b>是我們最想你立即試的；<b>值得一試</b>有亮點但未必人人喜歡；<b>普通</b>則適合特別喜歡該類型的玩家。</p>
<h2>AI 協作說明</h2>
<p>評測由 AI 根據遊戲官方頁面的文字和圖片撰寫，所以會清楚標明不確定的地方。遊戲版權屬各開發者所有，本站只作介紹及連結，不轉載遊戲檔案。</p>
<h2>開發者想被介紹？</h2>
<p>只要你的遊戲可以在瀏覽器直接玩，並在 itch.io 上架，就有機會被我們發現。</p>
</div>"""
    return page("關於", body, path="about/")


def feed(items: list[dict]) -> str:
    def rfc(d: str) -> str:
        return datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).strftime("%a, %d %b %Y 00:00:00 +0000")
    entries = "".join(f"""<item><title>{e(r['title_zh'])}（{r['score']:.1f} 分）</title><link>{SITE_URL}/r/{r['slug']}/</link>
<guid>{SITE_URL}/r/{r['slug']}/</guid><pubDate>{rfc(r['date'])}</pubDate><description>{e(r['one_liner'])}</description></item>""" for r in items[:30])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{SITE}</title><link>{SITE_URL}/</link><description>{TAGLINE}</description><language>zh-Hant</language>{entries}</channel></rss>"""


def sitemap(items: list[dict]) -> str:
    urls = [f"{SITE_URL}/", f"{SITE_URL}/about/"] + [f"{SITE_URL}/r/{r['slug']}/" for r in items]
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + \
        "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"


def manifest() -> str:
    return json.dumps({
        "name": f"{SITE}｜最新網頁遊戲評測", "short_name": SITE, "lang": "zh-Hant",
        "start_url": BASE, "scope": BASE, "display": "standalone",
        "background_color": "#0e1020", "theme_color": "#0e1020",
        "icons": [{"src": f"{BASE}icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}],
    }, ensure_ascii=False, indent=1)


def service_worker() -> str:
    # Network first, cache as fallback: always fresh, still opens offline.
    return """const C = "jwz-v1";
self.addEventListener("install", e => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || !e.request.url.startsWith(self.location.origin)) return;
  e.respondWith(fetch(e.request).then(r => {
    const copy = r.clone(); caches.open(C).then(c => c.put(e.request, copy)); return r;
  }).catch(() => caches.match(e.request)));
});"""


def write(rel: str, text: str) -> None:
    p = DIST / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def main() -> None:
    items = load()
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "static", DIST)
    write("index.html", index(items))
    write("about/index.html", about())
    for r in items:
        write(f"r/{r['slug']}/index.html", review_page(r, items))
    write("feed.xml", feed(items))
    write("sitemap.xml", sitemap(items))
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write("manifest.webmanifest", manifest())
    write("sw.js", service_worker())
    write(".nojekyll", "")
    print(f"Built {len(items)} review page(s) -> dist/")


if __name__ == "__main__":
    main()
