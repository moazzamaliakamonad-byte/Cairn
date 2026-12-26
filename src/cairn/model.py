"""Model configuration and connectivity check for cairn."""

import os
import time

import requests
from dotenv import load_dotenv
from smolagents import OpenAIModel
from smolagents.models import ChatMessage, MessageRole

load_dotenv()

DEFAULT_API_BASE = "http://127.0.0.1:9931/v1"
DEFAULT_API_KEY = "not-needed"


def fetch_served_models(api_base: str, timeout: int = 5) -> list[str]:
    """Query an OpenAI-compatible /models endpoint and return served model IDs."""
    url = f"{api_base.rstrip('/')}/models"
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Could not reach model server at {url}. "
            "Make sure llama.cpp is running on that host and port."
        ) from exc

    payload = response.json()
    return [entry["id"] for entry in payload.get("data", []) if "id" in entry]


def build_model(
    api_base: str | None = None,
    api_key: str | None = None,
    model_id: str | None = None,
) -> OpenAIModel:
    """Create a smolagents OpenAIModel connected to an OpenAI-compatible server."""
    base = api_base or os.getenv("LOCAL_API_BASE", DEFAULT_API_BASE)
    key = api_key or os.getenv("LOCAL_API_KEY", DEFAULT_API_KEY)
    chosen_id = model_id or os.getenv("MODEL_ID", "").strip()

    if not chosen_id or chosen_id == "your-model-id-here":
        served = fetch_served_models(base)
        if not served:
            raise RuntimeError(
                f"Server at {base} responded, but returned no model IDs. "
                "Set MODEL_ID explicitly in your .env file."
            )
        chosen_id = served[0]

    return OpenAIModel(
        model_id=chosen_id,
        api_base=base,
        api_key=key,
    )


def check_connection() -> None:
    """Verify server reachability and run a tiny single-turn completion test."""
    api_base = os.getenv("LOCAL_API_BASE", DEFAULT_API_BASE)
    served = fetch_served_models(api_base)
    print(f"Endpoint: {api_base}")
    print(f"Served models: {served or ['(none listed)']}")

    model = build_model(api_base=api_base)
    print(f"Using model_id: {model.model_id}")

    test_message = [
        ChatMessage(
            role=MessageRole.USER,
            content=[{"type": "text", "text": "Reply with exactly: cairn online"}],
        )
    ]

    start = time.perf_counter()
    reply = model.generate(test_message)
    elapsed = time.perf_counter() - start

    print(f"Response ({elapsed:.2f}s): {reply.content}")


if __name__ == "__main__":
    check_connection()