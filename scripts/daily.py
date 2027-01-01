"""The whole daily update behind one command, so the scheduled task needs one approval.

  python scripts/daily.py prepare [n]     pull, find new games, print the writing guide
                                          and the next n games to introduce (default 8)
  python scripts/daily.py save < draft    check and save one introduction; the draft JSON
                                          comes on standard input (or give a file path)
  python scripts/daily.py skip <id> <reason...>
  python scripts/daily.py publish         build the site, commit and push (Cloudflare
                                          Pages then publishes it)

Every command runs in this repo's folder, wherever it is called from.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    print("$", " ".join(args), flush=True)
    return subprocess.run(args, cwd=ROOT, check=check)


def prepare(n: str = "8") -> None:
    run("git", "pull", "--rebase", "--quiet")
    run(PY, "scripts/discover.py")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n===== REVIEW_GUIDE.md =====\n" + (ROOT / "REVIEW_GUIDE.md").read_text(encoding="utf-8"))
    print("\n===== NEXT GAMES =====", flush=True)
    run(PY, "scripts/next_games.py", n)


def save(path: str | None = None) -> None:
    temp = None
    if path in (None, "-"):
        data = sys.stdin.buffer.read().decode("utf-8-sig")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write(data)
            path = temp = f.name
    try:
        code = run(PY, "scripts/save_review.py", str(Path(path).resolve()), check=False).returncode
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)
    sys.exit(code)


def skip(cid: str, *reason: str) -> None:
    run(PY, "scripts/save_review.py", "--skip", cid, " ".join(reason) or "skipped")


def publish() -> None:
    run(PY, "scripts/build.py")
    run("git", "add", "content", "data", "static/covers")
    if run("git", "diff", "--cached", "--quiet", check=False).returncode == 0:
        print("Nothing new to publish.")
        return
    run("git", "commit", "--quiet", "-m", f"Daily game introductions {datetime.now():%Y-%m-%d}")
    if run("git", "push", "--quiet", check=False).returncode != 0:
        run("git", "pull", "--rebase", "--quiet")
        run("git", "push", "--quiet")
    print("Pushed. Cloudflare Pages publishes the site in about a minute.")


if __name__ == "__main__":
    cmds = {"prepare": prepare, "save": save, "skip": skip, "publish": publish}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](*sys.argv[2:])
