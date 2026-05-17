import os
from datetime import datetime, timezone

import structlog

from sync_forge.analysis.crd import pr_touches_crd
from sync_forge.analysis.impact import analyze_impact
from sync_forge.app.config import Config
from sync_forge.budget import BudgetTracker
from sync_forge.claude.executor import ClaudeExecutor
from sync_forge.claude.prompts import PromptRenderer
from sync_forge.claude.validator import validate_diff
from sync_forge.git.client import GitClient
from sync_forge.github.client import GitHubClient
from sync_forge.github.models import PullRequest
from sync_forge.github.poller import poll_merged_prs
from sync_forge.gitlab.client import GitLabClient
from sync_forge.gitlab.merge_requests import (
    branch_name,
    create_impl_mr,
    create_plan_mr,
    impl_branch_name,
)
from sync_forge.gitlab.reviews import (
    collect_unaddressed_comments,
    format_comments_for_prompt,
    post_review_replies,
)
from sync_forge.metrics import mrs_created, prs_discovered, prs_impactful, review_cycles
from sync_forge.workflow.cache import PRCache, PRState
from sync_forge.workflow.states import PRStatus
from sync_forge.workspace.cleanup import cleanup_completed
from sync_forge.workspace.manager import WorkspaceManager

log = structlog.get_logger()

PLAN_TOOLS = (
    "Read,Write,Edit,"
    "Bash(find *),Bash(grep *),Bash(rg *),"
    "Bash(git log*),Bash(git diff*),"
    "Bash(ls *),Bash(cat *)"
)

REVIEW_TOOLS = (
    "Read,Write,Edit,"
    "Bash(find *),Bash(grep *),Bash(rg *),"
    "Bash(cat *),Bash(ls *)"
)

IMPL_TOOLS = "Read,Write,Edit,Bash"


