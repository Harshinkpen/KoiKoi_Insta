"""Auto-engagement for @twogether_koikoiapp. Runs every 15 minutes from GitHub Actions.

1. Comments: on posts from the last 7 days, a comment containing a keyword from assets/links.json
   (e.g. "Birthday") gets a private DM with that card's link plus a short public reply.
2. DMs: a direct message containing a keyword (in the last 24 hours) gets the link back.
Everything handled is remembered in data/engaged.json so nobody is messaged twice.
Every other comment also gets the card link by DM plus a fitting public reply (thank-you for
compliments, "send it to them" for friend tags). Complaints or anything bad for the brand are never
answered; they are listed in data/engaged.json "to_review".

Env: IG_TOKEN, IG_USER_ID, DRY_RUN=1 to only print what would be sent.
Optional: ENGAGE_STATE, ENGAGE_LINKS (paths from the repo root) for another account, e.g. @koikoi_builds.
"""
import os as _os, sys as _sys
def _window_open():
    """Harsh can switch engage on for a time window while the rest stays PAUSED
    (assets/engage_config.json active_until)."""
    import json as _j
    from datetime import datetime as _dt, timezone as _tz
    _p = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "assets", "engage_config.json")
    try:
        _u = _j.load(open(_p)).get("active_until")
        return bool(_u) and _dt.now(_tz.utc) < _dt.fromisoformat(_u)
    except Exception:
        return False
if not _window_open() and _os.path.exists(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","PAUSED")):
    print("PAUSED: automation stopped by Harsh"); _sys.exit(0)
import json, os, random, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ig  # reuses call(), auth and host selection

ROOT = ig.ROOT
# A second account can run this with its own state and links (defaults are @twogether's files).
STATE = ROOT / os.environ.get("ENGAGE_STATE", "data/engaged.json")
LINKS = json.loads((ROOT / os.environ.get("ENGAGE_LINKS", "assets/links.json")).read_text())
NOW = datetime.now(timezone.utc)
# "Human mode" (Harsh, 9 Dec): look like a real page, not a bot. Edit assets/engage_config.json to change.
_cfg_path = ROOT / os.environ.get("ENGAGE_CONFIG", "assets/engage_config.json")
CFG = json.loads(_cfg_path.read_text()) if _cfg_path.exists() else {}

PUBLIC_REPLIES = [
    "Sent you the link in DM 💌", "Check your DMs 💗", "Link bhej diya DM mein 💌",
    "DM check karo 💝", "Sent! Check your inbox 💌",
]


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"comments": [], "messages": [], "to_review": []}


def match_keyword(text):
    t = (text or "").lower()
    for kw, info in LINKS.items():
        if kw.startswith("_") or not info.get("url"):
            continue
        words = [kw.lower()] + [a.lower() for a in info.get("aliases", [])]
        if any(w in t for w in words):
            return kw, info
    return None, None


DM_OPENERS = ["Hey! Here's the {kw} card link 💌", "Hii 🥹 here's the {kw} card", "Here you go 💗 {kw} card link",
              "Sending you the {kw} card 💌", "Heyy! This is the {kw} card link ✨"]
DM_CLOSERS = ["Make it personal: add their name, your photos and your words ✨",
              "Add their name and your photos, they'll love it 🥹", "Takes 2 mins to make it yours 💗", ""]


def dm_text(kw, info):
    if CFG.get("vary_dm_text") and not info.get("dm_fixed"):
        opener = random.choice(DM_OPENERS).format(kw=kw.lower())
        closer = random.choice(DM_CLOSERS)
        return f"{opener}\n{info['url']}" + (f"\n\n{closer}" if closer else "")
    if info.get("dm"):
        return info["dm"].replace("{url}", info["url"])
    return (f"Hey! Here's the {kw.lower()} card link 💌\n{info['url']}\n\n"
                              "Make it personal: add their name, your photos and your words ✨")


STORY_REPLIES = ["Hehe same 🥹💜", "Sahi jawab 😌💗", "Haha we knew it 😄💝", "Aww 🥺 noted!"]
THANKS = ["Thank you 💗", "Aww thank you 🥹💗", "Means a lot 💝", "Thank you so much ✨", "🥹💗💗"]
TAG_REPLIES = ["Send it to them 😉 Link in your DMs 💌", "They deserve this one 🥹 Check your DMs 💗"]
THANKS_DM = ["Thank you 💗 Sent you the link in DM 💌", "Aww thank you 🥹 Check your DMs 💗",
             "Means a lot 💝 Link bhej diya DM mein", "Thank you so much ✨ Check your inbox 💌"]
