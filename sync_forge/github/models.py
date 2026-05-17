from datetime import datetime

from pydantic import BaseModel, Field


class PRFile(BaseModel):
    filename: str
    status: str = ""
    patch: str = ""


class PullRequest(BaseModel):
    number: int
    title: str
    merged: bool = False
    merged_at: datetime | None = None
    html_url: str = ""
    diff_url: str = ""
    user_login: str = ""
    merge_commit_sha: str = ""
