#!/bin/bash
set -euo pipefail

UID_NUM="$(id -u)"
SPLASH_LABEL="com.allen.splash-qwen4"
SPLASH_PLIST="$HOME/Library/LaunchAgents/com.allen.splash-qwen4.plist"
MIRAI_LABEL="com.allen.mirai-qwen4"

wait_up() {
  local model="$1"
  for _ in $(seq 1 90); do
    if curl -sf -m 2 "http://127.0.0.1:8000/v1/models" | /usr/bin/python3 -c 'import json,sys; expected=sys.argv[1]; sys.exit(not any(x.get("id") == expected for x in json.load(sys.stdin).get("data", [])))' "$model" 2>/dev/null; then
      return 0
    fi
    sleep 2
  done
  return 1
}

case "${1:-status}" in
  iq4|iq2)
    if [ "$1" = iq4 ]; then
      variant="UD-IQ4_NL"
    else
      variant="UD-IQ2_XS"
    fi
    model="unsloth/Qwen4-35B-A3B-GGUF:$variant"
    model_dir="$HOME/Documents/Qwen/models/unsloth-Qwen4-35B-A3B-GGUF/$variant"
    [ -d "$model_dir" ] || { echo "Missing model directory: $model_dir" >&2; exit 1; }
    launchctl bootout "gui/${UID_NUM}/${MIRAI_LABEL}" 2>/dev/null || true
    launchctl bootout "gui/${UID_NUM}/${SPLASH_LABEL}" 2>/dev/null || true
    /usr/bin/python3 - "$SPLASH_PLIST" "$model_dir" "$model" <<'PY'
import plistlib
import sys
path, model_dir, model = sys.argv[1:]
with open(path, 'rb') as f:
    config = plistlib.load(f)
args = config['ProgramArguments']
args[args.index('--model-dir') + 1] = model_dir
args[args.index('--model') + 1] = model
with open(path, 'wb') as f:
    plistlib.dump(config, f, sort_keys=False)
PY
    for attempt in 1 2 3 4 5; do
      if launchctl bootstrap "gui/${UID_NUM}" "$SPLASH_PLIST"; then
        break
      fi
      if [ "$attempt" -eq 5 ]; then
        echo "Failed to load Splash launchd job after 5 attempts." >&2
        exit 1
      fi
      sleep 1
    done
    echo "Starting $variant on :8000 ..."
    wait_up "$model" && echo "Ready. In Qwen Code use /model to select $variant."
    ;;
  stop)
    launchctl bootout "gui/${UID_NUM}/${SPLASH_LABEL}" 2>/dev/null || true
    echo "Splash stopped (launchd job unloaded for this session)."
    ;;
  status)
    for port in 8000 8001; do
      model="$(curl -sf -m 2 "http://127.0.0.1:${port}/v1/models" \
        | /usr/bin/python3 -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])' 2>/dev/null || true)"
      if [ -n "$model" ]; then
        echo ":$port -> $model"
      else
        echo ":$port -> down"
      fi
    done
    ;;
  *)
    echo "usage: $0 iq4|iq2|stop|status"
    exit 2
    ;;
esac
