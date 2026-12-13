import json, os, re, sys
sys.path.insert(0, "scripts")
import ig
qs = ["Khat Navjot Ahuja","Barsaat Banjaare","Bairan Banjaare","Arz Kiya Hai Anuv Jain","Alfaaz Hamza Malik","Tu Keh De Toh Anuv Jain",
      "Dilruba Dilnasheen","I Met Her Again Maan Panu","Gehra Hua","December Magic","Ehsaas","Mast Magan","Labon Ko","Be My Baby",
      "jingle bells","christmas","hindi romantic","hindi sad","lofi love",""]
out=[]
for q in qs:
    params={"audio_type":"music","user_id":ig.IG_ID}
    if q: params["search_query"]=q
    try:
        items=ig._audio_items(ig.call("GET","ig_audio",params, token=ig.MUSIC_TOKEN or None))
        out.append(f"## {q or 'TRENDING'}: " + " | ".join(f"{a.get('title','?')} — {a.get('artist_name') or a.get('display_artist','?')} [{a.get('id')}]" for a in items[:5]))
    except Exception as e:
        out.append(f"## {q}: ERR " + re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}","***",str(e))[:150])
txt=re.sub(r"(EAA|IGAA)[A-Za-z0-9]{20,}","***","\n".join(out))
open("data/musiccheck.txt","w").write(txt+"\n"); print(txt)
