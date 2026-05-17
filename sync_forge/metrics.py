import threading

import structlog
from prometheus_client import Counter, Histogram, start_http_server

log = structlog.get_logger()

runs_total = Counter(
    "sync_forge_runs_total",
    "Total Claude runs",
    ["phase", "status"],
)
cost_usd = Histogram(
    "sync_forge_run_cost_usd",
    "Cost per run in USD",
    ["phase"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0],
)
duration_seconds = Histogram(
    "sync_forge_run_duration_seconds",
    "Wall-clock duration per run",
    ["phase"],
    buckets=[10, 30, 60, 120, 300, 600, 1200, 1800],
)
turns = Histogram(
    "sync_forge_run_turns",
    "Number of turns per run",
    ["phase"],
    buckets=[1, 5, 10, 15, 20, 30, 50],
)
input_tokens = Counter(
    "sync_forge_input_tokens_total",
    "Total input tokens",
    ["phase", "model"],
)
output_tokens = Counter(
    "sync_forge_output_tokens_total",
    "Total output tokens",
    ["phase", "model"],
)
prs_discovered = Counter(
    "sync_forge_prs_discovered_total",
    "Total PRs discovered",
    ["repo"],
)
prs_impactful = Counter(
    "sync_forge_prs_impactful_total",
    "Total PRs with CRD impact",
    ["repo"],
)
mrs_created = Counter(
    "sync_forge_mrs_created_total",
    "Total GitLab MRs created",
)
review_cycles = Counter(
    "sync_forge_review_cycles_total",
    "Total review revision cycles",
)


def record_run(phase: str, pr_key: str, output: dict, exit_code: int):
    status = "success" if exit_code == 0 else "failure"
    runs_total.labels(phase=phase, status=status).inc()
    cost_usd.labels(phase=phase).observe(output.get("total_cost_usd", 0))
    duration_seconds.labels(phase=phase).observe(output.get("duration_ms", 0) / 1000.0)
    turns.labels(phase=phase).observe(output.get("num_turns", 0))

    for model, usage in output.get("modelUsage", {}).items():
        input_tokens.labels(phase=phase, model=model).inc(usage.get("inputTokens", 0))
        output_tokens.labels(phase=phase, model=model).inc(usage.get("outputTokens", 0))


_metrics_started = False


def start_metrics_server(port: int = 9090):
    global _metrics_started
    if _metrics_started:
        return
    _metrics_started = True

    def _start():
        try:
            start_http_server(port)
            log.info("metrics_server_started", port=port)
        except Exception as e:
            log.error("metrics_server_failed", error=str(e))

    t = threading.Thread(target=_start, daemon=True)
    t.start()