QUESTION_WORDS = ["?", "price", "kitna", "kitne", "cost", "how", "kaise", "kaha", "kahan", "where",
                  "link", "buy", "order", "kya hai", "what is", "app", "website", "send me", "bhejo", "chahiye"]
POSITIVE = ["love", "cute", "nice", "wow", "beautiful", "amazing", "awesome", "omg", "best", "great",
            "sweet", "pyaara", "pyara", "mast", "superb", "lovely", "so good", "crying"]
NEGATIVE = ["scam", "fake", "fraud", "worst", "bad", "hate", "useless", "bakwas", "refund", "chor",
            "cheat", "loot", "waste", "complaint", "not working", "doesn't work", "didn't get", "nahi mila",
            "paisa wapas", "ghatiya", "bekar", "faltu", "spam", "cringe", "money back", "never received"]
POSITIVE_EMOJI = set("❤🧡💛💚💙💜🤍💗💖💕💞💓💘😍🥹🥰😭😊🔥✨👏🙌💝")


def classify(text):
    t = (text or "").lower().strip()
    if any(w in t for w in NEGATIVE):
        return "negative"          # never auto-reply; a human should handle it
    if any(w in t for w in QUESTION_WORDS):
        return "question"
    if "@" in t:
        return "tag"
    stripped = re.sub(r"[\s\W_]+", "", t)
    if any(w in t for w in POSITIVE) or (t and (not stripped or all(ch in POSITIVE_EMOJI for ch in t if not ch.isspace()))):
        return "positive"
    return "other"


def default_link():
    for kw, info in LINKS.items():
        if not kw.startswith("_") and info.get("url"):
            return kw, info
    return None, None


def send(path, payload):
    if ig.DRY:
        print(f"[dry-run] POST {path} {json.dumps(payload, ensure_ascii=False)[:200]}")
        return {}
    return ig.call("POST", path, payload)


def post_keyword(info):
    card = (info.get("tags") or {}).get("card", "")
    for kw, link in LINKS.items():
        if kw.lower() == card.lower() and link.get("url"):
            return kw, link
    return None


def caption_keyword(caption):
    """For reels posted by hand (not in published.json): take the card from the caption's
    call to action, e.g. 'Comment "WEDDING" for the link', else any card keyword in the caption."""
    if not caption:
        return None
    m = re.search(r'comment\s*["“”\'‘’]?\s*([^\s"“”\'‘’]+)', caption, re.I)
    if m:
        kw, link = match_keyword(m.group(1))
        if kw:
            return kw, link
    kw, link = match_keyword(caption)
    return (kw, link) if kw else None


