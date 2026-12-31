"""Print the next games to review (no API key needed).

Lists the best-ranked games in data/candidates.json that have no review and
were not skipped, with each game's page text, so whoever writes the review
(you, or the Claude desktop scheduled task) has everything in one place.

Run:  python scripts/next_games.py [how_many]   (default 5)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from discover import page_info  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    reviews = ROOT / "content" / "reviews"
    done = {json.loads(p.read_text(encoding="utf-8")).get("candidate_id") for p in reviews.glob("*.json")}
    skipped_f = ROOT / "data" / "skipped.json"
    skipped = json.loads(skipped_f.read_text(encoding="utf-8")) if skipped_f.exists() else {}
    queue = [c for c in json.loads((ROOT / "data" / "candidates.json").read_text(encoding="utf-8"))
             if c["id"] not in done and c["id"] not in skipped][:n]
    for c in queue:
        try:
            text, og = page_info(c["url"])
        except Exception as e:
            text, og = f"(page could not be read: {e})", ""
        c["image"] = c.get("image") or og
        c["page_text"] = text
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(queue, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
