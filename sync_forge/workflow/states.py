from enum import Enum


class PRStatus(str, Enum):
    DISCOVERED = "discovered"
    SKIPPED = "skipped"
    PLANNING = "planning"
    WAITING_PLAN_REVIEW = "waiting_plan_review"
    PLAN_REVISING = "plan_revising"
    PLAN_MERGED = "plan_merged"
    IMPLEMENTING = "implementing"
    WAITING_IMPL_REVIEW = "waiting_impl_review"
    IMPL_REVISING = "impl_revising"
    MERGED = "merged"
    CLOSED = "closed"
    FAILED = "failed"
    ESCALATED = "escalated"


TRANSITIONS: dict[PRStatus, set[PRStatus]] = {
    PRStatus.DISCOVERED: {PRStatus.SKIPPED, PRStatus.PLANNING, PRStatus.FAILED},
    PRStatus.PLANNING: {PRStatus.WAITING_PLAN_REVIEW, PRStatus.FAILED, PRStatus.ESCALATED},
    PRStatus.WAITING_PLAN_REVIEW: {PRStatus.PLAN_REVISING, PRStatus.PLAN_MERGED, PRStatus.CLOSED, PRStatus.ESCALATED},
    PRStatus.PLAN_REVISING: {PRStatus.WAITING_PLAN_REVIEW, PRStatus.FAILED, PRStatus.ESCALATED},
    PRStatus.PLAN_MERGED: {PRStatus.IMPLEMENTING, PRStatus.FAILED},
    PRStatus.IMPLEMENTING: {PRStatus.WAITING_IMPL_REVIEW, PRStatus.FAILED, PRStatus.ESCALATED},
    PRStatus.WAITING_IMPL_REVIEW: {PRStatus.IMPL_REVISING, PRStatus.MERGED, PRStatus.CLOSED, PRStatus.ESCALATED},
    PRStatus.IMPL_REVISING: {PRStatus.WAITING_IMPL_REVIEW, PRStatus.FAILED, PRStatus.ESCALATED},
    PRStatus.SKIPPED: set(),
    PRStatus.MERGED: set(),
    PRStatus.CLOSED: set(),
    PRStatus.FAILED: set(),
    PRStatus.ESCALATED: set(),
}


def validate_transition(current: PRStatus, target: PRStatus) -> bool:
    return target in TRANSITIONS.get(current, set())
