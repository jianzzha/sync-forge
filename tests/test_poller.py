from datetime import datetime, timezone
from unittest.mock import MagicMock

from sync_forge.app.config import SourceConfig
from sync_forge.github.models import PullRequest
from sync_forge.github.poller import poll_merged_prs
from sync_forge.workflow.cache import PRCache


def test_poll_new_prs():
    config = SourceConfig(
        repo="org/repo",
        merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    cache = PRCache()
    client = MagicMock()
    client.list_merged_prs.return_value = [
        PullRequest(number=1, title="PR 1", merged=True, merged_at=datetime(2026, 5, 1, tzinfo=timezone.utc)),
        PullRequest(number=2, title="PR 2", merged=True, merged_at=datetime(2026, 5, 2, tzinfo=timezone.utc)),
    ]

    result = poll_merged_prs(client, config, cache)
    assert len(result) == 2


def test_poll_skips_cached():
    config = SourceConfig(
        repo="org/repo",
        merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    cache = PRCache()
    from sync_forge.workflow.cache import PRState
    from sync_forge.workflow.states import PRStatus
    cache.set("org/repo", 1, PRState(status=PRStatus.SKIPPED, source_pr_number=1, source_repo="org/repo"))

    client = MagicMock()
    client.list_merged_prs.return_value = [
        PullRequest(number=1, title="PR 1", merged=True, merged_at=datetime(2026, 5, 1, tzinfo=timezone.utc)),
        PullRequest(number=2, title="PR 2", merged=True, merged_at=datetime(2026, 5, 2, tzinfo=timezone.utc)),
    ]

    result = poll_merged_prs(client, config, cache)
    assert len(result) == 1
    assert result[0].number == 2


def test_poll_by_pr_numbers():
    config = SourceConfig(
        repo="org/repo",
        merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
        pr_numbers=[10, 20],
    )
    cache = PRCache()
    client = MagicMock()
    client.get_pr.side_effect = lambda n: PullRequest(
        number=n, title=f"PR {n}", merged=True,
        merged_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )

    result = poll_merged_prs(client, config, cache)
    assert len(result) == 2
    assert {pr.number for pr in result} == {10, 20}
    client.list_merged_prs.assert_not_called()


def test_poll_by_pr_numbers_skips_cached():
    config = SourceConfig(
        repo="org/repo",
        merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
        pr_numbers=[10, 20],
    )
    cache = PRCache()
    from sync_forge.workflow.cache import PRState
    from sync_forge.workflow.states import PRStatus
    cache.set("org/repo", 10, PRState(status=PRStatus.SKIPPED, source_pr_number=10, source_repo="org/repo"))

    client = MagicMock()
    client.get_pr.return_value = PullRequest(
        number=20, title="PR 20", merged=True,
        merged_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )

    result = poll_merged_prs(client, config, cache)
    assert len(result) == 1
    assert result[0].number == 20


def test_poll_by_pr_numbers_skips_unmerged():
    config = SourceConfig(
        repo="org/repo",
        merged_after=datetime(2026, 1, 1, tzinfo=timezone.utc),
        pr_numbers=[10, 20],
    )
    cache = PRCache()
    client = MagicMock()
    client.get_pr.side_effect = lambda n: (
        PullRequest(number=10, title="PR 10", merged=True, merged_at=datetime(2026, 5, 1, tzinfo=timezone.utc))
        if n == 10 else None
    )

    result = poll_merged_prs(client, config, cache)
    assert len(result) == 1
    assert result[0].number == 10
