import time

from src.cairn.triage import run_triage

SCENARIOS = [
    {
        "log": "normal.log",
        "expected_status": "HEALTHY",
        "expected_page": False,
        "expected_warn": False,
        "expected_sla": "0.09%",
    },
    {
        "log": "outage_db_pool.log",
        "expected_status": "PAGE_ON_CALL",
        "expected_page": True,
        "expected_warn": False,
        "expected_sla": "0.45%",
    },
    {
        "log": "silent_500_storm.log",
        "expected_status": "WARN_NON_SLA_5XX",
        "expected_page": False,
        "expected_warn": True,
        "expected_sla": "0.02%",
    },
]


def main() -> None:
    passed = 0
    print("| Scenario | Status | SLA Rate | Page | Warn | Clusters | Latency (ms) | Pass |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for case in SCENARIOS:
        start = time.perf_counter()
        v = run_triage(case["log"])
        ms = (time.perf_counter() - start) * 1000
        ok = (
            v.get("status") == case["expected_status"]
            and v.get("should_page") is case["expected_page"]
            and v.get("non_sla_warning") is case["expected_warn"]
            and v.get("sla_error_rate") == case["expected_sla"]
        )
        passed += int(ok)
        print(
            f"| `{case['log']}` | `{v['status']}` | {v['sla_error_rate']} | "
            f"{v['should_page']} | {v['non_sla_warning']} | {v['cluster_count']} | "
            f"{ms:.1f} | {'PASS' if ok else 'FAIL'} |"
        )
    print(f"\nScore: {passed}/{len(SCENARIOS)} scenarios passed (0 LLM tokens for verdict).")
    if passed != len(SCENARIOS):
        raise SystemExit(1)


if __name__ == "__main__":
    main()