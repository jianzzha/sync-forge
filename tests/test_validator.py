from unittest.mock import MagicMock

from sync_forge.claude.validator import validate_diff


def test_only_plan_md_valid():
    git = MagicMock()
    git.diff_name_only.return_value = ["plan.md"]
    valid, unauthorized = validate_diff(git)
    assert valid is True
    assert unauthorized == []


def test_unauthorized_files():
    git = MagicMock()
    git.diff_name_only.return_value = ["plan.md", "src/main.py", "config.yaml"]
    git.clone_path = "/tmp/repo"
    valid, unauthorized = validate_diff(git)
    assert valid is False
    assert set(unauthorized) == {"src/main.py", "config.yaml"}


def test_no_changes():
    git = MagicMock()
    git.diff_name_only.return_value = []
    valid, unauthorized = validate_diff(git)
    assert valid is True
    assert unauthorized == []


def test_custom_allowed_files():
    git = MagicMock()
    git.diff_name_only.return_value = ["plan.md", "review-replies.json"]
    valid, unauthorized = validate_diff(git, allowed_files=["plan.md", "review-replies.json"])
    assert valid is True
    assert unauthorized == []
