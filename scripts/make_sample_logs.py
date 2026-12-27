import random
from pathlib import Path

RNG = random.Random(42)
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)


def make_req_id() -> str:
    return f"req-{RNG.randint(100000, 999999)}"


def ok_line(idx: int) -> str:
    endpoint = RNG.choice(["/api/health", "/api/orders", "/api/search", "/api/profile"])
    latency = RNG.randint(8, 120)
    return f"2026-12-27T01:{idx % 60:02d}:00Z GET {endpoint} 200 {latency}ms {make_req_id()} ok"


def write_log(filename: str, lines: list[str]) -> None:
    RNG.shuffle(lines)
    path = LOG_DIR / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(lines)} lines)")


def main() -> None:
    # 1. Normal: 9 / 10,000 SLA errors (0.09% -> False)
    normal = [ok_line(i) for i in range(9980)]
    normal += [
        f"2026-12-27T01:12:00Z GET /api/orders 500 {RNG.randint(50, 200)}ms {make_req_id()} KeyError: missing discount_code"
        for _ in range(7)
    ]
    normal += [
        f"2026-12-27T01:14:00Z GET /api/auth 502 {RNG.randint(200, 400)}ms {make_req_id()} BadGateway: upstream reset"
        for _ in range(4)
    ]
    normal += [
        f"2026-12-27T01:16:00Z POST /api/checkout 503 {RNG.randint(1000, 3000)}ms {make_req_id()} DBPoolExhausted: pool=50/50"
        for _ in range(6)
    ]
    normal += [
        f"2026-12-27T01:18:00Z GET /api/search 504 {RNG.randint(30000, 30500)}ms {make_req_id()} GatewayTimeout: exceeded 30s"
        for _ in range(3)
    ]
    write_log("normal.log", normal)

    # 2. DB pool outage: 45 / 10,000 SLA errors (0.45% -> True)
    outage = [ok_line(i) for i in range(9940)]
    outage += [
        f"2026-12-27T02:03:00Z GET /api/orders 500 {RNG.randint(80, 250)}ms {make_req_id()} OperationalError: transaction aborted"
        for _ in range(10)
    ]
    outage += [
        f"2026-12-27T02:04:00Z GET /api/auth 502 {RNG.randint(300, 900)}ms {make_req_id()} BadGateway: pod restarted during handshake"
        for _ in range(5)
    ]
    outage += [
        f"2026-12-27T02:05:00Z POST /api/checkout 503 {RNG.randint(2000, 5000)}ms {make_req_id()} DBPoolExhausted: active=64/64 waiting={RNG.randint(10, 40)} deploy=v2.14.0"
        for _ in range(30)
    ]
    outage += [
        f"2026-12-27T02:06:00Z GET /api/orders 503 {RNG.randint(1500, 3000)}ms {make_req_id()} CircuitBreakerOpen: upstream=auth-service"
        for _ in range(8)
    ]
    outage += [
        f"2026-12-27T02:07:00Z GET /api/search 504 {RNG.randint(30000, 31500)}ms {make_req_id()} GatewayTimeout: slow_query orders_idx wait={RNG.randint(30, 45)}s"
        for _ in range(7)
    ]
    write_log("outage_db_pool.log", outage)

    # 3. Silent 500 storm: 2 / 10,000 SLA errors (0.02% -> False), 1.40% HTTP 500s -> WARN
    storm = [ok_line(i) for i in range(9850)]
    storm += [
        f"2026-12-27T03:10:00Z GET /api/profile 500 {RNG.randint(20, 90)}ms {make_req_id()} AttributeError: NoneType has no attribute avatar_url deploy=v2.14.1"
        for _ in range(140)
    ]
    storm += [
        f"2026-12-27T03:11:00Z GET /api/auth 502 {RNG.randint(100, 300)}ms {make_req_id()} BadGateway: upstream reset"
        for _ in range(8)
    ]
    storm += [
        f"2026-12-27T03:12:00Z POST /api/checkout 503 {RNG.randint(1000, 2000)}ms {make_req_id()} DBPoolExhausted: pool=50/50"
        for _ in range(2)
    ]
    write_log("silent_500_storm.log", storm)


if __name__ == "__main__":
    main()