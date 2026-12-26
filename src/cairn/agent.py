from smolagents import CodeAgent, OpenAIModel, tools
from src.cairn.tools import search_runbook, calculate_sla_rate

model = OpenAIModel(
    model_id="Qwen3.5-4B-abliterated-Q4_K_M",
    api_base="http://localhost:9931/v1",
    api_key="not-needed"
)

agent = CodeAgent(
    tools = [search_runbook, calculate_sla_rate],
    model = model,
    verbosity_level =  2,
    max_steps=6,
    instructions=(
        "You are Cairn, an incident-triage assistant. "
        "Available tools are ONLY `search_runbook`, `calculate_sla_rate`, and `final_answer`. "
        "There is NO `web_search` tool—never call it. "
        "First copy every HTTP status code and count from the user's message into a Python dict "
        "named `counts` (include every code, like 500 and 502, so you do not shift numbers). "
        "Call `search_runbook` for the SLA policy, then call `calculate_sla_rate` using "
        "counts[503] and counts[504], and report `error_rate_pct` and `page_on_call` from the returned dict."
    ),
)

answer = agent.run("In the last 24 hours we served 50,000 requests and saw "
    "35 HTTP 500, 25 HTTP 502, 18 HTTP 503, and 12 HTTP 504 errors. "
    "According to our HTTP 5xx runbook, what is our SLA error rate "
    "and should we page the on-call engineer?")

print(answer)