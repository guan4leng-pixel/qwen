import json,sys,time,urllib.request,subprocess,os
URL=sys.argv[1]; MODEL=sys.argv[2]; OUT=sys.argv[3]
contexts=[512,2048,4096,8192]
unit='The history of computing includes early mechanical calculators, vacuum-tube computers, transistorized systems, integrated circuits, and modern programmable machines. '
def prompt(n): return (unit*((n*4//len(unit))+2))[:n*4]
def snap():
 p=subprocess.run(['sysctl','-n','kern.memorystatus_vm_pressure_level'],capture_output=True,text=True).stdout.strip()
 s=subprocess.run(['sysctl','-n','vm.swapusage'],capture_output=True,text=True).stdout.strip()
 return {'pressure_level':p,'swap':s}
results=[]
for n in contexts:
 body={'model':MODEL,'messages':[{'role':'user','content':prompt(n)}],'stream':True,'max_tokens':256,'temperature':0,'seed':7,'reasoning_effort':'none'}
 req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 before=snap(); start=time.perf_counter(); first=None; last=None; text=[]; usage=None
 try:
  with urllib.request.urlopen(req,timeout=300) as r:
   for raw in r:
    if not raw.startswith(b'data:'): continue
    v=raw[5:].strip()
    if v==b'[DONE]': break
    e=json.loads(v); d=e.get('choices',[{}])[0].get('delta',{})
    if d.get('content') and first is None: first=time.perf_counter()
    if d.get('content'): text.append(d['content'])
    if e.get('usage'): usage=e['usage']
    last=time.perf_counter()
  end=last or time.perf_counter(); out=(usage or {}).get('completion_tokens',len(''.join(text).split()))
  results.append({'requested_context':n,'server_usage':usage,'client_ttft_s':(first or end)-start,'total_s':end-start,'client_generation_tps':out/max(end-(first or start),1e-9),'response':''.join(text)[:250],'before':before,'after':snap(),'status':'ok'})
 except Exception as e: results.append({'requested_context':n,'before':before,'after':snap(),'status':'error','error':repr(e)})
 print(json.dumps(results[-1]),flush=True)
json.dump({'url':URL,'model':MODEL,'contexts':results},open(OUT,'w'),indent=2)
