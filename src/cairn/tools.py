from pathlib import Path
from smolagents import tool
@tool
def search_runbook(query: str) -> str:
    """Search the local HTTP 5xx incident runbook. Always call this BEFORE
    answering or calculating anything about HTTP 5xx incidents, SLA error
    rates, which status codes count, or paging/escalation policies—never
    assume standard rules from memory.

    Args:
        query: Keyword to search for, such as "503", "504", or "SLA".
    """
    path = Path("docs/http_errors.md")
    if not path.exists():
        return f"Error: {path} not found."
    text = path.read_text(encoding="utf-8")
    matches = []
    words = query.lower().split()
    for line in text.split("\n\n"):
        if any(word in line.lower() for word in words):
            matches.append(line)
    if not matches:
        return f"No lines matched '{query}'."
    return "\n".join(matches)

@tool
def calculate_sla_rate(
    total_requests: int,
    count_503: int,
    count_504: int,
    threshold_pct: float,
) -> dict:
    """Calculate the HTTP SLA error rate (counting only 503 and 504) and paging decision.

    Returns a dictionary with keys: sla_errors, error_rate_pct, threshold_pct, page_on_call.

    Args:
        total_requests: Total HTTP requests served in the window.
        count_503: Number of HTTP 503 errors.
        count_504: Number of HTTP 504 errors.
        threshold_pct: Runbook paging threshold as a percentage number (e.g., 0.10 for 0.10%).
    """
    if total_requests <= 0:
        return {"error": "total_requests must be greater than 0."}
    sla_errors = count_503 + count_504
    error_rate_pct = round((sla_errors / total_requests) * 100, 4)
    return {
        "sla_errors": sla_errors,
        "error_rate_pct": error_rate_pct,
        "threshold_pct": threshold_pct,
        "page_on_call": error_rate_pct > threshold_pct,
    }

@tool
def summarize_http_log(filename: str) -> dict:
    """Count total requests and HTTP status codes in a log file inside logs/.

    Returns a dictionary with keys: total_requests (int) and counts (dict mapping
    status code strings such as "503" and "504" to integer counts).

    Args:
        filename: Name of the log file inside logs/, such as "http.log".
    """
    log_dir = Path("logs").resolve()
    path = (log_dir / filename).resolve()
    if path.parent != log_dir:
        return {"error": "Access denied: filename must stay inside logs/."}
    if not path.exists():
        return {"error": f"logs/{filename} not found."}

    counts = {}
    total_requests = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        code = line.split()[-1]
        total_requests += 1
        counts[code] = counts.get(code, 0) + 1

    return {
        "total_requests": total_requests,
        "counts": counts,
    }

if __name__ == "__main__":
    print("name:", search_runbook.name)
    print("description:", search_runbook.description)
    print("inputs:", search_runbook.inputs)
    print("output_type:", search_runbook.output_type)