def handle_comments(state):
    """One API call fetches recent posts with their comments (keeps well under rate limits)."""
    done = set(state["comments"])
    by_media = {v["media_id"]: (k, v) for k, v in ig.load_published().items()}
    try:
        media = ig.call("GET", f"{ig.IG_ID}/media", {
            "fields": "id,timestamp,caption,comments_count,"
                      "comments.limit(50){id,text,username,timestamp,from,replies{from}}",
            "limit": 10}).get("data", [])
    except Exception as e:
        print(f"media/comments fetch failed: {e}")
        return
    only = set(CFG.get("only_media") or [])
    for m in media:
        if only and m["id"] not in only:  # time-window mode: just the chosen reel(s)
            continue
        ts = datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        if NOW - ts > timedelta(days=7):  # private replies are only allowed within 7 days
            continue
        post_id, info = by_media.get(m["id"], (f"media-{m['id']}", {"tags": {}}))
        caption_link = caption_keyword(m.get("caption"))
        data = (m.get("comments") or {}).get("data", [])
        sweep_due = (NOW.timestamp() - state.get("last_sweep", {}).get(m["id"], 0)) > 15 * 60
        cache = state.setdefault("sweep_cache", {})
        if only and not sweep_due and cache.get(m["id"]):  # between sweeps: newest 50 + cached backlog
            seen = {c["id"] for c in data}
            data = data + [c for c in cache[m["id"]] if c["id"] not in seen and c["id"] not in done]
        elif only and m.get("comments_count", 0) > len(data):  # window mode: page through ALL comments
            first, data, after = data, [], None
            for _ in range(30):
                params = {"fields": "id,text,username,timestamp,from,replies{from}", "limit": 50}
                if after:
                    params["after"] = after
                try:
                    r = ig.call("GET", f"{m['id']}/comments", params)
                except Exception as e:
                    print(f"comment paging failed: {e}")
                    break
                data += r.get("data", [])
                after = ((r.get("paging") or {}).get("cursors") or {}).get("after")
                if not after or not (r.get("paging") or {}).get("next"):
                    break
            seen = {c["id"] for c in data}
            data = data + [c for c in first if c["id"] not in seen]  # never lose the newest 50
            state.setdefault("last_sweep", {})[m["id"]] = NOW.timestamp()
            cache[m["id"]] = [{k: c.get(k) for k in ("id", "text", "username", "timestamp", "from")}
                              for c in data if c["id"] not in done
                              and not any((r.get("from") or {}).get("id") == ig.IG_ID
                                          for r in (c.get("replies") or {}).get("data", []))]
            print(f"{m['id']}: fetched {len(data)} of {m.get('comments_count')} comments, {len(cache[m['id']])} unanswered")
        visible = len(data) + sum(len((c.get("replies") or {}).get("data", [])) for c in data)
        hidden = max(0, m.get("comments_count", 0) - visible)
        if hidden != state.setdefault("invisible", {}).get(post_id):
            state["invisible"][post_id] = hidden
            if hidden:
                print(f"{post_id}: {hidden} comment(s) not visible to the API (private accounts); answer in the app")
        for c in data:
            if c["id"] in done or (c.get("from") or {}).get("id") == ig.IG_ID:
                continue
            if state.get("_stop"):
                break
            if state.get("_sent", 0) >= int(CFG.get("max_people_per_run", 1000)):
                break
            if any((r.get("from") or {}).get("id") == ig.IG_ID for r in (c.get("replies") or {}).get("data", [])):
                done.add(c["id"])  # already answered (e.g. by the webhook or an earlier run)
                continue
            lo, hi = (CFG.get("dm_delay_seconds") or [0, 0])
            if hi > lo:  # answer after a human-looking pause (fixed per comment, 2-10 min by default)
                age = (NOW - datetime.fromisoformat(c["timestamp"].replace("+0000", "+00:00"))).total_seconds()
                if age < lo + int(c["id"]) % (hi - lo):
                    continue
            kw, link = match_keyword(c.get("text"))
            kind = "keyword" if kw else classify(c.get("text"))
            try:
                if kind != "negative":
                    if not link:
                        kw, link = (post_keyword(info) or caption_link or default_link())
                    if link:
                        send(f"{ig.IG_ID}/messages", {"recipient": {"comment_id": c["id"]},
                                                      "message": {"text": dm_text(kw, link)}})
                    pool = {"positive": THANKS_DM, "tag": TAG_REPLIES}.get(kind, PUBLIC_REPLIES)
                    if random.random() < CFG.get("public_reply_chance", 1.0):
                        send(f"{c['id']}/replies", {"message": random.choice(pool)})
                    if random.random() < CFG.get("like_chance", 1.0):
                        try:  # like the comment (not complaints)
                            send(f"{ig.IG_ID}/likes", {"comment_id": c["id"]})
                        except Exception as e:
                            print(f"like failed: {e}")
                else:  # complaints / anything bad for the brand: no reply, a person decides
                    state["to_review"].append({"post": post_id, "user": c.get("username"),
                                               "text": c.get("text"), "at": c.get("timestamp"),
                                               "kind": kind})
                print(f"{kind}: @{c.get('username')}: {c.get('text')}")
            except Exception as e:
                print(f"reply failed for comment {c['id']}: {e}")
                if "request limit" in str(e) or '"code":4' in str(e) or '"code":17' in str(e):
                    state["cooldown_until"] = NOW.timestamp() + 20 * 60  # Instagram rate limit: back off
                    state["_stop"] = True
                    print("rate limited: pausing 20 min")
                    break
                continue
            state["_sent"] = state.get("_sent", 0) + 1
            done.add(c["id"])
    for k in list(state.get("sweep_cache", {})):
        state["sweep_cache"][k] = [c for c in state["sweep_cache"][k] if c["id"] not in done]
    state["comments"] = sorted(done)[-2000:]
    state["to_review"] = state["to_review"][-200:]


