"""Build the static site from content/reviews/*.json into dist/.

Env:
  SITE_URL   full address of the site, default https://webplayland.pages.dev (Cloudflare)
  BASE_PATH  path the site is served under, e.g. /  (default "/")
Run:  python scripts/build.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime, timezone
from html import escape as e
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from discover import host_label, unsafe_reason  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = "網頁遊"
TAGLINE = "每日精選最新網頁遊戲・打開瀏覽器就玩"
SITE_URL = os.environ.get("SITE_URL", "https://webplayland.pages.dev").rstrip("/")
BASE = "/" + os.environ.get("BASE_PATH", "/").strip("/") + "/"
BASE = BASE.replace("//", "/")


def load() -> list[dict]:
    items = []
    for p in sorted((ROOT / "content" / "reviews").glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("status") not in ("published", "demo"):
            continue
        reason = unsafe_reason(r["url"], r.get("personal", False))
        if reason:  # never link to a game that fails the safety check
            print(f"not shown: {p.name}: {reason}")
            continue
        items.append(r)
    if sum(r["status"] == "published" for r in items) >= 3:  # real reviews take over from the demos
        items = [r for r in items if r["status"] == "published"]
    items.sort(key=lambda r: (r["date"], r["slug"]), reverse=True)
    return items


def img_src(image: str, absolute: bool = False) -> str:
    """A cover image: a web address, or a file of ours under static/ (e.g. covers/x.jpg)."""
    if not image or image.startswith("http"):
        return image
    return f"{SITE_URL}/{image}" if absolute else f"{BASE}{image}"


def cover(r: dict) -> str:
    """Inline style for a cover: the game's image, or a gradient when it has none."""
    if r.get("image"):
        return f"background-image:url('{e(img_src(r['image']))}')"
    return "background-image:linear-gradient(135deg,#ff5d73,#6ad7ff)"


def page(title: str, body: str, desc: str = TAGLINE, image: str = "", path: str = "") -> str:
    full = f"{title}｜{SITE}" if title != SITE else f"{SITE}｜{TAGLINE}"
    og_img = f'<meta property="og:image" content="{e(img_src(image, absolute=True))}">' if image else ""
    return f"""<!doctype html>
<html lang="zh-Hant" data-base="{BASE}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{'<meta name="robots" content="noindex,nofollow">' if path.startswith("admin") else ""}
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
  <a class="logo" href="{BASE}"><span class="mark">遊</span><span>{SITE}<br><small>WEBPLAYLAND</small></span></a>
  <nav><a href="{BASE}">最新遊戲</a><a href="{BASE}about/">關於</a><a href="{BASE}feed.xml">RSS</a></nav>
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
    b = '<span class="demo">示範</span>' if r.get("status") == "demo" else ""
    if r.get("personal"):
        b += ' <span class="personal" title="遊戲放在開發者自己的網站">個人網站</span>'
    return b


def card(r: dict) -> str:
    text = " ".join([r["title_zh"], r["title_original"], r["one_liner"], " ".join(r.get("tags", []))]).lower()
    return f"""<a class="card" href="{BASE}r/{r['slug']}/" data-genre="{e(r['genre'])}" data-text="{e(text)}">
  <div class="cover" style="{cover(r)}"></div>
  <div class="body">
    <h3>{e(r['title_zh'])}</h3>
    <p>{e(r['one_liner'])}</p>
    <div class="meta"><span class="tag">{e(r['genre'])}</span>{demo_badge(r)}<span style="margin-left:auto">{r['date'][5:].replace('-', '/')}</span></div>
  </div>
</a>"""


def index(items: list[dict]) -> str:
    if not items:
        return page(SITE, '<p class="empty">第一批遊戲簡介準備中，請稍後再來。</p>')
    f = items[0]
    genres = ["全部"] + sorted({r["genre"] for r in items})
    chips = "".join(f'<button class="chip{" on" if g == "全部" else ""}" data-genre="{e(g)}">{e(g)}</button>' for g in genres)
    body = f"""<section class="hero">
  <h1>今日<em>即開即玩</em>的新遊戲</h1>
  <p>我們每天從 itch.io、Hacker News 等地方搜羅最新上架的網頁遊戲，逐一寫成簡介。不用下載、不用安裝，手機電腦都能玩。</p>
</section>
<a class="feature" href="{BASE}r/{f['slug']}/">
  <div class="cover" style="{cover(f)}"></div>
  <div class="body">
    <span class="verdict">最新上架</span> {demo_badge(f)}
    <h2>{e(f['title_zh'])}</h2>
    <p class="oneliner" style="margin:0 0 12px">{e(f['one_liner'])}</p>
    <span class="tag">{e(f['genre'])}</span> <small style="color:var(--muted)">{e(f['devices'])}・{e(f['play_time'])}</small>
  </div>
