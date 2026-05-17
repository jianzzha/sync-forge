import os

import structlog

from sync_forge.git.client import GitClient

log = structlog.get_logger()


def validate_diff(
    git_client: GitClient,
    allowed_files: list[str] | None = None,
) -> tuple[bool, list[str]]:
    if allowed_files is None:
        allowed_files = ["plan.md"]

    changed = git_client.diff_name_only()
    unauthorized = [f for f in changed if os.path.basename(f) not in allowed_files]

    if unauthorized:
        log.warning("unauthorized_modifications", files=unauthorized)
        for f in unauthorized:
            full_path = os.path.join(git_client.clone_path, f)
            if os.path.exists(full_path):
                from sync_forge.git.client import _git
                _git(git_client.clone_path, "checkout", "--", f)
        log.info("unauthorized_modifications_reverted", count=len(unauthorized))

    return len(unauthorized) == 0, unauthorized
