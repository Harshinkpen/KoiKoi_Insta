"""Scheduled publishing for @koikoi_builds. Called every ~40 s by the engage2.yml loop.

A reel is a folder posts_builds/<id>/ with reel.mp4, cover.jpg and post.json:
  {"type": "reel", "media": ["reel.mp4"], "cover": "cover.jpg", "caption": "...",
   "post_at": "2026-12-02T19:00:00+05:30",   # goes out at (or just after) this time
   "audio_id": "...",                          # optional Instagram music (needs IG_MUSIC_TOKEN)
   "is_ai_generated": false}
Being on main = approved. Published reels are recorded in data/published_builds.json so nothing posts twice.
Env: IG_TOKEN / IG_USER_ID (the @koikoi_builds secrets), IG_MUSIC_TOKEN (optional), MEDIA_BASE_URL.
"""
import os as _os, sys as _sys
if _os.path.exists(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","PAUSED")):
    print("PAUSED: automation stopped by Harsh"); _sys.exit(0)
import json, sys, urllib.parse
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ig  # noqa: E402

ROOT = ig.ROOT
POSTS = ROOT / "posts_builds"
RECORD = ROOT / "data" / "published_builds.json"
ig.media_url = lambda post_dir, name: f"{ig.BASE}/posts_builds/{post_dir.name}/{urllib.parse.quote(name)}"


def main():
    if not (ig.TOKEN and ig.IG_ID):
        sys.exit("IG_TOKEN and IG_USER_ID must be set")
    done = json.loads(RECORD.read_text()) if RECORD.exists() else {}
    now = datetime.now(timezone.utc)
    for d in sorted(p for p in POSTS.glob("*") if (p / "post.json").exists()):
        if d.name in done:
            continue
        post = json.loads((d / "post.json").read_text())
        at = datetime.fromisoformat(post["post_at"])
        if at > now:
            continue
        if (now - at).total_seconds() > 6 * 3600:
            print(f"{d.name}: slot passed more than 6 h ago, not posting late; move post_at")
            continue
        try:
            mid = ig.publish_post(d, post)
        except Exception as e:
            print(f"{d.name}: publish failed: {str(e)[:300]}")
            continue
        try:
            link = ig.call("GET", mid, {"fields": "permalink"}).get("permalink")
        except Exception:
            link = None
        done[d.name] = {"media_id": mid, "permalink": link, "published_at": now.isoformat(),
                        "post_at": post["post_at"], "tags": post.get("tags", {})}
        RECORD.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n")
        print(f"PUBLISHED {d.name}: {link}")
        break  # one per run


if __name__ == "__main__":
    main()
