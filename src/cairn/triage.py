import re
import time
from smolagents import OpenAIModel
from src.cairn.tools import calculate_sla_rate, search_runbook, summarize_http_log


def run_triage(log_filename: str = "http.log") -> dict:
    # 1. Read exact log counts (no LLM involved)
    summary = summarize_http_log(log_filename)
    if "error" in summary:
        return summary

    # 2. Read the real 24-hour paging threshold from docs/http_errors.md
    policy = search_runbook("24-hour")
    threshold_match = re.search(r"exceeds\s+(\d+(?:\.\d+)?)%", policy)
    if not threshold_match:
        return {"error": "Could not find 24-hour SLA threshold in runbook."}
    threshold_pct = float(threshold_match.group(1))

    # 3. Compute the exact SLA rate and paging verdict
    counts = summary["counts"]
    sla = calculate_sla_rate(
        total_requests=summary["total_requests"],
        count_503=counts.get("503", 0),
        count_504=counts.get("504", 0),
        threshold_pct=threshold_pct,
    )
    if "error" in sla:
        return sla

    # 4. Pull the HTTP 503 first check directly from the runbook
    section_503 = search_runbook("unavailable")
    step_match = re.search(r"First step:\s*(.+)", section_503)
    first_check_503 = step_match.group(1).strip() if step_match else "Not found in runbook."

    return {
        "sla_error_rate": f"{sla['error_rate_pct']:.2f}%",
        "threshold": f"{sla['threshold_pct']:.2f}%",
        "should_page": sla["page_on_call"],
        "first_check_503": first_check_503,
        "sla_errors": sla["sla_errors"],
        "total_requests": summary["total_requests"],
    }

def draft_incident_note(verdict: dict) -> str:
    model = OpenAIModel(
        model_id="Qwen3.5-4B-abliterated-Q4_K_M",
        api_base="http://127.0.0.1:9931/v1",
        api_key="local",
    )
    action = (
        "Page the on-call engineer immediately."
        if verdict["should_page"]
        else "Do NOT page the on-call engineer."
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You write concise #incident-triage Slack updates. "
                "Use ONLY the exact facts provided. Do not change any number or paging decision."
            ),
        },
        {
            "role": "user",
            "content": (
                "Write a 3-sentence #incident-triage note from these verified facts:\n"
                f"- SLA error rate (503+504): {verdict['sla_error_rate']} "
                f"({verdict['sla_errors']} / {verdict['total_requests']} requests)\n"
                f"- 24-hour threshold: {verdict['threshold']}\n"
                f"- Paging decision: {action}\n"
                f"- First check for HTTP 503: {verdict['first_check_503']}"
            ),
        },
    ]
    response = model(messages)
    return response.content or "(empty response)"

if __name__ == "__main__":
    start = time.perf_counter()
    verdict = run_triage("http.log")
    triage_ms = (time.perf_counter() - start) * 1000
    print(f"Verified verdict ({triage_ms:.1f} ms): {verdict}")

    if "error" not in verdict:
        note_start = time.perf_counter()
        note = draft_incident_note(verdict)
        note_s = time.perf_counter() - note_start
        print(f"\n#incident-triage draft ({note_s:.1f}s):\n{note}")