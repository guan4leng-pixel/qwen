#!/usr/bin/env python3
import json, subprocess, sys, time, urllib.request

def pressure():
    return {"level": subprocess.run(["sysctl","-n","kern.memorystatus_vm_pressure_level"],capture_output=True,text=True).stdout.strip(), "swap": subprocess.run(["sysctl","-n","vm.swapusage"],capture_output=True,text=True).stdout.strip()}

def run(url, model, prompt, max_tokens=128):
    body={"model":model,"messages":[{"role":"user","content":prompt}],"stream":True,"max_tokens":max_tokens,"temperature":0,"seed":7,"reasoning_effort":("none" if "splash" in model.lower() or model.startswith("local/") else "disabled")}
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    start=time.perf_counter(); first_content=None; last=None; usage=None; text=[]
    with urllib.request.urlopen(req,timeout=300) as r:
        for raw in r:
            if not raw.startswith(b"data:"): continue
            val=raw[5:].strip()
            if val==b"[DONE]": break
            e=json.loads(val); ch=e.get("choices",[{}])[0]; d=ch.get("delta",{})
            if d.get("content") and first_content is None: first_content=time.perf_counter()
            if d.get("content"): text.append(d["content"])
            if e.get("usage"): usage=e["usage"]
            last=time.perf_counter()
    end=last or time.perf_counter(); out=(usage or {}).get("completion_tokens",len("".join(text).split()))
    return {"model":model,"prompt_tokens":(usage or {}).get("prompt_tokens"),"completion_tokens":out,"ttft_s":(first_content or end)-start,"decode_tps":out/max(end-(first_content or start),1e-9),"total_s":end-start,"spec_verify_ct":(usage or {}).get("spec_verify_ct"),"response":"".join(text)[:300],"resources":pressure()}

if __name__ == "__main__":
    prompt="Write one concise factual sentence about the history of computing. "*100
    if len(sys.argv)!=4: raise SystemExit("usage: qwen4_compare.py URL MODEL NAME")
    print(json.dumps({"name":sys.argv[3],"result":run(sys.argv[1],sys.argv[2],prompt)},indent=2))
