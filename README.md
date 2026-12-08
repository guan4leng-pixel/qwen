# Qwen Workbench

Local benchmarking toolkit for Qwen4 inference engines plus a few standalone games.

## Contents

### Benchmarks
- `bench_engine.py` — generic OpenAI-compatible engine benchmark (prefill/decode TPS, prompt sizes).
- `mirai_benchmark.py` — Mirai Qwen4 35B A3B (port 8001) benchmark wrapper.
- `qwen4_compare.py` — cross-engine comparison helper.
- `qwen_code_quant_benchmark.py` / `qwen_code_quant_benchmark_short.py` — quantization benchmarks for Qwen Code.
- `engine-switch.sh` — switch the active local engine entry in `~/.qwen/settings.json`.
- `deep-bench/` — long-context orchestration scripts (`context_bench.py`, `splash_ctx_orchestrator.py`, `splash_longctx_bench.py`) and their result JSONs.

### Games
- `snake.html` — self-contained neon snake arcade game (no dependencies, works offline).
- `xiangkou-preview.html` / `xiangkou.svg` — logo preview assets.

## Usage

```bash
# Benchmark an OpenAI-compatible endpoint
python3 bench_engine.py http://127.0.0.1:8001/v1 <model> <name> 512 2048

# Play the snake game
open snake.html
```

## Notes

- Heavy artifacts (model weights, venvs, benchmark DBs) are git-ignored — see `.gitignore`.
- Engine ports: Splash on 8000, Mirai on 8001; only one may run at a time on this 32 GB machine.