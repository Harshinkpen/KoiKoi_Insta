import json, os, re, sys, time
sys.path.insert(0, "scripts")
import ig
out=[]
def scrub(s): return re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}","***",str(s))
url="https://raw.githubusercontent.com/Harshinkpen/KoiKoi_Insta/main/posts_builds/2026-12-13-maa-thankyou/reel.mp4"
try:
    r=ig.call("POST",f"{ig.IG_ID}/media",{"media_type":"REELS","video_url":url,"caption":"test (not published)","share_to_feed":"false",
        "audio_configuration":json.dumps({"audio_id":"823145229909724","audio_volume":100,"video_volume":0})}, token=ig.MUSIC_TOKEN or None)
    out.append("create: "+scrub(r)[:200])
    cid=r.get("id")
    for i in range(30):
        time.sleep(10)
        s=ig.call("GET",cid,{"fields":"status_code,status"}, token=ig.MUSIC_TOKEN or None)
        if s.get("status_code") in ("FINISHED","ERROR","EXPIRED"): break
    out.append("status: "+scrub(s)[:300])
except Exception as e:
    out.append("ERR "+scrub(e)[:400])
txt="\n".join(out); open("data/musiccheck.txt","w").write(txt+"\n"); print(txt)
