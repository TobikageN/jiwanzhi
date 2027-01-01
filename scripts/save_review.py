"""Check a game introduction draft and save it, or record a skipped game.

  python scripts/save_review.py draft.json
      draft.json holds the review fields described in REVIEW_GUIDE.md plus
      "candidate_id" (the game's id from next_games.py). Fills in the game's
      url, image, source and price from data/candidates.json, checks every
      field, and writes content/reviews/<date>-<slug>.json as published.

  python scripts/save_review.py --skip <candidate_id> "<reason>"
      Records the game in data/skipped.json so it is never offered again.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from discover import page_info, unsafe_reason  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GENRES = ["動作", "解謎", "策略", "模擬", "角色扮演", "冒險", "休閒", "射擊", "競速", "音樂", "恐怖", "多人", "其他"]
OPINION = re.compile(r"值得|推介|推薦|必玩|好玩|出色|精彩|可惜|略嫌|優點|缺點|適合")
TEXT = ["title_zh", "one_liner", "how_to_play", "devices", "play_time", "languages"]
LISTS = ["body", "tags"]


def candidates() -> dict:
    return {c["id"]: c for c in json.loads((ROOT / "data" / "candidates.json").read_text(encoding="utf-8"))}


def skip(cid: str, reason: str) -> None:
    f = ROOT / "data" / "skipped.json"
    s = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    c = candidates().get(cid, {})
    s[cid] = {"title": c.get("title", ""), "url": c.get("url", ""), "reason": reason}
    f.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"skipped {cid}: {reason}")


def save(path: str) -> None:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    c = candidates().get(d.get("candidate_id"))
    errors = []
    if not c:
        errors.append("candidate_id not found in data/candidates.json")
    else:
        reason = unsafe_reason(c["url"], c.get("personal", False))
        if reason:
            errors.append(f"game link fails the safety check: {reason}")
        if not (c.get("title") or str(d.get("title_original", "")).strip()):
            errors.append("title_original: the game's own name is needed (links added by hand have none)")
    for k in TEXT:
        if not isinstance(d.get(k), str) or not d[k].strip():
            errors.append(f"{k}: needs text")
    for k in LISTS:
        if not isinstance(d.get(k), list) or not d[k]:
            errors.append(f"{k}: needs a non-empty list")
    if d.get("genre") not in GENRES:
        errors.append(f"genre: must be one of {GENRES}")
    for k in ("score", "verdict", "pros", "cons", "best_for"):
        if k in d:
            errors.append(f"{k}: remove it; entries are introductions without opinions or scores")
    m = OPINION.search(" ".join([d.get("one_liner", "")] + list(d.get("body") or [])))
    if m:
        errors.append(f"one_liner/body: opinion word '{m.group()}'; describe the game, do not judge it")
    if re.search(r"[视频质软网络这们说为时会对发现题门关开长东车马鸟游戏戏]", json.dumps(d, ensure_ascii=False)):
        errors.append("text contains Simplified Chinese characters; use Traditional Chinese")
    today = datetime.now().strftime("%Y-%m-%d")
    date = d.get("date") or today
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date)):
        errors.append("date: use YYYY-MM-DD")
    elif date > today:
        errors.append("date: cannot be in the future")
    elif c and c.get("created") and date < c["created"][:10]:
        errors.append(f"date: cannot be before the game came out ({c['created'][:10]})")
    if errors:
        sys.exit("NOT SAVED:\n- " + "\n- ".join(errors))

    slug = re.sub(r"[^a-z0-9-]+", "-", str(d.get("slug", "")).lower()).strip("-") or c["id"]
    review = {
        "candidate_id": c["id"], "status": "published", "date": date, "slug": slug,
        "title_original": str(d.get("title_original") or "").strip() or c.get("title"), "url": c["url"],
        "personal": bool(c.get("personal")), "image": d.get("image") or c.get("image", ""),
        "source": c["source"], "discussion": c.get("discussion", ""), "price": d.get("price") or c.get("price", ""),
        **{k: d[k] for k in TEXT + LISTS + ["genre"]},
    }
    if not review["image"]:  # Hacker News / Reddit finds carry no picture: use the page's og:image
        try:
            review["image"] = page_info(c["url"])[1]
        except Exception:
            pass
    from covers import localize  # keep the cover on our own site, shrunk for phones
    review["image"] = localize(review)
    out = ROOT / "content" / "reviews" / f"{date}-{slug}.json"
    out.write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--skip":
        skip(sys.argv[2], " ".join(sys.argv[3:]))
    elif len(sys.argv) == 2:
        save(sys.argv[1])
    else:
        sys.exit(__doc__)
