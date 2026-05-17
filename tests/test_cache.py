from sync_forge.workflow.cache import PRCache, PRState
from sync_forge.workflow.states import PRStatus


def test_set_and_get():
    cache = PRCache()
    state = PRState(status=PRStatus.DISCOVERED, source_pr_number=42, source_repo="org/repo")
    cache.set("org/repo", 42, state)
    result = cache.get("org/repo", 42)
    assert result is not None
    assert result.status == PRStatus.DISCOVERED
    assert result.source_pr_number == 42


def test_is_processed():
    cache = PRCache()
    assert not cache.is_processed("org/repo", 42)
    state = PRState(status=PRStatus.SKIPPED, source_pr_number=42, source_repo="org/repo")
    cache.set("org/repo", 42, state)
    assert cache.is_processed("org/repo", 42)


def test_transition_valid():
    cache = PRCache()
    state = PRState(status=PRStatus.DISCOVERED, source_pr_number=1, source_repo="org/repo")
    cache.set("org/repo", 1, state)
    cache.transition("org/repo", 1, PRStatus.PLANNING)
    assert cache.get("org/repo", 1).status == PRStatus.PLANNING


def test_transition_invalid():
    cache = PRCache()
    state = PRState(status=PRStatus.DISCOVERED, source_pr_number=1, source_repo="org/repo")
    cache.set("org/repo", 1, state)
    cache.transition("org/repo", 1, PRStatus.MERGED)
    assert cache.get("org/repo", 1).status == PRStatus.DISCOVERED


def test_get_by_status():
    cache = PRCache()
    cache.set("org/repo", 1, PRState(status=PRStatus.DISCOVERED, source_pr_number=1, source_repo="org/repo"))
    cache.set("org/repo", 2, PRState(status=PRStatus.SKIPPED, source_pr_number=2, source_repo="org/repo"))
    cache.set("org/repo", 3, PRState(status=PRStatus.DISCOVERED, source_pr_number=3, source_repo="org/repo"))
    discovered = cache.get_by_status(PRStatus.DISCOVERED)
    assert len(discovered) == 2


def test_all_active():
    cache = PRCache()
    cache.set("org/repo", 1, PRState(status=PRStatus.WAITING_PLAN_REVIEW, source_pr_number=1, source_repo="org/repo"))
    cache.set("org/repo", 2, PRState(status=PRStatus.MERGED, source_pr_number=2, source_repo="org/repo"))
    cache.set("org/repo", 3, PRState(status=PRStatus.PLANNING, source_pr_number=3, source_repo="org/repo"))
    active = cache.all_active()
    assert len(active) == 2


def test_impl_fields():
    cache = PRCache()
    state = PRState(
        status=PRStatus.WAITING_IMPL_REVIEW,
        source_pr_number=10,
        source_repo="org/repo",
        plan_branch="plan/capoa-pr-10",
        plan_mr_iid=5,
        impl_branch="impl/capoa-pr-10",
        impl_mr_iid=8,
        impl_revision_count=1,
    )
    cache.set("org/repo", 10, state)
    result = cache.get("org/repo", 10)
    assert result.plan_branch == "plan/capoa-pr-10"
    assert result.impl_branch == "impl/capoa-pr-10"
    assert result.impl_mr_iid == 8
    assert result.impl_revision_count == 1
