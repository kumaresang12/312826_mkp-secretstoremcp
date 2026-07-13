import argparse
import asyncio
import json
import math
import os
import statistics
import time
from typing import Any

from fastmcp import Client


def parse_mcp_result(result: Any) -> dict:
    """
    Parse a FastMCP tool response into a dictionary.
    """
    if isinstance(result, dict):
        return result

    if isinstance(result, list) and result:
        first = result[0]

        if hasattr(first, "text"):
            text = first.text
        elif isinstance(first, dict):
            text = first.get("text")
        else:
            text = str(first)

        return json.loads(text)

    if hasattr(result, "data") and isinstance(result.data, dict):
        return result.data

    if hasattr(result, "content") and result.content:
        first = result.content[0]
        text = first.text if hasattr(first, "text") else str(first)
        return json.loads(text)

    raise ValueError(f"Unexpected MCP response format: {result}")


def percentile(values: list[float], percentile_value: int) -> float:
    """
    Return a simple percentile from a sorted list of latency samples.
    """
    if not values:
        return 0.0

    index = max(
        0,
        min(
            len(values) - 1,
            math.ceil((percentile_value / 100) * len(values)) - 1
        )
    )
    return round(values[index], 2)


async def run_worker(
    worker_id: int,
    url: str,
    secret_name: str,
    request_count: int,
) -> list[dict]:
    """
    Reuse one MCP client per worker and record per-request latency and status.
    """
    del worker_id
    results = []

    async with Client(url) as client:
        for _ in range(request_count):
            started_at = time.perf_counter()
            status_code = 500
            error_message = None

            try:
                result = await client.call_tool(
                    "fetch_secrets",
                    {"name": secret_name}
                )
                data = parse_mcp_result(result)
                status_code = int(data.get("status_code", 500))

                if status_code >= 400:
                    error_message = data.get("message") or "MCP request failed"

            except Exception as exc:
                error_message = str(exc)

            results.append({
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
                "status_code": status_code,
                "error_message": error_message,
            })

    return results


def summarize_results(results: list[dict]) -> dict:
    """
    Summarize latency and error-rate metrics from the collected samples.
    """
    durations = sorted(result["duration_ms"] for result in results)
    success_count = sum(1 for result in results if result["status_code"] < 400)
    error_count = len(results) - success_count

    return {
        "total_requests": len(results),
        "success_count": success_count,
        "error_count": error_count,
        "min_ms": round(durations[0], 2) if durations else 0.0,
        "avg_ms": round(statistics.fmean(durations), 2) if durations else 0.0,
        "p50_ms": percentile(durations, 50),
        "p95_ms": percentile(durations, 95),
        "p99_ms": percentile(durations, 99),
        "max_ms": round(durations[-1], 2) if durations else 0.0,
    }


async def main() -> None:
    """
    Execute a concurrent fetch-secrets load test against the secret-store MCP server.
    """
    parser = argparse.ArgumentParser(
        description="Load test the fetch_secrets MCP tool with concurrent requests."
    )
    parser.add_argument(
        "--url",
        default=os.getenv("SECRET_STORE_MCP_URL", "http://127.0.0.1:9000/secretstoremcp"),
        help="Secret-store MCP URL"
    )
    parser.add_argument(
        "--secret-name",
        required=True,
        help="Existing secret name to fetch during the test"
    )
    parser.add_argument(
        "--requests",
        type=int,
        default=100,
        help="Total number of fetch requests to send"
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Number of concurrent workers"
    )
    args = parser.parse_args()

    if args.requests < 1:
        raise ValueError("--requests must be at least 1")

    if args.concurrency < 1:
        raise ValueError("--concurrency must be at least 1")

    worker_count = min(args.concurrency, args.requests)
    base_request_count, remainder = divmod(args.requests, worker_count)
    worker_sizes = [base_request_count] * worker_count

    for worker_index in range(remainder):
        worker_sizes[worker_index] += 1

    started_at = time.perf_counter()
    results = await asyncio.gather(*[
        run_worker(worker_index, args.url, args.secret_name, worker_sizes[worker_index])
        for worker_index in range(worker_count)
    ])
    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
    flattened_results = [result for worker_results in results for result in worker_results]
    summary = summarize_results(flattened_results)
    summary["elapsed_ms"] = elapsed_ms
    summary["workers"] = worker_count
    summary["requests_per_second"] = round(
        summary["total_requests"] / max(elapsed_ms / 1000, 0.001),
        2
    )

    print(json.dumps(summary, indent=2, sort_keys=True))

    failed_results = [
        result for result in flattened_results
        if result["status_code"] >= 400 or result["error_message"]
    ]

    if failed_results:
        print("\nSample failures:")

        for failed_result in failed_results[:5]:
            print(json.dumps(failed_result, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())