import structlog

from sync_forge.app.config import SourceConfig
from sync_forge.github.client import GitHubClient
from sync_forge.github.models import PullRequest
from sync_forge.workflow.cache import PRCache

log = structlog.get_logger()


def poll_merged_prs(
    client: GitHubClient,
    config: SourceConfig,
    cache: PRCache,
) -> list[PullRequest]:
    all_prs = client.list_merged_prs(since=config.merged_after)
    new_prs = []
    for pr in all_prs:
        if cache.is_processed(config.repo, pr.number):
            continue
        new_prs.append(pr)
        log.info("pr_discovered", pr_number=pr.number, title=pr.title)

    return new_prs
