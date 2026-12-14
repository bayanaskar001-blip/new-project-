import json, sys, time, urllib.request
H={"Authorization":"Key dummy","Content-Type":"application/json"}
def req(url,data=None):
    r=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,headers=H,method="POST" if data is not None else "GET")
    with urllib.request.urlopen(r,timeout=120) as f: return json.load(f)
def run(ep,args,timeout=900):
    s=req(f"https://queue.fal.run/{ep}",args)
    t=time.time()
    while time.time()-t<timeout:
        st=req(s["status_url"])
        if st["status"]=="COMPLETED":
            return req(s["response_url"])
        time.sleep(5)
    raise TimeoutError(ep)
def dl(url,path):
    urllib.request.urlretrieve(url,path); return path
if __name__=="__main__":
    ep=sys.argv[1]; args=json.loads(open(sys.argv[2]).read()); out=sys.argv[3]
    try:
        res=run(ep,args)
    except urllib.error.HTTPError as e:
        print("ERR",e.code,e.read().decode()[:800]); sys.exit(1)
    json.dump(res,open(out+".json","w"),ensure_ascii=False,indent=1)
    url=(res.get("video") or res.get("audio") or res.get("audio_file") or (res.get("images") or [{}])[0]).get("url")
    ext=url.split("?")[0].rsplit(".",1)[-1]
    print(dl(url,f"{out}.{ext}"))
