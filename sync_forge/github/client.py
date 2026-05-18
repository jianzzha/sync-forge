import base64
from datetime import datetime

import httpx
import structlog

from sync_forge.github.models import PRFile, PullRequest

log = structlog.get_logger()


class GitHubClient:
    def __init__(self, token: str, repo: str):
        self.repo = repo
        self._client = httpx.Client(
            base_url="https://api.github.com",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30.0,
        )

    def list_merged_prs(self, since: datetime, page: int = 1, per_page: int = 50) -> list[PullRequest]:
        prs = []
        while True:
            resp = self._client.get(
                f"/repos/{self.repo}/pulls",
                params={
                    "state": "closed",
                    "sort": "updated",
                    "direction": "desc",
                    "per_page": per_page,
                    "page": page,
                },
            )
            resp.raise_for_status()
            items = resp.json()
            if not items:
                break

            for item in items:
                if not item.get("merged_at"):
                    continue
                merged_at = datetime.fromisoformat(item["merged_at"].replace("Z", "+00:00"))
                if merged_at < since:
                    return prs
                prs.append(PullRequest(
                    number=item["number"],
                    title=item["title"],
                    merged=True,
                    merged_at=merged_at,
                    html_url=item.get("html_url", ""),
                    diff_url=item.get("diff_url", ""),
                    user_login=item.get("user", {}).get("login", ""),
                    merge_commit_sha=item.get("merge_commit_sha", ""),
                ))

            if len(items) < per_page:
                break
            page += 1

        return prs

    def get_pr(self, pr_number: int) -> PullRequest | None:
        resp = self._client.get(f"/repos/{self.repo}/pulls/{pr_number}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        item = resp.json()
        if not item.get("merged_at"):
            return None
        merged_at = datetime.fromisoformat(item["merged_at"].replace("Z", "+00:00"))
        return PullRequest(
            number=item["number"],
            title=item["title"],
            merged=True,
            merged_at=merged_at,
            html_url=item.get("html_url", ""),
            diff_url=item.get("diff_url", ""),
            user_login=item.get("user", {}).get("login", ""),
            merge_commit_sha=item.get("merge_commit_sha", ""),
        )

    def get_pr_files(self, pr_number: int) -> list[PRFile]:
        files = []
        page = 1
        while True:
            resp = self._client.get(
                f"/repos/{self.repo}/pulls/{pr_number}/files",
                params={"per_page": 100, "page": page},
            )
            resp.raise_for_status()
            items = resp.json()
            if not items:
                break
            for item in items:
                files.append(PRFile(
                    filename=item["filename"],
                    status=item.get("status", ""),
                    patch=item.get("patch", ""),
                ))
            if len(items) < 100:
                break
            page += 1
        return files

    def get_pr_diff(self, pr_number: int) -> str:
        resp = self._client.get(
            f"/repos/{self.repo}/pulls/{pr_number}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        resp.raise_for_status()
        return resp.text

    def get_file_content(self, path: str, ref: str) -> str:
        resp = self._client.get(
            f"/repos/{self.repo}/contents/{path}",
            params={"ref": ref},
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("encoding") == "base64":
            return base64.b64decode(data["content"]).decode("utf-8")
        return data.get("content", "")

    def check_connectivity(self) -> bool:
        try:
            resp = self._client.get("/rate_limit")
            return resp.status_code == 200
        except Exception:
            return False

    def close(self):
        self._client.close()
