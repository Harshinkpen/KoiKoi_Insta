import json, os, urllib.request, urllib.parse, urllib.error
def get(tok, path, params):
    url = "https://graph.facebook.com/v25.0/" + path + "?" + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp: return True, json.load(resp)
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode()).get("error", {})
        except Exception: err = {}
        return False, {"code": err.get("code"), "msg": str(err.get("message", ""))[:160]}
for label, T, U in (("BUILDS", os.environ["T2"].strip(), os.environ["U2"].strip()),
                    ("TWOGETHER", os.environ["T1"].strip(), os.environ["U1"].strip())):
    print("==", label)
    ok, d = get(T, f"{U}/media", {"fields": "id,timestamp,comments_count", "limit": 3})
    for m in (d.get("data", []) if ok else []):
        ok2, c = get(T, f"{m['id']}/comments", {"fields": "id,text,username,timestamp,hidden,from", "limit": 50})
        items = c.get("data", []) if ok2 else []
        print(m["timestamp"], "count:", m.get("comments_count"), "visible:", len(items), "" if ok2 else c)
        for x in items[:6]:
            print("   ", x.get("timestamp"), "@" + str(x.get("username")), "hidden=" + str(x.get("hidden")), repr((x.get("text") or "")[:40]))
