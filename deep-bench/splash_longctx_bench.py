#!/usr/bin/env python3
"""Long-context benchmark for a running Splash server.

Builds a unique prompt near the requested token count (unique text per run so
prompt-cache reuse cannot flatter the prefill measurement), then records client
TTFT/decode and the server's own memory accounting and throughput gauges.

usage: splash_longctx_bench.py URL MODEL PROMPT_TOKENS [MAX_TOKENS]
"""
import json
import random
import re
import subprocess
import sys
import time
import urllib.request

WORDS = (
    "archive ledger signal vector lattice orbit cipher harbor meadow quartz "
    "tunnel fabric compass ember glacier thistle canopy prairie beacon cobalt "
    "anvil raven summit delta furnace hollow ingot juniper kernel lantern "
    "marble nectar opal pepper quarry ribbon saffron timber umber velvet "
    "willow yarrow zephyr basalt cedar dune fjord garnet heath ivory jetty "
    "kestrel lagoon mesa nickel onyx plume reef slate tundra vine wren"
).split()


def pressure():
    level = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip()
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
    free = subprocess.run(["memory_pressure"], capture_output=True, text=True).stdout
    m = re.search(r"System-wide memory free percentage: (\d+)%", free or "")
    return {"level": level, "swap": swap, "free_pct": int(m.group(1)) if m else None}


def metrics(base):
    out = {}
    try:
        text = urllib.request.urlopen(base.rstrip("/") + "/metrics", timeout=10).read().decode()
    except Exception as exc:
        return {"error": repr(exc)}
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        name, _, value = line.rpartition(" ")
        try:
            value = float(value)
        except ValueError:
            continue
        if name in out:
            out[name] += value
        else:
            out[name] = value
    return out


def build_prompt(tokens, seed):
    rng = random.Random(seed)
    parts = ["Read the following technical log carefully. Then reply in exactly this format: a first line 'Beacon: <color>.' naming the beacon color from the final entry, followed by a roughly 300-word summary of the log.\n\n"]
    size = 0
    target = tokens * 4
    n = 0
    while size < target:
        n += 1
        words = " ".join(rng.choice(WORDS) for _ in range(rng.randint(8, 24)))
        sentence = f"Entry {n}: the {words} was recorded near station {rng.randint(1000, 9999)}.\n"
        parts.append(sentence)
        size += len(sentence)
    parts.append("\nFinal entry: the beacon at the last station was cobalt.\n\nBegin your reply now.")
    return "".join(parts)


def run(base, model, prompt_tokens, max_tokens):
    url = base.rstrip("/") + "/v1/chat/completions"
    prompt = build_prompt(prompt_tokens, seed=prompt_tokens)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "max_tokens": max_tokens,
        "temperature": 0,
        "seed": 7,
        "reasoning_effort": "none",
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    before = metrics(base)
    res_before = pressure()
    start = time.perf_counter()
    first = None
    last = None
    text = []
    usage = None
    status = "ok"
    error = None
    try:
        with urllib.request.urlopen(req, timeout=1800) as r:
            for raw in r:
                if not raw.startswith(b"data:"):
                    continue
                val = raw[5:].strip()
                if val == b"[DONE]":
                    break
                event = json.loads(val)
                choice = event.get("choices", [{}])[0]
                delta = choice.get("delta", {})
                content = delta.get("content")
                if content and first is None:
                    first = time.perf_counter()
                if content:
                    text.append(content)
                if event.get("usage"):
                    usage = event["usage"]
                last = time.perf_counter()
    except Exception as exc:
        status = "error"
        error = repr(exc)
    end = last or time.perf_counter()
    out_tokens = (usage or {}).get("completion_tokens") or len("".join(text).split())
    after = metrics(base)
    prefill_delta = after.get("splash_prefill_input_tokens_total", 0) - before.get("splash_prefill_input_tokens_total", 0)
    decode_delta = after.get("splash_decode_output_tokens_total", 0) - before.get("splash_decode_output_tokens_total", 0)
    return {
        "status": status,
        "error": error,
        "requested_prompt_tokens": prompt_tokens,
        "prompt_tokens_server": prefill_delta if prefill_delta else (usage or {}).get("prompt_tokens"),
        "completion_tokens": out_tokens,
        "client_ttft_s": round((first or end) - start, 3),
        "total_s": round(end - start, 3),
        "client_decode_tps": round(out_tokens / max(end - (first or start), 1e-9), 1),
        "server_prefill_tps": after.get("splash_prefill_tokens_per_second"),
        "server_decode_tps": after.get("splash_decode_tokens_per_second"),
        "server_decode_tokens": decode_delta,
        "kv_current_mb": round(after.get("splash_memory_account_bytes{account=\"kv\",measure=\"current\"}", 0) / 1e6, 1),
        "kv_cap_mb": round(after.get("splash_memory_account_bytes{account=\"kv\",measure=\"cap\"}", 0) / 1e6, 1),
        "hot_kv_cap_mb": round(after.get("splash_memory_account_bytes{account=\"hot_kv\",measure=\"cap\"}", 0) / 1e6, 1),
        "states_mb": round(after.get("splash_memory_account_bytes{account=\"states\",measure=\"current\"}", 0) / 1e6, 1),
        "pressure_level": after.get("splash_memory_pressure{state=\"normal\"}"),
        "before": res_before,
        "after": pressure(),
        "response": "".join(text)[:300],
    }


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit("usage: splash_longctx_bench.py URL MODEL PROMPT_TOKENS [MAX_TOKENS]")
    result = run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 256)
    print(json.dumps(result, indent=2))
