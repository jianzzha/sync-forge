import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

import structlog

from sync_forge.workflow.states import PRStatus, validate_transition

log = structlog.get_logger()


@dataclass
class PRState:
    status: PRStatus
    source_pr_number: int
    source_repo: str
    plan_branch: str = ""
    plan_mr_iid: int | None = None
    impl_branch: str = ""
    impl_mr_iid: int | None = None
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    revision_count: int = 0
    impl_revision_count: int = 0
    failed_claude_runs: int = 0
    impact_reason: str = ""
    changed_fields: list[str] = field(default_factory=list)


class PRCache:
    def __init__(self):
        self._cache: dict[str, PRState] = {}

    def _key(self, repo: str, pr_number: int) -> str:
        return f"github:{repo}#{pr_number}"

    def get(self, repo: str, pr_number: int) -> PRState | None:
        return self._cache.get(self._key(repo, pr_number))

    def set(self, repo: str, pr_number: int, state: PRState):
        key = self._key(repo, pr_number)
        state.updated_at = datetime.now(timezone.utc)
        self._cache[key] = state
        log.info("cache_set", key=key, status=state.status.value)

    def is_processed(self, repo: str, pr_number: int) -> bool:
        return self._key(repo, pr_number) in self._cache

    def transition(self, repo: str, pr_number: int, new_status: PRStatus):
        key = self._key(repo, pr_number)
        state = self._cache.get(key)
        if state is None:
            log.warning("cache_transition_missing", key=key, target=new_status.value)
            return
        if not validate_transition(state.status, new_status):
            log.warning(
                "cache_invalid_transition",
                key=key,
                current=state.status.value,
                target=new_status.value,
            )
            return
        old = state.status.value
        state.status = new_status
        state.updated_at = datetime.now(timezone.utc)
        log.info("cache_transition", key=key, old_status=old, new_status=new_status.value)

    def get_by_status(self, status: PRStatus) -> list[PRState]:
        return [s for s in self._cache.values() if s.status == status]

    def all_active(self) -> list[PRState]:
        terminal = {PRStatus.SKIPPED, PRStatus.MERGED, PRStatus.CLOSED, PRStatus.FAILED, PRStatus.ESCALATED}
        return [s for s in self._cache.values() if s.status not in terminal]

    def rebuild_from_gitlab(self, gitlab_client, config):
        log.info("cache_rebuilding")

        plan_branch_re = re.compile(
            rf"^plan/{re.escape(config.project_name)}-pr-(\d+)$"
        )
        impl_branch_re = re.compile(
            rf"^impl/{re.escape(config.project_name)}-pr-(\d+)$"
        )

        # Pass 1: scan plan MRs
        try:
            plan_mrs = gitlab_client.get_all_mrs_by_prefix(f"ai-plan: {config.project_name}")
        except Exception:
            log.exception("cache_rebuild_plan_mrs_failed")
            plan_mrs = []

        plan_info: dict[int, tuple] = {}
        for mr in plan_mrs:
            match = plan_branch_re.match(mr.source_branch)
            if not match:
                continue
            pr_number = int(match.group(1))
            plan_info[pr_number] = (mr.source_branch, mr.iid, mr.state)

        # Pass 2: scan impl MRs
        try:
            impl_mrs = gitlab_client.get_all_mrs_by_prefix(f"ai-impl: {config.project_name}")
        except Exception:
            log.exception("cache_rebuild_impl_mrs_failed")
            impl_mrs = []

        impl_info: dict[int, tuple] = {}
        for mr in impl_mrs:
            match = impl_branch_re.match(mr.source_branch)
            if not match:
                continue
            pr_number = int(match.group(1))
            impl_info[pr_number] = (mr.source_branch, mr.iid, mr.state)

        # Pass 3: determine status for each PR
        all_pr_numbers = set(plan_info.keys()) | set(impl_info.keys())
        for pr_number in all_pr_numbers:
            plan = plan_info.get(pr_number)
            impl = impl_info.get(pr_number)

            state = PRState(
                status=PRStatus.DISCOVERED,
                source_pr_number=pr_number,
                source_repo=config.source.repo,
            )

            if plan:
                state.plan_branch = plan[0]
                state.plan_mr_iid = plan[1]

            if impl:
                state.impl_branch = impl[0]
                state.impl_mr_iid = impl[1]

            if impl:
                impl_state = impl[2]
                if impl_state == "merged":
                    state.status = PRStatus.MERGED
                elif impl_state == "closed":
                    state.status = PRStatus.CLOSED
                else:
                    state.status = PRStatus.WAITING_IMPL_REVIEW
            elif plan:
                plan_state = plan[2]
                if plan_state == "merged":
                    state.status = PRStatus.PLAN_MERGED
                elif plan_state == "closed":
                    state.status = PRStatus.CLOSED
                else:
                    state.status = PRStatus.WAITING_PLAN_REVIEW

            self._cache[self._key(config.source.repo, pr_number)] = state
            log.info(
                "cache_rebuilt_mr",
                pr_number=pr_number,
                plan_mr_iid=state.plan_mr_iid,
                impl_mr_iid=state.impl_mr_iid,
                status=state.status.value,
            )

        log.info("cache_rebuild_complete", count=len(self._cache))