</a>
<div class="tools">{chips}<input id="q" class="search" type="search" placeholder="搜尋遊戲…" aria-label="搜尋遊戲"></div>
<div class="listbar"><span id="count"></span><label>每頁顯示 <select id="size" aria-label="每頁顯示數量"><option>20</option><option>50</option><option>100</option></select> 個</label></div>
<div class="grid" id="grid">{''.join(card(r) for r in items)}</div>
<p class="empty" id="empty" style="display:none">找不到相關遊戲。</p>
<nav class="pager" id="pager" aria-label="分頁"></nav>"""
    return page(SITE, body, image=f["image"])


def personal_note(r: dict) -> str:
    if not r.get("personal"):
        return ""
    return ("<p class=\"warn\"><b>個人網站</b>這個遊戲放在開發者自己的網站，沒有經過大型遊戲平台審核。"
            "本站已檢查連結使用 https 加密、不在已知的惡意或詐騙網站名單上、網頁不要求密碼或信用卡資料，"
            "但無法保證完全安全。遊玩時請勿下載任何檔案，也不要輸入密碼或個人資料。</p>")


def review_page(r: dict, items: list[dict]) -> str:
    paras = "".join(f"<p>{e(p)}</p>" for p in r["body"])
    tags = " ".join(f'<span class="tag">{e(t)}</span>' for t in r.get("tags", []))
    related = [x for x in items if x["slug"] != r["slug"] and x["genre"] == r["genre"]][:3] \
        or [x for x in items if x["slug"] != r["slug"]][:3]
    disc = f'・<a href="{e(r["discussion"])}" rel="noopener" target="_blank" style="text-decoration:underline">原討論串</a>' if r.get("discussion") else ""
    body = f"""<section class="review-head">
  <div class="cover" style="{cover(r)}"></div>
  <div>
    <span class="tag">{e(r['genre'])}</span> {demo_badge(r)}
    <h1>{e(r['title_zh'])}</h1>
    <div class="orig">{e(r['title_original'])}</div>
    <p class="oneliner">{e(r['one_liner'])}</p>
    <a class="btn" href="{e(r['url'])}" rel="noopener" target="_blank">▶ 立即試玩</a>
  </div>
</section>
<div class="article">
  <div class="facts">
    <div class="fact"><b>價格</b>{e(r.get('price') or '—')}</div>
    <div class="fact"><b>裝置</b>{e(r['devices'])}</div>
    <div class="fact"><b>遊玩時間</b>{e(r['play_time'])}</div>
    <div class="fact"><b>語言</b>{e(r['languages'])}</div>
    <div class="fact"><b>架設平台</b>{e(host_label(r['url']))}</div>
  </div>
  {personal_note(r)}
  <h2>遊戲簡介</h2>
  {paras}
  <h2>怎樣玩</h2>
  <p>{e(r['how_to_play'])}</p>
  <p>{tags}</p>
  <p class="note">發佈於 {r['date']}・發現自 {e(r['source'])}{disc}<br>
  本文根據遊戲官方頁面資料整理，實際內容以遊戲本身為準。遊戲由第三方開發者提供，連結會開啟外部網站。</p>
</div>
<section class="related"><h2>更多遊戲</h2><div class="grid">{''.join(card(x) for x in related)}</div></section>"""
    return page(r["title_zh"], body, desc=r["one_liner"], image=r["image"], path=f"r/{r['slug']}/")


REPO = os.environ.get("GITHUB_REPOSITORY", "TobikageN/jiwanzhi")


def admin(items: list[dict]) -> str:
    """Unlisted page for the site owner: every game with its code and a way to take it down."""
    action = f"https://github.com/{REPO}/actions/workflows/admin.yml"
    rows = "".join(f"""<li data-text="{e((r['slug'] + ' ' + r['title_zh'] + ' ' + r['title_original']).lower())}">
  <div class="thumb" style="{cover(r)}"></div>
  <div class="info"><a href="{BASE}r/{r['slug']}/" target="_blank">{e(r['title_zh'])}</a>
    <small>{r['date']}・{e(host_label(r['url']))}{'・個人網站' if r.get('personal') else ''}</small>
    <code>{e(r['slug'])}</code></div>
  <button type="button" class="copy" data-slug="{e(r['slug'])}">複製代號</button>
</li>""" for r in items)
    body = f"""<section class="admin">
<h1>管理遊戲</h1>
<p>這一頁不會出現在網站選單和搜尋器上。下架或重新上架要在 GitHub 進行，只有這個網站的 GitHub 帳戶（及你授權的人）才可以操作。</p>
<ol class="steps">
  <li>在下面找到遊戲，按「複製代號」。</li>
  <li>按 <a class="btn small" href="{action}" target="_blank" rel="noopener">開啟 GitHub 管理</a>，登入 GitHub。</li>
  <li>按右邊的「Run workflow」，「要做甚麼」揀「下架」，把代號貼在「遊戲代號」，再按綠色的「Run workflow」。</li>
  <li>大約 1 至 2 分鐘後，遊戲會從網站消失。要放回，同樣步驟揀「重新上架」；揀「列出已下架」可以查看所有已下架的遊戲。</li>
