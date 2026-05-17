from datetime import datetime, timezone

import pytest

from sync_forge.app.config import (
    CRDConfig,
    ClaudeConfig,
    Config,
    EscalationConfig,
    GitLabConfig,
    RetryConfig,
    ReviewConfig,
    SourceConfig,
)


@pytest.fixture
def sample_config():
    return Config(
        source=SourceConfig(
            repo="org/source-repo",
            poll_interval_seconds=60,
            merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ),
        crd=CRDConfig(
            watched_paths=[
                "config/crd/bases/example.io_widgets.yaml",
                "api/crds/example.io_gadgets.yaml",
            ],
        ),
        gitlab=GitLabConfig(
            url="https://gitlab.example.com",
            repo="group/target-repo",
            default_branch="main",
        ),
        claude=ClaudeConfig(
            max_turns_plan=5,
            max_budget_plan_usd=1.0,
            max_turns_impl=10,
            max_budget_impl_usd=2.0,
            max_turns_review=5,
            max_budget_review_usd=0.5,
            timeout_seconds=60,
        ),
        review=ReviewConfig(),
        retry=RetryConfig(),
        escalation=EscalationConfig(),
        project_name="capoa",
        work_dir="/tmp/test-workspaces",
        max_total_budget_usd=10.0,
    )
