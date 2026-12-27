import argparse
import os
import re
import time

from smolagents import OpenAIModel

from src.cairn.tools import (
    calculate_sla_rate,
    cluster_log_errors,
    load_sla_policy,
    search_runbook,
    summarize_http_log,
)


def run_triage(log_filename: str = "normal.log", policy_path: str = "policy/sla.yaml") -> dict:
    # 1. Load hard policy rules from YAML (no regex over Markdown)
    policy = load_sla_policy(policy_path)
    if "error" in policy:
        return policy

    counted_codes = [str(c) for c in policy["sla"]["counted_status_codes"]]
    threshold_pct = float(policy["sla"]["threshold_pct"])
    non_sla_warn_pct = float(policy["alerts"]["non_sla_5xx_warn_pct"])

    # 2. Count status codes deterministically
    summary = summarize_http_log(log_filename)
    if "error" in summary:
        return summary

    total_requests = summary["total_requests"]
    counts = summary["counts"]
    if total_requests <= 0:
        return {"error": f"No valid HTTP requests found in {log_filename}."}

    # 3. Compute SLA verdict (reusing calculate_sla_rate for 503/504 policy)
    if set(counted_codes) == {"503", "504"}:
        sla = calculate_sla_rate(
            total_requests=total_requests,
            count_503=counts.get("503", 0),
            count_504=counts.get("504", 0),
            threshold_pct=threshold_pct,
        )
    else:
        sla_errors = sum(counts.get(code, 0) for code in counted_codes)
        rate = round((sla_errors / total_requests) * 100, 4)
        sla = {
            "sla_errors": sla_errors,
            "error_rate_pct": rate,
            "threshold_pct": threshold_pct,
            "page_on_call": rate > threshold_pct,
        }
    if "error" in sla:
        return sla

    # 4. Catch non-SLA 5xx storms (e.g., HTTP 500 spikes) without falsely paging SLA
    non_sla_5xx = sum(
        count
        for code, count in counts.items()
        if code.isdigit() and int(code) >= 500 and code not in counted_codes
    )
    non_sla_5xx_pct = round((non_sla_5xx / total_requests) * 100, 4)
    non_sla_warning = non_sla_5xx_pct >= non_sla_warn_pct

    # 5. Cluster messy error lines with Drain3
    clusters = cluster_log_errors(log_filename, top_k=5)
    if "error" in clusters:
        return clusters

    if sla["page_on_call"]:
        status = "PAGE_ON_CALL"
    elif non_sla_warning:
        status = "WARN_NON_SLA_5XX"
    else:
        status = "HEALTHY"

    return {
        "service": policy["service"],
        "window": policy["window"],
        "log_file": log_filename,
        "status": status,
        "should_page": sla["page_on_call"],
        "sla_codes": counted_codes,
        "sla_errors": sla["sla_errors"],
        "sla_error_rate": f"{sla['error_rate_pct']:.2f}%",
        "threshold": f"{sla['threshold_pct']:.2f}%",
        "non_sla_5xx_errors": non_sla_5xx,
        "non_sla_5xx_rate": f"{non_sla_5xx_pct:.2f}%",
        "non_sla_warn_threshold": f"{non_sla_warn_pct:.2f}%",
        "non_sla_warning": non_sla_warning,
        "total_requests": total_requests,
        "counts": counts,
        "cluster_count": clusters["cluster_count"],
        "top_clusters": clusters["top_clusters"],
    }


def check_brief_grounding(verdict: dict, brief: str) -> list[str]:
    """Flag any percentage literal in the LLM brief not backed by the verified verdict."""
    allowed = {
        float(verdict["sla_error_rate"].rstrip("%")),
        float(verdict["threshold"].rstrip("%")),
        float(verdict["non_sla_5xx_rate"].rstrip("%")),
        float(verdict["non_sla_warn_threshold"].rstrip("%")),
    }
    issues = []
    for raw in re.findall(r"(\d+(?:\.\d+)?)\s*%", brief):
        val = float(raw)
        if not any(abs(val - ok) < 1e-6 for ok in allowed):
            issues.append(f"Unverified percentage in LLM brief: {raw}%")
    return issues


