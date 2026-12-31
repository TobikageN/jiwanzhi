"""Keep every cover picture on our own site, small enough for phones.

    python scripts/covers.py          # every entry whose cover is still a web address,
                                      # plus any of our own covers that are too big
    python scripts/covers.py <slug>   # just one entry

A cover that is a web address is downloaded, shrunk to at most 800 pixels wide,
saved as static/covers/<slug>.jpg, and the entry's "image" becomes covers/<slug>.jpg.
If a download fails the entry keeps its web address, so nothing breaks.
save_review.py calls localize() for every new entry.
"""
from __future__ import annotations

import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEWS = ROOT / "content" / "reviews"
COVERS = ROOT / "static" / "covers"
MAX_W = 800
QUALITY = 80
MAX_BYTES = 150_000  # our own covers bigger than this get shrunk again


def shrink(data: bytes) -> bytes:
    from PIL import Image  # Pillow

    im = Image.open(io.BytesIO(data))
    im.seek(0)  # first frame of an animated picture
    im = im.convert("RGB")
    if im.width > MAX_W:
        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return out.getvalue()


def fetch(url: str) -> bytes:
    safe = urllib.parse.quote(url, safe=":/?=&%#+,;@~")
    req = urllib.request.Request(safe, headers={"User-Agent": "Mozilla/5.0 (webplayland cover saver)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if not r.headers.get("Content-Type", "").startswith("image/"):
            raise ValueError(f"not a picture: {r.headers.get('Content-Type')}")
        return r.read(8_000_000)


def localize(entry: dict) -> str:
    """Return the cover path to store in the entry; download and shrink it if needed."""
    image = entry.get("image", "")
    slug = entry["slug"]
    if image.startswith("http"):
        try:
            data = shrink(fetch(image))
        except Exception as ex:  # keep the web address rather than lose the picture
            print(f"cover not saved for {slug}: {ex}")
            return image
        COVERS.mkdir(parents=True, exist_ok=True)
        (COVERS / f"{slug}.jpg").write_bytes(data)
        return f"covers/{slug}.jpg"
    if image:
        p = ROOT / "static" / image
        if p.exists() and p.stat().st_size > MAX_BYTES:
            data = shrink(p.read_bytes())
            new = COVERS / f"{slug}.jpg"
            new.write_bytes(data)
            if p != new:
                p.unlink()
            return f"covers/{slug}.jpg"
    return image


def main() -> None:
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for path in sorted(REVIEWS.glob("*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        if only and r["slug"] != only:
            continue
        new = localize(r)
        if new != r.get("image", ""):
            r["image"] = new
            path.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{r['slug']}: {new}")


if __name__ == "__main__":
    main()
