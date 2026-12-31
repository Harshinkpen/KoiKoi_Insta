import re
"""Koi Koi Instagram automation: publish approved posts and collect insights.

Usage:
  python scripts/ig.py publish    # publish every post in posts/ not yet in data/published.json
  python scripts/ig.py insights   # append a metrics snapshot for recent posts to data/metrics.csv
  python scripts/ig.py music      # list trending (or MUSIC_QUERY) music that can be attached
  python scripts/ig.py check      # confirm the token works and show which account it posts to

Env: IG_TOKEN, IG_USER_ID, MEDIA_BASE_URL (public URL prefix of the repo root), DRY_RUN=1 to skip API calls.
Standard library only.
"""
import csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = os.environ.get("IG_TOKEN", "").strip()
# Instagram music (Audio API) only works with a Facebook-Login user token; when IG_MUSIC_TOKEN is set,
# music search and reels that carry Instagram music use it (graph.facebook.com).
_raw_mt = os.environ.get("IG_MUSIC_TOKEN", "")
# keep only the EAA... token itself (pasted secrets sometimes carry labels, spaces or line breaks)
_m = re.search(r"EAA[A-Za-z0-9]+", _raw_mt)
MUSIC_TOKEN = _m.group(0) if _m else re.sub(r"[^A-Za-z0-9]", "", _raw_mt)
if _raw_mt and MUSIC_TOKEN != _raw_mt.strip():
    print("note: IG_MUSIC_TOKEN had extra characters; cleaned (len %d -> %d)" % (len(_raw_mt), len(MUSIC_TOKEN)))
# Instagram-login tokens start with "IG" and use graph.instagram.com; Facebook/system-user tokens ("EAA...")
# use graph.facebook.com. IG_API_HOST overrides the guess.
_HOST = os.environ.get("IG_API_HOST") or ("graph.instagram.com" if TOKEN.startswith("IG") else "graph.facebook.com")
API = f"https://{_HOST}/" + os.environ.get("IG_API_VERSION", "v25.0")
IG_ID = os.environ.get("IG_USER_ID", "")
BASE = os.environ.get("MEDIA_BASE_URL", "").rstrip("/")
DRY = os.environ.get("DRY_RUN") == "1"
PUBLISHED = ROOT / "data" / "published.json"
METRICS = ROOT / "data" / "metrics.csv"
REEL_METRICS = ["views", "reach", "likes", "comments", "shares", "saved",
                "ig_reels_avg_watch_time", "reels_skip_rate", "reposts"]
FEED_METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "follows", "reposts"]
ALL_METRICS = sorted(set(REEL_METRICS + FEED_METRICS))
TRACK_DAYS = 30


def call(method, path, params=None, token=None):
    if DRY:
        print(f"[dry-run] {method} {path} {json.dumps(params or {})[:200]}")
        return {"id": "DRY", "status_code": "FINISHED", "data": []}
    base = "https://graph.facebook.com/" + os.environ.get("IG_API_VERSION", "v25.0") if token else API
    url = path if path.startswith("http") else f"{base}/{path}"
    data = None
    if method == "GET":
        if params:
            url += "?" + urllib.parse.urlencode(params)
    else:
        data = json.dumps(params or {}).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token or TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> {e.code}: {e.read().decode()[:500]}") from None


def load_published():
    return json.loads(PUBLISHED.read_text()) if PUBLISHED.exists() else {}


def wait_ready(container_id):
    # Docs: poll about once a minute, up to 5 minutes.
    for _ in range(10):
        status = call("GET", container_id, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container_id} status {status}")
        time.sleep(30)
    raise RuntimeError(f"container {container_id} not ready after 5 minutes")


def media_url(post_dir, name):
    return f"{BASE}/posts/{post_dir.name}/{urllib.parse.quote(name)}"


def is_video(name):
    return name.lower().endswith((".mp4", ".mov"))


