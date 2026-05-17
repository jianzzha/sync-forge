import json
import re


def parse_claude_output(output: dict) -> str:
    return output.get("result", "")


def parse_json_from_text(text: str) -> dict | None:
    fence_pattern = re.compile(r"```(?:json)?\s*\n(.*?)\n```", re.DOTALL)
    match = fence_pattern.search(text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    brace_pattern = re.compile(r"\{[^{}]*\}", re.DOTALL)
    for match in brace_pattern.finditer(text):
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            continue

    return None
