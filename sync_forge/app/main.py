import os
import signal
import threading

import structlog

from sync_forge.app.config import load_config
from sync_forge.app.health import set_clients, start_health_server
from sync_forge.app.logging import setup_logging
from sync_forge.budget import BudgetTracker
from sync_forge.claude.executor import ClaudeExecutor
from sync_forge.claude.prompts import PromptRenderer
from sync_forge.git.client import GitClient
from sync_forge.github.client import GitHubClient
from sync_forge.gitlab.client import GitLabClient
from sync_forge.metrics import start_metrics_server
from sync_forge.workflow.cache import PRCache
from sync_forge.workflow.engine import WorkflowEngine
from sync_forge.workspace.manager import WorkspaceManager

log = structlog.get_logger()


def main():
    setup_logging()
    log.info("sync_forge_starting")

    config = load_config()

    start_metrics_server(port=9090)
    start_health_server(port=8080)

    github_token = os.environ.get("SYNC_FORGE_GITHUB_TOKEN", "")
    gitlab_token = os.environ.get("SYNC_FORGE_GITLAB_TOKEN", "")

    github = GitHubClient(token=github_token, repo=config.source.repo)
    gitlab_client = GitLabClient(
        url=config.gitlab.url,
        token=gitlab_token,
        repo=config.gitlab.repo,
    )
    set_clients(github, gitlab_client)

    clone_url = f"{config.gitlab.url}/{config.gitlab.repo}.git"
    git_client = GitClient(
        clone_url=clone_url,
        clone_path=os.path.join(config.work_dir, "target-repo"),
        token=gitlab_token,
        default_branch=config.gitlab.default_branch,
    )

    budget = BudgetTracker(
        max_budget=config.max_total_budget_usd,
        state_file=os.path.join(config.work_dir, ".budget.json"),
    )
    log.info("budget_initialized", max_budget=budget.max_budget, spent=budget.spent)

    executor = ClaudeExecutor(config.claude, budget)
    prompts = PromptRenderer()
    cache = PRCache()
    workspace_mgr = WorkspaceManager(config)

    cache.rebuild_from_gitlab(gitlab_client, config)

    engine = WorkflowEngine(
        config=config,
        github=github,
        gitlab_client=gitlab_client,
        git_client=git_client,
        executor=executor,
        prompts=prompts,
        cache=cache,
        workspace_mgr=workspace_mgr,
        budget=budget,
    )

    shutdown = threading.Event()

    def _handle_signal(signum, frame):
        log.info("signal_received", signal=signum)
        shutdown.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    log.info("polling_loop_started", interval=config.source.poll_interval_seconds)

    while not shutdown.is_set():
        try:
            engine.run_cycle()
        except Exception:
            log.exception("cycle_failed")

        if not shutdown.is_set():
            shutdown.wait(timeout=config.source.poll_interval_seconds)

    log.info("sync_forge_stopped")
    github.close()
