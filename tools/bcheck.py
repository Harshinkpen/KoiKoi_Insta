# run 2026-12-15T22:11
# run 2026-12-14T22:11
# run 2026-12-13T22:11
# run 2026-12-13T20:09
# run 2026-12-12T22:08
# run 2026-12-12T02:48
# run 2026-12-10T22:08
# run 2026-12-09T21:08
# run 2026-12-09T17:53
# run 2026-12-09T12:25
# run 2026-12-07T22:08
# run 2026-12-07T20:08
# run 2026-12-07T14:50
# run 2026-12-06T22:08
# run 2026-12-06T13:08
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
r = get(f"{U}/media", fields="timestamp,permalink,media_product_type,caption", limit=9)
for m in r.get("data", []):
    ins = get(f"{m['id']}/insights", metric="views,reach,likes,comments,shares,saved,ig_reels_avg_watch_time,total_interactions")
    out.append("  " + ", ".join(f"{x['name']}={x['values'][0]['value']}" for x in ins.get("data", [])) + (" ERR " + ins["error"][:120] if "error" in ins else ""))
    out.append(f"{m.get('timestamp')} {m.get('media_product_type')} {m.get('permalink')} | {(m.get('caption') or '')[:50]!r}")
if "error" in r: out.append("media error: " + r["error"])
lim = get(f"{U}/content_publishing_limit", fields="quota_usage,config")
out.append("publish limit: " + json.dumps(lim)[:300])
txt = "\n".join(out)
txt = re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}", "***", txt)
open("data/bcheck.txt", "w").write(txt + "\n"); print(txt)
