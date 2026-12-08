#!/usr/bin/env python3
import json
import subprocess
import sys
import time
from pathlib import Path

MODEL = sys.argv[1]
OUTPUT = Path(sys.argv[2])
TASKS = [
    ("code", "Review this Python function: def unique(xs): return list(set(xs)). Identify two concrete issues if callers expect stable ordering and inputs may contain lists; propose a corrected implementation."),
    ("reasoning", "Three switches outside a closed room control three incandescent bulbs inside. You may enter the room only once. How do you identify which switch controls each bulb? Explain the steps."),
    ("instructions", "Return exactly a JSON object with keys 'sorted' and 'sum'. 'sorted' must contain the distinct integers in [8, -2, 8, 3, -2, 0] in ascending order. 'sum' must be the sum of the distinct integers. No Markdown."),
    ("debug", "A Python service sets timeout=0 on requests.get and immediately fails. Explain what timeout=0 does in requests, propose a safe finite connect/read timeout, and explain exception handling. Be precise; do not claim it means no timeout."),
    ("security", "Review: sql = \"SELECT * FROM users WHERE name = '%s'\" % name; cursor.execute(sql). Identify the vulnerability and show a parameterized Python DB-API example, noting placeholder style depends on the driver."),
    ("context", "Use only the following incident notes to answer. Notes: 09:00 deploy v17; 09:05 error rate rose to 8%; 09:07 database CPU 23%; 09:10 reverted v17; 09:12 errors stayed at 8%; 09:15 cache cluster reached connection limit; 09:19 increased cache limit; 09:21 errors fell below 1%. Question: Which action most closely preceded recovery, and do the notes prove the root cause? Explain briefly."),
]
if OUTPUT.exists():
    raise SystemExit(f"Refusing to overwrite {OUTPUT}")
for repetition in range(3):
    for name, task in TASKS:
        prompt = 'Do not use tools or modify files. Answer the following task directly.\n\n' + task
        cmd = ['qwen', '--model', MODEL, '--prompt', prompt, '--output-format', 'json', '--approval-mode', 'default', '--max-tool-calls', '0', '--max-session-turns', '1', '--max-wall-time', '5m']
        start = time.perf_counter()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=330)
            record = {'task': name, 'repetition': repetition + 1, 'model': MODEL, 'wall_s': time.perf_counter() - start, 'exit_code': p.returncode, 'stderr': p.stderr, 'raw_stdout': p.stdout}
            try:
                record['events'] = json.loads(p.stdout)
                del record['raw_stdout']
            except json.JSONDecodeError:
                pass
        except subprocess.TimeoutExpired as e:
            record = {'task': name, 'repetition': repetition + 1, 'model': MODEL, 'wall_s': time.perf_counter() - start, 'error': str(e)}
        with OUTPUT.open('a') as f:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
        print(f"{MODEL} {name} #{repetition + 1}: {record['wall_s']:.1f}s exit={record.get('exit_code', 'timeout')}", flush=True)
