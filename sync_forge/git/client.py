import os
import subprocess
from urllib.parse import urlparse, urlunparse

import structlog

log = structlog.get_logger()


def _authed_url(url: str, token: str) -> str:
    parsed = urlparse(url)
    authed = parsed._replace(netloc=f"oauth2:{token}@{parsed.hostname}")
    return urlunparse(authed)


def _git(clone_path: str, *args, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", clone_path, *args],
        capture_output=True, text=True,
        timeout=kwargs.get("timeout", 300),
        env={**os.environ, "GIT_ASKPASS": "echo", "GIT_TERMINAL_PROMPT": "0"},
    )


class GitClient:
    def __init__(self, clone_url: str, clone_path: str, token: str, default_branch: str = "main"):
        self.clone_url = clone_url
        self.clone_path = clone_path
        self.token = token
        self.default_branch = default_branch

    def ensure_repo_cloned(self):
        os.makedirs(os.path.dirname(self.clone_path), exist_ok=True)

        if os.path.isdir(os.path.join(self.clone_path, ".git")):
            log.info("repo_updating", path=self.clone_path)
            self._update_remote()
            _git(self.clone_path, "fetch", "origin")
            _git(self.clone_path, "checkout", self.default_branch)
            _git(self.clone_path, "reset", "--hard", f"origin/{self.default_branch}")
        else:
            log.info("repo_cloning", url=self.clone_url, path=self.clone_path)
            url = _authed_url(self.clone_url, self.token)
            subprocess.run(
                ["git", "clone", url, self.clone_path],
                capture_output=True, text=True, timeout=600, check=True,
                env={**os.environ, "GIT_ASKPASS": "echo", "GIT_TERMINAL_PROMPT": "0"},
            )

    def _update_remote(self):
        url = _authed_url(self.clone_url, self.token)
        _git(self.clone_path, "remote", "set-url", "origin", url)

    def create_branch(self, branch: str):
        _git(self.clone_path, "checkout", self.default_branch)
        _git(self.clone_path, "checkout", "-b", branch)

    def checkout_branch(self, branch: str):
        self._update_remote()
        _git(self.clone_path, "fetch", "origin")
        _git(self.clone_path, "checkout", branch)
        _git(self.clone_path, "pull", "origin", branch)

    def status(self, pathspec: str = "") -> str:
        args = ["status", "--porcelain"]
        if pathspec:
            args += ["--", pathspec]
        result = _git(self.clone_path, *args)
        return result.stdout.strip()

    def diff_name_only(self, ref: str = "HEAD") -> list[str]:
        result = _git(self.clone_path, "diff", "--name-only", ref)
        return [line for line in result.stdout.strip().splitlines() if line]

    def add(self, path: str = "."):
        if path == ".":
            _git(self.clone_path, "add", "-A")
        else:
            _git(self.clone_path, "add", path)

    def commit(self, message: str):
        _git(self.clone_path, "commit", "-m", message)

    def push_branch(self, branch: str, force: bool = False) -> bool:
        self._update_remote()
        args = ["push", "-u", "origin", branch]
        if force:
            args.append("--force-with-lease")
        result = _git(self.clone_path, *args, timeout=120)
        if result.returncode != 0:
            log.warning("push_failed", branch=branch, stderr=result.stderr.strip())
            return False
        return True

    def remove_file(self, path: str):
        full_path = os.path.join(self.clone_path, path)
        if os.path.exists(full_path):
            os.remove(full_path)
