import os
from datetime import datetime

import yaml
from pydantic import BaseModel, Field


class SourceConfig(BaseModel):
    repo: str
    poll_interval_seconds: int = 120
    merged_after: datetime
    pr_numbers: list[int] = []


class CRDConfig(BaseModel):
    watched_paths: list[str]


class GitLabConfig(BaseModel):
    url: str = "https://gitlab.com"
    repo: str
    default_branch: str = "main"
    review_poll_interval_seconds: int = 120


class ClaudeConfig(BaseModel):
    plugin_dir: str = "/opt/superpowers"
    timeout_seconds: int = 900
    max_turns_plan: int = 8
    max_budget_plan_usd: float = 3.0
    max_turns_impl: int = 15
    max_budget_impl_usd: float = 5.0
    max_turns_review: int = 8
    max_budget_review_usd: float = 2.0


class ReviewConfig(BaseModel):
    max_revision_cycles_per_mr: int = 10
    max_revision_cycles_per_thread: int = 3
    min_revision_interval_seconds: int = 300


class RetryConfig(BaseModel):
    max_attempts: int = 5
    initial_backoff_seconds: int = 5
    max_backoff_seconds: int = 300


class EscalationConfig(BaseModel):
    max_failed_claude_runs: int = 3
    max_unresolved_review_cycles: int = 5


class Config(BaseModel):
    source: SourceConfig
    crd: CRDConfig
    gitlab: GitLabConfig
    claude: ClaudeConfig = Field(default_factory=ClaudeConfig)
    review: ReviewConfig = Field(default_factory=ReviewConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    escalation: EscalationConfig = Field(default_factory=EscalationConfig)
    project_name: str = "capoa"
    work_dir: str = "/workspaces"
    max_total_budget_usd: float = 50.0


def load_config() -> Config:
    config_path = os.environ.get("SYNC_FORGE_CONFIG", "/etc/sync-forge/config.yaml")
    with open(config_path) as f:
        raw = yaml.safe_load(f)
    return Config(**raw)
