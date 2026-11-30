"""Instant replies: Instagram calls this URL the moment someone comments or DMs.

Deployed on Vercel at /api/webhook. Env vars (set in Vercel):
  IG_TOKEN, IG_USER_ID          same values as the GitHub secrets
  WEBHOOK_VERIFY_TOKEN          any phrase; type the same phrase in the Meta app's webhook settings
  APP_SECRET                    optional; Meta app secret, used to check requests really come from Meta
Comment (not a complaint) -> card link by DM + public reply. DM with a keyword -> link back.
The 5-minute GitHub check stays as a backup; both skip comments the account already replied to.
"""
import hashlib, hmac, json, os, random, sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ig      # noqa: E402
import engage  # noqa: E402  (classify, match_keyword, dm_text, reply lists)


def already_replied(comment_id):
    try:
        r = ig.call("GET", comment_id, {"fields": "replies{from}"})
        return any((x.get("from") or {}).get("id") == ig.IG_ID for x in (r.get("replies") or {}).get("data", []))
    except Exception:
        return False


def handle_comment(v):
    cid, text = v.get("id"), v.get("text", "")
    if not cid or (v.get("from") or {}).get("id") == ig.IG_ID or v.get("parent_id"):
        return  # own replies and replies-to-replies are ignored
    if already_replied(cid):
        return
    kw, link = engage.match_keyword(text)
    kind = "keyword" if kw else engage.classify(text)
    if kind == "negative":
        print(f"complaint left for a person: {text}")
        return
    if not link:
        kw, link = engage.default_link()
    if link:
        ig.call("POST", f"{ig.IG_ID}/messages", {"recipient": {"comment_id": cid},
                                                 "message": {"text": engage.dm_text(kw, link)}})
    pool = {"positive": engage.THANKS_DM, "tag": engage.TAG_REPLIES}.get(kind, engage.PUBLIC_REPLIES)
    ig.call("POST", f"{cid}/replies", {"message": random.choice(pool)})
    try:
        ig.call("POST", f"{ig.IG_ID}/likes", {"comment_id": cid})
    except Exception as e:
        print(f"like failed: {e}")
    print(f"replied instantly ({kind}) to {(v.get('from') or {}).get('username')}")


def handle_message(m):
    sender = (m.get("sender") or {}).get("id")
    msg = m.get("message") or {}
    if not sender or sender == ig.IG_ID or msg.get("is_echo"):
        return
    kw, link = engage.match_keyword(msg.get("text", ""))
    if kw:
        ig.call("POST", f"{ig.IG_ID}/messages", {"recipient": {"id": sender},
                                                 "message": {"text": engage.dm_text(kw, link)}})
        print(f"sent {kw} link by DM")


class handler(BaseHTTPRequestHandler):
    def _send(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # Meta's one-time verification
        q = parse_qs(urlparse(self.path).query)
        if q.get("hub.mode", [""])[0] == "subscribe" and \
                q.get("hub.verify_token", [""])[0] == os.environ.get("WEBHOOK_VERIFY_TOKEN", "\0"):
            return self._send(200, q.get("hub.challenge", [""])[0].encode())
        self._send(403, b"forbidden")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        secret = os.environ.get("APP_SECRET")
        if secret:
            sig = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, self.headers.get("X-Hub-Signature-256", "")):
                return self._send(403, b"bad signature")
        try:
            body = json.loads(raw or b"{}")
            for entry in body.get("entry", []):
                for ch in entry.get("changes", []):
                    if ch.get("field") in ("comments", "live_comments"):
                        handle_comment(ch.get("value") or {})
                for m in entry.get("messaging", []):
                    handle_message(m)
        except Exception as e:  # always 200 so Meta doesn't retry-storm; the GitHub check is the backup
            print(f"webhook error: {e}")
        self._send(200, b"ok")
