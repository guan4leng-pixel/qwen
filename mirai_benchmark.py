#!/usr/bin/env python3
import json, os, subprocess, sys, time, urllib.request

URL = "http://127.0.0.1:8000/v1/chat/completions"
MODEL = "alibaba:qwen4:35b:a3b:mirai:mirai-s:2"
TESTS = [("T01", 512, 256), ("T02", 4096, 256)]


def pressure():
    level = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip()
    vm = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
    return {"pressure_level": level, "vm_stat": vm, "swap": swap}


def prompt(tokens):
    unit = "Write one concise factual sentence about the history of computing. "
    return (unit * ((tokens * 4 // len(unit)) + 1))[:tokens * 4]


def run(name, input_tokens, max_tokens):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt(input_tokens)}], "stream": True, "max_tokens": max_tokens, "temperature": 0, "reasoning_effort": "disabled", "seed": 7}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    start = time.perf_counter(); first = None; chunks = []; usage = None
    with urllib.request.urlopen(req, timeout=900) as response:
        for line in response:
            if not line.startswith(b"data:"): continue
            value = line[5:].strip()
            if value == b"[DONE]": break
            event = json.loads(value)
            if first is None: first = time.perf_counter()
            chunks.append(event)
            if event.get("usage"): usage = event["usage"]
    end = time.perf_counter()
    text = "".join(c.get("choices", [{}])[0].get("delta", {}).get("content", "") or "" for c in chunks)
    output_tokens = (usage or {}).get("completion_tokens", len(text.split()))
    generated_time = max(end - (first or start), 1e-9)
    return {"test": name, "requested_input_tokens": input_tokens, "max_output_tokens": max_tokens, "server_usage": usage, "output_tokens": output_tokens, "ttft_s": (first or end) - start, "total_s": end - start, "generation_tps": output_tokens / generated_time, "peak_generation_tps": None, "response_preview": text[:500], "resource_end": pressure()}


if __name__ == "__main__":
    results = {"started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "model": MODEL, "tests": []}
    for test in TESTS:
        results["tests"].append(run(*test))
    print(json.dumps(results, indent=2))
