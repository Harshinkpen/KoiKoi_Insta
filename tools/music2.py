import json, os, urllib.request, urllib.parse, urllib.error
TM = os.environ["TM"].strip(); U2 = os.environ["U2"].strip()
def get(path, params):
    url = "https://graph.facebook.com/v25.0/" + path + "?" + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + TM})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp: return True, json.load(resp)
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode()).get("error", {})
        except Exception: err = {}
        return False, {"code": err.get("code"), "msg": str(err.get("message", ""))[:160].replace(TM, "***")}
    except Exception as e:
        return False, {"err": type(e).__name__}
print("music token clean:", TM != "" and not any(c.isspace() for c in TM))
ok, d = get("me", {"fields": "id"}); print("music token works:", ok, "" if ok else d)
ok, d = get(U2, {"fields": "username"}); print("can see koikoi_builds:", ok, d.get("username") if ok else d)
for q in ["arijit singh", "bollywood romantic", "hindi love song", "birthday song", "happy birthday", "lofi hindi", "kesariya", "apna bana le", "tum se", "hindi"]:
    p = {"audio_type": "music", "user_id": U2}
    if q: p["search_query"] = q
    ok, d = get("ig_audio", p)
    items = (d.get("audio") or d.get("data") or []) if ok else []
    print(f"\nSEARCH '{q or 'trending'}': ok={ok} n={len(items)} {'' if ok else d}")
    for a in items[:8]:
        print(f"  {a.get('audio_id') or a.get('id')} | {a.get('title')} | {a.get('display_artist')} | {a.get('duration_in_ms','')}")
