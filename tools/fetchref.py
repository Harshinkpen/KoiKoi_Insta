import json, os, urllib.request, urllib.parse, urllib.error
T = os.environ["T2"].strip(); U = os.environ["U2"].strip()
WANT = {"DI1L9PSy5e1", "DT7-O7iEqky", "DNlIuX6yHSp", "DMQMMcZyOHu"}
os.makedirs("refvid", exist_ok=True)
after, found = "", {}
for page in range(4):
    cur = f".after({after})" if after else ""
    f = f"business_discovery.username(anujbuilds){{media.limit(40){cur}{{id,permalink,media_url,timestamp}}}}"
    url = f"https://graph.facebook.com/v25.0/{U}?" + urllib.parse.urlencode({"fields": f})
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + T})
    try:
        with urllib.request.urlopen(r, timeout=90) as resp: d = json.load(resp)
    except Exception as e:
        print("lookup failed", type(e).__name__); break
    m = d["business_discovery"]["media"]
    for x in m.get("data", []):
        code = x["permalink"].rstrip("/").split("/")[-1]
        if code in WANT: found[code] = x.get("media_url")
    after = m.get("paging", {}).get("cursors", {}).get("after", "")
    if not after or len(found) == len(WANT): break
for code in WANT:
    u = found.get(code)
    if not u: print(code, "no video url"); continue
    try:
        urllib.request.urlretrieve(u, f"refvid/{code}.mp4"); print(code, "downloaded", os.path.getsize(f"refvid/{code}.mp4"))
    except Exception as e:
        print(code, "download failed", type(e).__name__)
