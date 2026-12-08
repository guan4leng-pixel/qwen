#!/usr/bin/env python3
"""Same-machine, same-prompt engine benchmark for Qwen4-35B-A3B.

Usage: bench_engine.py URL MODEL NAME [prompt_tokens,...] [max_tokens]

Each request gets a random nonce prefix so prefix caches cannot reuse
state across runs. Decode TPS is measured from first content token to
last content token (client-side, the user-visible rate).
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
import uuid


def resources():
    level = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip()
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
    return {"pressure_level": level, "swap": swap}


def build_prompt(approx_tokens, mode="chat"):
    nonce = uuid.uuid4().hex[:8]
    unit = "Write one concise factual sentence about the history of computing. "
    target_chars = approx_tokens * 4
    body = (unit * (target_chars // len(unit) + 1))[:target_chars]
    if mode == "count":
        return f"Run {nonce}. Ignore the following filler text.\n{body}\n\nOutput the integers from 1 to 280 separated by commas and nothing else."
    return f"Run {nonce}. " + body


def run(url, model, approx_tokens, max_tokens, effort="none", mode="chat"):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(approx_tokens, mode)}],
        "stream": True,
        "max_tokens": max_tokens,
        "temperature": 0,
        "seed": 7,
        "reasoning_effort": effort,
        "ignore_eos": True,
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    first = None
    last = None
    usage = None
    text = []
    stream_tokens = 0
    with urllib.request.urlopen(req, timeout=1800) as resp:
        for raw in resp:
            if not raw.startswith(b"data:"):
                continue
            val = raw[5:].strip()
            if val == b"[DONE]":
                break
            event = json.loads(val)
            choices = event.get("choices") or [{}]
            delta = choices[0].get("delta") or {}
            piece = delta.get("content")
            if piece:
                now = time.perf_counter()
                if first is None:
                    first = now
                text.append(piece)
                stream_tokens += 1
                last = now
            if event.get("usage"):
                usage = event["usage"]
    end = last or time.perf_counter()
    out_tokens = (usage or {}).get("completion_tokens") or stream_tokens
    decode_s = max(end - (first or start), 1e-9)
    return {
        "requested_prompt_tokens": approx_tokens,
        "server_prompt_tokens": (usage or {}).get("prompt_tokens"),
        "completion_tokens": out_tokens,
        "ttft_s": (first or end) - start,
        "decode_tps": out_tokens / decode_s,
        "total_s": end - start,
        "resources": resources(),
    }


def main():
    if len(sys.argv) < 4:
        raise SystemExit("usage: bench_engine.py URL MODEL NAME [prompt_tokens,...] [max_tokens]")
    url, model, name = sys.argv[1:4]
    sizes = [int(x) for x in (sys.argv[4].split(",") if len(sys.argv) > 4 else ["1024", "4096", "16384"])]
    max_tokens = int(sys.argv[5]) if len(sys.argv) > 5 else 256
    effort = sys.argv[6] if len(sys.argv) > 6 else "none"
    mode = sys.argv[7] if len(sys.argv) > 7 else "chat"
    result = {"engine": name, "model": model, "url": url,
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "max_tokens": max_tokens, "reasoning_effort": effort, "mode": mode, "runs": []}
    for size in sizes:
        print(f"[{name}] prompt~{size} tokens ...", file=sys.stderr, flush=True)
        run_result = run(url, model, size, max_tokens, effort, mode)
        print(f"[{name}] prompt~{size}: ttft={run_result['ttft_s']:.2f}s "
              f"decode={run_result['decode_tps']:.1f} tok/s", file=sys.stderr, flush=True)
        result["runs"].append(run_result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
