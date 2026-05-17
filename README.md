# Sync-Forge

Autonomous AI-driven integration maintenance agent that monitors merged pull requests in a source GitHub repository and determines whether the changes require updates to a target GitLab integration repository.

## How It Works

Sync-Forge watches for CRD (Custom Resource Definition) changes in a Kubernetes operator source repo and runs a two-stage workflow:

1. **Plan stage** — Generates an implementation plan (`plan.md`) via Claude Code, opens a GitLab MR (`ai-plan:` prefix), and autonomously addresses review comments until the plan is merged or closed.

2. **Implementation stage** — Once the plan MR is merged, implements the described changes via Claude Code, opens a GitLab MR (`ai-impl:` prefix), and autonomously addresses review comments until merged or closed.

## Configuration

Create a YAML config file and set `SYNC_FORGE_CONFIG` to its path:

```yaml
source:
  repo: org/source-repo
  poll_interval_seconds: 120
  merged_after: "2026-01-01T00:00:00Z"

crd:
  watched_paths:
    - config/crd/bases/example.yaml

gitlab:
  url: https://gitlab.com
  repo: group/target-repo
  default_branch: main

claude:
  timeout_seconds: 900
  max_turns_plan: 8
  max_budget_plan_usd: 3.0
  max_turns_impl: 15
  max_budget_impl_usd: 5.0
  max_turns_review: 8
  max_budget_review_usd: 2.0

project_name: capoa
work_dir: /workspaces
max_total_budget_usd: 50.0
```

## Required Environment Variables

| Variable | Purpose |
|---|---|
| `SYNC_FORGE_GITHUB_TOKEN` | Read source GitHub repo |
| `SYNC_FORGE_GITLAB_TOKEN` | Manage target GitLab repo |
| `ANTHROPIC_API_KEY` | Claude CLI execution |
| `SYNC_FORGE_CONFIG` | Path to config YAML |

## Running

```bash
pip install -e .
sync-forge
```

## Development

```bash
pip install -e ".[dev]"
python -m pytest tests/
```

## Deployment

Sync-Forge is designed to run as a single-replica Kubernetes Deployment. See `k8s/` for manifests.

```bash
docker build -t sync-forge .
```

## Architecture

See [SPEC.md](SPEC.md) for the full specification.
