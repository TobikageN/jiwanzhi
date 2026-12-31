"""Write Traditional Chinese (HK/TW) game introductions for the top new games with Claude.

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

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).parent))
from discover import page_info, unsafe_reason  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CANDIDATES = ROOT / "data" / "candidates.json"
SKIPPED = ROOT / "data" / "skipped.json"
REVIEWS = ROOT / "content" / "reviews"
MODEL = "claude-opus-5-5"
PER_RUN = int(os.environ.get("REVIEWS_PER_RUN", "3"))
AUTO_PUBLISH = os.environ.get("AUTO_PUBLISH", "1") == "1"

GENRES = ["動作", "解謎", "策略", "模擬", "角色扮演", "冒險", "休閒", "射擊", "競速", "音樂", "恐怖", "多人", "其他"]

SYSTEM = (ROOT / "REVIEW_GUIDE.md").read_text(encoding="utf-8")

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["skip", "skip_reason", "title_zh", "slug", "genre", "tags", "one_liner", "body",
                 "how_to_play", "devices", "play_time", "languages"],
    "properties": {
        "skip": {"type": "boolean"},
        "skip_reason": {"type": "string"},
        "title_zh": {"type": "string"},
        "slug": {"type": "string"},
        "genre": {"type": "string", "enum": GENRES},
        "tags": {"type": "array", "items": {"type": "string"}},
        "one_liner": {"type": "string"},
        "body": {"type": "array", "items": {"type": "string"}},
        "how_to_play": {"type": "string"},
        "devices": {"type": "string"},
        "play_time": {"type": "string"},
        "languages": {"type": "string"},
    },
}


def write_review(client: anthropic.Anthropic, c: dict) -> dict | None:
    text, og, problem = page_info(c["url"])  # a fetch error is retried next run
    problem = unsafe_reason(c["url"], c.get("personal", False)) or problem
    if problem:
        return {"skip": True, "skip_reason": problem}
    image = c.get("image") or og
    content: list[dict] = []
    if image.startswith("http"):
        content.append({"type": "image", "source": {"type": "url", "url": image}})
    content.append({"type": "text", "text": (
        f"遊戲名稱：{c['title']}\n網址：{c['url']}\n發現來源：{c['source']}\n"
        f"價格：{c.get('price', '')}\n分類提示：{', '.join(c.get('hints', []))}\n"
        f"簡介：{c.get('summary', '')}\n\n遊戲頁面內容：\n{text}\n\n"
        "請按格式寫遊戲簡介（或判斷應否略過）。")})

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
        except (anthropic.APIStatusError, anthropic.APIConnectionError, json.JSONDecodeError, OSError) as e:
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
            "title_original": c["title"] or r.get("title_zh", ""),
            "url": c["url"],
            "personal": bool(c.get("personal")),
            "image": r.pop("_image", ""),
            "source": c["source"],
            "discussion": c.get("discussion", ""),
            "price": c.get("price", ""),
            **{k: v for k, v in r.items() if k not in ("skip", "skip_reason", "slug")},
        }
        (REVIEWS / f"{date}-{slug}.json").write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
        written += 1
        print(f"  saved ({review['status']}): {review['title_zh']}")
    SKIPPED.write_text(json.dumps(skipped, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{written} review(s) written.")


if __name__ == "__main__":
    main()
