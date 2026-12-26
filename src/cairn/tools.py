from pathlib import Path
from smolagents import tool
@tool
def search_runbook(query: str) -> str:
    """Search the local HTTP 5xx incident runbook for lines matching a keyword.

    Args:
        query: Keyword to search for, such as "503", "504", or "SLA".
    """
    path = Path("docs/http_errors.md")
    if not path.exists():
        return f"Error: {path} not found."
    text = path.read_text(encoding="utf-8")
    matches = []
    for line in text.split("\n\n"):
        if query in line:
            matches.append(line)
    if not matches:
        return f"No lines matched '{query}'."
    return "\n".join(matches)

if __name__ == "__main__":
    print("name:", search_runbook.name)
    print("description:", search_runbook.description)
    print("inputs:", search_runbook.inputs)
    print("output_type:", search_runbook.output_type)