import json
import subprocess

import structlog

from sync_forge.app.config import ClaudeConfig
from sync_forge.budget import BudgetTracker
from sync_forge.metrics import record_run

log = structlog.get_logger()


class ClaudeExecutor:
    def __init__(self, config: ClaudeConfig, budget: BudgetTracker):
        self.config = config
        self.budget = budget

    def run(
        self,
        phase: str,
        pr_key: str,
        prompt: str,
        tools: str,
        max_turns: int | None = None,
        max_budget: float | None = None,
        cwd: str = ".",
    ) -> tuple[int, dict]:
        max_turns = max_turns or self.config.max_turns_plan
        max_budget = max_budget or self.config.max_budget_plan_usd

        if not self.budget.can_spend(max_budget):
            log.warning(
                "budget_exhausted_skip",
                phase=phase,
                pr_key=pr_key,
                spent=self.budget.spent,
                max_budget=self.budget.max_budget,
            )
            return 1, {}

        cmd = [
            "claude", "-p", prompt,
            "--allowedTools", tools,
            "--max-turns", str(max_turns),
            "--max-budget-usd", str(max_budget),
            "--output-format", "json",
        ]

        log.info(
            "claude_starting",
            phase=phase,
            pr_key=pr_key,
            max_turns=max_turns,
            max_budget=max_budget,
        )

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=cwd,
                timeout=self.config.timeout_seconds,
            )
            exit_code = result.returncode
            output = {}
            if result.stdout.strip():
                try:
                    output = json.loads(result.stdout)
                except json.JSONDecodeError:
                    log.warning("claude_output_parse_failed", phase=phase, pr_key=pr_key)
        except subprocess.TimeoutExpired:
            log.error("claude_timeout", phase=phase, pr_key=pr_key)
            exit_code = 1
            output = {}
        except Exception as e:
            log.error("claude_failed", phase=phase, pr_key=pr_key, error=str(e))
            exit_code = 1
            output = {}

        record_run(phase, pr_key, output, exit_code)
        self.budget.record(output.get("total_cost_usd", 0.0))

        if exit_code != 0:
            log.warning(
                "claude_nonzero_exit",
                phase=phase,
                pr_key=pr_key,
                exit_code=exit_code,
            )

        return exit_code, output
