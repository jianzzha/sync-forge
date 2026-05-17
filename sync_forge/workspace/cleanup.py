import structlog

from sync_forge.workflow.cache import PRCache
from sync_forge.workflow.states import PRStatus
from sync_forge.workspace.manager import WorkspaceManager

log = structlog.get_logger()

TERMINAL_STATES = {PRStatus.MERGED, PRStatus.CLOSED, PRStatus.FAILED, PRStatus.ESCALATED}


def cleanup_completed(cache: PRCache, workspace_mgr: WorkspaceManager):
    for state in list(cache._cache.values()):
        if state.status in TERMINAL_STATES:
            if workspace_mgr.exists(state.source_pr_number):
                workspace_mgr.cleanup(state.source_pr_number)
