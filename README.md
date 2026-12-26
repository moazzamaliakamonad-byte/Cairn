# cairn

A local, evidence-first engineering agent built incrementally with [`smolagents`](https://github.com/huggingface/smolagents) and an OpenAI-compatible `llama.cpp` server—zero cloud API billing required.

Named after stacked-stone trail markers: every conclusion should trace back to an executed check, a local document, or a cited source.

*(Built alongside and going beyond Hugging Face Agents Course Unit 2.1, using a real engineering triage workflow instead of the default party-planning example.)*

## Status

- [x] Minimal repo setup, `.gitignore`, `.env.example`, and dependencies
- [x] Local `llama.cpp` model config & `/v1/models` connectivity check (`src/cairn/model.py`)
- [x] Bare-bones `CodeAgent` loop running against localhost (`src/cairn/agent.py`)
- [ ] First custom tool (coming next)
- [ ] Local runbook/doc retrieval (agentic RAG)
- [ ] Web search tool & `CodeAgent` vs. `ToolCallingAgent` comparison
- [ ] Multi-agent setup (manager + web search agent)
- [ ] JSONL trace logging & small evaluation harness

## Structure

```text
.
├── .env.example        # Template for local server URL and model ID
├── requirements.txt    # Minimal dependencies (smolagents[openai], ddgs)
└── src/
    └── cairn/
        ├── __init__.py
        ├── model.py    # OpenAI-compatible endpoint check & build_model()
        └── agent.py    # Minimal standalone CodeAgent learning script
```

## Quickstart

1. Start an OpenAI-compatible local server (for example, `llama.cpp` serving on `http://localhost:9931/v1`).
2. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux
   # source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `LOCAL_API_BASE` and `MODEL_ID` (leave `MODEL_ID` blank to auto-pick the first served model from `/v1/models`).
4. Verify server connectivity:

   ```bash
   python -m src.cairn.model
   ```

5. Run the minimal `CodeAgent`:

   ```bash
   python src/cairn/agent.py
   ```

   *(Note: `src/cairn/agent.py` currently initializes `OpenAIModel` directly as a minimal standalone step before wiring back into `model.py`.)*

## Lab Notes (Observed Experiments)

Real findings from running locally on `llama.cpp` (`http://localhost:9931/v1`):

### Connectivity Check
- `Gemma-4-12B-OBLITERATED-Q4_K_M` returned `"cairn online"` in **19.97s**.
- Switched iteration to `Qwen3.5-4B-abliterated-Q4_K_M` for faster turnarounds.

### Raw LLM vs. `CodeAgent` (`"Count how many time the letter r appears in strawberry"`)

| Setup | Model | Answer | Notes |
| :--- | :--- | :--- | :--- |
| Raw chat (`/v1/chat/completions`, no code) | `Qwen3.5-4B-abliterated-Q4_K_M` | **5** (wrong) | Hallucinated `'r'` at positions 2, 4, 6, 8, and 10 inside `reasoning_content` |
| `CodeAgent` (`tools=[]`, Run 1) | `Qwen3.5-4B-abliterated-Q4_K_M` | **3** (right) | 5 steps, 85.73s, 11,922 input / 909 output tokens |
| `CodeAgent` (`tools=[]`, Run 2, `verbosity_level=2`) | `Qwen3.5-4B-abliterated-Q4_K_M` | **3** (right) | 2 steps, 31.28s, 4,344 input / 387 output tokens |

### Failure Modes Observed on a 4B Local Model
1. **Hidden thinking (`reasoning_content`):** `llama.cpp` splits internal reasoning into `reasoning_content`, leaving `content` blank if a step stops early (e.g., 146 output tokens generated in Step 1 of Run 2 with empty visible output).
2. **Unicode smart-quote `SyntaxError`:** The model repeatedly emitted `’` (`U+2019`) instead of ASCII `'`, breaking Python parsing until it fell back to `"`.
3. **Compounding token cost:** Every retry resends the full growing prompt + history, so small syntax/empty-output errors quickly multiply latency and input tokens.

## Security Note

`CodeAgent` executes generated Python using `smolagents`' `LocalPythonExecutor`. It applies best-effort import and syntax restrictions, **not** a true OS/container sandbox. Do not expose this setup to untrusted prompts or privileged local files.