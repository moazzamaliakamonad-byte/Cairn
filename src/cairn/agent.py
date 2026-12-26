from smolagents import CodeAgent, OpenAIModel, tools
from src.cairn.tools import search_runbook

model = OpenAIModel(
    model_id="Qwen3.5-4B-abliterated-Q4_K_M",
    api_base="http://localhost:9931/v1",
    api_key="not-needed"
)

agent = CodeAgent(
    tools = [search_runbook],
    model = model,
    verbosity_level =  2,
    max_steps=6,
)

answer = agent.run("According to our HTTP 5xx runbook, what should we check first on an HTTP 503 spike?")

print(answer)