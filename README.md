# cairn

A local, evidence-first incident-triage engine built incrementally with [`smolagents`](https://github.com/huggingface/smolagents) and an OpenAI-compatible `llama.cpp` server—zero cloud API billing required.

Named after stacked-stone trail markers: every conclusion traces back to an executed check, a local document, or structured policy config.

*(Started alongside and went beyond Hugging Face Agents Course Unit 2.1, using a real HTTP 5xx triage workflow instead of the default party-planning example.)*

## Status

- [x] Minimal repo setup, `.gitignore`, `.env.example`, and dependencies
- [x] Local `llama.cpp` model config & `/v1/models` connectivity check (`src/cairn/model.py`)
- [x] Bare-bones `CodeAgent` loop running against localhost (`src/cairn/agent.py`)
- [x] Sandboxed custom tools (`search_runbook`, `calculate_sla_rate`, `summarize_http_log`, `cluster_log_errors`)
- [x] Structured SLA policy (`policy/sla.yaml`) separated from remediation prose (`docs/http_errors.md`)
- [x] Streaming Drain3 log template clustering & hybrid pipeline (`src/cairn/triage.py`)
- [x] Bounded LLM root-cause brief (`--brief`) with percentage grounding check (`check_brief_grounding`)
- [x] Reproducible multi-scenario log generator, `pytest` suite, and evaluation script (`scripts/eval.py`)
- [ ] Optional future extension: `CodeAgent` vs. `ToolCallingAgent` comparison & JSONL trace logging

## Architecture

1. **Structured policy (`policy/sla.yaml`)** — Hard SLA status codes (`503`, `504`), paging threshold (`0.10%`), and non-SLA 5xx warning threshold (`0.50%`) live in YAML rather than being scraped from Markdown.
2. **Deterministic parsing + path-locked tools (`src/cairn/tools.py`)** — `summarize_http_log` and `cluster_log_errors` enforce `path.parent != log_dir` via `.resolve()` to block path traversal (e.g., `../docs/http_errors.md`).
3. **Streaming log clustering (`Drain3`)** — Strips high-cardinality tokens (timestamps, latencies, request IDs) and collapses 10,000 raw HTTP log lines into deduplicated `<*>` templates with exact counts before any text reaches the LLM.
4. **Bounded LLM brief (`src/cairn/triage.py --brief`)** — Python owns every metric, status classification, and `should_page` verdict. The LLM only correlates Drain3 templates with matching runbook excerpts, and `check_brief_grounding` flags any `%` literal not present in the verified verdict.

## Structure

```text
.
├── .env.example                 # Template for local server URL and model ID
├── requirements.txt             # Dependencies (smolagents[openai], ddgs, pyyaml, drain3, pytest)
├── docs/
│   └── http_errors.md           # Human remediation runbook (503 / 504 checks & escalation)
├── policy/
│   └── sla.yaml                 # Structured SLA codes, paging & non-SLA warning thresholds
├── scripts/
│   ├── make_sample_logs.py      # Seeded generator for 3 x 10,000-line log scenarios
│   └── eval.py                  # Deterministic scenario accuracy & latency harness
├── tests/
│   └── test_triage.py           # Pytest suite (scenarios, YAML flip, traversal, grounding)
└── src/
    └── cairn/
        ├── __init__.py
        ├── model.py             # OpenAI-compatible endpoint check & build_model()
        ├── tools.py             # @tool functions + YAML loader + Drain3 clustering
        ├── agent.py             # Autonomous smolagents CodeAgent baseline
        └── triage.py            # Deterministic-core hybrid triage pipeline (+ --brief)
```

## Quickstart

1. Start an OpenAI-compatible local server (for example, `llama.cpp` serving on `http://127.0.0.1:9931/v1`).
2. Create a virtual environment and install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux: source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `LOCAL_API_BASE` and `MODEL_ID` (leave `MODEL_ID` blank to auto-pick the first served model from `/v1/models`), then verify connectivity:

   ```powershell
   python -m src.cairn.model
   ```

4. Generate the reproducible sample logs, run tests, and run the evaluation harness:

   ```powershell
   python scripts/make_sample_logs.py
   pytest -v
   python -m scripts.eval
   ```

5. Run the hybrid triage pipeline on any scenario:

   ```powershell
   python -m src.cairn.triage normal.log
   python -m src.cairn.triage outage_db_pool.log
   python -m src.cairn.triage silent_500_storm.log
   ```

6. Run with the optional bounded LLM root-cause brief (`triage.py` reads `CAIRN_*` env vars and defaults to `http://127.0.0.1:9931/v1` and `Qwen3.5-4B-abliterated-Q4_K_M`):

   ```powershell
   $env:CAIRN_API_BASE="[http://127.0.0.1:9931/v1](http://127.0.0.1:9931/v1)"
   $env:CAIRN_API_KEY="local"
   $env:CAIRN_MODEL_ID="Qwen3.5-4B-abliterated-Q4_K_M"
   python -m src.cairn.triage outage_db_pool.log --brief
   ```

*(You can also run the autonomous `CodeAgent` baseline with `python -m src.cairn.agent`.)*

## Lab Notes & Benchmarks

All local runs executed against `llama.cpp` (`http://127.0.0.1:9931/v1`).

### Connectivity Check
- `Gemma-4-12B-OBLITERATED-Q4_K_M` returned `"cairn online"` in **19.97s**.
- Switched iteration to `Qwen3.5-4B-abliterated-Q4_K_M` for faster turnarounds.

### Raw LLM vs. `CodeAgent` (`"Count how many time the letter r appears in strawberry"`)

| Setup | Model | Answer | Notes |
| :--- | :--- | :--- | :--- |
| Raw chat (`/v1/chat/completions`, no code) | `Qwen3.5-4B-abliterated-Q4_K_M` | **5** (wrong) | Hallucinated `'r'` at positions 2, 4, 6, 8, and 10 inside `reasoning_content` |
| `CodeAgent` (`tools=[]`, Run 1) | `Qwen3.5-4B-abliterated-Q4_K_M` | **3** (right) | 5 steps, 85.73s, 11,922 input / 909 output tokens |
| `CodeAgent` (`tools=[]`, Run 2, `verbosity_level=2`) | `Qwen3.5-4B-abliterated-Q4_K_M` | **3** (right) | 2 steps, 31.28s, 4,344 input / 387 output tokens |

### Autonomous `CodeAgent` vs. Hybrid Pipeline (`http.log`, 10,000 lines)

| Approach | Runtime | Tokens (verdict) | SLA Rate | `should_page` | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CodeAgent` (`agent.py`) | 315.02s (6 steps) | 20,947 in / 2,057 out | `0.09%` | `True` (wrong) | Overrode `calculate_sla_rate` returning `False` |
| Deterministic `triage.py` v1 | **9.7 ms** | 0 | `0.09%` | `False` (exact) | Wired directly from structured tool dict |
| `triage.py` v1 + template-echo LLM | 125.7s | 1 call | `0.09%` | `False` (exact) | Echoed 4 structured bullets — f-string beats LLM here |

### Multi-Scenario Suite (`policy/sla.yaml` + Drain3)

| Scenario | Status | SLA (503+504) | Non-SLA 5xx | Clusters | Verdict Time |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `normal.log` | `HEALTHY` | `0.09%` (`False`) | `0.11%` (`False`) | 4 | 14.9 ms |
| `outage_db_pool.log` | `PAGE_ON_CALL` | `0.45%` (`True`) | `0.15%` (`False`) | 5 | 11.6 ms |
| `silent_500_storm.log` | `WARN_NON_SLA_5XX` | `0.02%` (`False`) | `1.48%` (`True`) | 3 | 15.6 ms |

Running `outage_db_pool.log --brief` generated the LLM root-cause correlation in **41.5s** with **0 grounding warnings** (citing `POST /api/checkout`, `503 DBPoolExhausted`, `deploy v2.14.0`, the `auth-service` circuit breaker, and `orders_idx` slow query timeouts).

## Failure Modes Observed on a 4B Local Model

1. **Hidden thinking (`reasoning_content`):** `llama.cpp` splits internal reasoning into `reasoning_content`, leaving visible `content` blank if a step stops early (e.g., 146 output tokens in Step 1 of `strawberry` Run 2 and blank Step 3 in the 3-tool run).
2. **Unicode smart-quote `SyntaxError`:** Repeatedly emitted `’` (`U+2019`) instead of ASCII `'`, breaking Python parsing until falling back to `"`.
3. **Compounding token cost:** Every retry resends the full growing prompt + history, multiplying latency and input tokens (up to 20,947 input tokens in a 6-step run).
4. **Skipped tool lookup & phantom tools:** Called nonexistent `web_search(...)` and answered from prior assumptions until `instructions=` constrained allowed tools and lookup order.
5. **Prose-output regex scraping:** Returning a formatted sentence from `calculate_sla_rate` led the model to regex-parse status code `503` as a **`503.0%`** error rate (5 steps, 181.59s); fixed by returning structured `dict` outputs.
6. **Blind same-step dependency:** Calling `search_runbook` and `calculate_sla_rate` inside one code block caused the model to guess `threshold = 0.10` before seeing the runbook output.
7. **Prose-to-literal boolean flip:** After `calculate_sla_rate` returned `page_on_call: False`, `final_answer` hardcoded `should_page: True`; fixed by keeping decision logic in deterministic Python.
8. **Remaining `--brief` misses:** On `outage_db_pool.log --brief`, `Qwen3.5-4B` omitted the runbook's 30-minute rollback rule for `deploy=v2.14.0` and did not explicitly note missing dedicated runbook coverage for HTTP 500/502.

## Security Note

`CodeAgent` executes generated Python using `smolagents`' `LocalPythonExecutor`, which applies best-effort import and syntax restrictions and is **not** a true OS/container sandbox. Do not expose it to untrusted prompts or privileged files; use container/remote execution (`docker`, `e2b`, `modal`, or `blaxel`) for untrusted inputs. File tools in `src/cairn/tools.py` additionally enforce folder-level containment (`path.parent != log_dir`) against `../` traversal.