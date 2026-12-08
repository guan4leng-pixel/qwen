#!/usr/bin/env python3
import json, subprocess, sys, time
from pathlib import Path
model, output = sys.argv[1], Path(sys.argv[2])
tasks = [
 ('code', 'Do not use tools. In at most 120 words, identify two issues with list(set(xs)) when stable order and list elements matter, and give one correct implementation.'),
 ('reasoning', 'Do not use tools. Solve the three-switches and three-bulbs puzzle in at most 120 words, giving the exact steps.'),
 ('structured', 'Do not use tools. Return exactly JSON, with no Markdown: {"sorted": distinct ascending values from [8,-2,8,3,-2,0], "sum": their sum}.'),
]
if output.exists(): raise SystemExit(f'{output} exists')
for rep in range(2):
 for name, prompt in tasks:
  cmd=['qwen','--model',model,'--prompt',prompt,'--output-format','json','--approval-mode','default','--max-tool-calls','0','--max-session-turns','1','--max-wall-time','120s']
  t=time.perf_counter()
  try:
   p=subprocess.run(cmd,capture_output=True,text=True,timeout=145)
   r={'model':model,'task':name,'rep':rep+1,'wall_s':time.perf_counter()-t,'exit_code':p.returncode,'stderr':p.stderr}
   try:r['events']=json.loads(p.stdout)
   except: r['stdout']=p.stdout
  except subprocess.TimeoutExpired as e:r={'model':model,'task':name,'rep':rep+1,'wall_s':time.perf_counter()-t,'timeout':True}
  with output.open('a') as f:f.write(json.dumps(r,ensure_ascii=False)+'\n')
  print(model,name,rep+1,round(r['wall_s'],1),r.get('exit_code','timeout'),flush=True)
