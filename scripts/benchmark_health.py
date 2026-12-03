# Batch 17 — reproducible local performance benchmark
"""Measure local health endpoint latency for a repeatable smoke benchmark."""

import argparse
import statistics
import time

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=200)
    args = parser.parse_args()
    if args.requests < 2:
        raise SystemExit("--requests must be at least 2")

    client = TestClient(app)
    samples = []
    for _ in range(args.requests):
        started = time.perf_counter()
        response = client.get("/healthz")
        samples.append((time.perf_counter() - started) * 1000)
        response.raise_for_status()

    ordered = sorted(samples)
    p95 = ordered[int(len(ordered) * 0.95) - 1]
    print(f"requests={len(samples)}")
    print(f"min_ms={min(samples):.3f}")
    print(f"median_ms={statistics.median(samples):.3f}")
    print(f"p95_ms={p95:.3f}")
    print(f"max_ms={max(samples):.3f}")


if __name__ == "__main__":
    main()
