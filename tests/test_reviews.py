from sync_forge.gitlab.reviews import BOT_MARKER, format_comments_for_prompt


def test_format_comments_empty():
    assert format_comments_for_prompt([]) == "No comments to process."


def test_format_review_comment():
    comments = [
        {
            "type": "review",
            "discussion_id": "d123",
            "note_id": 456,
            "body": "Please fix this.",
            "author": "reviewer",
            "path": "plan.md",
            "line": 10,
        },
    ]
    result = format_comments_for_prompt(comments)
    assert "d123" in result
    assert "456" in result
    assert "@reviewer" in result
    assert "plan.md" in result
    assert "line 10" in result
    assert "Please fix this." in result


def test_format_issue_comment():
    comments = [
        {
            "type": "issue",
            "discussion_id": "d789",
            "note_id": 101,
            "body": "General feedback.",
            "author": "user1",
        },
    ]
    result = format_comments_for_prompt(comments)
    assert "General feedback." in result
    assert "@user1" in result
