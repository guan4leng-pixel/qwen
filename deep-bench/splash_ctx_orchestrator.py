#!/usr/bin/env python3
"""Restart Splash at each requested context and benchmark it cold.

usage: splash_ctx_orchestrator.py CONTEXT [CONTEXT ...]
Writes deep-bench/splash_longctx_results.json and prints one JSON line per context.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8000"
MODEL = "mlx-community/Qwen4-35B-A3B-3bit-text"
MODEL_DIR = "/Users/allen/.cache/huggingface/hub/models--mlx-community--Qwen4-35B-A3B-3bit-text/snapshots/4516e87f30a760cf71d80a71b3f36fbdd866242a"
DRAFT_DIR = "/Users/allen/.cache/huggingface/hub/models--RadixArk--Qwen4-35B-A3B-Dflash2/snapshots/162f0a55c9d0649a91eaf7d4514df15f6c5c95c8"
LOG = "/Users/allen/Documents/Qwen/deep-bench/splash-serve.log"
OUT = "/Users/allen/Documents/Qwen/deep-bench/splash_longctx_results.json"
PROMPT_RATIO = 0.85
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from splash_longctx_bench import run as bench  # noqa: E402


def server_pids():
    out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    pids = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        pid, _, cmd = line.partition(" ")
        if ("server.server" in cmd and "--port 8000" in cmd) or ("serve-native" in cmd and "Splash/models/.resolved" in cmd):
            pids.append(int(pid))
    return pids


def stop_server():
    for _ in range(2):
        pids = server_pids()
        if not pids:
            return True
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for _ in range(60):
            time.sleep(1)
            if not server_pids():
                return True
        for pid in server_pids():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        time.sleep(2)
    return not server_pids()


def kv_cap_bytes():
    text = urllib.request.urlopen(BASE + "/metrics", timeout=5).read().decode()
    m = re.search(r'splash_memory_account_bytes\{account="kv",measure="cap"\} (\d+)', text)
    return int(m.group(1)) if m else 0


def start_server(ctx):
    cmd = [
        "splash", "serve",
        "--model-dir", MODEL_DIR,
        "--model", MODEL,
        "--draft-model", DRAFT_DIR,
        "--language-only",
        "--offline",
        "--host", "127.0.0.1",
        "--port", "8000",
        f"--max-context={ctx}",
        "--max-concurrent-requests=1",
        "--reasoning-effort=none",
    ]
    log = open(LOG, "w")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.time() + 420
    while time.time() < deadline:
        if proc.poll() is not None and proc.returncode != 0:
            return False, open(LOG).read()[-2000:]
        try:
            with urllib.request.urlopen(BASE + "/ready", timeout=5) as r:
                ready = json.loads(r.read()).get("status") == "ready"
            if ready and models_info().get("max_model_len") == ctx:
                return True, ""
        except Exception:
            pass
        time.sleep(3)
    return False, "readiness timeout: " + open(LOG).read()[-1000:]


def models_info():
    with urllib.request.urlopen(BASE + "/v1/models", timeout=10) as r:
        d = json.loads(r.read())["data"][0]
    return {"max_model_len": d.get("max_model_len"), "context_length": d.get("context_length")}


def accounts():
    text = urllib.request.urlopen(BASE + "/metrics", timeout=10).read().decode()
    out = {}
    for line in text.splitlines():
        if line.startswith("splash_memory_account_bytes"):
            name, _, value = line.rpartition(" ")
            out[name] = float(value)
    return {k: round(v / 1e9, 3) for k, v in out.items()}


def main():
    contexts = [int(a) for a in sys.argv[1:]]
    results = json.load(open(OUT)) if os.path.exists(OUT) else {"model": MODEL, "runs": []}
    results["runs"] = [r for r in results.get("runs", []) if r.get("context") not in contexts]
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    for ctx in contexts:
        print(f"[orch] context={ctx}: stopping server", flush=True)
        stop_server()
        print(f"[orch] context={ctx}: starting server", flush=True)
        t0 = time.time()
        ok, err = start_server(ctx)
        load_s = round(time.time() - t0, 1)
        rec = {"context": ctx, "load_s": load_s, "prompt_tokens": int(ctx * PROMPT_RATIO)}
        if not ok:
            rec["status"] = "start_failed"
            rec["error"] = err
            print(json.dumps(rec), flush=True)
            results["runs"].append(rec)
            json.dump(results, open(OUT, "w"), indent=2)
            stop_server()
            continue
        time.sleep(3)
        rec["models"] = models_info()
        rec["accounts_gb"] = accounts()
        print(f"[orch] context={ctx}: ready in {load_s}s, running bench", flush=True)
        rec["bench"] = bench(BASE, MODEL, rec["prompt_tokens"], 256)
        rec["status"] = rec["bench"]["status"]
        print(json.dumps({"context": ctx, "status": rec["status"], "ttft_s": rec["bench"].get("client_ttft_s"), "decode_tps": rec["bench"].get("client_decode_tps"), "kv_mb": rec["bench"].get("kv_current_mb"), "free_pct": rec["bench"].get("after", {}).get("free_pct")}), flush=True)
        results["runs"].append(rec)
        json.dump(results, open(OUT, "w"), indent=2)
        print(f"[orch] context={ctx}: stopping server", flush=True)
        stop_server()
    print("[orch] done", flush=True)


if __name__ == "__main__":
    main()