def publish_post(post_dir, post):
    kind, media, caption = post["type"], post["media"], post.get("caption", "")
    ai = {"is_ai_generated": True} if post.get("is_ai_generated", True) else {}
    if kind == "reel":
        extra = {"cover_url": media_url(post_dir, post["cover"])} if post.get("cover") else {}
        if post.get("poll"):  # caption add-on: {"option_a": "...", "option_b": "...", (option_c, option_d)}
            poll = {k: v for k, v in post["poll"].items() if k.startswith("option_")}
            extra["poll_attachment"] = json.dumps(poll, ensure_ascii=False)
            if post["poll"].get("extended"):
                extra["is_poll_duration_extended"] = True
        elif post.get("comment_prompt"):
            extra["is_comment_prompt_used"] = True
        if post.get("audio_id"):
            # Licensed Instagram music (Audio API). Our videos carry a silent track, so video_volume=0.
            extra["audio_configuration"] = {"audio_id": str(post["audio_id"]),
                                            "audio_volume": post.get("audio_volume", 100),
                                            "video_volume": post.get("video_volume", 0)}
        tok = MUSIC_TOKEN if ("audio_configuration" in extra and MUSIC_TOKEN) else None
        cid = call("POST", f"{IG_ID}/media", {"media_type": "REELS", "caption": caption,
                   "video_url": media_url(post_dir, media[0]), **extra, **ai}, token=tok)["id"]
        if tok:
            for _ in range(10):
                st = call("GET", cid, {"fields": "status_code"}, token=tok).get("status_code")
                if st == "FINISHED":
                    break
                if st in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"container {cid} status {st}")
                time.sleep(30)
            return publish_container(cid, caption, token=tok)
    elif kind == "image":
        cid = call("POST", f"{IG_ID}/media", {"caption": caption,
                   "image_url": media_url(post_dir, media[0]), **ai})["id"]
    elif kind == "carousel":
        children = []
        for m in media:
            key = "video_url" if is_video(m) else "image_url"
            item = {"is_carousel_item": True, key: media_url(post_dir, m)}
            if is_video(m):
                item["media_type"] = "VIDEO"
            child = call("POST", f"{IG_ID}/media", item)["id"]
            wait_ready(child)
            children.append(child)
        cid = call("POST", f"{IG_ID}/media", {"media_type": "CAROUSEL", "caption": caption,
                   "children": ",".join(children), **ai})["id"]
    else:
        raise ValueError(f"unknown type {kind!r}")
    wait_ready(cid)
    return publish_container(cid, caption)


def pick_music(post):
    """Choose a Bollywood/Hindi Instagram track at publish time, using assets/music.json.

    Order: the post's own music_query, then the searches for its music_mood, then its card type,
    then the default Bollywood searches. Tracks already used by recent posts are avoided.
    Returns None (post is skipped) if no Bollywood search returns anything.
    """
    if post.get("music_artist"):
        # Exact song requested: only accept a track by that artist, never a substitute.
        want = post["music_artist"].lower()
        for q in [f"{post.get('music_query', '')} {post['music_artist']}".strip(), post.get("music_query")]:
            if not q:
                continue
            try:
                items = call("GET", "ig_audio", {"audio_type": "music", "user_id": IG_ID,
                                                  "search_query": q}, token=MUSIC_TOKEN or None)
                items = _audio_items(items)
            except Exception as e:
                print(f"music search failed ({q}): {e}")
                continue
            for a in items:
                if want in (a.get("display_artist") or "").lower():
                    a["_query"] = q
                    return a
        print(f"requested song not found: {post.get('music_query')} by {post['music_artist']}")
        return None
    cfg = json.loads((ROOT / "assets" / "music.json").read_text())
    tags = post.get("tags", {})
    queries = []
    if post.get("music_query"):
        queries.append(post["music_query"])
    for key in (tags.get("music_mood"), tags.get("card"), "default"):
        queries += cfg.get(key or "", [])
    recent = {v.get("tags", {}).get("music_id") for v in list(load_published().values())[-10:]}
    for q in dict.fromkeys(queries):
        try:
            items = call("GET", "ig_audio", {"audio_type": "music", "user_id": IG_ID,
                                              "search_query": q}, token=MUSIC_TOKEN or None)
            items = _audio_items(items)
        except Exception as e:
            print(f"music search failed ({q}): {e}")
            continue
        fresh = [a for a in items if a.get("id") not in recent]
        if fresh or items:
            track = (fresh or items)[0]
            track["_query"] = q
            return track
    return None


class AlreadyPosted(Exception):
    def __init__(self, media_id):
        super().__init__(f"already on the account as {media_id}")
        self.media_id = media_id


