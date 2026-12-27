from pathlib import Path

from src.cairn.tools import calculate_sla_rate, cluster_log_errors, summarize_http_log
from src.cairn.triage import check_brief_grounding, run_triage


def test_normal_log_is_healthy():
    v = run_triage("normal.log")
    assert v["status"] == "HEALTHY"
    assert v["should_page"] is False
    assert v["non_sla_warning"] is False
    assert v["sla_error_rate"] == "0.09%"
    assert v["non_sla_5xx_rate"] == "0.11%"


def test_outage_log_pages_on_call_and_clusters_errors():
    v = run_triage("outage_db_pool.log")
    assert v["status"] == "PAGE_ON_CALL"
    assert v["should_page"] is True
    assert v["non_sla_warning"] is False
    assert v["sla_error_rate"] == "0.45%"
    assert v["cluster_count"] == 5
    top = v["top_clusters"][0]
    assert top["count"] == 30
    assert "DBPoolExhausted" in top["template"]
    assert "deploy=v2.14.0" in top["template"]


def test_silent_500_storm_warns_without_sla_page():
    v = run_triage("silent_500_storm.log")
    assert v["status"] == "WARN_NON_SLA_5XX"
    assert v["should_page"] is False
    assert v["non_sla_warning"] is True
    assert v["sla_error_rate"] == "0.02%"
    assert v["non_sla_5xx_rate"] == "1.48%"
    top = v["top_clusters"][0]
    assert top["count"] == 140
    assert "AttributeError" in top["template"]


def test_custom_yaml_policy_flips_verdict(tmp_path: Path):
    strict_policy = tmp_path / "strict.yaml"
    strict_policy.write_text(
        "service: payments-api\n"
        "window: 24h\n"
        "sla:\n"
        '  counted_status_codes: ["503", "504"]\n'
        "  threshold_pct: 0.05\n"
        "alerts:\n"
        "  non_sla_5xx_warn_pct: 0.50\n",
        encoding="utf-8",
    )
    v = run_triage("normal.log", policy_path=str(strict_policy))
    assert v["status"] == "PAGE_ON_CALL"
    assert v["should_page"] is True


def test_path_traversal_blocked():
    assert "error" in summarize_http_log("../docs/http_errors.md")
    assert "error" in cluster_log_errors("../docs/http_errors.md")


def test_missing_log_and_zero_requests():
    assert "error" in summarize_http_log("does_not_exist.log")
    assert "error" in calculate_sla_rate(0, 1, 1, 0.10)


def test_brief_grounding_catches_unverified_percentages():
    v = run_triage("outage_db_pool.log")
    assert check_brief_grounding(v, "SLA rate is 0.45% against 0.10% threshold.") == []
    issues = check_brief_grounding(v, "SLA rate spiked to 503.0% and 0.18%.")
    assert len(issues) == 2