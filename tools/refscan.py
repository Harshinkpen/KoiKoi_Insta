import json, os, subprocess, sys, urllib.request, urllib.parse, urllib.error
HANDLE = sys.argv[1]
OUT = f"data/ref/{HANDLE}"
os.makedirs(OUT, exist_ok=True)
CREDS = [(os.environ.get("T2", "").strip(), os.environ.get("U2", "").strip()),
         (os.environ.get("T1", "").strip(), os.environ.get("U1", "").strip())]
def scrub(s):
    s = str(s)
    for t, _ in CREDS:
        if t: s = s.replace(t, "***")
    return s
def get(tok, uid, fields):
    url = f"https://graph.facebook.com/v25.0/{uid}?" + urllib.parse.urlencode({"fields": fields})
    r = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    try:
        with urllib.request.urlopen(r, timeout=90) as resp:
            return json.load(resp), None
    except urllib.error.HTTPError as e:
        try: err = json.loads(e.read().decode()).get("error", {})
        except Exception: err = {}
        return None, scrub(f"{e.code} code={err.get('code')} {err.get('message','')}")[:300]
    except Exception as e:
        return None, type(e).__name__
MF = "id,caption,media_type,media_product_type,like_count,comments_count,timestamp,permalink,media_url"
log, media, profile = [], [], {}
done = False
for tok, uid in CREDS:
    if not tok or done: continue
    for mf in (MF + ",view_count", MF):
        after, media, ok = "", [], True
        for page in range(3):
            cur = f".after({after})" if after else ""
            f = f"business_discovery.username({HANDLE}){{username,name,biography,followers_count,media_count,media.limit(40){cur}{{{mf}}}}}"
            d, err = get(tok, uid, f)
            if err:
                log.append(f"page {page} fields={'views' if 'view_count' in mf else 'basic'}: {err}"); ok = page > 0; break
            bd = d["business_discovery"]
            profile = {k: bd.get(k) for k in ("username", "name", "biography", "followers_count", "media_count")}
            m = bd.get("media", {})
            media += m.get("data", [])
            after = m.get("paging", {}).get("cursors", {}).get("after", "")
            if not after: break
        if ok and media:
            done = True; break
def score(m):
    return m.get("view_count") or 0, (m.get("like_count") or 0) + 5 * (m.get("comments_count") or 0)
reels = [m for m in media if m.get("media_product_type") == "REELS" or m.get("media_type") == "VIDEO"]
reels.sort(key=score, reverse=True)
top = reels[:6]
try:
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
except Exception as e:
    model = None; log.append("whisper unavailable: " + type(e).__name__)
for i, m in enumerate(top, 1):
    u = m.get("media_url")
    if not u: m["_note"] = "no media_url"; continue
    vid = f"/tmp/v{i}.mp4"
    try:
        urllib.request.urlretrieve(u, vid)
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", vid], capture_output=True, text=True).stdout.strip()
        m["_duration"] = dur
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-vf", "fps=1,scale=200:-1,tile=8x5", "-frames:v", "1", "-q:v", "5", f"{OUT}/top{i}_sheet.jpg"])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-vf", "fps=2,scale=300:-1,tile=4x2", "-frames:v", "1", "-q:v", "4", f"{OUT}/top{i}_hook.jpg"])
        if model:
            segs, info = model.transcribe(vid)
            m["_lang"] = info.language
            m["_transcript"] = [[round(s.start, 1), s.text.strip()] for s in segs]
    except Exception as e:
        m["_note"] = "analysis failed: " + type(e).__name__
for m in media: m.pop("media_url", None)
json.dump({"profile": profile, "log": log, "count": len(media), "reels": reels, "others": [m for m in media if m not in reels]},
          open(f"{OUT}/data.json", "w"), ensure_ascii=False, indent=1)
print("media:", len(media), "reels:", len(reels), "log:", log)
