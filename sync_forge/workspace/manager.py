import os
import shutil
from dataclasses import dataclass

import structlog

from sync_forge.app.config import Config

log = structlog.get_logger()


@dataclass
class Workspace:
    root: str
    repo_dir: str
    prompts_dir: str
    outputs_dir: str
    logs_dir: str


class WorkspaceManager:
    def __init__(self, config: Config):
        self.work_dir = config.work_dir
        self.project_name = config.project_name

    def _workspace_name(self, pr_number: int) -> str:
        return f"{self.project_name}-pr-{pr_number}"

    def _workspace_root(self, pr_number: int) -> str:
        return os.path.join(self.work_dir, self._workspace_name(pr_number))

    def create(self, pr_number: int) -> Workspace:
        root = self._workspace_root(pr_number)
        ws = Workspace(
            root=root,
            repo_dir=os.path.join(root, "target-repo"),
            prompts_dir=os.path.join(root, "prompts"),
            outputs_dir=os.path.join(root, "outputs"),
            logs_dir=os.path.join(root, "logs"),
        )
        for d in [ws.repo_dir, ws.prompts_dir, ws.outputs_dir, ws.logs_dir]:
            os.makedirs(d, exist_ok=True)
        log.info("workspace_created", pr_number=pr_number, root=root)
        return ws

    def get(self, pr_number: int) -> Workspace:
        root = self._workspace_root(pr_number)
        return Workspace(
            root=root,
            repo_dir=os.path.join(root, "target-repo"),
            prompts_dir=os.path.join(root, "prompts"),
            outputs_dir=os.path.join(root, "outputs"),
            logs_dir=os.path.join(root, "logs"),
        )

    def exists(self, pr_number: int) -> bool:
        return os.path.isdir(self._workspace_root(pr_number))

    def cleanup(self, pr_number: int):
        root = self._workspace_root(pr_number)
        if os.path.isdir(root):
            shutil.rmtree(root)
            log.info("workspace_cleaned", pr_number=pr_number)