class WorkflowEngine:
    def __init__(
        self,
        config: Config,
        github: GitHubClient,
        gitlab_client: GitLabClient,
        git_client: GitClient,
        executor: ClaudeExecutor,
        prompts: PromptRenderer,
        cache: PRCache,
        workspace_mgr: WorkspaceManager,
        budget: BudgetTracker,
    ):
        self.config = config
        self.github = github
        self.gitlab_client = gitlab_client
        self.git_client = git_client
        self.executor = executor
        self.prompts = prompts
        self.cache = cache
        self.workspace_mgr = workspace_mgr
        self.budget = budget

    def run_cycle(self):
        log.info("cycle_start")
        self._discover_new_prs()
        self._process_discovered()
        self._process_planning()
        self._process_waiting_plan_review()
        self._process_plan_merged()
        self._process_waiting_impl_review()
        self._check_mr_status()
        self._cleanup_completed()
        log.info("cycle_end")

    # ── Discovery ──

    def _discover_new_prs(self):
        new_prs = poll_merged_prs(self.github, self.config.source, self.cache)
        for pr in new_prs:
            prs_discovered.labels(repo=self.config.source.repo).inc()
            files = self.github.get_pr_files(pr.number)
            crd_files = pr_touches_crd(files, self.config.crd.watched_paths)

            if not crd_files:
                self.cache.set(
                    self.config.source.repo,
                    pr.number,
                    PRState(
                        status=PRStatus.SKIPPED,
                        source_pr_number=pr.number,
                        source_repo=self.config.source.repo,
                        impact_reason="No CRD files changed",
                    ),
                )
                log.info("pr_skipped_no_crd", pr_number=pr.number)
                continue

            self.cache.set(
                self.config.source.repo,
                pr.number,
                PRState(
                    status=PRStatus.DISCOVERED,
                    source_pr_number=pr.number,
                    source_repo=self.config.source.repo,
                ),
            )

    # ── Impact Analysis ──

    def _process_discovered(self):
        for state in self.cache.get_by_status(PRStatus.DISCOVERED):
            pr_key = f"{state.source_repo}#{state.source_pr_number}"
            try:
                self._run_impact_analysis(state)
            except Exception:
                log.exception("impact_analysis_failed", pr_key=pr_key)
                self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.FAILED)

    def _run_impact_analysis(self, state: PRState):
        pr_number = state.source_pr_number

        crd_diff = self._get_crd_diff(pr_number)
        if not crd_diff:
            self.cache.transition(state.source_repo, pr_number, PRStatus.SKIPPED)
            return

        ws = self.workspace_mgr.create(pr_number)
        pr_key = f"{state.source_repo}#{pr_number}"

        result = analyze_impact(
            self.executor, self.prompts, crd_diff, pr_key, ws.root,
        )

        if not result.impact:
            log.info("pr_no_impact", pr_number=pr_number, reason=result.reason)
            self.cache.transition(state.source_repo, pr_number, PRStatus.SKIPPED)
            state.impact_reason = result.reason
            return

        prs_impactful.labels(repo=state.source_repo).inc()
        log.info(
            "pr_impact_detected",
            pr_number=pr_number,
            reason=result.reason,
            changed_fields=result.changed_fields,
        )
        state.impact_reason = result.reason
        state.changed_fields = result.changed_fields
        self.cache.transition(state.source_repo, pr_number, PRStatus.PLANNING)

    # ── Plan Generation ──

    def _process_planning(self):
        for state in self.cache.get_by_status(PRStatus.PLANNING):
            pr_key = f"{state.source_repo}#{state.source_pr_number}"
            try:
                self._generate_plan(state)
            except Exception:
                log.exception("plan_generation_failed", pr_key=pr_key)
                state.failed_claude_runs += 1
                if state.failed_claude_runs >= self.config.escalation.max_failed_claude_runs:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)
                else:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.FAILED)

    def _generate_plan(self, state: PRState):
        pr_number = state.source_pr_number
        pr_key = f"{state.source_repo}#{pr_number}"

        ws = self.workspace_mgr.get(pr_number)

        self.git_client.clone_path = ws.repo_dir
        self.git_client.ensure_repo_cloned()

        branch = branch_name(self.config, pr_number)
        self.git_client.create_branch(branch)

        crd_diff = self._get_crd_diff(pr_number)
        pr_html_url = f"https://github.com/{state.source_repo}/pull/{pr_number}"

        prompt = self.prompts.render(
            "plan_generation.md",
            SOURCE_PR_URL=pr_html_url,
            CRD_DIFF=crd_diff or "",
            IMPACT_REASON=state.impact_reason,
            CHANGED_FIELDS=", ".join(state.changed_fields),
        )

        self.executor.run(
            phase="plan_generation",
            pr_key=pr_key,
            prompt=prompt,
            tools=PLAN_TOOLS,
            cwd=ws.repo_dir,
            max_turns=self.config.claude.max_turns_plan,
            max_budget=self.config.claude.max_budget_plan_usd,
        )

        valid, unauthorized = validate_diff(self.git_client, ["plan.md"])
        if not valid:
            log.warning("plan_unauthorized_files", pr_number=pr_number, files=unauthorized)

        plan_file = os.path.join(ws.repo_dir, "plan.md")
        if not os.path.isfile(plan_file):
            log.error("plan_not_created", pr_number=pr_number)
            self.cache.transition(state.source_repo, pr_number, PRStatus.FAILED)
            return

        self.git_client.add("plan.md")
        self.git_client.commit(f"plan: {self.config.project_name} PR #{pr_number} CRD update")
        self.git_client.push_branch(branch)

        with open(plan_file) as f:
            plan_content = f.read()

        pr = PullRequest(
            number=pr_number,
            title=f"PR #{pr_number}",
            html_url=pr_html_url,
        )

        _, mr_iid = create_plan_mr(
            self.gitlab_client, self.config, pr, plan_content,
        )

        state.plan_branch = branch
        state.plan_mr_iid = mr_iid
        mrs_created.inc()
        self.cache.transition(state.source_repo, pr_number, PRStatus.WAITING_PLAN_REVIEW)

    # ── Plan Review ──

    def _process_waiting_plan_review(self):
        for state in self.cache.get_by_status(PRStatus.WAITING_PLAN_REVIEW):
            pr_key = f"{state.source_repo}#{state.source_pr_number}"
            if state.plan_mr_iid is None:
                continue

            if state.revision_count >= self.config.review.max_revision_cycles_per_mr:
                log.warning("plan_review_cycles_exhausted", pr_key=pr_key)
                self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)
                continue

            try:
                self._handle_plan_review(state)
            except Exception:
                log.exception("plan_review_handling_failed", pr_key=pr_key)
                state.failed_claude_runs += 1
                if state.failed_claude_runs >= self.config.escalation.max_failed_claude_runs:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)

    def _handle_plan_review(self, state: PRState):
        mr_iid = state.plan_mr_iid
        pr_number = state.source_pr_number
        pr_key = f"{state.source_repo}#{pr_number}"

        comments = collect_unaddressed_comments(self.gitlab_client, mr_iid)
        if not comments:
            return

        log.info("plan_review_comments_found", pr_key=pr_key, count=len(comments))
        self.cache.transition(state.source_repo, pr_number, PRStatus.PLAN_REVISING)

        ws = self.workspace_mgr.get(pr_number)
        self.git_client.clone_path = ws.repo_dir
        self.git_client.ensure_repo_cloned()
        self.git_client.checkout_branch(state.plan_branch)

        replies_file = os.path.join(ws.repo_dir, "review-replies.json")
        if os.path.exists(replies_file):
            os.remove(replies_file)

        formatted = format_comments_for_prompt(comments)
        prompt = self.prompts.render("review_remediation.md", COMMENTS=formatted)

        self.executor.run(
            phase="review_remediation",
            pr_key=pr_key,
            prompt=prompt,
            tools=REVIEW_TOOLS,
            cwd=ws.repo_dir,
            max_turns=self.config.claude.max_turns_review,
            max_budget=self.config.claude.max_budget_review_usd,
        )

        valid, unauthorized = validate_diff(self.git_client, ["plan.md", "review-replies.json"])
        if not valid:
            log.warning("plan_review_unauthorized_files", pr_number=pr_number, files=unauthorized)

        has_changes = bool(self.git_client.status("plan.md"))
        if has_changes:
            self.git_client.add("plan.md")
            self.git_client.commit(
                f"plan: {self.config.project_name} PR #{pr_number} address review comments"
            )
            self.git_client.push_branch(state.plan_branch, force=True)

        post_review_replies(
            self.gitlab_client, mr_iid, comments, replies_file, has_changes,
        )

        state.revision_count += 1
        review_cycles.inc()
        self.cache.transition(state.source_repo, pr_number, PRStatus.WAITING_PLAN_REVIEW)

    # ── Implementation ──

    def _process_plan_merged(self):
        for state in self.cache.get_by_status(PRStatus.PLAN_MERGED):
            pr_key = f"{state.source_repo}#{state.source_pr_number}"
            try:
                self._generate_implementation(state)
            except Exception:
                log.exception("implementation_failed", pr_key=pr_key)
                state.failed_claude_runs += 1
                if state.failed_claude_runs >= self.config.escalation.max_failed_claude_runs:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)
                else:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.FAILED)

    def _generate_implementation(self, state: PRState):
        pr_number = state.source_pr_number
        pr_key = f"{state.source_repo}#{pr_number}"

        ws = self.workspace_mgr.get(pr_number)
        if ws is None:
            ws = self.workspace_mgr.create(pr_number)

        self.git_client.clone_path = ws.repo_dir
        self.git_client.ensure_repo_cloned()

        self.cache.transition(state.source_repo, pr_number, PRStatus.IMPLEMENTING)

        plan_file = os.path.join(ws.repo_dir, "plan.md")
        if not os.path.isfile(plan_file):
            log.error("plan_md_not_found", pr_number=pr_number)
            self.cache.transition(state.source_repo, pr_number, PRStatus.FAILED)
            return

        with open(plan_file) as f:
            plan_content = f.read()

        branch = impl_branch_name(self.config, pr_number)
        self.git_client.create_branch(branch)

        crd_diff = self._get_crd_diff(pr_number)
        pr_html_url = f"https://github.com/{state.source_repo}/pull/{pr_number}"

        prompt = self.prompts.render(
            "implementation.md",
            SOURCE_PR_URL=pr_html_url,
            CRD_DIFF=crd_diff or "",
            CHANGED_FIELDS=", ".join(state.changed_fields),
            PLAN_CONTENT=plan_content,
        )

        self.executor.run(
            phase="implementation",
            pr_key=pr_key,
            prompt=prompt,
            tools=IMPL_TOOLS,
            cwd=ws.repo_dir,
            max_turns=self.config.claude.max_turns_impl,
            max_budget=self.config.claude.max_budget_impl_usd,
        )

        if not self.git_client.status():
            log.warning("implementation_no_changes", pr_number=pr_number)
            self.cache.transition(state.source_repo, pr_number, PRStatus.FAILED)
            return

        self.git_client.add(".")
        self.git_client.commit(f"impl: {self.config.project_name} PR #{pr_number} CRD implementation")
        self.git_client.push_branch(branch)

        pr = PullRequest(
            number=pr_number,
            title=f"PR #{pr_number}",
            html_url=pr_html_url,
        )

        _, mr_iid = create_impl_mr(
            self.gitlab_client, self.config, pr, plan_mr_iid=state.plan_mr_iid,
        )

        state.impl_branch = branch
        state.impl_mr_iid = mr_iid
        mrs_created.inc()
        self.cache.transition(state.source_repo, pr_number, PRStatus.WAITING_IMPL_REVIEW)

    # ── Implementation Review ──

    def _process_waiting_impl_review(self):
        for state in self.cache.get_by_status(PRStatus.WAITING_IMPL_REVIEW):
            pr_key = f"{state.source_repo}#{state.source_pr_number}"
            if state.impl_mr_iid is None:
                continue

            if state.impl_revision_count >= self.config.review.max_revision_cycles_per_mr:
                log.warning("impl_review_cycles_exhausted", pr_key=pr_key)
                self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)
                continue

            try:
                self._handle_impl_review(state)
            except Exception:
                log.exception("impl_review_handling_failed", pr_key=pr_key)
                state.failed_claude_runs += 1
                if state.failed_claude_runs >= self.config.escalation.max_failed_claude_runs:
                    self.cache.transition(state.source_repo, state.source_pr_number, PRStatus.ESCALATED)

    def _handle_impl_review(self, state: PRState):
        mr_iid = state.impl_mr_iid
        pr_number = state.source_pr_number
        pr_key = f"{state.source_repo}#{pr_number}"

        comments = collect_unaddressed_comments(self.gitlab_client, mr_iid)
        if not comments:
            return

        log.info("impl_review_comments_found", pr_key=pr_key, count=len(comments))
        self.cache.transition(state.source_repo, pr_number, PRStatus.IMPL_REVISING)

        ws = self.workspace_mgr.get(pr_number)
        self.git_client.clone_path = ws.repo_dir
        self.git_client.ensure_repo_cloned()
        self.git_client.checkout_branch(state.impl_branch)

        replies_file = os.path.join(ws.repo_dir, "review-replies.json")
        if os.path.exists(replies_file):
            os.remove(replies_file)

        formatted = format_comments_for_prompt(comments)
        prompt = self.prompts.render("impl_review_remediation.md", COMMENTS=formatted)

        self.executor.run(
            phase="impl_review_remediation",
            pr_key=pr_key,
            prompt=prompt,
            tools=IMPL_TOOLS,
            cwd=ws.repo_dir,
            max_turns=self.config.claude.max_turns_review,
            max_budget=self.config.claude.max_budget_review_usd,
        )

        has_changes = bool(self.git_client.status())
        if has_changes:
            self.git_client.add(".")
            self.git_client.commit(
                f"impl: {self.config.project_name} PR #{pr_number} address review comments"
            )
            self.git_client.push_branch(state.impl_branch, force=True)

        post_review_replies(
            self.gitlab_client, mr_iid, comments, replies_file, has_changes,
        )

        state.impl_revision_count += 1
        review_cycles.inc()
        self.cache.transition(state.source_repo, pr_number, PRStatus.WAITING_IMPL_REVIEW)

    # ── MR Status Checks ──

    def _check_mr_status(self):
        plan_statuses = {PRStatus.WAITING_PLAN_REVIEW, PRStatus.PLAN_REVISING}
        impl_statuses = {PRStatus.WAITING_IMPL_REVIEW, PRStatus.IMPL_REVISING}

        for state in list(self.cache._cache.values()):
            if state.status in plan_statuses and state.plan_mr_iid is not None:
                try:
                    mr_state = self.gitlab_client.get_mr_state(state.plan_mr_iid)
                except Exception:
                    continue
                if mr_state == "merged":
                    log.info("plan_mr_merged", pr_number=state.source_pr_number, mr_iid=state.plan_mr_iid)
                    state.status = PRStatus.PLAN_MERGED
                    state.updated_at = datetime.now(timezone.utc)
                elif mr_state == "closed":
                    log.info("plan_mr_closed", pr_number=state.source_pr_number, mr_iid=state.plan_mr_iid)
                    state.status = PRStatus.CLOSED
                    state.updated_at = datetime.now(timezone.utc)

            elif state.status in impl_statuses and state.impl_mr_iid is not None:
                try:
                    mr_state = self.gitlab_client.get_mr_state(state.impl_mr_iid)
                except Exception:
                    continue
                if mr_state == "merged":
                    log.info("impl_mr_merged", pr_number=state.source_pr_number, mr_iid=state.impl_mr_iid)
                    state.status = PRStatus.MERGED
                    state.updated_at = datetime.now(timezone.utc)
                elif mr_state == "closed":
                    log.info("impl_mr_closed", pr_number=state.source_pr_number, mr_iid=state.impl_mr_iid)
                    state.status = PRStatus.CLOSED
                    state.updated_at = datetime.now(timezone.utc)

    # ── Cleanup ──

    def _cleanup_completed(self):
        cleanup_completed(self.cache, self.workspace_mgr)

    # ── Helpers ──

    def _get_crd_diff(self, pr_number: int) -> str:
        files = self.github.get_pr_files(pr_number)
        crd_files = pr_touches_crd(files, self.config.crd.watched_paths)
        if not crd_files:
            return ""
        patches = []
        for f in crd_files:
            if f.patch:
                patches.append(f"--- {f.filename}\n{f.patch}")
        return "\n\n".join(patches)
