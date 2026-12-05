import json, os, urllib.request, urllib.parse, re
T, U = os.environ["IG_TOKEN"], os.environ["IG_USER_ID"]
def get(path, **p):
    p["access_token"] = T
    try:
        with urllib.request.urlopen(f"https://graph.facebook.com/v25.0/{path}?" + urllib.parse.urlencode(p), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}", "***", e.read().decode()[:300])}
out = []
r = get(f"{U}/media", fields="timestamp,permalink,media_product_type,caption", limit=6)
for m in r.get("data", []):
    out.append(f"{m.get('timestamp')} {m.get('media_product_type')} {m.get('permalink')} | {(m.get('caption') or '')[:50]!r}")
if "error" in r: out.append("media error: " + r["error"])
lim = get(f"{U}/content_publishing_limit", fields="quota_usage,config")
out.append("publish limit: " + json.dumps(lim)[:300])
txt = "\n".join(out)
txt = re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}", "***", txt)
open("data/bcheck.txt", "w").write(txt + "\n"); print(txt)
