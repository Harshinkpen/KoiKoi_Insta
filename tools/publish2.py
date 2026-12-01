import json, os, sys, time, urllib.request, urllib.parse, urllib.error
T = os.environ["T2"].strip(); U = os.environ["U2"].strip(); BASE = os.environ["BASE"]; D = sys.argv[1]
API = "https://graph.facebook.com/v25.0/"
def call(method, path, params):
    data = urllib.parse.urlencode(params).encode() if method == "POST" else None
    url = API + path + ("" if method == "POST" else "?" + urllib.parse.urlencode(params))
    r = urllib.request.Request(url, data=data, method=method, headers={"Authorization": "Bearer " + T})
    try:
        with urllib.request.urlopen(r, timeout=120) as resp: return json.load(resp)
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode()).get("error", {})
        except Exception: err = {}
        raise SystemExit(f"{method} {path.split('/')[-1]} failed: code={err.get('code')} {str(err.get('message',''))[:200]}".replace(T, "***"))
post = json.load(open(f"{D}/post.json"))
c = call("POST", f"{U}/media", {"media_type": "REELS", "video_url": f"{BASE}/{D}/reel.mp4",
        "cover_url": f"{BASE}/{D}/cover.jpg", "caption": post["caption"], "share_to_feed": "true"})
cid = c["id"]; print("container created")
for i in range(30):
    time.sleep(10)
    s = call("GET", cid, {"fields": "status_code"}).get("status_code")
    if s == "FINISHED": break
    if s in ("ERROR", "EXPIRED"): raise SystemExit("container status " + s)
print("container ready after", (i + 1) * 10, "s")
m = call("POST", f"{U}/media_publish", {"creation_id": cid})
info = call("GET", m["id"], {"fields": "permalink,timestamp"})
print("PUBLISHED", m["id"], info.get("permalink"), info.get("timestamp"))
