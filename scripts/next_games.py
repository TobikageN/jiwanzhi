"""Print the next games to introduce (no API key needed).

Lists the best-ranked games in data/candidates.json that have no entry and
were not skipped, with each game's page text, so whoever writes the entry
(you, or the Claude desktop scheduled task) has everything in one place.

Safety checks run first: a game whose link is not https, is not on a trusted
site (data/trusted_domains.txt; links added by hand may be on a personal site
instead, if it passes the extra checks), or cannot be played in the browser is
recorded in data/skipped.json and never offered. A page that cannot be read
right now is left for a later run.

Run:  python scripts/next_games.py [how_many]   (default 5)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from discover import host_label, page_info, unsafe_reason  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    reviews = ROOT / "content" / "reviews"
    done = {json.loads(p.read_text(encoding="utf-8")).get("candidate_id") for p in reviews.glob("*.json")}
    skipped_f = ROOT / "data" / "skipped.json"
    skipped = json.loads(skipped_f.read_text(encoding="utf-8")) if skipped_f.exists() else {}
    queue = [c for c in json.loads((ROOT / "data" / "candidates.json").read_text(encoding="utf-8"))
             if c["id"] not in done and c["id"] not in skipped]
    # Personal-site games rank lower than busy itch.io ones, so put the best two first,
    # Hong Kong / Taiwan finds (PTT, HKGolden) ahead of the rest: each day's list then has
    # some games from developers' own websites, mainly local ones.
    personal = sorted((c for c in queue if c.get("personal")),
                      key=lambda c: (c.get("region") == "港台", c["score"]), reverse=True)[:2]
    queue = personal + [c for c in queue if c not in personal]

    out = []
    for c in queue:
        if len(out) >= n:
            break
        try:
            reason = unsafe_reason(c["url"], c.get("personal", False))
            if not reason:
                text, og, reason = page_info(c["url"])
        except Exception as e:
            print(f"(left for later, could not check: {c['url']}: {e})", file=sys.stderr)
            continue
        if reason:
            skipped[c["id"]] = {"title": c["title"], "url": c["url"], "reason": reason}
            print(f"(skipped automatically: {c['title']}: {reason})", file=sys.stderr)
            continue
        c["image"] = c.get("image") or og
        c["host"] = host_label(c["url"])
        c["page_text"] = text
        out.append(c)

    skipped_f.write_text(json.dumps(skipped, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
