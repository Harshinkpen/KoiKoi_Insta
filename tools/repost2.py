import json, os, sys, time, urllib.request, urllib.parse, urllib.error
T2 = os.environ["T2"].strip(); TM = os.environ["TM"].strip(); U = os.environ["U2"].strip()
BASE = os.environ["BASE"]; D = sys.argv[1]; AUDIO = sys.argv[2]; OLD = sys.argv[3]
API = "https://graph.facebook.com/v25.0/"
def call(method, path, params=None, tok=None, as_json=False):
    tok = tok or T2
    url = API + path
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params or {})
    elif params is not None:
        data = json.dumps(params).encode() if as_json else urllib.parse.urlencode(params).encode()
    h = {"Authorization": "Bearer " + tok}
    if as_json: h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp: return json.load(resp)
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode()).get("error", {})
        except Exception: err = {}
        msg = f"{method} failed: code={err.get('code')} {str(err.get('message',''))[:200]}"
        raise RuntimeError(msg.replace(T2, "***").replace(TM, "***"))
# 1) find the old reel
media = call("GET", f"{U}/media", {"fields": "id,permalink", "limit": 10}).get("data", [])
old = [m for m in media if OLD in (m.get("permalink") or "")]
print("old reel found:", bool(old))
# 2) delete it
if old:
    try:
        call("DELETE", old[0]["id"]); print("old reel deleted")
    except RuntimeError as e:
        print("DELETE FAILED, not reposting:", e); sys.exit(0)
# 3) publish with Instagram music
post = json.load(open(f"{D}/post.json"))
c = call("POST", f"{U}/media", {"media_type": "REELS", "video_url": f"{BASE}/{D}/reel.mp4",
         "cover_url": f"{BASE}/{D}/cover.jpg", "caption": post["caption"], "share_to_feed": True,
         "audio_configuration": {"audio_id": AUDIO, "audio_volume": 100, "video_volume": 0}}, tok=TM, as_json=True)
cid = c["id"]; print("container created with music")
for i in range(30):
    time.sleep(10)
    s = call("GET", cid, {"fields": "status_code"}, tok=TM).get("status_code")
    if s == "FINISHED": break
    if s in ("ERROR", "EXPIRED"): print("container status", s); sys.exit(0)
m = call("POST", f"{U}/media_publish", {"creation_id": cid}, tok=TM)
info = call("GET", m["id"], {"fields": "permalink,timestamp"})
print("PUBLISHED", info.get("permalink"), info.get("timestamp"))
