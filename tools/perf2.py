import json, os, urllib.request, urllib.parse, urllib.error
T = os.environ["T2"].strip(); U = os.environ["U2"].strip()
def get(path, params):
    url = "https://graph.facebook.com/v25.0/" + path + "?" + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + T})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp: return json.load(resp)
    except urllib.error.HTTPError as e:
        try: return {"error": json.loads(e.read().decode()).get("error", {}).get("message", "")[:120]}
        except Exception: return {"error": e.code}
    except Exception as e:
        return {"error": type(e).__name__}
p = get(U, {"fields": "followers_count,media_count"}); print("account:", {k: p.get(k) for k in ("followers_count", "media_count", "error") if k in p})
for m in get(f"{U}/media", {"fields": "id,timestamp,permalink,like_count,comments_count", "limit": 10}).get("data", []):
    ins = get(f"{m['id']}/insights", {"metric": "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time"})
    vals = {d["name"]: (d.get("values") or [{}])[0].get("value") for d in ins.get("data", [])} if "data" in ins else ins
    print(m["timestamp"], m["permalink"], "likes", m.get("like_count"), "comments", m.get("comments_count"), vals)