def handle_dms(state):
    done = set(state["messages"])
    try:
        convs = ig.call("GET", f"{ig.IG_ID}/conversations",
                        {"platform": "instagram",
                         "fields": "messages.limit(5){id,message,from,created_time,story}"}).get("data", [])
    except Exception as e:
        print(f"conversations failed: {e}")
        return
    for conv in convs:
        for m in (conv.get("messages") or {}).get("data", []):
            sender = (m.get("from") or {}).get("id")
            if m["id"] in done or sender == ig.IG_ID:
                continue
            created = datetime.fromisoformat(m["created_time"].replace("+0000", "+00:00"))
            if NOW - created > timedelta(hours=24):  # Instagram's 24h messaging window
                done.add(m["id"])
                continue
            kw, link = match_keyword(m.get("message"))
            only_kw = CFG.get("only_keywords")
            if only_kw:  # time-window mode: answer only the chosen keyword(s), nothing else
                if kw not in only_kw:
                    done.add(m["id"])
                    continue
            if not kw and m.get("story"):
                # reply to one of our question stories (e.g. "1", "2", an emoji): answer warmly + link
                kw, link = default_link()
                if link:
                    try:
                        send(f"{ig.IG_ID}/messages", {"recipient": {"id": sender}, "message": {"text":
                             random.choice(STORY_REPLIES) + "\n\n" + dm_text(kw, link)}})
                        print("answered a story reply")
                    except Exception as e:
                        print(f"story reply failed: {e}")
                        continue
                done.add(m["id"])
                continue
            if kw:
                try:
                    send(f"{ig.IG_ID}/messages", {"recipient": {"id": sender},
                                                  "message": {"text": dm_text(kw, link)}})
                    print(f"sent {kw} link by DM")
                except Exception as e:
                    print(f"DM reply failed: {e}")
                    continue
            done.add(m["id"])
    state["messages"] = sorted(done)[-2000:]


def fix_links(hours=24):
    """Resend the right card link to people who got the default (birthday) link on a reel
    posted by hand. Only touches untracked reels from the last `hours`."""
    tracked = {v["media_id"] for v in ig.load_published().values()}
    media = ig.call("GET", f"{ig.IG_ID}/media", {
        "fields": "id,timestamp,caption,permalink,comments.limit(50){id,text,username,from,replies{from}}",
        "limit": 10}).get("data", [])
    for m in media:
        ts = datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        if m["id"] in tracked or NOW - ts > timedelta(hours=hours):
            continue
        right = caption_keyword(m.get("caption"))
        dflt = default_link()
        if not right or right[0] == dflt[0]:
            continue
        kw, link = right
        print(f"{m.get('permalink')}: card {kw}")
        for c in (m.get("comments") or {}).get("data", []):
            who = c.get("from") or {}
            if who.get("id") == ig.IG_ID:
                continue
            answered = any((r.get("from") or {}).get("id") == ig.IG_ID for r in (c.get("replies") or {}).get("data", []))
            own_kw, _ = match_keyword(c.get("text"))
            if not answered or own_kw == kw:
                continue  # not replied yet (the loop will now send the right link) or already got the right one
            try:
                send(f"{ig.IG_ID}/messages", {"recipient": {"id": who.get("id")},
                                              "message": {"text": "Sorry, wrong link earlier 🙈\n\n" + dm_text(kw, link)}})
                print(f"  sent {kw} link to @{c.get('username')}")
            except Exception as e:
                print(f"  could not DM @{c.get('username')} ({c.get('text')!r}): {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fixlinks":
        fix_links()
        sys.exit(0)
    if not ig.DRY and not (ig.TOKEN and ig.IG_ID):
        sys.exit("IG_TOKEN and IG_USER_ID must be set")
    st = load_state()
    if NOW.timestamp() < st.get("cooldown_until", 0):
        print(f"rate-limit cooldown, {int(st['cooldown_until'] - NOW.timestamp())}s left")
        sys.exit(0)
    handle_comments(st)
    if os.environ.get("ENGAGE_SKIP_DMS") != "1" and not st.get("_stop"):
        handle_dms(st)
    st.pop("_stop", None); st.pop("_sent", None)
    if not ig.DRY:
        STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n")
