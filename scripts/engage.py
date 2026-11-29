"""Auto-engagement for @twogether_koikoiapp. Runs every 15 minutes from GitHub Actions.

1. Comments: on posts from the last 7 days, a comment containing a keyword from assets/links.json
   (e.g. "Birthday") gets a private DM with that card's link plus a short public reply.
2. DMs: a direct message containing a keyword (in the last 24 hours) gets the link back.
Everything handled is remembered in data/engaged.json so nobody is messaged twice.
Other comments: questions (price/how/where/link) get the card link by DM and a public reply;
compliments and emoji get a varied thank-you; friend tags get a short reply. Negative or unclear
comments are never auto-answered; they are listed in data/engaged.json "to_review".

Env: IG_TOKEN, IG_USER_ID, DRY_RUN=1 to only print what would be sent.
"""
import json, random, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ig  # reuses call(), auth and host selection

ROOT = ig.ROOT
STATE = ROOT / "data" / "engaged.json"
LINKS = json.loads((ROOT / "assets" / "links.json").read_text())
NOW = datetime.now(timezone.utc)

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


def dm_text(kw, info):
    if info.get("dm"):
        return info["dm"].replace("{url}", info["url"])
    return (f"Hey! Here's the {kw.lower()} card link 💌\n{info['url']}\n\n"
                              "Make it personal: add their name, your photos and your words ✨")


THANKS = ["Thank you 💗", "Aww thank you 🥹💗", "Means a lot 💝", "Thank you so much ✨", "🥹💗💗"]
TAG_REPLIES = ["Send it to them 😉💗", "Tag them and make their day 💝", "They deserve this one 🥹💗"]
QUESTION_WORDS = ["?", "price", "kitna", "kitne", "cost", "how", "kaise", "kaha", "kahan", "where",
                  "link", "buy", "order", "kya hai", "what is", "app", "website", "send me", "bhejo", "chahiye"]
POSITIVE = ["love", "cute", "nice", "wow", "beautiful", "amazing", "awesome", "omg", "best", "great",
            "sweet", "pyaara", "pyara", "mast", "superb", "lovely", "so good", "crying"]
NEGATIVE = ["scam", "fake", "fraud", "worst", "bad", "hate", "useless", "bakwas", "refund", "chor"]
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


def handle_comments(state):
    done = set(state["comments"])
    for post_id, info in ig.load_published().items():
        age = NOW - datetime.fromisoformat(info["published_at"])
        if age > timedelta(days=7):  # private replies are only allowed within 7 days
            continue
        try:
            data = ig.call("GET", f"{info['media_id']}/comments",
                           {"fields": "id,text,username,timestamp,from", "limit": 50}).get("data", [])
        except Exception as e:
            print(f"comments failed for {post_id}: {e}")
            continue
        for c in data:
            if c["id"] in done or (c.get("from") or {}).get("id") == ig.IG_ID:
                continue
            kw, link = match_keyword(c.get("text"))
            if kw:
                try:
                    send(f"{ig.IG_ID}/messages", {"recipient": {"comment_id": c["id"]},
                                                  "message": {"text": dm_text(kw, link)}})
                    send(f"{c['id']}/replies", {"message": random.choice(PUBLIC_REPLIES)})
                    print(f"replied to @{c.get('username')} on {post_id} ({kw})")
                except Exception as e:
                    print(f"reply failed for comment {c['id']}: {e}")
                    continue
            else:
                kind = classify(c.get("text"))
                try:
                    if kind == "question":
                        # Questions (price, how, where, link...) get the card link by DM.
                        pk, plink = (post_keyword(info) or default_link())
                        if plink:
                            send(f"{ig.IG_ID}/messages", {"recipient": {"comment_id": c["id"]},
                                                          "message": {"text": dm_text(pk, plink)}})
                        send(f"{c['id']}/replies", {"message": random.choice(PUBLIC_REPLIES)})
                    elif kind == "positive":
                        send(f"{c['id']}/replies", {"message": random.choice(THANKS)})
                    elif kind == "tag":
                        send(f"{c['id']}/replies", {"message": random.choice(TAG_REPLIES)})
                    elif kind == "other":
                        send(f"{c['id']}/replies", {"message": random.choice(["💗", "💗✨", "🥹💗", "💝"])})
                    else:  # negative: a person should answer complaints, never a bot
                        state["to_review"].append({"post": post_id, "user": c.get("username"),
                                                   "text": c.get("text"), "at": c.get("timestamp"),
                                                   "kind": kind})
                    print(f"{kind}: @{c.get('username')}: {c.get('text')}")
                except Exception as e:
                    print(f"reply failed for comment {c['id']}: {e}")
                    continue
            done.add(c["id"])
    state["comments"] = sorted(done)[-2000:]
    state["to_review"] = state["to_review"][-200:]


def handle_dms(state):
    done = set(state["messages"])
    try:
        convs = ig.call("GET", f"{ig.IG_ID}/conversations",
                        {"platform": "instagram",
                         "fields": "messages.limit(5){id,message,from,created_time}"}).get("data", [])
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


if __name__ == "__main__":
    if not ig.DRY and not (ig.TOKEN and ig.IG_ID):
        sys.exit("IG_TOKEN and IG_USER_ID must be set")
    st = load_state()
    handle_comments(st)
    handle_dms(st)
    if not ig.DRY:
        STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n")
