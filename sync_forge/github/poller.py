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
    seen: dict[int, PullRequest] = {}

    if config.pr_numbers:
        for pr_number in config.pr_numbers:
            if cache.is_processed(config.repo, pr_number):
                continue
            pr = client.get_pr(pr_number)
            if pr is not None:
                seen[pr.number] = pr
    else:
        for pr in client.list_merged_prs(since=config.merged_after):
            if not cache.is_processed(config.repo, pr.number):
                seen[pr.number] = pr

    new_prs = list(seen.values())
    for pr in new_prs:
        log.info("pr_discovered", pr_number=pr.number, title=pr.title)

    return new_prs