def draft_root_cause_brief(verdict: dict) -> str:
    """Ask the LLM only to correlate Drain3 clusters with runbook guidance."""
    active_codes = [
        code
        for code, count in verdict["counts"].items()
        if code.isdigit() and int(code) >= 500 and count > 0
    ]
    runbook_context = search_runbook(" ".join(sorted(active_codes))) if active_codes else "No 5xx errors."

    cluster_lines = "\n".join(
        f"- ({c['count']}x) {c['template']}" for c in verdict["top_clusters"]
    ) or "- None"

    model = OpenAIModel(
        model_id=os.getenv("CAIRN_MODEL_ID", "Qwen3.5-4B-abliterated-Q4_K_M"),
        api_base=os.getenv("CAIRN_API_BASE", "http://127.0.0.1:9931/v1"),
        api_key=os.getenv("CAIRN_API_KEY", "local"),
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are Cairn, an SRE incident analyst. "
                "Metrics and paging decisions are already computed in Python—do NOT alter them. "
                "Your ONLY job is to connect the error clusters to likely root causes and runbook steps. "
                "If a status code (such as HTTP 500) has no dedicated runbook section, explicitly say so."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Service: {verdict['service']} | Log: {verdict['log_file']} | Status: {verdict['status']}\n"
                f"SLA error rate ({'+'.join(verdict['sla_codes'])}): {verdict['sla_error_rate']} "
                f"(threshold: {verdict['threshold']}, page_on_call={verdict['should_page']})\n"
                f"Non-SLA 5xx rate: {verdict['non_sla_5xx_rate']} "
                f"(warning threshold: {verdict['non_sla_warn_threshold']}, warning={verdict['non_sla_warning']})\n\n"
                f"Drain3 error clusters:\n{cluster_lines}\n\n"
                f"Matched runbook excerpts:\n{runbook_context}\n\n"
                "Write exactly 3 concise bullet points:\n"
                "1. Likely root cause(s) — cite the top cluster template(s), endpoints, and any deploy tag.\n"
                "2. Immediate engineering action — map to the runbook step (or note missing runbook coverage).\n"
                "3. Escalation note — match the verified status above."
            ),
        },
    ]
    response = model(messages)
    return response.content or "(empty response)"


def print_verdict(verdict: dict, elapsed_ms: float) -> None:
    if "error" in verdict:
        print(f"Error: {verdict['error']}")
        return
    print(
        f"[{verdict['status']}] {verdict['service']} | {verdict['log_file']} ({elapsed_ms:.1f} ms)\n"
        f"  SLA ({'+'.join(verdict['sla_codes'])}): {verdict['sla_error_rate']} "
        f"({verdict['sla_errors']}/{verdict['total_requests']}, threshold {verdict['threshold']}) "
        f"-> should_page={verdict['should_page']}\n"
        f"  Non-SLA 5xx: {verdict['non_sla_5xx_rate']} "
        f"({verdict['non_sla_5xx_errors']}/{verdict['total_requests']}, warn {verdict['non_sla_warn_threshold']}) "
        f"-> warning={verdict['non_sla_warning']}\n"
        f"  Drain3 clusters ({verdict['cluster_count']}):"
    )
    for c in verdict["top_clusters"]:
        print(f"    - {c['count']:>3}x  {c['template']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cairn hybrid incident-triage pipeline")
    parser.add_argument("log_file", nargs="?", default="outage_db_pool.log", help="Log file inside logs/")
    parser.add_argument("--brief", action="store_true", help="Call LLM to correlate Drain3 clusters with runbook")
    args = parser.parse_args()

    start = time.perf_counter()
    verdict = run_triage(args.log_file)
    elapsed_ms = (time.perf_counter() - start) * 1000
    print_verdict(verdict, elapsed_ms)

    if args.brief and "error" not in verdict:
        brief_start = time.perf_counter()
        brief = draft_root_cause_brief(verdict)
        brief_s = time.perf_counter() - brief_start
        print(f"\nLLM root-cause brief ({brief_s:.1f}s):\n{brief}")
        issues = check_brief_grounding(verdict, brief)
        if issues:
            print("\nGrounding warnings:")
            for issue in issues:
                print(f"  ! {issue}")


if __name__ == "__main__":
    main()