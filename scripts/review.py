"""Write Traditional Chinese (HK/TW) reviews for the top new games with Claude.

Takes the best-ranked games from data/candidates.json that have no review yet,
reads each game's page (text + cover image), and asks Claude for a review.
Claude also screens each game: non-games, adult content, broken or not
browser-playable pages are skipped automatically, so nobody has to check them.

Env:
  ANTHROPIC_API_KEY   required
  REVIEWS_PER_RUN     how many new reviews per run (default 3)
  AUTO_PUBLISH        "1" (default) publishes at once; "0" saves as draft for you to approve
Run:  python scripts/review.py
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from discover import fetch, strip_tags  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "data" / "candidates.json"
SKIPPED = ROOT / "data" / "skipped.json"
REVIEWS = ROOT / "content" / "reviews"
MODEL = "claude-opus-5-5"
PER_RUN = int(os.environ.get("REVIEWS_PER_RUN", "3"))
AUTO_PUBLISH = os.environ.get("AUTO_PUBLISH", "1") == "1"

GENRES = ["動作", "解謎", "策略", "模擬", "角色扮演", "冒險", "休閒", "射擊", "競速", "音樂", "恐怖", "多人", "其他"]

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["skip", "skip_reason", "title_zh", "slug", "genre", "tags", "score", "verdict",
                 "one_liner", "body", "how_to_play", "pros", "cons", "best_for",
                 "devices", "play_time", "languages"],
    "properties": {
        "skip": {"type": "boolean"},
        "skip_reason": {"type": "string"},
        "title_zh": {"type": "string"},
        "slug": {"type": "string"},
        "genre": {"type": "string", "enum": GENRES},
        "tags": {"type": "array", "items": {"type": "string"}},
        "score": {"type": "number"},
        "verdict": {"type": "string", "enum": ["強烈推介", "值得一試", "普通", "略過"]},
        "one_liner": {"type": "string"},
        "body": {"type": "array", "items": {"type": "string"}},
        "how_to_play": {"type": "string"},
        "pros": {"type": "array", "items": {"type": "string"}},
        "cons": {"type": "array", "items": {"type": "string"}},
        "best_for": {"type": "string"},
        "devices": {"type": "string"},
        "play_time": {"type": "string"},
        "languages": {"type": "string"},
    },
}

SYSTEM = """你是「即玩誌」的遊戲編輯，為香港及台灣讀者介紹最新的網頁遊戲（瀏覽器即開即玩的 HTML5 / Web 遊戲）。

寫作要求：
- 全部使用繁體中文。用字要港台讀者都看得懂，避免簡體中文用語（例如用「影片」不用「視頻」、「品質」不用「質量」、「滑鼠」或「鼠標」皆可）。語氣輕鬆、像朋友推介，但具體，不要空泛形容詞。
- 你沒有親自玩過，只看了遊戲頁面的文字和封面圖。只寫頁面資料能支持的內容；不確定的事（例如難度、長度）用「看來」「據開發者介紹」等字眼，不要編造玩法細節。
- body 是 3 至 5 段正文，每段 60 至 140 字：先講遊戲是什麼、玩法核心，再講亮點與賣點，最後誰會喜歡。
- one_liner 是 30 字內的一句話推介。title_zh 是中文譯名（原名已是中文就照用；不適合翻譯就用原名）。
- slug 是英文小寫加連字號的網址名，例如 "fall-line-downhill"。
- score 是 1.0 至 10.0 的「推介指數」，反映頁面呈現的完成度、創意和吸引力；大部分遊戲應在 5.5 至 8.5 之間，不要全部給高分。
- devices 例如「電腦（鍵盤）」「手機及電腦」；languages 寫遊戲本身支援的語言。

篩選（skip = true 並在 skip_reason 說明）：不是遊戲（例如工具、模擬器、作業系統移植）、成人或色情內容、賭博、仇恨內容、頁面看來無法在瀏覽器直接玩、資料太少無法介紹。skip 為 true 時其他欄位可填空字串或空陣列。"""


def page_info(url: str) -> tuple[str, str]:
    """Return (readable page text, og:image url) for a game page."""
    raw = fetch(url).decode("utf-8", "replace")
    img = ""
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', raw)
    if m:
        img = html.unescape(m.group(1))
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", strip_tags(raw))
    return text[:7000], img


def write_review(client: anthropic.Anthropic, c: dict) -> dict | None:
    try:
        text, og = page_info(c["url"])
    except Exception as e:
        print(f"  page fetch failed: {e}")
        text, og = c.get("summary", ""), ""
    image = c.get("image") or og
    content: list[dict] = []
    if image.startswith("http"):
        content.append({"type": "image", "source": {"type": "url", "url": image}})
    content.append({"type": "text", "text": (
        f"遊戲名稱：{c['title']}\n網址：{c['url']}\n發現來源：{c['source']}\n"
        f"價格：{c.get('price', '')}\n分類提示：{', '.join(c.get('hints', []))}\n"
        f"簡介：{c.get('summary', '')}\n\n遊戲頁面內容：\n{text}\n\n"
        "請按格式寫評測（或判斷應否略過）。")})

    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        return {"skip": True, "skip_reason": "model declined"}
    raw = "".join(b.text for b in resp.content if b.type == "text")
    data = json.loads(raw)
    data["_image"] = image
    return data


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set - skipping review step.")
        return
    REVIEWS.mkdir(parents=True, exist_ok=True)
    done = {json.loads(p.read_text(encoding="utf-8")).get("candidate_id") for p in REVIEWS.glob("*.json")}
    skipped = json.loads(SKIPPED.read_text(encoding="utf-8")) if SKIPPED.exists() else {}
    queue = [c for c in json.loads(CANDIDATES.read_text(encoding="utf-8"))
             if c["id"] not in done and c["id"] not in skipped]

    client = anthropic.Anthropic()
    written = 0
    for c in queue:
        if written >= PER_RUN:
            break
        print(f"- {c['title']} ({c['url']})")
        try:
            r = write_review(client, c)
        except (anthropic.APIStatusError, anthropic.APIConnectionError, json.JSONDecodeError) as e:
            print(f"  failed, will retry next run: {e}")
            continue
        if r is None or r.get("skip"):
            skipped[c["id"]] = {"title": c["title"], "url": c["url"], "reason": (r or {}).get("skip_reason", "")}
            print(f"  skipped: {skipped[c['id']]['reason']}")
            continue
        slug = re.sub(r"[^a-z0-9-]+", "-", r["slug"].lower()).strip("-") or c["id"]
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        review = {
            "candidate_id": c["id"],
            "status": "published" if AUTO_PUBLISH else "draft",
            "date": date,
            "slug": slug,
            "title_original": c["title"],
            "url": c["url"],
            "image": r.pop("_image", ""),
            "source": c["source"],
            "discussion": c.get("discussion", ""),
            "price": c.get("price", ""),
            **{k: v for k, v in r.items() if k not in ("skip", "skip_reason", "slug")},
            "score": round(max(1.0, min(10.0, float(r["score"]))), 1),
        }
        (REVIEWS / f"{date}-{slug}.json").write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
        written += 1
        print(f"  saved ({review['status']}): {review['title_zh']} {review['score']}")
    SKIPPED.write_text(json.dumps(skipped, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{written} review(s) written.")


if __name__ == "__main__":
    main()
