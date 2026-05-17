import json
import os
import re

import structlog

from sync_forge.gitlab.client import GitLabClient

log = structlog.get_logger()

BOT_MARKER = "<!-- sync-forge -->"
BOT_ACCOUNT_PATTERN = re.compile(r"\[bot\]$|^sync-forge$")


def collect_unaddressed_comments(gitlab_client: GitLabClient, mr_iid: int) -> list[dict]:
    discussions = gitlab_client.get_mr_discussions(mr_iid)
    comments = []

    for discussion in discussions:
        notes = discussion.attributes.get("notes", [])
        if not notes:
            continue

        if discussion.attributes.get("individual_note", False):
            note = notes[0]
            if _should_skip_note(note, gitlab_client, mr_iid):
                continue
            comments.append({
                "type": "issue",
                "discussion_id": discussion.id,
                "note_id": note["id"],
                "body": note.get("body", ""),
                "author": note.get("author", {}).get("username", ""),
            })
        else:
            if _is_resolved(notes):
                continue
            last_note = notes[-1]
            if _should_skip_note(last_note, gitlab_client, mr_iid):
                continue

            comment = {
                "type": "review",
                "discussion_id": discussion.id,
                "note_id": last_note["id"],
                "body": last_note.get("body", ""),
                "author": last_note.get("author", {}).get("username", ""),
            }
            position = last_note.get("position")
            if position:
                comment["path"] = position.get("new_path", "")
                comment["line"] = position.get("new_line")
            comments.append(comment)

    return comments


def _is_resolved(notes: list[dict]) -> bool:
    for note in notes:
        if note.get("resolved") is True or note.get("resolvable") is False:
            return True
    return all(n.get("resolved", False) for n in notes if n.get("resolvable", False))


def _should_skip_note(note: dict, gitlab_client: GitLabClient, mr_iid: int) -> bool:
    body = note.get("body", "")
    if BOT_MARKER in body:
        return True
    author = note.get("author", {}).get("username", "")
    if BOT_ACCOUNT_PATTERN.search(author):
        return True
    if gitlab_client.note_has_reaction(mr_iid, note["id"], "eyes"):
        return True
    return False


def format_comments_for_prompt(comments: list[dict]) -> str:
    if not comments:
        return "No comments to process."
    lines = []
    for c in comments:
        header = (
            f"### Discussion {c['discussion_id']} / Note {c['note_id']} "
            f"(by @{c['author']}) [type: {c['type']}]"
        )
        lines.append(header)
        if c.get("path"):
            loc = f"**File:** `{c['path']}`"
            if c.get("line"):
                loc += f" line {c['line']}"
            lines.append(loc)
        lines.append(c["body"])
        lines.append("\n---\n")
    return "\n".join(lines)


def post_review_replies(
    gitlab_client: GitLabClient,
    mr_iid: int,
    original_comments: list[dict],
    replies_file: str,
    has_changes: bool = True,
):
    if not os.path.isfile(replies_file):
        log.warning("no_replies_file", mr_iid=mr_iid)
        if has_changes:
            _auto_resolve(gitlab_client, mr_iid, original_comments)
        else:
            _post_fallback(gitlab_client, mr_iid, original_comments)
        _mark_seen(gitlab_client, mr_iid, original_comments)
        return

    with open(replies_file) as f:
        replies = json.load(f)

    log.info("posting_replies", mr_iid=mr_iid, count=len(replies))

    for reply_item in replies:
        discussion_id = reply_item.get("discussion_id")
        reply_body = reply_item.get("reply", "")
        resolved = reply_item.get("resolved", True)

        if reply_body:
            body = f"{reply_body}\n\n{BOT_MARKER}"
            gitlab_client.reply_to_discussion(mr_iid, discussion_id, body)

        if resolved:
            try:
                gitlab_client.resolve_discussion(mr_iid, discussion_id)
            except Exception:
                log.warning("resolve_failed", discussion_id=discussion_id)

    os.remove(replies_file)
    _mark_seen(gitlab_client, mr_iid, original_comments)


def _auto_resolve(gitlab_client: GitLabClient, mr_iid: int, comments: list[dict]):
    for c in comments:
        if c["type"] == "review":
            body = f"Addressed in latest commit.\n\n{BOT_MARKER}"
            gitlab_client.reply_to_discussion(mr_iid, c["discussion_id"], body)
            try:
                gitlab_client.resolve_discussion(mr_iid, c["discussion_id"])
            except Exception:
                pass


def _post_fallback(gitlab_client: GitLabClient, mr_iid: int, comments: list[dict]):
    fallback = (
        f"Acknowledged — leaving for maintainer review.\n\n{BOT_MARKER}"
    )
    for c in comments:
        gitlab_client.reply_to_discussion(mr_iid, c["discussion_id"], fallback)


def _mark_seen(gitlab_client: GitLabClient, mr_iid: int, comments: list[dict]):
    for c in comments:
        try:
            gitlab_client.add_reaction(mr_iid, c["note_id"], "eyes")
        except Exception:
            pass
