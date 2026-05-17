import json
from dataclasses import dataclass, field

import structlog

from sync_forge.claude.executor import ClaudeExecutor
from sync_forge.claude.parser import parse_json_from_text
from sync_forge.claude.prompts import PromptRenderer

log = structlog.get_logger()

IMPACT_TOOLS = "Read,Bash(cat *)"


@dataclass
class ImpactResult:
    impact: bool = False
    reason: str = ""
    changed_fields: list[str] = field(default_factory=list)


def analyze_impact(
    executor: ClaudeExecutor,
    prompts: PromptRenderer,
    crd_diff: str,
    pr_key: str,
    workspace_path: str,
) -> ImpactResult:
    prompt = prompts.render("impact_analysis.md", CRD_DIFF=crd_diff)

    exit_code, output = executor.run(
        phase="impact_analysis",
        pr_key=pr_key,
        prompt=prompt,
        tools=IMPACT_TOOLS,
        cwd=workspace_path,
    )

    result_text = output.get("result", "")
    parsed = parse_json_from_text(result_text)

    if parsed is None:
        log.warning("impact_analysis_parse_failed", pr_key=pr_key)
        return ImpactResult(impact=True, reason="Failed to parse impact analysis — treating as impactful")

    return ImpactResult(
        impact=parsed.get("impact", False),
        reason=parsed.get("reason", ""),
        changed_fields=parsed.get("changed_fields", []),
    )
