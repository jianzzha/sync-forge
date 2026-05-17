from sync_forge.workflow.states import PRStatus, validate_transition


def test_discovered_to_planning():
    assert validate_transition(PRStatus.DISCOVERED, PRStatus.PLANNING)


def test_discovered_to_skipped():
    assert validate_transition(PRStatus.DISCOVERED, PRStatus.SKIPPED)


def test_discovered_to_failed():
    assert validate_transition(PRStatus.DISCOVERED, PRStatus.FAILED)


def test_discovered_to_merged_invalid():
    assert not validate_transition(PRStatus.DISCOVERED, PRStatus.MERGED)


def test_planning_to_waiting_plan_review():
    assert validate_transition(PRStatus.PLANNING, PRStatus.WAITING_PLAN_REVIEW)


def test_waiting_plan_review_to_plan_revising():
    assert validate_transition(PRStatus.WAITING_PLAN_REVIEW, PRStatus.PLAN_REVISING)


def test_plan_revising_to_waiting_plan_review():
    assert validate_transition(PRStatus.PLAN_REVISING, PRStatus.WAITING_PLAN_REVIEW)


def test_waiting_plan_review_to_plan_merged():
    assert validate_transition(PRStatus.WAITING_PLAN_REVIEW, PRStatus.PLAN_MERGED)


def test_plan_merged_to_implementing():
    assert validate_transition(PRStatus.PLAN_MERGED, PRStatus.IMPLEMENTING)


def test_implementing_to_waiting_impl_review():
    assert validate_transition(PRStatus.IMPLEMENTING, PRStatus.WAITING_IMPL_REVIEW)


def test_waiting_impl_review_to_impl_revising():
    assert validate_transition(PRStatus.WAITING_IMPL_REVIEW, PRStatus.IMPL_REVISING)


def test_impl_revising_to_waiting_impl_review():
    assert validate_transition(PRStatus.IMPL_REVISING, PRStatus.WAITING_IMPL_REVIEW)


def test_waiting_impl_review_to_merged():
    assert validate_transition(PRStatus.WAITING_IMPL_REVIEW, PRStatus.MERGED)


def test_terminal_states_no_transitions():
    for terminal in [PRStatus.SKIPPED, PRStatus.MERGED, PRStatus.CLOSED, PRStatus.FAILED, PRStatus.ESCALATED]:
        for target in PRStatus:
            assert not validate_transition(terminal, target)
