from smolagents import CodeAgent, OpenAIModel, tools

model = OpenAIModel(
    model_id="Qwen3.5-4B-abliterated-Q4_K_M",
    api_base="http://localhost:9931/v1",
    api_key="not-needed"
)

agent = CodeAgent(
    tools = [],
    model = model,
    verbosity_level =  2,
)

answer = agent.run("Count how many time the letter r appears in strawberry")

print(answer)