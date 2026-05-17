import os
import tempfile

import pytest
import yaml

from sync_forge.app.config import Config, load_config


def test_config_from_dict():
    raw = {
        "source": {
            "repo": "org/repo",
            "poll_interval_seconds": 60,
            "merged_after": "2026-01-01T00:00:00Z",
        },
        "crd": {"watched_paths": ["path/to/crd.yaml"]},
        "gitlab": {"url": "https://gitlab.com", "repo": "grp/repo"},
    }
    config = Config(**raw)
    assert config.source.repo == "org/repo"
    assert config.crd.watched_paths == ["path/to/crd.yaml"]
    assert config.project_name == "capoa"
    assert config.claude.max_turns_plan == 8


def test_config_defaults():
    raw = {
        "source": {
            "repo": "org/repo",
            "merged_after": "2026-06-01T00:00:00Z",
        },
        "crd": {"watched_paths": []},
        "gitlab": {"repo": "grp/repo"},
    }
    config = Config(**raw)
    assert config.source.poll_interval_seconds == 120
    assert config.gitlab.default_branch == "main"
    assert config.claude.timeout_seconds == 900
    assert config.review.max_revision_cycles_per_mr == 10
    assert config.max_total_budget_usd == 50.0


def test_config_missing_required_field():
    with pytest.raises(Exception):
        Config(
            source={"repo": "org/repo", "merged_after": "2026-01-01T00:00:00Z"},
            crd={"watched_paths": []},
        )


def test_load_config_from_file():
    raw = {
        "source": {
            "repo": "org/repo",
            "merged_after": "2026-01-01T00:00:00Z",
        },
        "crd": {"watched_paths": ["a.yaml"]},
        "gitlab": {"repo": "grp/repo"},
        "project_name": "myproject",
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(raw, f)
        f.flush()
        os.environ["SYNC_FORGE_CONFIG"] = f.name
        try:
            config = load_config()
            assert config.project_name == "myproject"
            assert config.source.repo == "org/repo"
        finally:
            del os.environ["SYNC_FORGE_CONFIG"]
            os.unlink(f.name)