</ol>
<input id="aq" class="search" type="search" placeholder="搜尋遊戲名稱或代號…" aria-label="搜尋遊戲" style="max-width:none;margin:8px 0 14px">
<p class="muted">目前上架：{len(items)} 個</p>
<ul class="admin-list" id="alist">{rows}</ul>
</section>
<script>
document.getElementById("aq").addEventListener("input", function () {{
  var q = this.value.trim().toLowerCase();
  document.querySelectorAll("#alist li").forEach(function (li) {{
    li.style.display = !q || li.dataset.text.indexOf(q) !== -1 ? "" : "none";
  }});
}});
document.querySelectorAll(".copy").forEach(function (b) {{
  b.addEventListener("click", function () {{
    var done = function () {{ b.textContent = "已複製 ✓"; setTimeout(function () {{ b.textContent = "複製代號"; }}, 1500); }};
    if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.slug).then(done, function () {{ prompt("代號：", b.dataset.slug); }});
    else prompt("代號：", b.dataset.slug);
  }});
}});
</script>"""
    return page("管理遊戲", body, path="admin/")


def about() -> str:
    body = f"""<div class="article" style="padding-top:30px">
<h1 style="font:900 34px var(--serif)">關於{SITE}</h1>
<p>{SITE}專門介紹「打開瀏覽器就能玩」的網頁遊戲（HTML5／Web 遊戲）。每天我們會自動搜羅 itch.io、Hacker News 等平台上剛推出或人氣急升的新遊戲，篩走非遊戲、成人內容和無法直接在瀏覽器玩的作品，再以繁體中文介紹遊戲的內容和玩法。</p>
<h2>簡介怎樣寫？</h2>
<p>每篇簡介只根據遊戲官方頁面的文字和圖片，客觀介紹遊戲是甚麼、怎樣玩、支援甚麼裝置和語言，不作評分或評論。好不好玩，就留給你親自試試。</p>
<h2>遊戲從哪裏來？</h2>
<p>大部分遊戲來自 itch.io 等大型遊戲平台。另外，我們也會收錄個人開發者放在自己網站的遊戲，例如放在 GitHub Pages 或 Cloudflare 的作品；這類遊戲會標示「個人網站」，並在每篇簡介列出架設平台。收錄前會檢查連結使用 https 加密、不在已知的惡意或詐騙網站名單上、網頁不要求密碼或信用卡資料，也不會直接下載檔案。不過個人網站沒有平台審核，遊玩時請勿下載檔案或輸入密碼。</p>
<h2>版權說明</h2>
<p>遊戲版權屬各開發者所有，本站只作介紹及連結，不轉載遊戲檔案。</p>
<h2>開發者想被介紹？</h2>
<p>只要你的遊戲可以在瀏覽器直接玩，並在 itch.io 上架，就有機會被我們發現。</p>
</div>"""
    return page("關於", body, path="about/")


def feed(items: list[dict]) -> str:
    def rfc(d: str) -> str:
        return datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).strftime("%a, %d %b %Y 00:00:00 +0000")
    entries = "".join(f"""<item><title>{e(r['title_zh'])}</title><link>{SITE_URL}/r/{r['slug']}/</link>
<guid>{SITE_URL}/r/{r['slug']}/</guid><pubDate>{rfc(r['date'])}</pubDate><description>{e(r['one_liner'])}</description></item>""" for r in items[:30])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{SITE}</title><link>{SITE_URL}/</link><description>{TAGLINE}</description><language>zh-Hant</language>{entries}</channel></rss>"""


def sitemap(items: list[dict]) -> str:
    urls = [f"{SITE_URL}/", f"{SITE_URL}/about/"] + [f"{SITE_URL}/r/{r['slug']}/" for r in items]
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + \
        "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"


def manifest() -> str:
    return json.dumps({
        "name": f"{SITE}｜最新網頁遊戲介紹", "short_name": SITE, "lang": "zh-Hant",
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
    write("admin/index.html", admin(items))
    # Cloudflare Pages serves this for unknown links, including games taken down.
    write("404.html", page("找不到這一頁", f"""<div class="article" style="padding-top:30px">
<h1 style="font:900 34px var(--serif)">找不到這一頁</h1>
<p>這個連結不存在，或者遊戲已經下架。</p>
<p><a class="btn" href="{BASE}">返回首頁</a></p></div>"""))
    for r in items:
        write(f"r/{r['slug']}/index.html", review_page(r, items))
    write("feed.xml", feed(items))
    write("sitemap.xml", sitemap(items))
    write("robots.txt", f"User-agent: *\nDisallow: {BASE}admin/\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write("manifest.webmanifest", manifest())
    write("sw.js", service_worker())
    write(".nojekyll", "")
    print(f"Built {len(items)} review page(s) -> dist/")


if __name__ == "__main__":
    main()