def find_posted(caption):
    """Return the id of a recent account post with the same caption (guards against two runs
    publishing the same post at once, e.g. the manual Publish NOW and the daily scheduler)."""
    key = (caption or "").strip()[:80]
    if not key:
        return None
    try:
        recent = call("GET", f"{IG_ID}/media", {"fields": "id,caption,timestamp", "limit": 10}).get("data", [])
    except Exception as e:
        print(f"duplicate check failed: {e}")
        return None
    for m in recent:
        if (m.get("caption") or "").strip()[:80] == key:
            return m["id"]
    return None


def publish_container(cid, caption, token=None):
    dup = find_posted(caption)
    if dup:
        raise AlreadyPosted(dup)
    return call("POST", f"{IG_ID}/media_publish", {"creation_id": cid}, token=token)["id"]


def cmd_publish(limit=None):
    published = load_published()
    failed = False
    count = 0
    for post_dir in sorted((ROOT / "posts").iterdir()):
        spec = post_dir / "post.json"
        if post_dir.name.startswith("_") or not spec.exists() or post_dir.name in published:
            continue
        post = json.loads(spec.read_text())
        card = (post.get("tags") or {}).get("card")
        links = json.loads((ROOT / "assets" / "links.json").read_text())
        if card and not any(k.lower() == card.lower() and v.get("url") for k, v in links.items()
                            if not k.startswith("_")):
            print(f"SKIPPED {post_dir.name}: no DM link for card '{card}' in assets/links.json yet")
            failed = True
            continue
        if post.get("needs_music") and not post.get("audio_id"):
            track = pick_music(post)
            if not track:
                print(f"SKIPPED {post_dir.name}: no Instagram music available to attach yet")
                failed = True
                continue
            post["audio_id"] = track["id"]
            post.setdefault("tags", {})["music"] = f"{track.get('title')} - {track.get('display_artist')}"
            post["tags"]["music_id"] = track["id"]
            post["tags"]["music_query"] = track["_query"]
            print(f"music for {post_dir.name}: {post['tags']['music']} ({track['id']})")
        dup = find_posted(post.get("caption"))
        try:
            if dup:
                raise AlreadyPosted(dup)
            media_id = publish_post(post_dir, post)
        except AlreadyPosted as e:
            print(f"{post_dir.name}: {e}; recording it instead of posting again")
            media_id = e.media_id
        except Exception as e:  # keep going so one bad post doesn't block the rest
            print(f"FAILED {post_dir.name}: {e}")
            failed = True
            continue
        print(f"published {post_dir.name} -> {media_id}")
        count += 1
        if not DRY:
            published[post_dir.name] = {
                "media_id": media_id, "type": post["type"], "tags": post.get("tags", {}),
                "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            PUBLISHED.write_text(json.dumps(published, indent=2) + "\n")
        if limit and count >= limit:
            break
    if limit is None:
        sys.exit(1 if failed else 0)


def cmd_insights():
    published = load_published()
    now = datetime.now(timezone.utc)
    rows = []
    for post_id, info in published.items():
        age = (now - datetime.fromisoformat(info["published_at"])).total_seconds() / 86400
        if age > TRACK_DAYS:
            continue
        names = REEL_METRICS if info["type"] == "reel" else FEED_METRICS
        try:
            data = call("GET", f"{info['media_id']}/insights", {"metric": ",".join(names)})["data"]
        except Exception as e:
            print(f"no insights for {post_id}: {e}")
            continue
        values = {d["name"]: d["values"][0]["value"] for d in data if d.get("values")}
        row = {"snapshot_at": now.isoformat(timespec="seconds"), "post_id": post_id,
               "type": info["type"], "age_days": round(age, 2),
               **{f"tag_{k}": v for k, v in info.get("tags", {}).items()},
               **{m: values.get(m, "") for m in ALL_METRICS}}
        rows.append(row)
    if not rows or DRY:
        print(f"{len(rows)} rows (nothing written)")
        return
    old = list(csv.DictReader(METRICS.open())) if METRICS.exists() else []
    fields = list(dict.fromkeys(k for r in old + rows for k in r))
    with METRICS.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(old + rows)
    print(f"wrote {len(rows)} rows")


def _audio_items(resp):
    """ig_audio returns {"audio": [...]} with audio_id; normalise to dicts that also carry "id"."""
    items = resp.get("audio") or resp.get("data") or []
    for a in items:
        a.setdefault("id", a.get("audio_id"))
    return items


def cmd_music():
    """List music Instagram allows apps to attach. MUSIC_QUERY empty = trending."""
    params = {"audio_type": "music", "user_id": IG_ID}
    if os.environ.get("MUSIC_QUERY"):
        params["search_query"] = os.environ["MUSIC_QUERY"]
    data = call("GET", "ig_audio", params, token=MUSIC_TOKEN or None)
    items = _audio_items(data)
    print(f"{len(items)} tracks")
    if not items:
        print(json.dumps(data)[:800])
    for a in items[:40]:
        print(f"{a.get('id')} | {a.get('title')} | {a.get('display_artist')} | {a.get('duration_in_ms', '')}")
    print(json.dumps(items[:1], indent=1)[:1500])


def cmd_track():
    """Register posts made by hand in the Instagram app so their views are tracked too.
    TRACK_POST=<post-id folder> links the newest untracked reel to that folder's tags."""
    published = load_published()
    known = {v["media_id"] for v in published.values()}
    media = call("GET", f"{IG_ID}/media", {"fields": "id,caption,media_product_type,timestamp", "limit": 25})
    new = [m for m in media.get("data", []) if m["id"] not in known]
    if not new:
        print("no untracked posts")
        return
    target = os.environ.get("TRACK_POST", "").strip()
    for m in (new[:1] if target else new):
        name = target or f"manual-{m['id']}"
        spec = ROOT / "posts" / name / "post.json"
        tags = json.loads(spec.read_text()).get("tags", {}) if spec.exists() else {}
        tags["posted"] = "manual"
        published[name] = {"media_id": m["id"],
                           "type": "reel" if m.get("media_product_type") == "REELS" else "image",
                           "tags": tags,
                           "published_at": m["timestamp"].replace("+0000", "+00:00")}
        print(f"tracking {name} -> {m['id']} ({m.get('timestamp')})")
    if not DRY:
        PUBLISHED.write_text(json.dumps(published, indent=2) + "\n")


def cmd_testaudio():
    """Dry test: create (but never publish) a reel container with AUDIO_ID attached and report
    whether Instagram accepts it. Unpublished containers expire on their own after 24 hours."""
    audio_id = os.environ["AUDIO_ID"].strip().strip("/").split("/")[-1]
    video = f"{BASE}/assets/footage/birthday-laptop-K584.mp4"
    try:
        info = call("GET", audio_id, {"user_id": IG_ID}, token=MUSIC_TOKEN or None)
        print(f"audio lookup: {info.get('title')} | {info.get('display_artist')}")
    except Exception as e:
        print(f"audio lookup failed: {e}")
    cid = call("POST", f"{IG_ID}/media", {"media_type": "REELS", "video_url": video,
               "audio_configuration": {"audio_id": audio_id, "audio_volume": 100, "video_volume": 0}}, token=MUSIC_TOKEN or None)["id"]
    for _ in range(10):
        st = call("GET", cid, {"fields": "status_code,status"}, token=MUSIC_TOKEN or None)
        print("container:", st.get("status_code"), st.get("status", ""))
        if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            break
        time.sleep(30)
    print("NOT published (test only).")


STORIES_PUBLISHED = ROOT / "data" / "stories_published.json"


def cmd_stories(slot=None):
    """Publish the next due story from stories/<id>/ (story.json + media). One per run.
    story.json "slot": "13:00" or "19:47" (IST, default 19:47); with slot given, only that slot's stories."""
    done = json.loads(STORIES_PUBLISHED.read_text()) if STORIES_PUBLISHED.exists() else {}
    today = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    folder = ROOT / "stories"
    for d in sorted(folder.iterdir()) if folder.exists() else []:
        spec = d / "story.json"
        if d.name.startswith("_") or not spec.exists() or d.name in done:
            continue
        st = json.loads(spec.read_text())
        if st.get("post_on", today) > today:
            continue
        if slot and st.get("slot", "19:47") != slot:
            continue
        name = st["media"]
        key = "video_url" if is_video(name) else "image_url"
        if not is_video(name) and not name.lower().endswith((".jpg", ".jpeg")):
            raise ValueError("story images must be JPEG")
        params = {"media_type": "STORIES", key: f"{BASE}/stories/{d.name}/{urllib.parse.quote(name)}"}
        cid = call("POST", f"{IG_ID}/media", params)["id"]
        wait_ready(cid)
        mid = call("POST", f"{IG_ID}/media_publish", {"creation_id": cid})["id"]
        print(f"story {d.name} -> {mid}")
        if not DRY:
            done[d.name] = {"media_id": mid, "tags": st.get("tags", {}), "slot": st.get("slot", "19:47"),
                            "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            STORIES_PUBLISHED.write_text(json.dumps(done, indent=2) + "\n")
        return
    print("no story due")


def cmd_comments():
    """Read-only debug: list every comment (and replies) on tracked posts, plus recent DMs."""
    tracked = {v["media_id"]: k for k, v in load_published().items()}
    recent = call("GET", f"{IG_ID}/media", {"fields": "id,timestamp,media_product_type", "limit": 5}).get("data", [])
    for r in recent:
        name, info = tracked.get(r["id"], f"untracked {r['timestamp']} {r.get('media_product_type')}"), {"media_id": r["id"]}
        try:
            m = call("GET", info["media_id"], {"fields": "comments_count,permalink,caption,timestamp"})
            print(f"{name}: {m}")
            data = call("GET", f"{info['media_id']}/comments",
                        {"fields": "id,text,username,timestamp,hidden,from,replies{id,text,username}", "limit": 50})
            for c in data.get("data", []):
                print("  ", json.dumps(c, ensure_ascii=False)[:300])
        except Exception as e:
            print(f"{name}: error {e}")
    try:
        convs = call("GET", f"{IG_ID}/conversations", {"platform": "instagram",
                     "fields": "updated_time,messages.limit(3){message,from,created_time}"})
        for c in convs.get("data", [])[:10]:
            print("DM", json.dumps(c, ensure_ascii=False)[:300])
    except Exception as e:
        print(f"DMs error {e}")


REEL_TIME = os.environ.get("REEL_TIME", "19:00")  # IST; approved reels go live at this time, one per day


def reel_slot(day):
    """Posting time for a date from assets/schedule.json (rotating experiment), else REEL_TIME."""
    try:
        sch = json.loads((ROOT / "assets" / "schedule.json").read_text())
        start = datetime.fromisoformat(sch["start_date"]).date()
        rot = sch["rotation"]
        return rot[(day - start).days % len(rot)]
    except Exception:
        return REEL_TIME


def next_post():
    """post.json of the next approved, unpublished reel (the one cmd_publish would post), or None."""
    published = load_published()
    for d in sorted((ROOT / "posts").iterdir()):
        spec = d / "post.json"
        if d.name.startswith("_") or not spec.exists() or d.name in published:
            continue
        return json.loads(spec.read_text())
    return None


def cmd_due():
    """Run time-based jobs that GitHub's own timer often skips. Safe to call every minute:
    insights once a day after 09:00 IST, one approved reel after 19:00 IST, the day's story after 19:47."""
    ist = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=5, minutes=30)))
    today = ist.date().isoformat()
    hm = ist.strftime("%H:%M")
    if hm >= "09:00":
        last = ""
        if METRICS.exists():
            rows = list(csv.DictReader(METRICS.open()))
            if rows:
                last_utc = datetime.fromisoformat(rows[-1]["snapshot_at"])
                last = last_utc.astimezone(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
        if last != today:
            print("due: insights")
            cmd_insights()
    slot = reel_slot(ist.date())
    nxt = next_post()
    if nxt and nxt.get("post_at"):
        slot = nxt["post_at"]
    if hm >= slot:
        pub = load_published()
        # at most one reel per day-slot: skip if a reel went out in the last 12 hours
        posted = any(datetime.now(timezone.utc) - datetime.fromisoformat(v["published_at"]) < timedelta(hours=12)
                     for v in pub.values())
        if not posted and nxt:
            print(f"due: reel (slot {slot})")
            cmd_publish(limit=1)
    done = json.loads(STORIES_PUBLISHED.read_text()) if STORIES_PUBLISHED.exists() else {}
    for slot in ("13:00", "19:47"):
        if hm < slot:
            continue
        posted = any(v.get("slot", "19:47") == slot and
                     datetime.fromisoformat(v["published_at"]).astimezone(ist.tzinfo).date().isoformat() == today
                     for v in done.values())
        cfg = ROOT / "assets" / "engage_config.json"
        if not posted and cfg.exists() and json.loads(cfg.read_text()).get("stories") is False:
            print("due: stories paused (assets/engage_config.json)"); break
        if not posted:
            print(f"due: story {slot}")
            cmd_stories(slot=slot)
            done = json.loads(STORIES_PUBLISHED.read_text()) if STORIES_PUBLISHED.exists() else {}


def cmd_check():
    me = call("GET", IG_ID, {"fields": "username,media_count"})
    print(f"Token OK. Posting account: @{me.get('username')} ({me.get('media_count')} posts)")
    try:
        call("GET", f"{IG_ID}/insights", {"metric": "reach", "period": "day"})
        print("Insights access: OK")
    except Exception as e:
        print(f"Insights access: NOT available ({e})")
    try:
        lim = call("GET", f"{IG_ID}/content_publishing_limit", {"fields": "quota_usage,config"})
        print(f"Publishing access: OK ({lim})")
    except Exception as e:
        print(f"Publishing access: check failed ({e})")
    try:
        acct = call("GET", IG_ID, {"fields": "account_type,followers_count"})
        print(f"Account: {acct}")
    except Exception as e:
        print(f"Account type: unknown ({e})")
    pub = load_published()
    if pub:
        mid = list(pub.values())[-1]["media_id"]
        try:
            c = call("GET", f"{mid}/comments", {"fields": "id,text,username,timestamp"})
            print(f"Comments access: OK ({len(c.get('data', []))} comments on latest post)")
        except Exception as e:
            print(f"Comments access: NOT available ({e})")
    try:
        call("GET", f"{IG_ID}/conversations", {"platform": "instagram"})
        print("Messages access: OK")
    except Exception as e:
        print(f"Messages access: NOT available ({e})")
    if BASE:
        try:
            cid = call("POST", f"{IG_ID}/media", {"media_type": "STORIES",
                       "video_url": f"{BASE}/assets/footage/birthday-laptop-K584.mp4"})["id"]
            for _ in range(10):
                st = call("GET", cid, {"fields": "status_code,status"})
                if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
                    break
                time.sleep(20)
            print(f"Stories access: container {st.get('status_code')} {st.get('status','')} (not published)")
        except Exception as e:
            print(f"Stories access: NOT available ({e})")


def cmd_discover():
    """Competitor study: public stats of Business/Creator accounts listed in assets/competitors.txt.
    Prints one line per post: handle|date|type|likes|comments|permalink|caption."""
    handles = [h.strip().lstrip("@") for h in open(ROOT / "assets" / "competitors.txt") if h.strip() and not h.startswith("#")]
    fields = "id,caption,media_type,media_product_type,like_count,comments_count,timestamp,permalink"
    for h in handles:
        posts, after, info = [], None, {}
        for _ in range(4):
            cur = f".after({after})" if after else ""
            try:
                r = call("GET", IG_ID, {"fields": f"business_discovery.username({h}){{username,followers_count,media_count,media.limit(50){cur}{{{fields}}}}}"})
            except Exception as e:
                print(f"DISCOVER {h}: not readable ({str(e)[:120]})"); break
            bd = r.get("business_discovery", {}); info = bd
            m = bd.get("media", {}); posts += m.get("data", [])
            after = (m.get("paging", {}).get("cursors") or {}).get("after")
            if not after or not m.get("paging", {}).get("next"):
                break
        if info:
            print(f"DISCOVER {h}: followers={info.get('followers_count')} posts={info.get('media_count')} fetched={len(posts)}")
        for p in posts:
            cap = (p.get("caption") or "").replace("\n", " / ").replace("|", "/")[:160]
            print(f"POST {h}|{p.get('timestamp','')[:10]}|{p.get('media_product_type') or p.get('media_type')}|{p.get('like_count')}|{p.get('comments_count')}|{p.get('permalink')}|{cap}")


def cmd_pagetest():
    for mid in ["18016230806777552", "18076500002501008"]:
        try:
            r = call("GET", f"{mid}/comments", {"fields": "id,text,username,timestamp,from,replies{from}", "limit": 50})
            print(mid, len(r.get("data", [])), json.dumps(r.get("paging", {}))[:300])
        except Exception as e:
            print(mid, "ERROR", str(e)[:400])


if __name__ == "__main__":
    cmds = {"publish": cmd_publish, "insights": cmd_insights, "check": cmd_check, "due": cmd_due, "comments": cmd_comments, "stories": cmd_stories, "testaudio": cmd_testaudio, "track": cmd_track, "music": cmd_music, "discover": cmd_discover, "pagetest": cmd_pagetest}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    if not DRY and not (TOKEN and IG_ID):
        sys.exit("IG_TOKEN and IG_USER_ID must be set")
    cmds[sys.argv[1]]()
