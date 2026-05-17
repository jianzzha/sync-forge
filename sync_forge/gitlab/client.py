import gitlab
import structlog

log = structlog.get_logger()


class GitLabClient:
    def __init__(self, url: str, token: str, repo: str):
        self._gl = gitlab.Gitlab(url, private_token=token)
        self._project = self._gl.projects.get(repo)
        self.repo = repo

    def create_branch(self, branch_name: str, ref: str = "main") -> bool:
        try:
            self._project.branches.create({"branch": branch_name, "ref": ref})
            log.info("branch_created", branch=branch_name, ref=ref)
            return True
        except gitlab.exceptions.GitlabCreateError as e:
            if "already exists" in str(e):
                log.info("branch_exists", branch=branch_name)
                return True
            log.error("branch_create_failed", branch=branch_name, error=str(e))
            return False

    def push_file(self, branch: str, file_path: str, content: str, commit_msg: str):
        self._project.files.create({
            "file_path": file_path,
            "branch": branch,
            "content": content,
            "commit_message": commit_msg,
        })
        log.info("file_pushed", branch=branch, file_path=file_path)

    def update_file(self, branch: str, file_path: str, content: str, commit_msg: str):
        f = self._project.files.get(file_path, ref=branch)
        f.content = content
        f.save(branch=branch, commit_message=commit_msg)
        log.info("file_updated", branch=branch, file_path=file_path)

    def create_mr(
        self,
        source_branch: str,
        title: str,
        description: str,
        target_branch: str = "main",
    ) -> int:
        mr = self._project.mergerequests.create({
            "source_branch": source_branch,
            "target_branch": target_branch,
            "title": title,
            "description": description,
        })
        log.info("mr_created", mr_iid=mr.iid, title=title)
        return mr.iid

    def get_mr_state(self, mr_iid: int) -> str:
        mr = self._project.mergerequests.get(mr_iid)
        return mr.state

    def get_mr_discussions(self, mr_iid: int) -> list:
        mr = self._project.mergerequests.get(mr_iid)
        return list(mr.discussions.list(iterator=True))

    def reply_to_discussion(self, mr_iid: int, discussion_id: str, body: str):
        mr = self._project.mergerequests.get(mr_iid)
        discussion = mr.discussions.get(discussion_id)
        discussion.notes.create({"body": body})

    def resolve_discussion(self, mr_iid: int, discussion_id: str):
        mr = self._project.mergerequests.get(mr_iid)
        discussion = mr.discussions.get(discussion_id)
        discussion.resolved = True
        discussion.save()

    def add_reaction(self, mr_iid: int, note_id: int, emoji: str = "eyes"):
        mr = self._project.mergerequests.get(mr_iid)
        note = mr.notes.get(note_id)
        try:
            note.awardemojis.create({"name": emoji})
        except gitlab.exceptions.GitlabCreateError:
            pass

    def note_has_reaction(self, mr_iid: int, note_id: int, emoji: str = "eyes") -> bool:
        mr = self._project.mergerequests.get(mr_iid)
        note = mr.notes.get(note_id)
        try:
            emojis = note.awardemojis.list()
            return any(e.name == emoji for e in emojis)
        except Exception:
            return False

    def get_open_mrs(self, title_prefix: str = "ai-plan:") -> list:
        mrs = self._project.mergerequests.list(state="opened", iterator=True)
        return [mr for mr in mrs if mr.title.startswith(title_prefix)]

    def get_all_mrs_by_prefix(self, title_prefix: str = "ai-plan:") -> list:
        mrs = self._project.mergerequests.list(state="all", iterator=True)
        return [mr for mr in mrs if mr.title.startswith(title_prefix)]

    def check_connectivity(self) -> bool:
        try:
            self._project.attributes
            return True
        except Exception:
            return False
