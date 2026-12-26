from smolagents import CodeAgent, OpenAIModel, tools
from src.cairn.tools import search_runbook, calculate_sla_rate, summarize_http_log

model = OpenAIModel(
    model_id="Qwen3.5-4B-abliterated-Q4_K_M",
    api_base="http://localhost:9931/v1",
    api_key="not-needed"
)

agent = CodeAgent(
    tools = [search_runbook, calculate_sla_rate, summarize_http_log],
    model = model,
    verbosity_level =  2,
    max_steps=6,
    instructions=(
        "You are Cairn, an incident-triage assistant. "
        "Available tools are ONLY `search_runbook`, `summarize_http_log`, "
        "`calculate_sla_rate`, and `final_answer`. There is NO `web_search` tool—never call it. "
        "Pass just the filename (e.g., \"http.log\"), not \"logs/http.log\", to `summarize_http_log`. "
        "Its returned `counts` dict uses string keys (e.g., `summary[\"counts\"].get(\"503\", 0)`). "
        "Call `search_runbook` for the SLA policy, `summarize_http_log` for the counts, "
        "and `calculate_sla_rate` for the error rate and paging decision."
    ),
)

answer = agent.run(
    "Triage http.log in logs/ against our HTTP 5xx runbook. "
    "What is our SLA error rate, should we page the on-call engineer, "
    "and what is the first thing to check for HTTP 503?"
)

print(answer)